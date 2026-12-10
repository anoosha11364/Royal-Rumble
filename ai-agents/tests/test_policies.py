import time
import unittest

from app.agents.base_agent import ActionType, AgentObservation, OpponentObservation
from app.agents.external import ExternalAgent
from app.agents.llm_agent import (LLMStrategistAgent, broken_llm, heuristic_llm, parse_directive)
from app.agents.opponent_aware import OpponentAwareAgent
from app.agents.registry import available_policies, make_agent
from app.agents.strategies import AggressiveAgent, RandomAgent, RuleBasedAgent
from app.agents.utility_agent import UtilityAgent
from app.engine.match import create_match


def obs(health=100, opponents=None, cooldown=0.0, **kw):
    return AgentObservation(
        fighter_id="F1", x=10, z=10, health=health, max_health=100, attack_range=2.0,
        opponents=opponents if opponents is not None else [], attack_cooldown_remaining=cooldown, **kw)


def opp(fid, dist, health=100, **kw):
    return OpponentObservation(fid, 10 + dist, 10, health, dist, **kw)


class TestRuleBased(unittest.TestCase):
    def setUp(self):
        self.agent = RuleBasedAgent("F1")

    def test_attacks_in_range_and_chases_when_far(self):
        self.assertEqual(self.agent.decide(obs(opponents=[opp("F2", 1.5)])).action_type, ActionType.ATTACK)
        self.assertEqual(self.agent.decide(obs(opponents=[opp("F2", 6)])).action_type, ActionType.MOVE_TO_TARGET)

    def test_retreats_at_low_health(self):
        a = self.agent.decide(obs(health=20, opponents=[opp("F2", 3)]))
        self.assertIn(a.action_type, (ActionType.DEFEND, ActionType.RETREAT))

    def test_leaves_danger_zone(self):
        a = self.agent.decide(obs(opponents=[opp("F2", 3)], zone_active=True, zone_half=0.5,
                                  arena_width=20, arena_height=20))
        self.assertEqual(a.action_type, ActionType.MOVE)
        self.assertEqual(self.agent.reason, "leave danger zone")


class TestAggressiveImprovement(unittest.TestCase):
    def test_keeps_pressure_while_attack_recharges(self):
        a = AggressiveAgent("F1").decide(obs(opponents=[opp("F2", 1.0)], cooldown=0.5))
        self.assertEqual(a.action_type, ActionType.MOVE_TO_TARGET)


class TestUtility(unittest.TestCase):
    def test_healthy_fighter_attacks(self):
        agent = UtilityAgent("F1", seed=1)
        a = agent.decide(obs(opponents=[opp("F2", 1.5)]))
        self.assertEqual(a.action_type, ActionType.ATTACK)

    def test_weak_fighter_under_threat_turns_defensive(self):
        agent = UtilityAgent("F1", seed=1)
        a = agent.decide(obs(health=18, opponents=[opp("F2", 1.5)], cooldown=0.4))
        self.assertIn(a.action_type, (ActionType.DEFEND, ActionType.RETREAT, ActionType.EVADE, ActionType.GADGET))

    def test_decision_is_explainable(self):
        agent = UtilityAgent("F1", seed=1)
        agent.decide(obs(opponents=[opp("F2", 4)]))
        self.assertGreaterEqual(len(agent.last_scores), 2)
        self.assertEqual(agent.last_scores[0][1], agent.reason.split(" ")[0])
        self.assertTrue(agent.last_scores[0][0] >= agent.last_scores[1][0])

    def test_weights_change_behaviour(self):
        o = obs(health=60, opponents=[opp("F2", 1.5)], cooldown=0.3)
        timid = UtilityAgent("F1", weights={"w_survival": 5.0, "w_attack": 0.1}).decide(o)
        self.assertNotEqual(timid.action_type, ActionType.ATTACK)

    def test_accepts_alliance_when_hurt(self):
        a = UtilityAgent("F1").decide(obs(health=50, opponents=[opp("F2", 5), opp("F3", 6)],
                                          alliance_offers=("F3",), alive_count=3))
        self.assertEqual((a.action_type, a.target_id), (ActionType.ALLY, "F3"))


