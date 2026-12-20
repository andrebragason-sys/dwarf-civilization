"""The story queue from the writer's side (Claude's scheduled writing session).

    python3 story_queue.py list          every story waiting, oldest first
    python3 story_queue.py show ID       the brief and the facts for one story
    python3 story_queue.py put ID        save the story read from standard input (fact-checked first)
    python3 story_queue.py recent [N]    the last N stories already told (for continuity)

The overseer writes requests to <fort folder>/story-queue/pending and takes
finished stories from <fort folder>/story-queue/done. This script only reads
requests and writes finished stories; it changes nothing else. It needs no
other file of the project and runs on any Python 3.
"""
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RANK = {'season': 1, 'year': 2}  # Diary pages, dispatches and epitaphs first.


# The game's names for what a dwarf feels about, as the harness passes them on
# (lower case, words run together), in the words a reader would use.
THOUGHTS = {
    'admirebuilding': 'admiring a fine building', 'admireownbuilding': 'admiring a building of their own',
    'admirearrangedbuilding': 'admiring a well-arranged room', 'bedroomquality': 'the quality of their bedroom',
    'diningquality': 'the quality of the dining hall', 'officequality': 'the quality of their office',
    'tombquality': 'the quality of their tomb', 'gooddrink': 'a good drink', 'goodmeal': 'a good meal',
    'goodfood': 'good food', 'needsunfulfilled': 'needs that go unmet', 'spousegavebirth': 'their spouse giving birth',
    'gavebirth': 'giving birth', 'syndrome': 'something that came over them', 'wearitem': 'something they are wearing',
    'complained': 'having made a complaint', 'talked': 'a conversation', 'witnessdeath': 'seeing a death',
    'unexpecteddeath': 'an unexpected death', 'death': 'a death', 'lackchairs': 'the lack of chairs',
    'lacktables': 'the lack of tables', 'sleptfloor': 'sleeping on the floor', 'bedroomnone': 'having no bedroom',
    'rain': 'the rain', 'conflict': 'a quarrel', 'trauma': 'what they have been through',
    'craftedartifact': 'making an artifact', 'masterpiececrafted': 'making a masterpiece',
    'joinconflict': 'joining a fight', 'makefriend': 'making a friend', 'formgrudge': 'forming a grudge',
    'sleepnoise': 'being woken by noise', 'drinkwithoutcup': 'drinking without a cup',
    'eatwithouttable': 'eating without a table', 'worship': 'prayer', 'nakedness': 'having nothing to wear',
    'tattered': 'wearing rags', 'newromance': 'a new romance', 'marriage': 'their marriage',
}
WORDS = sorted("""admire arranged artifact bedroom birth building child crafted death dining drink eat fight food
friend gave good grudge item lack made make masterpiece meal needs new noise office own quality rain room slept
sleep spouse table tables chairs tomb unfulfilled water wear without witness""".split(), key=len, reverse=True)


def split_words(code):
    """Words that were run together, told apart with a small vocabulary; None when that fails."""
    parts = []
    while code:
        word = next((w for w in WORDS if code.startswith(w)), None)
        if not word:
            return None
        parts.append(word)
        code = code[len(word):]
    return ' '.join(parts)


def feeling(text):
    """'bliss about diningquality' -> 'bliss about the quality of the dining hall'. None for an empty feeling."""
    match = re.fullmatch(r'([a-z_ ]+) about ([a-z_ ]+)', str(text))
    if not match:
        return text
    emotion, thought = match.group(1).replace('_', ' '), match.group(2).replace(' ', '').replace('_', '')
    if emotion == 'anything' or thought == 'none':
        return None
    return emotion + ' about ' + (THOUGHTS.get(thought) or split_words(thought) or match.group(2))


def reader_words(value):
    """Every recent_feelings list in the facts, in plain words."""
    if isinstance(value, dict):
        return {k: ([f for f in map(feeling, v) if f] if k == 'recent_feelings' and isinstance(v, list)
                    else reader_words(v)) for k, v in value.items()}
    if isinstance(value, list):
        return [reader_words(v) for v in value]
    return value


def queues():
    # 0.100.304: the forts live in forts/ since the 2026-12-20 layout; this glob saw none of them and 241 stories waited unseen.
    return sorted(p for p in __import__('fortress_paths').glob2(ROOT, '*/story-queue') if (p / 'pending').is_dir())


def waiting():
    rows = []
    for queue in queues():
        for path in (queue / 'pending').glob('*.json'):
            try:
                record = json.loads(path.read_text(encoding='utf-8'))
            except (OSError, ValueError):
                continue
            if not (queue / 'done' / (record['id'] + '.md')).exists():
                rows.append((queue, record))
    try:  # The fort being played first; grave and last things first (fortress_chronicler, owner 2026-12-15).
        from fortress_chronicler import order_key
        return sorted(rows, key=lambda row: order_key(*row))
    except Exception:
        return sorted(rows, key=lambda row: (RANK.get(row[1].get('kind'), 0), row[1].get('requested_at', 0)))


