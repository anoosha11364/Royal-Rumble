# Royal Rumble - Python simulation and AI agents
An MCP-based autonomous AI battle royale arena where AI agents compete, form alliances, and are compared across strategies.
This repo is the **authoritative, headless Python side** (strategy document phases 3, 4, 6 and 7, plus the HTTP bridge of phase 5). Unity only renders.

```
Unity (3D presentation, player input) <--HTTP JSON--> Simulation (rules = truth) <-- agents: aggressive / random / rule / utility / opponent-aware / learned / llm
                                                              ^
                                                              +-- MCP server <-- external or LLM agents
```

## Run (Windows PowerShell, from the repo folder)
```
python -m venv .venv
.venv\Scripts\activate
pip install fastapi uvicorn pydantic "mcp<2" pytest httpx
python -m pytest                                        # 57 tests
python -m app.evaluation.tournament --matches 480       # policy comparison -> results/
python -m uvicorn app.main:app --port 8000              # simulation API, docs at http://127.0.0.1:8000/docs
python scripts/demo_external_agent.py                   # an external (MCP-style) agent plays against built-in agents
python -m app.mcp.server                                # MCP server (needs the API running)
```
Quick look without any server:
```
python -c "from app.engine.match import create_match; s=create_match(['utility','opponent','rule','random'], seed=1); print(s.run())"
```

## Layout
| Path | What |
|---|---|
| `app/engine/` | `Fighter`, `Arena`, `CombatSystem`, `Simulation` (authoritative rules), `SimConfig` (all numbers), `create_match` |
| `app/agents/` | `BaseAgent` interface + `strategies.py`, `utility_agent.py`, `opponent_aware.py`, `llm_agent.py`, `external.py`, `registry.py` |
| `app/api/`, `app/main.py` | versioned local HTTP + JSON bridge (`/api/v1`) |
| `app/mcp/server.py` | MCP tools for external agents |
| `app/evaluation/` | `tournament.py` (metrics, repeatability) and `tuning.py` (learning from simulation) |
| `tests/` | rules, policies, API, evaluation (your original tests are kept) |
| `docs/` | `AGENTS.md` (design), `PROTOCOL.md` (**contract for the Unity developer**), `COMPARISON.md` |
| `results/` | tournament and learning results |

## Result summary (see `results/tournament.md` for all tables and an honest reading)
Duels: random < rule-based < utility ~ opponent-aware (utility and opponent-aware beat the rule agent 100% of the time).
4-way free-for-all (480 matches): rule 33.5%, utility 26.2%, opponent-aware 25.4%, random 14.8%; against the original `aggressive` agent, utility wins 54%.
Learned weights did not beat the hand-set ones on held-out seeds. Same seed always reproduces the same match.
