
import unittest

from app.engine.fighter import Fighter
from app.engine.arena import Arena
from app.engine.combat import CombatSystem


class TestRoyalRumbleEngine(unittest.TestCase):

    def setUp(self):
        self.arena = Arena(width=20, height=20)

        self.fighter_a = Fighter(
            fighter_id="F1",
            name="Alpha",
            x=5,
            z=5,
            attack_damage=20,
            attack_range=2,
            attack_cooldown=1
        )

        self.fighter_b = Fighter(
            fighter_id="F2",
            name="Beta",
            x=6,
            z=5,
            health=40
        )

        self.arena.add_fighter(self.fighter_a)
        self.arena.add_fighter(self.fighter_b)

    def test_attack(self):
        result = CombatSystem.attack(
            self.fighter_a,
            self.fighter_b
        )

        self.assertTrue(result)
        self.assertEqual(self.fighter_b.health, 20)

    def test_cooldown(self):
        CombatSystem.attack(self.fighter_a, self.fighter_b)

        # Cannot attack again immediately
        result = CombatSystem.attack(
            self.fighter_a,
            self.fighter_b
        )

        self.assertFalse(result)

        # Advance simulation time by 1 second
        CombatSystem.update_cooldowns(
            self.arena.get_alive_fighters(), 1
        )

        result = CombatSystem.attack(
            self.fighter_a,
            self.fighter_b
        )

        self.assertTrue(result)
        self.assertEqual(self.fighter_b.health, 0)

    def test_elimination_and_winner(self):
        CombatSystem.attack(self.fighter_a, self.fighter_b)

        CombatSystem.update_cooldowns(
            self.arena.get_alive_fighters(), 1
        )

        CombatSystem.attack(self.fighter_a, self.fighter_b)

        self.assertFalse(self.fighter_b.is_alive)
        self.assertEqual(len(self.arena.get_alive_fighters()), 1)
        self.assertEqual(self.arena.winner.name, "Alpha")
        self.assertTrue(self.arena.is_game_over)


if __name__ == "__main__":
    unittest.main()
