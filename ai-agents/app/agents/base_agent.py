import math
import random
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum


class ActionType(str, Enum):
    ATTACK = "attack"
    MOVE_TO_TARGET = "move_to_target"
    RETREAT = "retreat"
    WAIT = "wait"
    # added for the full strategy document (move / evade / defend / gadget / alliance)
    MOVE = "move"
    EVADE = "evade"
    DEFEND = "defend"
    GADGET = "gadget"
    ALLY = "ally"


@dataclass(frozen=True)
class OpponentObservation:
    fighter_id: str
    x: float
    z: float
    health: float
    distance: float
    # optional extra information (defaults keep older code valid)
    max_health: float = 100.0
    is_guarding: bool = False
    has_shield: bool = False
    allied: bool = False
    cooldown_remaining: float = 0.0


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

    # optional extra information
    tick: int = 0
    time: float = 0.0
    attack_cooldown_remaining: float = 0.0
    attack_damage: float = 10.0
    movement_speed: float = 4.0
    stamina: float = 100.0
    is_guarding: bool = False
    shield: float = 0.0
    evade_cooldown_remaining: float = 0.0
    shield_cooldown_remaining: float = 0.0
    arena_width: float = 20.0
    arena_height: float = 20.0
    zone_active: bool = False
    zone_half: float = 10.0
    ally_id: str | None = None
    alliance_offers: tuple = ()
    recent_events: tuple = ()
    alive_count: int = 0

    def to_dict(self) -> dict:
        from app.engine.config import SCHEMA_VERSION
        return {
            "schema_version": SCHEMA_VERSION,
            "fighter_id": self.fighter_id, "tick": self.tick, "time": round(self.time, 2),
            "self": {
                "x": self.x, "z": self.z, "health": self.health, "max_health": self.max_health,
                "attack_range": self.attack_range, "attack_damage": self.attack_damage,
                "movement_speed": self.movement_speed,
                "attack_cooldown_remaining": self.attack_cooldown_remaining,
                "stamina": self.stamina, "is_guarding": self.is_guarding, "shield": self.shield,
                "evade_cooldown_remaining": self.evade_cooldown_remaining,
                "shield_cooldown_remaining": self.shield_cooldown_remaining,
                "ally_id": self.ally_id,
            },
            "opponents": [vars(o) for o in self.opponents],
            "arena": {"width": self.arena_width, "height": self.arena_height,
                      "zone_active": self.zone_active, "zone_half": self.zone_half},
            "alive_count": self.alive_count,
            "alliance_offers": list(self.alliance_offers),
            "recent_events": list(self.recent_events),
        }


@dataclass(frozen=True)
class AgentAction:
    """
    The action selected by an autonomous agent.

    JSON form (see docs/PROTOCOL.md):
      {"fighter_id":"F2","type":"move","direction":{"x":1.0,"z":0.0}}
      {"fighter_id":"F2","type":"attack","target_id":"F3"}
    """

    action_type: ActionType
    target_id: str | None = None
    dx: float = 0.0          # direction x (move / evade / defend)
    dz: float = 0.0          # direction z
    gadget: str | None = None

    def to_dict(self, fighter_id: str | None = None) -> dict:
        d: dict = {"type": self.action_type.value}
        if fighter_id:
            d["fighter_id"] = fighter_id
        if self.target_id is not None:
            d["target_id"] = self.target_id
        if self.dx or self.dz:
            d["direction"] = {"x": self.dx, "z": self.dz}
        if self.gadget:
            d["gadget"] = self.gadget
        return d

    @staticmethod
    def from_dict(data: dict) -> "AgentAction":
        """Parse an external message. Raises ValueError with a clear message if it is malformed."""

        if not isinstance(data, dict):
            raise ValueError("action must be a JSON object")
        raw_type = data.get("type", data.get("action_type", "wait"))
        try:
            atype = ActionType(raw_type)
        except ValueError:
            raise ValueError(f"unknown action type {raw_type!r}; allowed: {[a.value for a in ActionType]}")
        direction = data.get("direction") or {}
        try:
            dx = float(direction.get("x", data.get("dx", 0.0)) or 0.0)
            dz = float(direction.get("z", data.get("dz", 0.0)) or 0.0)
        except (TypeError, ValueError, AttributeError):
            raise ValueError("direction x/z must be numbers")
        if not (math.isfinite(dx) and math.isfinite(dz)):
            raise ValueError("direction x/z must be finite numbers")
        target = data.get("target_id")
        if target is not None and not isinstance(target, str):
            raise ValueError("target_id must be a string")
        gadget = data.get("gadget")
        if gadget is not None and not isinstance(gadget, str):
            raise ValueError("gadget must be a string")
        return AgentAction(atype, target or None, dx, dz, gadget or None)


class BaseAgent(ABC):
    """
    Common interface that every autonomous agent must implement:
    observation in, action out. An agent never edits world state.
    """

    policy_name = "base"

    def __init__(self, fighter_id: str, seed: int | None = None):
        self.fighter_id = fighter_id
        self.rng = random.Random(seed if seed is not None else 0)
        self.reason = ""          # human-readable explanation of the last decision (shown in the HUD)

    @abstractmethod
    def decide(self, observation: AgentObservation) -> AgentAction:
        """
        Analyze the observation and return the next action.
        """
        pass
