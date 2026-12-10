import unittest

from fastapi.testclient import TestClient

from app.main import app

c = TestClient(app)
V = "/api/v1"


class TestApi(unittest.TestCase):

    def test_new_match_and_step(self):
        r = c.post(f"{V}/match", json={"seed": 5})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.json()["fighters"]), 4)
        s = c.post(f"{V}/match/step", json={"steps": 3}).json()
        self.assertEqual(s["tick"], 3)
        self.assertEqual(s["schema_version"], "1.0")
        for key in ("position", "health", "alive", "guarding", "policy", "reason"):
            self.assertIn(key, s["fighters"][0])

    def test_bad_policy_rejected(self):
        self.assertEqual(c.post(f"{V}/match", json={"policies": ["utility", "wizard"]}).status_code, 400)

    def test_human_action_is_applied(self):
        c.post(f"{V}/match", json={"seed": 1, "human": True})
        before = c.get(f"{V}/match/state").json()["fighters"][0]["position"]["x"]
        c.post(f"{V}/match/step", json={"steps": 2, "human_action": {"type": "move", "direction": {"x": 1, "z": 0}}})
        after = c.get(f"{V}/match/state").json()["fighters"][0]["position"]["x"]
        self.assertGreater(after, before)

    def test_external_agent_flow_like_mcp(self):
        c.post(f"{V}/match", json={"seed": 2, "policies": ["external", "utility", "rule", "random"]})
        obs = c.get(f"{V}/match/observation/F1").json()
        self.assertEqual(obs["self"]["health"], 100)
        self.assertEqual(len(obs["opponents"]), 3)
        self.assertTrue(c.post(f"{V}/match/action/F1", json={"type": "move", "direction": {"x": 1, "z": 0}}).json()["accepted"])
        self.assertFalse(c.post(f"{V}/match/action/F1", json={"type": "attack", "target_id": "nobody"}).json()["accepted"])
        self.assertFalse(c.post(f"{V}/match/action/F1", json={"type": "fly"}).json()["accepted"])
        self.assertFalse(c.post(f"{V}/match/action/F2", json={"type": "wait"}).json()["accepted"])
        self.assertEqual(c.get(f"{V}/match/observation/F9").status_code, 404)

    def test_status_events_and_run(self):
        c.post(f"{V}/match", json={"seed": 9})
        c.post(f"{V}/match/step", json={"steps": 20})
        self.assertIn("alive", c.get(f"{V}/match/status").json())
        self.assertIsInstance(c.get(f"{V}/match/events").json(), list)
        summary = c.post(f"{V}/match/run").json()
        self.assertTrue(summary["winner_id"] or summary["end_reason"] == "draw")


if __name__ == "__main__":
    unittest.main()
