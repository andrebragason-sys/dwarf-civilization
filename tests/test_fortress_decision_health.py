import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import json
import unittest

import fortress_decision_health as dh


def line(event, **kw):
    return json.dumps(dict(event=event, time=0, **kw))


class DecisionHealthTest(unittest.TestCase):
    def test_streak_and_spread(self):
        lines = [line('ollama_priority_decision', decision={'focus': 'automation'})] * 25 + \
                [line('moot_judgement', sentence='watch'), line('moot_judgement', sentence='exile')]
        t = dh.tally(lines)
        self.assertEqual(t['ollama_priority_decision']['streak'], 25)
        self.assertEqual(t['ollama_priority_decision']['last'], 'automation')
        self.assertEqual(t['moot_judgement']['streak'], 1)
        self.assertEqual(t['moot_judgement']['kinds'], 2)

    def test_unrelated_events_ignored(self):
        self.assertEqual(dh.tally([line('chronicle_fed', beats=2), 'garbage']), {})


if __name__ == '__main__':
    unittest.main()
