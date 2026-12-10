import math
import unittest

from app.agents.base_agent import ActionType, AgentAction, BaseAgent
from app.agents.external import ExternalAgent
from app.engine.arena import Arena
from app.engine.config import SimConfig
from app.engine.fighter import Fighter
from app.engine.match import create_match
from app.engine.simulation import Simulation


def duel(positions=((5, 5), (6, 5)), config=None, seed=1):
    arena = Arena(width=20, height=20)
    sim = Simulation(arena, seed=seed, config=config)
    for i, (x, z) in enumerate(positions):
        arena.add_fighter(Fighter(fighter_id=f"F{i + 1}", name=f"N{i + 1}", x=x, z=z))
        sim.add_agent(ExternalAgent(f"F{i + 1}"))
    return sim


def send(sim, fid, action):
    ok, err = sim.submit_action(fid, action)
    return ok, err


class TestDefenceAndGadgets(unittest.TestCase):

    def test_guard_reduces_damage_and_costs_stamina(self):
        sim = duel()
        send(sim, "F2", AgentAction(ActionType.DEFEND))
        send(sim, "F1", AgentAction(ActionType.ATTACK, "F2"))
        sim.step(0.1)
        f2 = sim.arena.fighters["F2"]
        self.assertAlmostEqual(f2.health, 100 - 10 * 0.25)
        self.assertLess(f2.stamina, 100)
        self.assertTrue(f2.is_guarding)

    def test_guard_needs_stamina(self):
        sim = duel()
        sim.arena.fighters["F1"].stamina = 3
        ok, err = send(sim, "F1", AgentAction(ActionType.DEFEND))
        self.assertFalse(ok)
        self.assertIn("stamina", err)

    def test_shield_absorbs_then_expires(self):
        sim = duel()
        send(sim, "F2", AgentAction(ActionType.GADGET, gadget="shield"))
        sim.step(0.1)
        f2 = sim.arena.fighters["F2"]
        self.assertEqual(f2.shield, 30)
        send(sim, "F1", AgentAction(ActionType.ATTACK, "F2"))
        sim.step(0.1)
        self.assertEqual(f2.health, 100)
        self.assertEqual(f2.shield, 20)
        for _ in range(55):
            sim.step(0.1)
        self.assertEqual(f2.shield, 0)

    def test_shield_cooldown(self):
        sim = duel()
        send(sim, "F1", AgentAction(ActionType.GADGET, gadget="shield"))
        sim.step(0.1)
        ok, err = send(sim, "F1", AgentAction(ActionType.GADGET, gadget="shield"))
        self.assertFalse(ok)
        self.assertIn("cooldown", err)

    def test_unknown_gadget_rejected(self):
        sim = duel()
        ok, err = send(sim, "F1", AgentAction(ActionType.GADGET, gadget="nuke"))
        self.assertFalse(ok)

    def test_evade_moves_and_has_cooldown(self):
        sim = duel(positions=((5, 5), (15, 15)))
        send(sim, "F1", AgentAction(ActionType.EVADE, dx=1.0, dz=0.0))
        sim.step(0.1)
        self.assertAlmostEqual(sim.arena.fighters["F1"].x, 8.0, places=3)
        ok, err = send(sim, "F1", AgentAction(ActionType.EVADE, dx=1.0))
        self.assertFalse(ok)
        self.assertIn("cooldown", err)


class TestValidationAndSafety(unittest.TestCase):

    def test_attack_rules(self):
        sim = duel(positions=((2, 2), (12, 12)))
        ok, err = send(sim, "F1", AgentAction(ActionType.ATTACK, "F2"))
        self.assertFalse(ok); self.assertIn("range", err)
        ok, err = send(sim, "F1", AgentAction(ActionType.ATTACK, "ghost"))
        self.assertFalse(ok); self.assertIn("unknown", err)
        ok, err = send(sim, "F1", AgentAction(ActionType.ATTACK, "F1"))
        self.assertFalse(ok)
        ok, err = send(sim, "F1", AgentAction(ActionType.ATTACK))
        self.assertFalse(ok); self.assertIn("target_id", err)

    def test_cannot_target_eliminated_fighter(self):
        sim = duel()
        sim.arena.fighters["F2"].health = 0
        ok, err = send(sim, "F1", AgentAction(ActionType.ATTACK, "F2"))
        self.assertFalse(ok)

    def test_invalid_actions_are_counted_and_replaced_by_wait(self):
        class Bad(BaseAgent):
            def decide(self, obs):
                return AgentAction(ActionType.ATTACK, "nobody")
        arena = Arena()
        arena.add_fighter(Fighter("F1", "A", 3, 3))
        arena.add_fighter(Fighter("F2", "B", 15, 15))
        sim = Simulation(arena)
        sim.add_agent(Bad("F1"))
        sim.step(0.1)
        self.assertEqual(arena.fighters["F1"].invalid_actions, 1)
        self.assertTrue(any(e["type"] == "invalid_action" for e in sim.events))

    def test_crashing_agent_does_not_crash_match(self):
        class Boom(BaseAgent):
            def decide(self, obs):
                raise RuntimeError("bug")
        arena = Arena()
        arena.add_fighter(Fighter("F1", "A", 3, 3))
        arena.add_fighter(Fighter("F2", "B", 15, 15))
        sim = Simulation(arena)
        sim.add_agent(Boom("F1"))
        sim.step(0.1)
        self.assertEqual(sim.tick, 1)

    def test_action_parsing(self):
        a = AgentAction.from_dict({"type": "move", "direction": {"x": 1.0, "z": 0.0}})
        self.assertEqual((a.action_type, a.dx, a.dz), (ActionType.MOVE, 1.0, 0.0))
        self.assertEqual(AgentAction.from_dict(a.to_dict("F1")).action_type, ActionType.MOVE)
        for bad in ({"type": "fly"}, {"type": "move", "direction": {"x": "a"}}, "junk",
                    {"type": "move", "direction": {"x": float("nan"), "z": 0}}):
            with self.assertRaises(ValueError):
                AgentAction.from_dict(bad)

    def test_submit_to_non_external_fighter_is_rejected(self):
        sim = create_match(["utility", "rule"])
        ok, err = sim.submit_action("F1", AgentAction(ActionType.WAIT))
        self.assertFalse(ok)


