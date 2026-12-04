
from math import hypot

from app.engine.arena import Arena
from app.engine.combat import CombatSystem
from app.agents.base_agent import (
    BaseAgent,
    AgentObservation,
    OpponentObservation,
    AgentAction,
    ActionType,
)


class Simulation:

    def __init__(self, arena: Arena):
        self.arena = arena
        self.agents: dict[str, BaseAgent] = {}
        self.elapsed_time = 0.0
        self.tick = 0

    def add_agent(self, agent: BaseAgent) -> None:
        if agent.fighter_id not in self.arena.fighters:
            raise ValueError("Agent fighter does not exist.")

        if agent.fighter_id in self.agents:
            raise ValueError("Agent already registered.")

        self.agents[agent.fighter_id] = agent

    def _observe(self, fighter_id: str) -> AgentObservation:

        fighter = self.arena.get_fighter(fighter_id)

        opponents = [
            OpponentObservation(
                fighter_id=opponent.fighter_id,
                x=opponent.x,
                z=opponent.z,
                health=opponent.health,
                distance=fighter.distance_to(opponent),
            )
            for opponent in self.arena.get_alive_fighters()
            if opponent.fighter_id != fighter_id
        ]

        return AgentObservation(
            fighter_id=fighter.fighter_id,
            x=fighter.x,
            z=fighter.z,
            health=fighter.health,
            max_health=fighter.max_health,
            attack_range=fighter.attack_range,
            opponents=opponents,
        )

    def _move_towards(self, fighter_id: str, target_id: str,
                      delta_time: float) -> None:

        fighter = self.arena.get_fighter(fighter_id)
        target = self.arena.get_fighter(target_id)

        if not fighter.is_alive or not target.is_alive:
            return

        dx = target.x - fighter.x
        dz = target.z - fighter.z

        distance = hypot(dx, dz)

        if distance == 0:
            return

        movement = min(
            fighter.movement_speed * delta_time,
            distance
        )

        new_x = fighter.x + (dx / distance) * movement
        new_z = fighter.z + (dz / distance) * movement

        fighter.x = max(0.0, min(self.arena.width, new_x))
        fighter.z = max(0.0, min(self.arena.height, new_z))

    def _execute_action(self, fighter_id: str,
                        action: AgentAction,
                        delta_time: float) -> None:

        if action.action_type == ActionType.WAIT:
            return

        if action.target_id is None:
            return

        if action.target_id not in self.arena.fighters:
            return

        fighter = self.arena.get_fighter(fighter_id)
        target = self.arena.get_fighter(action.target_id)

        if not fighter.is_alive or not target.is_alive:
            return

        if action.action_type == ActionType.ATTACK:
            CombatSystem.attack(fighter, target)

        elif action.action_type == ActionType.MOVE_TO_TARGET:
            self._move_towards(
                fighter_id,
                action.target_id,
                delta_time
            )

        elif action.action_type == ActionType.RETREAT:
            # Retreat implementation will be added
            # when we introduce defensive strategies.
            return

    def step(self, delta_time: float = 0.1) -> None:

        if delta_time <= 0:
            raise ValueError("delta_time must be positive.")

        if self.arena.is_game_over:
            return

        fighters = self.arena.get_alive_fighters()

        CombatSystem.update_cooldowns(fighters, delta_time)

        # First collect every agent's decision.
        # This ensures decisions use the same game snapshot.
        decisions = []

        for fighter_id, agent in self.agents.items():

            fighter = self.arena.get_fighter(fighter_id)

            if not fighter.is_alive:
                continue

            observation = self._observe(fighter_id)
            action = agent.decide(observation)

            decisions.append((fighter_id, action))

        # Then execute the decisions.
        for fighter_id, action in decisions:
            self._execute_action(
                fighter_id,
                action,
                delta_time
            )

        self.elapsed_time += delta_time
        self.tick += 1

    def get_state(self) -> dict:

        return {
            "tick": self.tick,
            "elapsed_time": round(self.elapsed_time, 2),
            "game_over": self.arena.is_game_over,
            "winner": (
                self.arena.winner.name
                if self.arena.winner
                else None
            ),
            "fighters": [
                {
                    "id": fighter.fighter_id,
                    "name": fighter.name,
                    "position": {
                        "x": fighter.x,
                        "z": fighter.z
                    },
                    "health": fighter.health,
                    "alive": fighter.is_alive,
                    "cooldown": fighter.cooldown_remaining
                }
                for fighter in self.arena.fighters.values()
            ]
        }
