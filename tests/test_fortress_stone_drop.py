import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
"""0.100.85: a wet first hall moves the stone quarter down instead of stalling everything deeper."""
import unittest

import fortress_rooms as fr


class Loop:
    def __init__(self):
        self.events = []

    def event(self, name, **kw):
        self.events.append((name, kw))

    def save(self):
        pass


class C:
    def __init__(self):
        self.loop = Loop()


def plan():
    return {'quarry_z': 124, 'bottom': 124, 'start': {'x': 50, 'y': 37, 'z': 128}, 'log': []}


class StoneDrop(unittest.TestCase):
    def test_flooded_hall_moves_the_quarter_down_and_carries_the_stair(self):
        q, records, c = plan(), {'deep_hall': {'status': 'flooded'}}, C()
        self.assertEqual(fr.drop_stone_quarter(c, q, records), 123)
        self.assertNotIn('deep_hall', records)
        self.assertEqual((q['quarry_z'], q['stair_from'], q['drops']), (123, 124, [124]))
        hall = fr.deep_layout(q)['deep_hall']['tiles']
        stair = [t for t in hall if t.get('dig')]
        self.assertEqual([(t['z'], t['dig']) for t in stair], [(124, 'UpDownStair'), (123, 'UpStair')])
        self.assertTrue(all((t['x'], t['y']) == (50, 37) for t in stair))
        self.assertTrue(all(t['z'] == 123 for t in hall if not t.get('dig')))
        self.assertEqual(c.loop.events[0][0], 'stone_quarter_lowered')

    def test_two_drops_stair_through_both_levels(self):
        q, c = plan(), C()
        fr.drop_stone_quarter(c, q, {'deep_hall': {'status': 'flooded'}})
        fr.drop_stone_quarter(c, q, {'deep_hall': {'status': 'flooded'}})
        stair = [(t['z'], t['dig']) for t in fr.deep_layout(q)['deep_hall']['tiles'] if t.get('dig')]
        self.assertEqual(stair, [(124, 'UpDownStair'), (123, 'UpDownStair'), (122, 'UpStair')])

    def test_dry_or_dug_hall_is_left_alone_and_drops_are_limited(self):
        q, c = plan(), C()
        self.assertIsNone(fr.drop_stone_quarter(c, q, {'deep_hall': {'status': 'done'}}))
        self.assertIsNone(fr.drop_stone_quarter(c, q, {}))
        for _ in range(fr.MAX_DROPS + 2):
            fr.drop_stone_quarter(c, q, {'deep_hall': {'status': 'flooded'}})
        self.assertEqual(q['quarry_z'], 124 - fr.MAX_DROPS)

    def test_undropped_layout_has_no_stair(self):
        self.assertFalse([t for t in fr.deep_layout(plan())['deep_hall']['tiles'] if t.get('dig')])


if __name__ == '__main__':
    unittest.main()
