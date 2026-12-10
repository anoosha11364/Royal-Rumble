
from dataclasses import dataclass
from math import hypot


@dataclass
class Fighter:
    """
    Represents an individual fighter in the Royal Rumble arena.
    """

    fighter_id: str
    name: str

    # Arena position (2D: X and Z)
    x: float
    z: float

    # Health
    health: float = 100.0
    max_health: float = 100.0

    # Movement attributes
    movement_speed: float = 4.0

    # Combat attributes
    attack_damage: float = 10.0
    attack_range: float = 2.0
    attack_cooldown: float = 1.0
    cooldown_remaining: float = 0.0

    @property
    def is_alive(self) -> bool:
        return self.health > 0

    def distance_to(self, other: "Fighter") -> float:
        """Calculate the distance between two fighters."""
        return hypot(
            self.x - other.x,
            self.z - other.z
        )

    def __post_init__(self):
        if self.max_health <= 0:
            raise ValueError("Maximum health must be positive.")

        if not 0 <= self.health <= self.max_health:
            raise ValueError("Health must be between 0 and max_health.")

        if self.movement_speed < 0:
            raise ValueError("Movement speed cannot be negative.")

        if self.attack_damage < 0:
            raise ValueError("Attack damage cannot be negative.")

        if self.attack_range < 0:
            raise ValueError("Attack range cannot be negative.")

        if self.attack_cooldown < 0:
            raise ValueError("Attack cooldown cannot be negative.")
