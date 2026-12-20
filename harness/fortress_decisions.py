"""The decision journal and its teacher's reviews (0.100.39; owner, 2026-12-09 23:04: "lets go
with 2 and 3 for now": a record of every decision the local model makes and how the fort
stood after it, and Claude's own answer to each, for judging and later teaching the model).

Every model call is already written to <state>/ollama-calls.jsonl by fortress_model (prompt,
reply, caller, timing), and since 0.100.39 with the fort as it stood ('fort': game time,
citizens, drink, food, mood bands). This module:

  journal     the calls that are decisions (not story writing), each with an id, what the
              model saw and chose, and its outcome: the fort a season later, read from the
              first later call that carries the fort (the planner is asked many times a day);
  reviews     <state>/decision-reviews.jsonl: for a decision, 'agree' or 'better' with the
              answer Claude would have given (in the model's own reply form) and why;
  stats       how often the teacher agrees, by kind of decision: the yardstick for any change
              of prompt or model;
  export      the reviewed decisions as chat examples (system, user, the teacher's answer)
              for fine-tuning later.

    python fortress_decisions.py list [--kind K] [--unreviewed] [--limit N]
    python fortress_decisions.py show ID
    python fortress_decisions.py review ID agree|better [--answer JSON] --why TEXT
    python fortress_decisions.py stats
    python fortress_decisions.py export OUT.jsonl
    python fortress_decisions.py lessons [--all]                    (the model's lessons waiting for a check)
    python fortress_decisions.py lesson N ok|fix|reject --why TEXT [--text NEW]

Lessons (0.100.42): what the model writes in its reviews about how the game works is held
back from every prompt until it is checked here against the game's real mechanics.
"""
import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

from fortress_ai import ROOT

from fortress_whichfort import current_folder
STATE = current_folder()  # 0.100.84: the fort being played (autonomy-runtime/current-fort.json).
SEASON = 403200 // 4
# The callers whose reply is a decision about the fort (story, lore and chronicle are writing).
KINDS = {
    'fortress_planner.choose_focus': 'focus',
    'fortress_priorities.ask_model': 'priorities',
    'fortress_institutions.ask_council': 'institutions',
    'fortress_seasoncouncil.ask': 'season',
    'fortress_moodcouncil.ask': 'moods',
    'fortress_threat.ask': 'threat',
    'fortress_greatworks.ask_council': 'greatworks',
    'fortress_expansion.step': 'expansion',
    'fortress_charter.deliberate': 'charter',
    'fortress_lore.hold_moot': 'moot',
    'fortress_tribunal.judge': 'trial',
    'fortress_lessons.review': 'lessons',
}
VERDICTS = ('agree', 'better')


def calls(state=STATE):
    """Every recorded call, oldest first, with long system prompts restored from their first copy."""
    path = Path(state) / 'ollama-calls.jsonl'
    if not path.exists():
        return []
    prompts, out = {}, []
    with path.open(encoding='utf-8') as handle:
        for line in handle:
            try:
                record = json.loads(line)
            except ValueError:
                continue
            for m in record.get('messages') or []:
                if m.get('prompt_id') and m.get('text'):
                    prompts[m['prompt_id']] = m['text']
            out.append(record)
    for record in out:
        for m in record.get('messages') or []:
            if m.get('prompt_id') and 'content' not in m:
                m['content'] = prompts.get(m['prompt_id'], '')
    return out


def ident(record):
    return hashlib.sha1(('%s|%s' % (record.get('caller'), record.get('start'))).encode()).hexdigest()[:10]


def outcome(fort, later):
    """How the fort changed between two snapshots ('fort' records), or None."""
    if not fort or not later:
        return None
    out = {'after_ticks': later['game'] - fort['game']}
    for key in ('citizens', 'drink', 'food', 'stress'):
        if fort.get(key) is not None and later.get(key) is not None:
            out[key] = [fort[key], later[key]]
    if fort.get('bands') and later.get('bands'):
        out['bands'] = [fort['bands'], later['bands']]
    return out


def journal(state=STATE):
    records = calls(state)
    timeline = [(r['fort']['game'], r['fort']) for r in records
                if isinstance(r.get('fort'), dict) and r['fort'].get('game') is not None]
    entries = []
    for r in records:
        kind = KINDS.get(r.get('caller'))
        if not kind or r.get('error') or not r.get('reply'):
            continue
        fort = r.get('fort')
        later = None
        if fort and fort.get('game') is not None:
            later = next((f for g, f in timeline if g >= fort['game'] + SEASON and f.get('save') == fort.get('save')), None)
        msgs = r.get('messages') or []
        entries.append({'id': ident(r), 'kind': kind, 'caller': r['caller'], 'start': r.get('start'),
                        'model': r.get('model'), 'fort': fort,
                        'system': next((m.get('content', '') for m in msgs if m.get('role') == 'system'), ''),
                        'user': next((m.get('content', '') for m in msgs if m.get('role') == 'user'), ''),
                        'reply': r['reply'], 'outcome': outcome(fort, later)})
    return entries


