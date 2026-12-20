"""Replay real logged calls through local models and compare their choices (0.100.261, efficiency plan).

    python ollama_replay.py OUT.jsonl MODEL[,MODEL...] [PER_CALLER] [CALLER,...]

Takes the last PER_CALLER (default 5) logged calls of each caller (default: the menu councils) from the fort
being played, sends each to every model with the same system prompt and facts, at temperature 0 and a 4,096
context, and writes one line per answer: model, caller, seconds, tokens read and written, the reply.
Each call is sent with its own answer schema: from the log (kept since 0.100.263), or the council's fixed
schema (institutions, priorities, season council). A call with neither is skipped: asked for bare JSON, a small
model echoes its input back (the first replay, 2026-12-19). A model other than the first is unloaded
after its last call (keep_alive 0). The game is never touched. A summary is printed at the end.
"""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MENU = ['fortress_petitions.ask', 'fortress_institutions.ask_council', 'fortress_priorities.ask_model',
        'fortress_seasoncouncil.ask', 'fortress_workaround.choose', 'fortress_threat.ask']


def fixed_schema(caller):
    """The schema of a council whose answer form never changes, for calls logged before schemas were kept."""
    try:
        if caller == 'fortress_institutions.ask_council':
            from fortress_institutions import SCHEMA
            return SCHEMA
        if caller == 'fortress_priorities.ask_model':
            from fortress_priorities import SCHEMA
            return SCHEMA
        if caller == 'fortress_seasoncouncil.ask':
            from fortress_seasoncouncil import schema
            return schema()
    except Exception:
        return None
    return None


def logged(path, callers, per):
    texts, schemas, by = {}, {}, {c: [] for c in callers}
    with path.open(encoding='utf-8', errors='replace') as f:
        for line in f:
            try:
                r = json.loads(line)
            except ValueError:
                continue
            for m in r.get('messages') or []:
                if m.get('text'):
                    texts[m['prompt_id']] = m['text']
            if r.get('schema'):
                schemas[r['schema_id']] = r['schema']
            r['_schema'] = schemas.get(r.get('schema_id'))
            if r.get('caller') in by and r.get('reply') and not r.get('error'):
                by[r['caller']].append(r)
    out = []
    for c in callers:
        for r in by[c][-per:]:
            msgs = []
            for m in r['messages']:
                content = m.get('content') if 'content' in m else texts.get(m.get('prompt_id'))
                if content is None:
                    break
                msgs.append({'role': m['role'], 'content': content})
            else:
                schema = r.get('_schema') or (fixed_schema(c) if r.get('format') == 'schema' else r.get('format'))
                if not schema:
                    continue
                out.append({'caller': c, 'start': r['start'], 'messages': msgs, 'live_reply': r['reply'], 'schema': schema,
                            'num_predict': (r.get('options') or {}).get('num_predict', 300)})
    return out


def choices(reply):
    """The short fields of an answer (menu picks, yes/no, lists of picks), for comparing two models."""
    try:
        data = json.loads(reply)
    except (TypeError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    keep = {}
    for k, v in data.items():
        if isinstance(v, (bool, int, float)) or (isinstance(v, str) and len(v) <= 40):
            keep[k] = v
        elif isinstance(v, list) and all(isinstance(x, str) and len(x) <= 40 for x in v):
            keep[k] = v
    return keep


def agreement(a, b):
    """Share of the short fields both answers have on which they agree."""
    if not a or not b:
        return None
    keys = set(a) & set(b)
    if not keys:
        return None
    return sum(1 for k in keys if a[k] == b[k]) / len(keys)


def main(argv):
    from ollama import Client
    out, models = Path(argv[1]), argv[2].split(',')
    per = int(argv[3]) if len(argv) > 3 else 5
    callers = argv[4].split(',') if len(argv) > 4 else MENU
    fort = ROOT / 'forts' / (ROOT / 'autonomy-runtime' / 'current-fort.txt').read_text(encoding='utf-8').strip()
    calls = logged(fort / 'ollama-calls.jsonl', callers, per)
    client = Client(host='http://127.0.0.1:11434', timeout=600, trust_env=False)
    results = {}
    with out.open('a', encoding='utf-8') as f:
        for mi, model in enumerate(models):
            for ci, call in enumerate(calls):
                last = ci == len(calls) - 1
                started = time.time()
                try:
                    r = client.chat(model=model, messages=call['messages'], format=call['schema'], think=False,
                                    keep_alive=0 if (mi > 0 and last) else '10m',
                                    options={'temperature': 0, 'num_ctx': 4096, 'num_predict': call['num_predict']})
                    rec = {'model': model, 'caller': call['caller'], 'start': call['start'],
                           'seconds': round(time.time() - started, 1), 'read': r.prompt_eval_count, 'wrote': r.eval_count,
                           'write_tps': round(r.eval_count / (r.eval_duration / 1e9), 2) if r.eval_duration else None,
                           'reply': r.message.content}
                except Exception as exc:
                    rec = {'model': model, 'caller': call['caller'], 'start': call['start'],
                           'seconds': round(time.time() - started, 1), 'error': str(exc)[:300]}
                f.write(json.dumps(rec, ensure_ascii=False) + '\n')
                f.flush()
                results[(model, call['caller'], call['start'])] = rec
    print(report(results, models, calls))
    (out.with_suffix('.txt')).write_text(report(results, models, calls), encoding='utf-8')


def report(results, models, calls):
    lines = []
    for model in models:
        recs = [results.get((model, c['caller'], c['start'])) or {} for c in calls]
        ok = [r for r in recs if 'reply' in r]
        secs = sum(r['seconds'] for r in recs if 'seconds' in r)
        tps = [r['write_tps'] for r in ok if r.get('write_tps')]
        valid = sum(1 for r in ok if choices(r['reply']) is not None)
        lines.append('%s: %d calls, %d answered, %d valid JSON, %.0f s in all (%.1f s each), writes %.1f tokens/s' % (
            model, len(recs), len(ok), valid, secs, secs / max(1, len(recs)), sorted(tps)[len(tps) // 2] if tps else 0))
    if len(models) > 1:
        base = models[0]
        for model in models[1:]:
            by = {}
            for c in calls:
                a = choices((results.get((base, c['caller'], c['start'])) or {}).get('reply'))
                b = choices((results.get((model, c['caller'], c['start'])) or {}).get('reply'))
                g = agreement(a, b)
                if g is not None:
                    by.setdefault(c['caller'], []).append(g)
            lines.append('%s against %s, share of short choices that agree:' % (model, base))
            for caller, gs in by.items():
                lines.append('  %-36s %3.0f%% over %d calls' % (caller, 100 * sum(gs) / len(gs), len(gs)))
    return '\n'.join(lines)


if __name__ == '__main__':
    main(sys.argv)