def find(job_id):
    for queue, record in waiting():
        if record['id'] == job_id:
            return queue, record
    sys.exit('No waiting story with id %s (it may already be written).' % job_id)


def count(text):
    return len(re.findall(r'\S+', text))


def main(argv):
    command = argv[1] if len(argv) > 1 else 'list'
    if command == 'list':
        try:  # Forts no longer played: commit what was written, ask for their last page, set aside routine stories.
            import fortress_chronicler as chronicler
            chronicler.commit_offline()
            chronicler.queue_last_pages()
            chronicler.trim()
        except Exception as exc:
            print('(chronicler housekeeping failed: %s)' % str(exc)[:200])
        rows = waiting()
        if not rows:
            print('NOTHING WAITING')
            return
        print('%d stories waiting. Write them in this order.' % len(rows))
        for queue, record in rows:
            minutes = int((time.time() - record.get('requested_at', time.time())) // 60)
            sent_back = record.get('rejected') or []
            print('%s | %s | %s | fort folder: %s | at most %s words | waiting %d min%s' % (
                record['id'], record.get('kind'), record.get('about') or '', queue.parent.name,
                record.get('word_limit'), minutes,
                ' | SENT BACK: ' + '; '.join(sent_back[-1].get('problems', [])) if sent_back else ''))
    elif command == 'show':
        queue, record = find(argv[2])
        try:  # The writer's desk: real scenes, the story so far, the council, repeats merged (fortress_desk.py).
            from fortress_desk import enrich
            record = enrich(record, queue.parent)
        except Exception as exc:
            record = dict(record, desk_error=str(exc)[:200])
        shown = {k: record.get(k) for k in ('id', 'kind', 'about', 'word_limit', 'brief', 'rejected', 'fact_check', 'facts')}
        shown['facts'] = reader_words(shown['facts'])
        try:  # Stores and the plan's judgement in the fort's own words (fortress_inworld.py).
            from fortress_inworld import in_world
            shown["facts"] = in_world(shown["facts"], queue.parent)
        except Exception:
            pass
        print(json.dumps(shown, ensure_ascii=False, indent=1))
    elif command == 'put':
        queue, record = find(argv[2])
        text = sys.stdin.read().strip()
        limit = record.get('word_limit') or 500
        if not text:
            sys.exit('Empty story; nothing saved.')
        if count(text) > limit:
            sys.exit('Too long: %d words, the limit is %d. Nothing saved; shorten it and put it again.' % (count(text), limit))
        if record.get('kind') in ('season', 'year') and len(text.splitlines()) < 2:
            sys.exit('A chapter needs a short title alone on its first line. Nothing saved.')
        confirm = next((a for a in argv[3:] if a.startswith('--confirm=')), None)
        try:  # The fact check (fortress_desk.py): what is not in the facts goes back to the writer.
            from fortress_desk import check
            problems = check(record, text, queue.parent)
        except Exception as exc:
            problems = []
            print('(fact check could not run: %s)' % str(exc)[:200])
        if problems and not confirm:
            sys.exit('FACT CHECK. Nothing saved. Fix these and put it again:\n- ' + '\n- '.join(problems) +
                     '\nIf an item truly is in the facts (show it), put again with --confirm="where it is in the facts".')
        if problems:
            (queue / 'done').mkdir(exist_ok=True)
            (queue / 'done' / (record['id'] + '.checked.json')).write_text(json.dumps(
                {'problems': problems, 'confirmed': confirm[len('--confirm='):], 'at': time.time()}, ensure_ascii=False),
                encoding='utf-8')
        (queue / 'done').mkdir(exist_ok=True)
        (queue / 'done' / (record['id'] + '.md')).write_text(text + '\n', encoding='utf-8')
        print('Saved %s (%d words).' % (record['id'], count(text)))
        try:  # A fort no longer played has no harness to commit it: commit it now (fortress_chronicler).
            from fortress_chronicler import commit_offline, current_fort
            if queue.parent.name != current_fort():
                for name in commit_offline():
                    print('Committed %s to its fort\'s diary.' % name)
        except Exception as exc:
            print('(could not commit for a fort no longer played: %s)' % str(exc)[:200])
    elif command == 'recent':
        keep = int(argv[2]) if len(argv) > 2 else 6
        rows = []
        for queue in queues():
            for path in (queue / 'archive').glob('*.json'):
                try:
                    record = json.loads(path.read_text(encoding='utf-8'))
                except (OSError, ValueError):
                    continue
                if record.get('text'):
                    rows.append(record)
        for record in sorted(rows, key=lambda r: r.get('finished_at', 0))[-keep:]:
            print('--- %s | %s | %s | written by %s\n%s\n' % (record['id'], record.get('kind'), record.get('about') or '',
                                                            record.get('written_by'), record['text']))
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    main(sys.argv)
