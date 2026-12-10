"""An external agent (the flow an MCP client uses) plays F1 over HTTP: observe -> decide -> submit -> advance.

1) python -m uvicorn app.main:app --port 8000
2) python scripts/demo_external_agent.py [seed]
"""
import json
import os
import sys
import urllib.request

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app.agents.base_agent import AgentObservation, OpponentObservation  # noqa: E402
from app.agents.utility_agent import UtilityAgent  # noqa: E402

BASE = os.environ.get("RR_API", "http://127.0.0.1:8000") + "/api/v1"


def call(method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.loads(r.read().decode())


def to_observation(o: dict) -> AgentObservation:
    me = o["self"]
    return AgentObservation(
        fighter_id=o["fighter_id"], x=me["x"], z=me["z"], health=me["health"], max_health=me["max_health"],
        attack_range=me["attack_range"],
        opponents=[OpponentObservation(**x) for x in o["opponents"]],
        time=o["time"], tick=o["tick"], attack_cooldown_remaining=me["attack_cooldown_remaining"],
        stamina=me["stamina"], is_guarding=me["is_guarding"], shield=me["shield"],
        evade_cooldown_remaining=me["evade_cooldown_remaining"], shield_cooldown_remaining=me["shield_cooldown_remaining"],
        zone_active=o["arena"]["zone_active"], zone_half=o["arena"]["zone_half"], alive_count=o["alive_count"],
        ally_id=me["ally_id"], alliance_offers=tuple(o["alliance_offers"]), recent_events=tuple(o["recent_events"]))


def main():
    seed = int(sys.argv[1]) if len(sys.argv) > 1 else 4
    call("POST", "/match", {"seed": seed, "policies": ["external", "rule", "rule", "random"]})
    me, brain, rejected = "F1", UtilityAgent("F1", seed=seed), 0
    while True:
        status = call("GET", "/match/status")
        if status["game_over"]:
            break
        if me in status["alive"]:
            action = brain.decide(to_observation(call("GET", f"/match/observation/{me}")))
            if not call("POST", f"/match/action/{me}", action.to_dict(me))["accepted"]:
                rejected += 1
        call("POST", "/match/step", {"steps": 1})
        if status["tick"] % 100 == 0:
            print(f"t={status['elapsed_time']:5.1f}s alive={status['alive']}")
    print(f"\nMatch over. Winner: {status['winner_id']} | rejected actions: {rejected}")


if __name__ == "__main__":
    main()