class TestMovementAndWorld(unittest.TestCase):

    def test_move_to_target_and_retreat(self):
        sim = duel(positions=((5, 5), (15, 5)))
        f1, f2 = sim.arena.fighters["F1"], sim.arena.fighters["F2"]
        d0 = f1.distance_to(f2)
        send(sim, "F1", AgentAction(ActionType.MOVE_TO_TARGET, "F2"))
        sim.step(0.1)
        self.assertLess(f1.distance_to(f2), d0)
        d1 = f1.distance_to(f2)
        send(sim, "F1", AgentAction(ActionType.RETREAT, "F2"))
        sim.step(0.1)
        self.assertGreater(f1.distance_to(f2), d1)

    def test_boundaries_are_enforced(self):
        sim = duel(positions=((0.2, 5), (15, 15)))
        for _ in range(10):
            send(sim, "F1", AgentAction(ActionType.MOVE, dx=-1.0, dz=0.0))
            sim.step(0.1)
        self.assertGreaterEqual(sim.arena.fighters["F1"].x, 0.0)

    def test_collision_is_separate_from_combat(self):
        sim = duel(positions=((5, 5), (5.1, 5)))
        sim.step(0.1)
        f1, f2 = sim.arena.fighters["F1"], sim.arena.fighters["F2"]
        self.assertGreaterEqual(f1.distance_to(f2), 1.0 - 1e-6)
        self.assertEqual(f1.health, 100)           # touching never causes damage

    def test_danger_zone_damages_and_eliminates(self):
        cfg = SimConfig(zone_start=0.0)
        sim = duel(positions=((1, 1), (10, 10)), config=cfg)
        sim.arena.zone_half = 3.0
        sim.step(0.1)
        f1 = sim.arena.fighters["F1"]
        self.assertLess(f1.health, 100)
        self.assertEqual(sim.arena.fighters["F2"].health, 100)
        f1.health = 0.01
        sim.step(0.1)
        self.assertFalse(f1.is_alive)
        self.assertTrue(sim.finished)
        self.assertEqual(sim.winner_id, "F2")
        self.assertTrue(any(e["type"] == "eliminated" for e in sim.events))

    def test_time_limit_picks_highest_health(self):
        sim = duel(positions=((2, 2), (15, 15)), config=SimConfig(max_time=0.5))
        sim.arena.fighters["F1"].health = 60
        for _ in range(6):
            sim.step(0.1)
        self.assertTrue(sim.finished)
        self.assertEqual(sim.end_reason, "time_up")
        self.assertEqual(sim.winner_id, "F2")

    def test_observation_contains_state_and_recent_events(self):
        sim = duel()
        send(sim, "F1", AgentAction(ActionType.ATTACK, "F2"))
        sim.step(0.1)
        obs = sim.observe("F2")
        self.assertEqual(obs.health, 90)
        self.assertGreater(obs.opponents[0].distance, 0)
        self.assertTrue(any(e["type"] == "attack" for e in obs.recent_events))
        self.assertEqual(obs.to_dict()["schema_version"], "1.0")


class TestAlliances(unittest.TestCase):

    def make(self):
        return duel(positions=((5, 5), (6, 5), (14, 14)))

    def test_alliance_needs_mutual_offer_then_betrayal_breaks_it(self):
        sim = self.make()
        f1, f2 = sim.arena.fighters["F1"], sim.arena.fighters["F2"]
        send(sim, "F1", AgentAction(ActionType.ALLY, "F2"))
        sim.step(0.1)
        self.assertIsNone(f1.ally_id)
        send(sim, "F2", AgentAction(ActionType.ALLY, "F1"))
        sim.step(0.1)
        self.assertEqual((f1.ally_id, f2.ally_id), ("F2", "F1"))
        send(sim, "F1", AgentAction(ActionType.ATTACK, "F2"))
        sim.step(0.1)
        self.assertIsNone(f1.ally_id)
        self.assertTrue(any(e["type"] == "betrayal" for e in sim.events))


class TestDeterminism(unittest.TestCase):

    @staticmethod
    def play(seed):
        s = create_match(["random", "rule", "utility", "opponent"], seed=seed).run()
        return (s["winner_id"], s["duration"],
                [(f["damage_dealt"], f["kills"], f["survival_time"]) for f in s["fighters"]])

    def test_same_seed_same_match(self):
        self.assertEqual(self.play(11), self.play(11))

    def test_different_seeds_differ(self):
        self.assertNotEqual(self.play(11), self.play(12))


if __name__ == "__main__":
    unittest.main()
