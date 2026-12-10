
from app.agents.base_agent import (
    BaseAgent,
    AgentObservation,
    AgentAction,
    ActionType,
)


class AggressiveAgent(BaseAgent):
    """
    An aggressive fighter that pursues and attacks
    the nearest available opponent.
    """

    def decide(self, observation: AgentObservation) -> AgentAction:

        # No opponents left
        if not observation.opponents:
            return AgentAction(ActionType.WAIT)

        # Find the nearest opponent
        target = min(
            observation.opponents,
            key=lambda opponent: opponent.distance
        )

        # Attack if close enough
        if target.distance <= observation.attack_range:
            return AgentAction(
                action_type=ActionType.ATTACK,
                target_id=target.fighter_id
            )

        # Otherwise, approach the target
        return AgentAction(
            action_type=ActionType.MOVE_TO_TARGET,
            target_id=target.fighter_id
        )
