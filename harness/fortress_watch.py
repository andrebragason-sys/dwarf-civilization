"""Chronicle-only mode: you play the fort, this only watches and tells its story (owner, 2026-12-20: "Let's make
it possible to run chronicle only (with all the data about the dwarves and the graphs functioning etc..)").

The same records the harness keeps while it plays, kept from the game without ever changing it:
progress.json (what the game shows), saga.json (the dwarves, their lives and the story's beats), history.jsonl
(arrivals, deaths, sieges and beasts in sight, caravans, moods), world-history.json (the forts of this world),
overseers.json (who leads), followed.json, moods.jsonl, pictures, and the story requests the writer works from
(diary entries and dispatches, grave tidings, dwarves' pages, epitaphs, season chapters, the year's chronicle,
a last page when the fort falls). The live-page syncer (fortress_live.py, started by the blog build) adds the
map, the 3D fort, the world, artifacts, friends and the charts, as it does for the harness.

Never: an order, a designation, a job, a pause, or a call to the local model, unless the local model is chosen to
write the stories (setup_wizard.py). It reuses the harness's own read-only parts: AutonomousController for the
observation and its bookkeeping, and only the story services of its cycle.

    python fortress_watch.py --state-dir <fort>-progress        (Start Chronicle.cmd picks the folder)
    python fortress_watch.py --test --cycles 3 --state-dir chronicle-test-run
        a trial: no lock, no current-fort files, no blog build; a folder not ending in -progress is never
        read by the site or the story queue.
"""
import argparse
import json
import time
from contextlib import ExitStack
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

THREATS_LUA = r'''
local json=require('json')
local out={threats={},count=0,caravans={}}
local function try(f,...) local ok,v=pcall(f,...);if ok then return v end;return nil end
local function seen(u)
 if u.flags1.hidden_in_ambush or u.flags1.hidden_ambusher then return false end
 local f=dfhack.maps.getTileFlags(u.pos.x,u.pos.y,u.pos.z)
 return f and not f.hidden
end
for _,u in ipairs(df.global.world.units.active) do
 if try(dfhack.units.isActive,u) and try(dfhack.units.isAlive,u) and not try(dfhack.units.isCitizen,u)
   and not try(dfhack.units.isResident,u) and not u.flags1.caged and seen(u) then
  local kind
  if try(dfhack.units.isGreatDanger,u) then kind='great beast'
  elseif try(dfhack.units.isInvader,u) then kind='invader'
  elseif try(dfhack.units.isUndead,u) then kind='undead' end
  if kind then
   out.count=out.count+1
   if #out.threats<10 then table.insert(out.threats,{kind=kind,
     name=try(function() return dfhack.df2utf(dfhack.units.getReadableName(u)) end) or '?'}) end
  end
 end
end
for _,c in ipairs(df.global.plotinfo.caravans) do
 local e=df.historical_entity.find(c.entity)
 local race=e and df.creature_raw.find(e.race)
 table.insert(out.caravans,{race=race and race.creature_id or '?',
  state=try(function() return df.caravan_state.T_trade_state[c.trade_state] end) or tostring(c.trade_state),
  time=c.time_remaining})
end
print('WATCH_RESULT:'..json.encode(out))
'''


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8-sig'))
    except (OSError, ValueError):
        return default


