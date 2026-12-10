from app.agents.base_agent import BaseAgent, AgentAction, ActionType, AgentObservation


class ExternalAgent(BaseAgent):
    """
    A fighter controlled from outside the simulation: an MCP client, an LLM, a script,
    or a human (keyboard in Unity). The action is queued with submit() and used on the next tick.
    If nothing was submitted the fighter simply waits (or repeats the last action if `repeat` is set).
    """

    policy_name = "external"

    def __init__(self, fighter_id: str, seed: int | None = None, repeat: bool = False):
        super().__init__(fighter_id, seed)
        self._queued: AgentAction | None = None
        self._last: AgentAction | None = None
        self.repeat = repeat

    def submit(self, action: AgentAction) -> None:
        self._queued = action

    def decide(self, observation: AgentObservation) -> AgentAction:
        if self._queued is not None:
            action, self._queued = self._queued, None
            self._last = action
            self.reason = "external command"
            return action
        if self.repeat and self._last is not None:
            self.reason = "external (repeat)"
            return self._last
        self.reason = "waiting for external command"
        return AgentAction(ActionType.WAIT)


class HumanAgent(ExternalAgent):
    """Keyboard-controlled fighter (Unity sends the pressed keys as an action every step)."""

    policy_name = "human"
