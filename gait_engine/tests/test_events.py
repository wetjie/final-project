"""Label-free gait cycles from detected events (events.cycles_from_events)."""
import unittest

from gait_engine.events import cycles_from_events

KW = dict(min_step_s=0.3, max_step_s=1.0)


def walk(n=8, step=0.55, stance_frac=0.62, t0=1.0):
    """Ideal alternating events: strike k at t0 + k*step, its toe off at stance_frac of the stride later."""
    hs = {"left": [], "right": []}
    to = {"left": [], "right": []}
    for k in range(n):
        side = "left" if k % 2 == 0 else "right"
        hs[side].append(t0 + k * step)
        to[side].append(t0 + k * step + stance_frac * 2 * step)
    return hs, to


class CycleTests(unittest.TestCase):
    def test_ideal_walk(self):
        hs, to = walk()
        c = cycles_from_events(hs, to, **KW)
        self.assertEqual(len(c.steps), 7)
        self.assertAlmostEqual(sum(c.steps) / len(c.steps), 0.55)
        self.assertEqual(len(c.strides), 6)
        for side, duration, stance, _ in c.strides:
            self.assertAlmostEqual(duration, 1.10)
            self.assertAlmostEqual(stance, 62.0)

    def test_swapped_labels_do_not_change_the_result(self):
        hs, to = walk()
        swapped = {"left": hs["left"][:2] + hs["right"][2:], "right": hs["right"][:2] + hs["left"][2:]}
        a = cycles_from_events(hs, to, **KW)
        b = cycles_from_events(swapped, to, **KW)
        self.assertEqual([round(x, 6) for x in a.steps], [round(x, 6) for x in b.steps])
        self.assertEqual([round(x[1], 6) for x in a.strides], [round(x[1], 6) for x in b.strides])

    def test_one_contact_labelled_as_both_feet_counts_once(self):
        hs, to = walk()
        hs["right"].append(hs["left"][2] + 0.04)          # the same contact, also called "right"
        c = cycles_from_events(hs, to, **KW)
        self.assertEqual(len(c.strikes), 8)
        self.assertAlmostEqual(sum(c.steps) / len(c.steps), 0.55, delta=0.01)

    def test_missed_contact_splits_the_walk(self):
        hs, to = walk(n=10)
        hs["left"].remove(hs["left"][2])                  # strike at t0 + 4 steps is missed
        c = cycles_from_events(hs, to, **KW)
        self.assertEqual(c.runs, 2)
        self.assertTrue(all(abs(s - 0.55) < 1e-9 for s in c.steps))

    def test_outlier_step_is_dropped(self):
        hs = {"left": [1.0, 2.1, 3.2, 4.3, 5.4], "right": [1.55, 2.65, 3.75, 4.5, 5.95]}   # 4.5: 0.2 s early
        c = cycles_from_events(hs, {}, **KW)
        self.assertTrue(any("outlier" in d for d in c.dropped))

    def test_paired_toe_off_is_used(self):
        hs, to = walk()
        own = {(hs["left"][0], "left"): hs["left"][0] + 0.70}
        c = cycles_from_events(hs, {}, own_to=own, **KW)
        first = min(c.strides, key=lambda x: x[3])
        self.assertAlmostEqual(first[2], 0.70 / 1.10 * 100)

    def test_unlabelled_strikes_get_sides_by_alternation(self):
        hs, _ = walk()
        c = cycles_from_events({"unknown": hs["left"] + hs["right"]}, {}, **KW)
        sides = [s for _, s in c.strikes]
        self.assertTrue(all(a != b for a, b in zip(sides, sides[1:])))

    def test_too_few_events(self):
        self.assertEqual(cycles_from_events({"left": [1.0]}, {}, **KW).strides, [])


if __name__ == "__main__":
    unittest.main()