def reviews(state=STATE):
    path = Path(state) / 'decision-reviews.jsonl'
    out = {}
    if path.exists():
        for line in path.read_text(encoding='utf-8').splitlines():
            try:
                r = json.loads(line)
                out[r['id']] = r  # The latest review of a decision stands.
            except (ValueError, KeyError):
                continue
    return out


def review(decision_id, verdict, why, answer=None, state=STATE, by='claude'):
    if verdict not in VERDICTS:
        raise ValueError('verdict must be one of %s' % (VERDICTS,))
    entry = next((e for e in journal(state) if e['id'] == decision_id), None)
    if entry is None:
        raise KeyError('no decision %s' % decision_id)
    if verdict == 'better':
        if answer is None:
            raise ValueError('a better answer is needed')
        json.loads(answer) if entry['reply'].lstrip().startswith('{') else None  # Same form as the model's.
    record = {'id': decision_id, 'kind': entry['kind'], 'verdict': verdict, 'why': why,
              'answer': answer if verdict == 'better' else entry['reply'], 'by': by, 'at': time.time()}
    with (Path(state) / 'decision-reviews.jsonl').open('a', encoding='utf-8') as handle:
        handle.write(json.dumps(record) + '\n')
    return record


def stats(state=STATE):
    entries, done = journal(state), reviews(state)
    out = {}
    for e in entries:
        s = out.setdefault(e['kind'], {'decisions': 0, 'reviewed': 0, 'agree': 0, 'with_outcome': 0})
        s['decisions'] += 1
        s['with_outcome'] += e['outcome'] is not None
        r = done.get(e['id'])
        if r:
            s['reviewed'] += 1
            s['agree'] += r['verdict'] == 'agree'
    for s in out.values():
        s['agreement'] = round(s['agree'] / s['reviewed'], 2) if s['reviewed'] else None
    return out


def export(path, state=STATE):
    """Reviewed decisions as chat examples: what the model saw, and the teacher's answer."""
    done = reviews(state)
    n = 0
    with Path(path).open('w', encoding='utf-8') as handle:
        for e in journal(state):
            r = done.get(e['id'])
            if not r:
                continue
            handle.write(json.dumps({'messages': [{'role': 'system', 'content': e['system']},
                                                  {'role': 'user', 'content': e['user']},
                                                  {'role': 'assistant', 'content': r['answer']}],
                                     'kind': e['kind'], 'verdict': r['verdict']}) + '\n')
            n += 1
    return n


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest='command', required=True)
    p = sub.add_parser('list')
    p.add_argument('--kind')
    p.add_argument('--unreviewed', action='store_true')
    p.add_argument('--limit', type=int, default=20)
    p = sub.add_parser('show')
    p.add_argument('id')
    p = sub.add_parser('review')
    p.add_argument('id')
    p.add_argument('verdict', choices=VERDICTS)
    p.add_argument('--answer')
    p.add_argument('--why', required=True)
    sub.add_parser('stats')
    p = sub.add_parser('export')
    p.add_argument('out')
    p = sub.add_parser('lessons')
    p.add_argument('--all', action='store_true')
    p = sub.add_parser('lesson')
    p.add_argument('index', type=int)
    p.add_argument('verdict', choices=('ok', 'fix', 'reject'))
    p.add_argument('--why', required=True)
    p.add_argument('--text')
    args = parser.parse_args(argv)
    if args.command == 'list':
        done = reviews()
        rows = [e for e in journal() if (not args.kind or e['kind'] == args.kind) and not (args.unreviewed and e['id'] in done)]
        for e in rows[-args.limit:]:
            print('%s  %-12s %s  %s  %s' % (e['id'], e['kind'], time.strftime('%m-%d %H:%M', time.gmtime(e['start'] or 0)),
                                           'outcome' if e['outcome'] else '-', e['reply'].replace('\n', ' ')[:90]))
    elif args.command == 'show':
        e = next((e for e in journal() if e['id'] == args.id), None)
        if not e:
            sys.exit('no decision %s' % args.id)
        print(json.dumps({k: e[k] for k in ('id', 'kind', 'fort', 'user', 'reply', 'outcome')}, indent=1, ensure_ascii=False))
        print('--- system prompt ---\n' + e['system'])
    elif args.command == 'review':
        print(json.dumps(review(args.id, args.verdict, args.why, args.answer)))
    elif args.command == 'stats':
        print(json.dumps(stats(), indent=1))
    elif args.command == 'export':
        print('%d examples written' % export(args.out))
    elif args.command == 'lessons':
        from fortress_lessons import Lessons
        book = Lessons()
        rows = list(enumerate(book.data['lessons'])) if args.all else book.pending()
        for i, entry in rows:
            print('%3d  %-10s %-12s y%-4s %s' % (i, entry.get('status', 'unverified'), entry.get('source'),
                                                 entry.get('year'), entry['text']))
    elif args.command == 'lesson':
        from fortress_lessons import Lessons
        print(json.dumps(Lessons().verify(args.index, args.verdict, args.why, args.text), ensure_ascii=False))


if __name__ == '__main__':
    main()
