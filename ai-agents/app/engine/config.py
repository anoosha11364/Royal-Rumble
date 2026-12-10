"""All tunable rule numbers of the simulation in one place (times are in seconds)."""
from dataclasses import dataclass

SCHEMA_VERSION = "1.0"


@dataclass(frozen=True)
class SimConfig:
    # --- match
    max_time: float = 100.0            # hard time limit; highest health wins
    fighter_radius: float = 0.5        # physical collision (separate from combat range)

    # --- defend / guard
    guard_damage_mult: float = 0.25    # damage taken while guarding
    guard_speed_mult: float = 0.4
    guard_stamina_drain: float = 25.0  # per second
    guard_min_stamina: float = 10.0
    stamina_regen: float = 10.0        # per second when not guarding

    # --- evade (short dash)
    evade_distance: float = 3.0
    evade_cooldown: float = 5.0

    # --- gadget: shield
    shield_absorb: float = 30.0
    shield_duration: float = 5.0
    shield_cooldown: float = 12.0

    # --- shrinking danger zone (safe square around the arena centre)
    zone_start: float = 20.0
    zone_shrink_rate: float = 0.25     # half-size shrinks by this per second
    zone_min_half: float = 2.0
    zone_damage: float = 3.0           # health per second outside the safe square

    # --- alliances (advanced extension)
    alliance_offer_ttl: float = 6.0
    alliance_duration: float = 40.0

    # --- bookkeeping
    event_history: int = 500
    obs_event_window: float = 3.0      # seconds of events visible inside an observation
    obs_event_limit: int = 20
