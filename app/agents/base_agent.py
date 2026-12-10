
from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum


class ActionType(str, Enum):
    ATTACK = "attack"
    MOVE_TO_TARGET = "move_to_target"
    RETREAT = "retreat"
    WAIT = "wait"


@dataclass(frozen=True)
class OpponentObservation:
    fighter_id: str
    x: float
    z: float
    health: float
    distance: float


@dataclass(frozen=True)
class AgentObservation:
    """
    Information available to an agent about the current match.
    """

    fighter_id: str
    x: float
    z: float
    health: float
    max_health: float
    attack_range: float
    opponents: list[OpponentObservation]


@dataclass(frozen=True)
class AgentAction:
    """
    The action selected by an autonomous agent.
    """

    action_type: ActionType
    target_id: str | None = None


class BaseAgent(ABC):
    """
    Common interface that every autonomous agent must implement.
    """

    def __init__(self, fighter_id: str):
        self.fighter_id = fighter_id

    @abstractmethod
    def decide(self, observation: AgentObservation) -> AgentAction:
        """
        Analyze the observation and return the next action.
        """
        pass
