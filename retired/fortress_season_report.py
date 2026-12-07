"""Judge a one-season survival test from the play monitor's journal. Read-only."""
import argparse
import json
from pathlib import Path

from fortress_ai import ROOT

YEAR_TICKS = 403200
SEASON_TICKS = YEAR_TICKS // 4
MAX_GAP = 2400
MANUAL_EVENTS = {'human_note', 'human_resolution', 'human_reset_recovery_window',
                 'human_acknowledged_losses'}


def evaluate(rows, events=()):
    samples = [(r['fortress'][1], r['survival_safety']) for r in rows]
    if not samples:
        return {'verdict': 'NO DATA', 'failures': [], 'elapsed_ticks': 0}
    failures = []
    times = [s['year'] * YEAR_TICKS + s['tick'] for _, s in samples]
    if len({site for site, _ in samples}) != 1:
        failures.append('More than one fortress appears in this journal')
    gaps = [b - a for a, b in zip(times, times[1:])]
    if any(g < 0 for g in gaps):
        failures.append('The game calendar moved backward (a save was reloaded)')
    if any(g > MAX_GAP for g in gaps):
        failures.append('Game time passed unobserved (largest gap %d ticks)' % max(gaps))
    seen, lost, dire = set(), set(), set()
    for _, s in samples:
        now = set(s['citizen_ids'])
        lost |= seen - now
        seen |= now
        dire |= {n['unit_id'] for n in s['needs'] if n['dire_hunger'] or n['dire_thirst']}
    if lost:
        failures.append('Citizens disappeared (check the game for deaths): %s' % sorted(lost))
    if dire:
        failures.append('Citizens reached dangerous hunger or thirst: %s' % sorted(dire))
    manual = sorted({e['event'] for e in events if e.get('event') in MANUAL_EVENTS})
    if manual:
        failures.append('Manual intervention was recorded: ' + ', '.join(manual))
    elapsed = times[-1] - times[0]
    first, last = samples[0][1], samples[-1][1]
    stocks = {k: [first[k], last[k]] for k in ('drink', 'food')}
    complete = elapsed >= SEASON_TICKS
    if complete:
        for kind, (start, end) in stocks.items():
            if end <= start:
                failures.append('%s did not rise (%d to %d)' % (kind.title(), start, end))
    verdict = 'FAIL' if failures else 'PASS' if complete else 'IN PROGRESS'
    return {'verdict': verdict, 'failures': failures, 'elapsed_ticks': elapsed,
            'season_ticks': SEASON_TICKS, 'citizens': [len(first['citizen_ids']), len(last['citizen_ids'])],
            'drink': stocks['drink'], 'food': stocks['food'],
            'last_hold_reason': rows[-1].get('hold_reason')}


def read_lines(path):
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding='utf-8').splitlines():
        try:
            rows.append(json.loads(line))
        except ValueError:
            pass  # A line cut off by an abrupt stop.
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--state-dir', type=Path, default=ROOT / 'season-test-progress')
    directory = parser.parse_args().state_dir
    result = evaluate(read_lines(directory / 'survival-observations.jsonl'),
                      read_lines(directory / 'history.jsonl'))
    print(json.dumps(result, indent=2))
    print('\nThis cannot see actions you take in the game window. A PASS counts only if you took none.')
    if result['verdict'] != 'NO DATA':
        (directory / 'season-report.json').write_text(json.dumps(result, indent=2), encoding='utf-8')


if __name__ == '__main__':
    main()
