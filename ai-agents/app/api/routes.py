"""
Versioned local HTTP + JSON bridge between Unity (renderer / player input) and the Python simulation.
Unity never applies damage: it sends player input, asks Python to advance, and draws the returned state.
Interactive docs: http://127.0.0.1:8000/docs
"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.agents.base_agent import AgentAction
from app.agents.registry import available_policies
from app.engine.config import SCHEMA_VERSION
from app.engine.match import create_match
from app.engine.simulation import Simulation

router = APIRouter(prefix="/api/v1")

DEFAULT_POLICIES = ["utility", "opponent", "rule", "random"]


class Holder:
    sim: Simulation | None = None


H = Holder()


class Direction(BaseModel):
    x: float = 0.0
    z: float = 0.0


class ActionIn(BaseModel):
    type: str = "wait"
    fighter_id: str | None = None
    target_id: str | None = None
    direction: Direction | None = None
    gadget: str | None = None

    model_config = {"json_schema_extra": {"examples": [
        {"type": "move", "direction": {"x": 1.0, "z": 0.0}}]}}

    def to_action(self) -> AgentAction:
        data = {"type": self.type or "wait", "target_id": self.target_id, "gadget": self.gadget}
        if self.direction:
            data["direction"] = {"x": self.direction.x, "z": self.direction.z}
        return AgentAction.from_dict(data)


class NewMatch(BaseModel):
    seed: int = 0
    policies: list[str] = Field(default_factory=lambda: list(DEFAULT_POLICIES))
    human: bool = False                   # first fighter becomes keyboard controlled
    width: float = 20.0
    height: float = 20.0

    model_config = {"json_schema_extra": {"examples": [
        {"seed": 0, "policies": ["utility", "opponent", "rule", "random"], "human": False}]}}


class StepRequest(BaseModel):
    steps: int = Field(1, ge=1, le=50)
    delta_time: float = Field(0.1, gt=0, le=1.0)
    human_action: ActionIn | None = None

    model_config = {"json_schema_extra": {"examples": [{"steps": 1, "delta_time": 0.1}]}}


def _sim() -> Simulation:
    if H.sim is None:
        H.sim = create_match(DEFAULT_POLICIES, seed=0)
    return H.sim


@router.get("/health")
def health():
    return {"ok": True, "schema_version": SCHEMA_VERSION, "policies": available_policies()}


@router.post("/match")
def new_match(req: NewMatch):
    policies = list(req.policies)
    if req.human and policies:
        policies[0] = "human"
    try:
        H.sim = create_match(policies, seed=req.seed, width=req.width, height=req.height)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    return H.sim.get_state(include_events=True)


@router.get("/match/state")
def state():
    return _sim().get_state(include_events=False)


@router.post("/match/step")
def step(req: StepRequest):
    sim = _sim()
    events: list[dict] = []
    for _ in range(req.steps):
        if req.human_action and req.human_action.type and req.human_action.type != "wait":
            try:
                action = req.human_action.to_action()
            except ValueError as exc:
                raise HTTPException(422, str(exc))
            for fid, agent in sim.agents.items():
                if agent.policy_name == "human":
                    sim.submit_action(fid, action)
        sim.step(req.delta_time)
        events.extend(sim.pop_new_events())
    out = sim.get_state(include_events=False)
    out["events"] = events
    return out


@router.post("/match/run")
def run_to_end():
    return _sim().run()


@router.get("/match/status")
def status():
    sim = _sim()
    return {"schema_version": SCHEMA_VERSION, "tick": sim.tick, "elapsed_time": round(sim.elapsed_time, 2),
            "game_over": sim.game_over, "winner_id": sim.winner_id,
            "alive": [f.fighter_id for f in sim.arena.get_alive_fighters()]}


@router.get("/match/observation/{fighter_id}")
def observation(fighter_id: str):
    sim = _sim()
    if fighter_id not in sim.arena.fighters:
        raise HTTPException(404, "unknown fighter")
    return sim.observe(fighter_id).to_dict()


@router.post("/match/action/{fighter_id}")
def submit_action(fighter_id: str, act: ActionIn):
    sim = _sim()
    if fighter_id not in sim.arena.fighters:
        raise HTTPException(404, "unknown fighter")
    try:
        action = act.to_action()
    except ValueError as exc:
        return {"accepted": False, "error": str(exc)}
    ok, error = sim.submit_action(fighter_id, action)
    return {"accepted": ok, "error": error}


@router.get("/match/events")
def events(since_tick: int = 0, limit: int = 30):
    sim = _sim()
    rows = [e for e in sim.events if e["tick"] >= since_tick and e["type"] != "invalid_action"]
    return rows[-max(1, min(limit, 100)):]
