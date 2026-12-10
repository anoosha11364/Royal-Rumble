import unittest

from app.evaluation.tournament import repeatability, run_match, tournament


def duel_wins(a, b, n=20):
    res = tournament([a, b], n)
    return res[a]["win_rate_%"], res[b]["win_rate_%"]


class TestEvaluation(unittest.TestCase):

    def test_metrics_are_reported(self):
        res = tournament(["rule", "utility"], 4)
        for row in res.values():
            for key in ("win_rate_%", "avg_survival_s", "avg_damage_dealt", "avg_damage_received",
                        "avg_eliminations", "invalid_action_%", "decision_ms"):
                self.assertIn(key, row)

    def test_repeatability(self):
        self.assertTrue(repeatability(["random", "rule", "utility", "opponent"], seed=3))

    def test_policy_hierarchy_in_duels(self):
        self.assertGreaterEqual(duel_wins("rule", "random")[0], 70)
        self.assertGreaterEqual(duel_wins("utility", "rule")[0], 70)
        self.assertGreaterEqual(duel_wins("opponent", "rule")[0], 70)

    def test_every_match_terminates(self):
        for seed in range(10):
            r = run_match(["aggressive", "random", "rule", "utility"], seed)
            self.assertTrue(r["winner_id"] or r["end_reason"] == "draw")
            self.assertLessEqual(r["duration"], 100.5)


if __name__ == "__main__":
    unittest.main()
