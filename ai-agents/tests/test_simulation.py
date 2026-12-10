
import unittest

from app.engine.arena import Arena
from app.engine.fighter import Fighter
from app.engine.combat import CombatSystem
from app.engine.simulation import Simulation
from app.agents.strategies import AggressiveAgent

class TestSimulation(unittest.TestCase):

    def test_simulation_time_and_cooldowns(self):
        arena = Arena()

        fighter_a = Fighter(
            fighter_id="F1",
            name="Alpha",
            x=2,
            z=2,
            attack_cooldown=2
        )

        fighter_b = Fighter(
            fighter_id="F2",
            name="Beta",
            x=3,
            z=2
        )

        arena.add_fighter(fighter_a)
        arena.add_fighter(fighter_b)

        CombatSystem.attack(fighter_a, fighter_b)

        simulation = Simulation(arena)

        simulation.step(0.5)

        self.assertEqual(simulation.tick, 1)
        self.assertAlmostEqual(simulation.elapsed_time, 0.5)
        self.assertAlmostEqual(
            fighter_a.cooldown_remaining, 1.5
        )

        state = simulation.get_state()

        self.assertEqual(state["tick"], 1)
        self.assertEqual(len(state["fighters"]), 2)
    


    def test_autonomous_fighters_combat(self):
        arena = Arena(width=20, height=20)

        fighter_a = Fighter(
            fighter_id="F1",
            name="Alpha",
            x=5,
            z=5,
            movement_speed=4,
            attack_damage=20,
            attack_range=2,
            attack_cooldown=1
        )

        fighter_b = Fighter(
            fighter_id="F2",
            name="Beta",
            x=10,
            z=5,
            movement_speed=4,
            attack_damage=20,
            attack_range=2,
            attack_cooldown=1
        )

        arena.add_fighter(fighter_a)
        arena.add_fighter(fighter_b)

        simulation = Simulation(arena)

        simulation.add_agent(AggressiveAgent("F1"))
        simulation.add_agent(AggressiveAgent("F2"))

        initial_distance = fighter_a.distance_to(fighter_b)

        simulation.step(0.1)

        new_distance = fighter_a.distance_to(fighter_b)

        self.assertLess(new_distance, initial_distance)

        # Run the autonomous match for a while.
        for _ in range(1000):
            simulation.step(0.1)

            if arena.is_game_over:
                break

        self.assertTrue(arena.is_game_over)
        self.assertIsNotNone(arena.winner)

if __name__ == "__main__":
    unittest.main()
