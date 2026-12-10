"""Builds a ready-to-run match: arena + fighters + agents."""
import math

from app.agents.registry import make_agent
from app.engine.arena import Arena
from app.engine.config import SimConfig
from app.engine.fighter import Fighter
from app.engine.simulation import Simulation

NAMES = ["Alpha", "Beta", "Gamma", "Delta", "Epsilon", "Zeta"]


def spawn_positions(count: int, width: float, height: float) -> list[tuple[float, float]]:
    """4 fighters start near the corners, any other count on a circle around the centre."""
    if count == 4:
        m = 2.0
        return [(m, m), (width - m, m), (width - m, height - m), (m, height - m)]
    cx, cz = width / 2.0, height / 2.0
    r = 0.35 * min(width, height)
    return [(cx + r * math.cos(2 * math.pi * i / count), cz + r * math.sin(2 * math.pi * i / count))
            for i in range(count)]


def create_match(policies: list[str], seed: int = 0, width: float = 20.0, height: float = 20.0,
                 config: SimConfig | None = None) -> Simulation:
    if not 2 <= len(policies) <= 6:
        raise ValueError("a match needs 2 to 6 fighters")
    arena = Arena(width=width, height=height)
    sim = Simulation(arena, seed=seed, config=config)
    for i, (policy, (x, z)) in enumerate(zip(policies, spawn_positions(len(policies), width, height))):
        fid = f"F{i + 1}"
        arena.add_fighter(Fighter(fighter_id=fid, name=NAMES[i], x=x, z=z))
        sim.add_agent(make_agent(policy, fid, seed * 1000 + i + 1))
    return sim
