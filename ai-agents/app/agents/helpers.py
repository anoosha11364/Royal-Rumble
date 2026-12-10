"""Small geometry helpers shared by the agents."""
import math

from app.agents.base_agent import AgentObservation, OpponentObservation


def enemies(obs: AgentObservation) -> list[OpponentObservation]:
    return [o for o in obs.opponents if not o.allied]


def nearest(opponents: list[OpponentObservation]) -> OpponentObservation | None:
    return min(opponents, key=lambda o: o.distance) if opponents else None


def unit_towards(obs: AgentObservation, o: OpponentObservation) -> tuple[float, float]:
    dx, dz = o.x - obs.x, o.z - obs.z
    d = math.hypot(dx, dz)
    return (dx / d, dz / d) if d > 1e-9 else (0.0, 0.0)


def unit_away(obs: AgentObservation, o: OpponentObservation) -> tuple[float, float]:
    ux, uz = unit_towards(obs, o)
    return (-ux, -uz)


def zone_margin(obs: AgentObservation) -> float:
    """Distance to the edge of the safe square (negative = outside)."""
    cx, cz = obs.arena_width / 2.0, obs.arena_height / 2.0
    return obs.zone_half - max(abs(obs.x - cx), abs(obs.z - cz))


def unit_to_center(obs: AgentObservation) -> tuple[float, float]:
    dx, dz = obs.arena_width / 2.0 - obs.x, obs.arena_height / 2.0 - obs.z
    d = math.hypot(dx, dz)
    return (dx / d, dz / d) if d > 1e-9 else (0.0, 0.0)


def can_attack(obs: AgentObservation, o: OpponentObservation) -> bool:
    return o.distance <= obs.attack_range and obs.attack_cooldown_remaining <= 0.0


def perpendicular(ux: float, uz: float) -> tuple[float, float]:
    return (-uz, ux)