def watch_steward(config, timeout=120):
    """The harness's Steward, with a longer wait for the game (a large fort's reading can take more than the
    harness's 20 seconds through dfhack-run). Through the game's standing link (the bridge) when config.json
    allows it and nothing else drives the game; otherwise through dfhack-run."""
    import subprocess
    import tempfile
    from fortress_ai import SAVE_GUARD, Steward

    class WatchSteward(Steward):
        def _run_inner(self, *args):
            if self.use_bridge:
                return Steward._run_inner(self, *args)
            if len(args) == 2 and args[0] == 'lua' and SAVE_GUARD in args[1]:
                args = (args[0], args[1].replace(SAVE_GUARD, ''))
            with self.interface_lock:
                if len(args) == 2 and args[0] == 'lua' and len(args[1]) > 6000:
                    folder = ROOT / 'autonomy-runtime' / 'commands'
                    folder.mkdir(parents=True, exist_ok=True)
                    with tempfile.TemporaryDirectory(prefix='watch-', dir=folder) as directory:
                        script = Path(directory) / 'command.lua'
                        script.write_text(args[1], encoding='utf-8')
                        result = subprocess.run([str(self.exe), 'lua', '-f', str(script)], cwd=self.game,
                                                capture_output=True, text=True, encoding='utf-8', errors='replace',
                                                timeout=timeout, shell=False,
                                                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
                else:
                    result = subprocess.run([str(self.exe), *args], cwd=self.game, capture_output=True, text=True,
                                            encoding='utf-8', errors='replace', timeout=timeout, shell=False,
                                            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            if result.returncode:
                raise RuntimeError((result.stdout + result.stderr).strip())
            return result.stdout.strip()
    return WatchSteward(config)


def make_controller(loop, prefs, test=False):
    from fortress_autonomy import AutonomousController

    class WatchController(AutonomousController):
        """The harness's controller, watching only: its observation and bookkeeping, and only its story parts."""
        watch_only = True

        def __init__(self):
            super().__init__(loop)
            from fortress_scribe import Scribe
            import fortress_settings
            self.tell_story = True
            self.background_writing = True
            self.use_planner = False
            self.allow_menus = False
            self.test = test
            self.scribe = Scribe(loop.directory, fortress_settings.fallback_minutes(prefs))
            # Shadow drafts (the local model writing the same story, to compare) only when both write.
            self.shadow = prefs.get('writer') == 'both'
            self.writer_model = prefs.get('local_model') or None
            if prefs.get('local_model'):
                self.steward.model = prefs['local_model']

        def take_model_turn(self):
            return False  # The watcher never asks the local model to decide anything.

        def watch_threats(self, s):
            """Sieges, beasts and caravans in sight, logged as the harness logs them (threat_seen, threat_over,
            caravan_arrived), read only."""
            output = self.steward._run('lua', THREATS_LUA)
            marker = output.rfind('WATCH_RESULT:')
            if marker < 0:
                raise RuntimeError('the threat watch printed nothing')
            state = json.JSONDecoder().raw_decode(output[marker + len('WATCH_RESULT:'):].lstrip())[0]
            memory = self.a.setdefault('watch', {})
            threats = state.get('threats') if isinstance(state.get('threats'), list) else []
            caravans = state.get('caravans') if isinstance(state.get('caravans'), list) else []
            messages = []
            under = bool(threats)
            if under and not memory.get('under_threat'):
                self.loop.event('threat_seen', threats=threats, count=state.get('count'))
                messages.append('In sight: %s.' % ', '.join('%s (%s)' % (t['name'], t['kind']) for t in threats[:4]))
            elif memory.get('under_threat') and not under:
                self.loop.event('threat_over')
                messages.append('No hostile creature in sight any more.')
            memory['under_threat'] = under
            active = any(c.get('state') in ('Approaching', 'AtDepot') for c in caravans)
            if active and not memory.get('caravan'):
                self.loop.event('caravan_arrived', caravans=caravans)
                race = next((c['race'] for c in caravans if c.get('state') in ('Approaching', 'AtDepot')), '?')
                messages.append('A %s caravan is coming.' % str(race).lower())
            memory['caravan'] = active
            self.loop.save()
            return ' '.join(messages) or None

        def moods(self, s):
            """How the fort feels, once a game day (fortress_moods' reading and summary; no mood council)."""
            from fortress_moods import DAY, read, report, summary
            from fortress_rules import due, game_now
            memory = self.a.setdefault('skills', {}).setdefault('moods', {})
            now = game_now(s)
            if not due(memory, now, DAY):
                return None
            raw = read(self.steward, s)
            line = summary(raw, s.get('year'), s.get('tick'))
            with (self.loop.directory / 'moods.jsonl').open('a', encoding='utf-8') as f:
                f.write(json.dumps(line, ensure_ascii=False) + '\n')
            memory.update(last=line, history=(memory.get('history') or [])[-59:] + [[now, line['bands'], line['mean_stress']]])
            if due(memory, now, 8400, key='reported_at'):
                self.loop.event('moods', bands=line['bands'], mean_stress=line['mean_stress'], needs=line['needs'][:5],
                                bad_thoughts=line['bad_thoughts'][:5])
            self.loop.save()
            return None

        def fallen(self, s):
            """When the last citizen is gone: the fort's record closes (the story queue then asks for its last page)."""
            memory = self.a.setdefault('watch', {})
            if s.get('citizens') or memory.get('fallen') or not self.saga.data.get('cast'):
                return None
            from collections import Counter
            causes = Counter(str((c.get('death') or {}).get('cause') or 'unknown').replace('_', ' ').lower()
                             for c in self.saga.data['cast'].values() if c.get('death'))
            dead = sum(causes.values())
            cause = causes.most_common(1)[0][0] if causes else 'unknown causes'
            epitaph = 'The hold fell: %d of its dwarves died, most of %s.' % (dead, cause)
            self.history.record(s, self.saga, fallen=True, epitaph=epitaph)
            memory['fallen'] = True
            self.loop.event('fort_fell', epitaph=epitaph)
            self.loop.save()
            return epitaph

        def cycle(self):
            s = self.observation()
            self.fresh_announcements = self.read_announcements()
            self.model_budget = 0
            messages = []
            self.a['runtime'] = {'mode': 'chronicle-only', 'observed_at': time.time(), 'services': {}}

            def service(name, operation):
                retry = self.a.setdefault('service_retries', {}).get(name, 0)
                if time.time() < retry:
                    self.a['runtime']['services'][name] = 'retry_pending'
                    return
                try:
                    result = operation()
                    self.a['runtime']['services'][name] = 'checked'
                    if result:
                        messages.append(result)
                except Exception as exc:
                    self.a['service_retries'][name] = time.time() + 60
                    self.a['runtime']['services'][name] = 'failed'
                    self.loop.event('service_retry_pending', service=name, error=str(exc)[:300])
                    messages.append('%s: %s; the rest goes on.' % (name, str(exc)[:160]))

            def story():
                from fortress_story import MAJOR, observe_cast
                new = self.saga.update(observe_cast(self.steward, s, self.saga.watch()), s)
                new += self.saga.announce(self.fresh_announcements)
                if not self.test and time.time() - self.a.get('blog_at', 0) >= 300:
                    try:  # The live-page syncer builds and publishes the website (fortress_live.maybe_build_blog).
                        import fortress_live
                        fortress_live.ensure_syncer()
                        self.a['blog_at'] = time.time()
                    except Exception as exc:
                        self.loop.event('syncer_keepalive_failed', error=str(exc)[:300])
                self.history.record(s, self.saga)
                for beat in new:
                    self.loop.event('story_beat', beat=beat)
                return '%d new moment(s) for the story.' % len(new) if new else None

            def chapters():
                from fortress_scribe import request_chapters
                return request_chapters(self, s)

            def diary():
                if not self.saga.data['cast']:
                    return None
                kind = self.diary.due(self.saga, s, False)
                if not kind:
                    return None
                context = {'earlier_fortresses_in_this_world': self.history.predecessors(s)[:3]}
                try:
                    from fortress_lore import story_extras
                    context.update(story_extras(self, s, kind))
                except Exception as exc:
                    self.loop.event('story_extras_failed', error=str(exc)[:300])
                from fortress_scribe import request_diary
                return request_diary(self, self.diary.prepare(self.saga, s, kind, context))

            def lore():
                """The story parts of fortress_lore.step: no charter, prophecy or season council (the local model's)."""
                import fortress_lore as L
                if not self.saga.data['cast']:
                    return None
                added = L.follow(self.saga, s)
                if added:
                    self.saga.save()
                    self.loop.event('dwarves_followed', names=[str(p.get('name')) for p in added])
                out = []
                for name, work in (('overseer', lambda: __import__('fortress_overseer').step(self, s)),
                                   ('epitaphs', lambda: L.request_epitaphs(self)),
                                   ('mourners', lambda: L.request_mourners(self, s)),
                                   ('occasions', lambda: L.request_occasions(self, s)),
                                   ('grave', lambda: __import__('fortress_grave').step(self, s)),
                                   ('world', lambda: L.observe_world(self, s))):
                    try:
                        message = work()
                        if isinstance(message, str):
                            out.append(message)
                    except Exception as exc:
                        self.loop.event('lore_failed', part=name, error=str(exc)[:300])
                self.loop.save()
                return ' '.join(out) or None

            from fortress_scribe import step as scribe_step
            from fortress_reports import step as feed_step
            from fortress_follow import step as follow_step
            from fortress_pictures import step as pictures_step
            service('writing', self.collect_writing)            # stories the local model wrote in the background
            service('scribe', lambda: scribe_step(self, s))      # stories written, committed to the diary
            service('watch', lambda: self.watch_threats(s))      # sieges, beasts, caravans
            service('moods', lambda: self.moods(s))
            service('follow', lambda: follow_step(self, s))      # dwarves of abnormal behaviour, followed
            service('chronicle_feed', lambda: feed_step(self, s))  # the game's reports become beats
            service('story', story)
            service('lore', lore)
            service('pictures', lambda: pictures_step(self, s))
            service('chronicle', chapters)
            service('diary', diary)
            service('fallen', lambda: self.fallen(s))
            self.loop.save()
            return ' '.join(messages) or 'Watching %s: %s citizens, year %s.' % (s.get('fort') or s.get('save'),
                                                                                   s.get('citizens'), s.get('year'))

    return WatchController()


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--state-dir', type=Path, required=True, help='the fort\'s folder, e.g. myfort-progress')
    p.add_argument('--cycles', type=int, default=0, help='stop after this many looks (0: keep watching)')
    p.add_argument('--interval', type=int, default=None, help='seconds between looks (chronicle-settings.json)')
    p.add_argument('--test', action='store_true', help='a trial: no lock, no current-fort files, no blog build')
    args = p.parse_args()
    import fortress_settings
    from fortress_loop import GoalLoop, lock
    prefs = fortress_settings.load()
    config = read_json(ROOT / 'config.json', {}) or {}
    config.setdefault('model', prefs.get('local_model') or 'qwen3:8b')
    if args.test:
        config['bridge'] = False  # dfhack-run only: safe beside the harness's own link
    goal = read_json(ROOT / 'city_goal_autonomous.json', {}) or {}
    state_dir = args.state_dir if args.state_dir.is_absolute() else __import__('fortress_paths').fort_dir(str(args.state_dir), ROOT)
    interval = args.interval or int(prefs.get('watch_seconds') or 60)
    stop = ROOT / 'autonomy-runtime' / 'stop-chronicle'
    with ExitStack() as locks:
        if not args.test:
            # One thing at a time drives a fort's records: the harness or the watcher, never both.
            locks.enter_context(lock(ROOT / 'autonomy-runtime'))
        locks.enter_context(lock(state_dir))
        loop = GoalLoop(watch_steward(config), goal, state_dir)
        controller = make_controller(loop, prefs, test=args.test)
        print('Chronicle only: watching the fort in %s every %d seconds. Nothing in the game is changed. '
              'Ctrl+C stops (or create autonomy-runtime/stop-chronicle).' % (state_dir.name, interval), flush=True)
        n, other = 0, 0
        while args.cycles == 0 or n < args.cycles:
            if stop.exists():
                print('Stopped on request.')
                break
            try:
                print(time.strftime('%H:%M:%S'), controller.cycle(), flush=True)
                other = 0
            except Exception as exc:
                print(time.strftime('%H:%M:%S'), 'Waiting: %s' % str(exc)[-300:], flush=True)
                other = other + 1 if 'Different fortress' in str(exc) else 0
                if other >= 3:  # Another fort is loaded: stop, so Start Chronicle.cmd finds its folder.
                    print('Another fort is loaded; handing over to its own record.', flush=True)
                    break
            n += 1
            if args.cycles and n >= args.cycles:
                break
            for _ in range(interval):
                if stop.exists():
                    break
                time.sleep(1)


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print('\nStopped. The record is saved.')
