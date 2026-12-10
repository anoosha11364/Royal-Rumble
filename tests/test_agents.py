
import unittest

from app.agents.base_agent import (
    AgentObservation,
    OpponentObservation,
    ActionType,
)
from app.agents.strategies import AggressiveAgent


class TestAggressiveAgent(unittest.TestCase):

    def setUp(self):
        self.agent = AggressiveAgent("F1")

    def test_selects_nearest_opponent(self):

        observation = AgentObservation(
            fighter_id="F1",
            x=0,
            z=0,
            health=100,
            max_health=100,
            attack_range=2.0,
            opponents=[
                OpponentObservation("F2", 8, 0, 100, 8),
                OpponentObservation("F3", 3, 0, 45, 3),
                OpponentObservation("F4", 6, 0, 80, 6),
            ]
        )

        action = self.agent.decide(observation)

        self.assertEqual(
            action.action_type,
            ActionType.MOVE_TO_TARGET
        )

        self.assertEqual(action.target_id, "F3")

    def test_attacks_when_opponent_is_close(self):

        observation = AgentObservation(
            fighter_id="F1",
            x=0,
            z=0,
            health=100,
            max_health=100,
            attack_range=2.0,
            opponents=[
                OpponentObservation("F2", 1, 0, 100, 1)
            ]
        )

        action = self.agent.decide(observation)

        self.assertEqual(action.action_type, ActionType.ATTACK)
        self.assertEqual(action.target_id, "F2")

    def test_waits_when_no_opponents_exist(self):

        observation = AgentObservation(
            fighter_id="F1",
            x=0,
            z=0,
            health=100,
            max_health=100,
            attack_range=2.0,
            opponents=[]
        )

        action = self.agent.decide(observation)

        self.assertEqual(action.action_type, ActionType.WAIT)


if __name__ == "__main__":
    unittest.main()
