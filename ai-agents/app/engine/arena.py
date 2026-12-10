from dataclasses import dataclass, field

from app.engine.fighter import Fighter


@dataclass
class Arena:
    """
    Manages the arena boundaries and all participating fighters.

    Coordinates: x and z in [0, width] x [0, height] (Unity: position = (x - width/2, 0, z - height/2)).
    The danger zone is a safe square around the centre that the simulation shrinks over time.
    """

    width: float = 20.0
    height: float = 20.0

    fighters: dict[str, Fighter] = field(default_factory=dict)

    # Danger zone: safe square, half size measured from the arena centre
    zone_half: float = field(init=False, default=0.0)
    zone_active: bool = field(init=False, default=False)

    def __post_init__(self) -> None:
        self.zone_half = min(self.width, self.height) / 2.0

    @property
    def center(self) -> tuple[float, float]:
        return (self.width / 2.0, self.height / 2.0)

    def add_fighter(self, fighter: Fighter) -> None:
        """Add a fighter to the arena."""

        if fighter.fighter_id in self.fighters:
            raise ValueError(
                f"Fighter {fighter.fighter_id} already exists."
            )

        if not self.is_inside(fighter.x, fighter.z):
            raise ValueError(
                f"{fighter.name} is outside the arena."
            )

        self.fighters[fighter.fighter_id] = fighter

    def remove_fighter(self, fighter_id: str) -> None:
        """Remove a fighter from the arena."""

        self.fighters.pop(fighter_id, None)

    def is_inside(self, x: float, z: float) -> bool:
        """Check whether a position is inside the arena."""

        return (
            0 <= x <= self.width
            and 0 <= z <= self.height
        )

    def clamp(self, x: float, z: float) -> tuple[float, float]:
        """Force a position back inside the arena boundary (enforced centrally)."""

        return (
            max(0.0, min(self.width, x)),
            max(0.0, min(self.height, z)),
        )

    def in_safe_zone(self, x: float, z: float) -> bool:
        cx, cz = self.center
        return abs(x - cx) <= self.zone_half and abs(z - cz) <= self.zone_half

    def zone_margin(self, x: float, z: float) -> float:
        """Distance to the nearest edge of the safe square (negative = outside)."""

        cx, cz = self.center
        return self.zone_half - max(abs(x - cx), abs(z - cz))

    def get_alive_fighters(self) -> list[Fighter]:
        """Return all fighters who are still alive."""

        return [
            fighter
            for fighter in self.fighters.values()
            if fighter.is_alive
        ]

    def get_fighter(self, fighter_id: str) -> Fighter:
        """Retrieve a fighter by ID."""

        if fighter_id not in self.fighters:
            raise ValueError(f"Unknown fighter: {fighter_id}")

        return self.fighters[fighter_id]

    @property
    def is_game_over(self) -> bool:
        """The game ends when zero or one fighters remain."""

        return len(self.get_alive_fighters()) <= 1

    @property
    def winner(self) -> Fighter | None:
        """Return the winner if exactly one fighter remains."""

        alive = self.get_alive_fighters()

        if len(alive) == 1:
            return alive[0]

        return None