class TestOpponentAware(unittest.TestCase):
    def test_learns_who_hits_it_and_takes_revenge(self):
        agent = OpponentAwareAgent("F1", seed=1)
        events = tuple({"tick": t, "time": t * 0.1, "type": "attack", "actor": "F3", "target": "F1",
                        "amount": 10, "text": ""} for t in range(1, 5))
        o = obs(opponents=[opp("F2", 5), opp("F3", 5)], recent_events=events, tick=5)
        agent.decide(o)
        self.assertEqual(agent.hits_taken["F3"], 4)
        self.assertEqual(agent.tendency("F3"), "aggressive")
        self.assertEqual(agent.cur_target, "F3")

    def test_learns_guarders_and_stops_wasting_melee(self):
        agent = OpponentAwareAgent("F1", seed=1)
        for t in range(1, 30):
            agent.decide(obs(opponents=[opp("F2", 1.5, is_guarding=True), opp("F3", 9)], tick=t))
        self.assertGreater(agent.guard_ratio("F2"), 0.9)
        self.assertEqual(agent.tendency("F2"), "defensive")
        agent.decide(obs(opponents=[opp("F2", 1.5, is_guarding=True), opp("F3", 9)], tick=40))
        learned = dict((label, score) for score, label in agent.last_scores)
        fresh = UtilityAgent("F1", seed=1)
        fresh.decide(obs(opponents=[opp("F2", 1.5, is_guarding=True), opp("F3", 9)], tick=40))
        naive = dict((label, score) for score, label in fresh.last_scores)
        self.assertLess(learned["attack"], naive["attack"])      # melee on a guarder is valued less


class TestLLMStrategist(unittest.TestCase):
    def test_directive_is_validated(self):
        self.assertEqual(parse_directive('{"mode":"defensive","target_id":"F2"}', {"F2"})["mode"], "defensive")
        for bad in ("no json", '{"mode":"berserk"}', '{"mode":"aggressive","target_id":"F9"}'):
            with self.assertRaises((ValueError, KeyError)):
                parse_directive(bad, {"F2"})

    def test_good_model_changes_the_mode(self):
        agent = LLMStrategistAgent("F1", seed=1, llm=heuristic_llm)
        agent.decide(obs(health=20, opponents=[opp("F2", 5)]))
        self.assertEqual(agent.brain.directive["mode"], "defensive")
        self.assertEqual(agent.failures, 0)

    def test_broken_model_falls_back_to_deterministic_behaviour(self):
        agent = LLMStrategistAgent("F1", seed=1, llm=broken_llm)
        a = agent.decide(obs(opponents=[opp("F2", 1.5)]))
        self.assertEqual(agent.failures, 1)
        self.assertEqual(a.action_type, ActionType.ATTACK)
        self.assertIn("fallback", agent.reason)

    def test_slow_model_is_discarded(self):
        def slow(prompt):
            time.sleep(0.05)
            return '{"mode":"aggressive","target_id":null}'
        agent = LLMStrategistAgent("F1", seed=1, llm=slow, max_latency=0.01)
        agent.decide(obs(opponents=[opp("F2", 5)]))
        self.assertEqual(agent.failures, 1)
        self.assertEqual(agent.brain.directive, {})

    def test_no_model_still_plays(self):
        a = LLMStrategistAgent("F1", llm=None).decide(obs(opponents=[opp("F2", 1.5)]))
        self.assertEqual(a.action_type, ActionType.ATTACK)


class TestExternalAndRegistry(unittest.TestCase):
    def test_external_agent_queue(self):
        from app.agents.base_agent import AgentAction
        agent = ExternalAgent("F1")
        self.assertEqual(agent.decide(obs()).action_type, ActionType.WAIT)
        agent.submit(AgentAction(ActionType.MOVE, dx=1))
        self.assertEqual(agent.decide(obs()).action_type, ActionType.MOVE)
        self.assertEqual(agent.decide(obs()).action_type, ActionType.WAIT)     # consumed once

    def test_registry(self):
        for p in available_policies():
            self.assertTrue(hasattr(make_agent(p, "F1"), "decide"))
        with self.assertRaises(ValueError):
            make_agent("wizard", "F1")


class TestBaselineIsLegal(unittest.TestCase):
    def test_random_baseline_never_submits_illegal_actions(self):
        for seed in range(6):
            s = create_match(["random", "random", "rule", "utility"], seed=seed).run()
            for f in s["fighters"]:
                self.assertEqual(f["invalid_actions"], 0, f"{f['policy']} seed {seed}")


if __name__ == "__main__":
    unittest.main()
