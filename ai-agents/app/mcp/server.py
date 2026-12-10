"""
MCP server: lets any MCP-capable agent (an LLM, a script) play as an `external` fighter.
It talks to the Python simulation over HTTP and NEVER to Unity objects.

1) python -m uvicorn app.main:app --port 8000
2) create a match with an external seat:
   curl -X POST localhost:8000/api/v1/match -H "Content-Type: application/json" \
        -d '{"policies":["external","utility","rule","opponent"]}'
3) python -m app.mcp.server
"""
import json
import os
import urllib.request

from mcp.server.fastmcp import FastMCP

BASE = os.environ.get("RR_API", "http://127.0.0.1:8000") + "/api/v1"
mcp = FastMCP("royal-rumble")


def _call(method: str, path: str, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.loads(r.read().decode())


@mcp.tool()
def get_observation(fighter_id: str) -> dict:
    """Permitted current view for one fighter: own health/stamina/cooldowns, opponents (distance, health,
    guarding), danger-zone state, alliance offers and a bounded list of recent events."""
    return _call("GET", f"/match/observation/{fighter_id}")


@mcp.tool()
def submit_action(fighter_id: str, type: str, target_id: str = "", dx: float = 0.0, dz: float = 0.0,
                  gadget: str = "") -> dict:
    """Submit ONE validated action. type: wait | move | move_to_target | attack | retreat | defend | evade | gadget | ally.
    move/evade/defend use the direction (dx, dz); attack, move_to_target and ally need target_id;
    gadget needs gadget='shield'. Illegal actions are rejected with a reason."""
    body = {"type": type, "target_id": target_id or None, "gadget": gadget or None}
    if dx or dz:
        body["direction"] = {"x": dx, "z": dz}
    return _call("POST", f"/match/action/{fighter_id}", body)


@mcp.tool()
def get_match_status() -> dict:
    """Tick, elapsed time, match state, winner and the fighters still alive."""
    return _call("GET", "/match/status")


@mcp.tool()
def get_recent_events(since_tick: int = 0, limit: int = 20) -> list:
    """Bounded event history (attacks, eliminations, alliances, betrayals ...) to reason about."""
    return _call("GET", f"/match/events?since_tick={since_tick}&limit={limit}")


@mcp.tool()
def advance_match(steps: int = 1) -> dict:
    """Turn-based helper for slow (LLM) agents: advance the simulation by 1-50 steps of 0.1 s."""
    s = _call("POST", "/match/step", {"steps": max(1, min(steps, 50))})
    return {"tick": s["tick"], "elapsed_time": s["elapsed_time"], "game_over": s["game_over"],
            "winner_id": s["winner_id"]}


if __name__ == "__main__":
    mcp.run()
