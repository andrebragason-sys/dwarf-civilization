"""How hard the local model works (0.100.261, the efficiency plan of 2026-12-19).

    python ollama_usage.py [hours]        (default 24; the fort being played)

Model-minutes, calls, write and read speed, the context sizes used, and the busiest callers, from
<fort>/ollama-calls.jsonl; and how many hearings were skipped because nothing had changed (history.jsonl).
Targets: the model busy under 10% of real time, a median decision under 15 s.
"""
import collections
import json
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def fort_dir():
    name = (ROOT / 'autonomy-runtime' / 'current-fort.txt').read_text(encoding='utf-8').strip()
    return ROOT / name


def rows(path, since):
    out = []
    if not path.exists():
        return out
    with path.open(encoding='utf-8', errors='replace') as f:
        for line in f:
            try:
                r = json.loads(line)
            except ValueError:
                continue
            try:
                when = float(r.get('start') or r.get('time') or 0)
            except (TypeError, ValueError):
                continue
            if when >= since:
                out.append(r)
    return out


def summary(calls, events, hours):
    done = [r for r in calls if r.get('eval_duration')]
    minutes = sum(float(r.get('seconds') or 0) for r in calls) / 60
    write = [int(r['eval_count']) / (int(r['eval_duration']) / 1e9) for r in done if int(r['eval_duration']) > 0]
    read = []
    for r in done:
        spent = (int(r.get('total_duration') or 0) - int(r['eval_duration']) - int(r.get('load_duration') or 0)) / 1e9
        if spent > 0 and r.get('prompt_eval_count'):
            read.append(int(r['prompt_eval_count']) / spent)
    by = collections.defaultdict(list)
    for r in calls:
        by[r.get('caller')].append(float(r.get('seconds') or 0))
    ctx = collections.Counter((r.get('options') or {}).get('num_ctx') for r in calls)
    skipped = collections.Counter(e.get('event') for e in events if e.get('event') in ('moot_case_unchanged',))
    lines = ['Last %g hours: %d calls, %.0f model-minutes (busy %.0f%% of the time), %d failed.' % (
        hours, len(calls), minutes, 100 * minutes / (hours * 60), sum(1 for r in calls if r.get('error')))]
    if write:
        lines.append('Writes %.1f tokens/s, reads %.0f tokens/s (median). Median call %.0f s.' % (
            statistics.median(write), statistics.median(read) if read else 0,
            statistics.median(float(r.get('seconds') or 0) for r in calls)))
    lines.append('Context sizes: ' + ', '.join('%s x%d' % (k, v) for k, v in ctx.most_common()))
    lines.append('Hearings skipped, nothing new: %d' % skipped.get('moot_case_unchanged', 0))
    lines.append('Busiest callers:')
    for caller, secs in sorted(by.items(), key=lambda kv: -sum(kv[1]))[:10]:
        lines.append('  %-36s %4d calls %6.1f min  %5.0f s each' % (caller, len(secs), sum(secs) / 60, sum(secs) / len(secs)))
    return '\n'.join(lines)


def main(argv):
    hours = float(argv[1]) if len(argv) > 1 else 24.0
    since = time.time() - hours * 3600
    d = fort_dir()
    print(summary(rows(d / 'ollama-calls.jsonl', since), rows(d / 'history.jsonl', since), hours))


if __name__ == '__main__':
    main(sys.argv)
