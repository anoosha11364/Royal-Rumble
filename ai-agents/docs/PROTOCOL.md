# Unity <-> Python protocol (schema_version "1.0")
Python is the authority. Unity (a) sends the player's input, (b) asks Python to advance, (c) draws the returned state. **Unity must never apply damage or decide who won.**

## Coordinates
Python uses `x` and `z` in `[0, 20] x [0, 20]` (arena width/height are in the state). The Unity floor in the strategy document is centred at the origin
with scale (20, 1, 20), so: **Unity position = (x - 10, 0, z - 10)** and **x = unity.x + 10, z = unity.z + 10**.
Fighters use stable ids `F1 ... F6` (not GameObject names): keep a `Dictionary<string, GameObject>` on the Unity side.

## Endpoints (all under `/api/v1`, local HTTP + JSON, docs at http://127.0.0.1:8000/docs)
| Method + path | Purpose |
|---|---|
| `POST /match` | new match `{"seed":0,"policies":["utility","opponent","rule","random"],"human":false}`; `human:true` makes F1 keyboard controlled |
| `POST /match/step` | `{"steps":1,"delta_time":0.1,"human_action":{"type":"move","direction":{"x":1,"z":0}}}` -> full state + the events of these steps |
| `GET /match/state` | current state without consuming events |
| `GET /match/status` | tick, game over, winner id, alive ids |
| `GET /match/observation/{id}` | what an agent sees (used by MCP) |
| `POST /match/action/{id}` | action of an `external` fighter -> `{"accepted":true}` or `{"accepted":false,"error":"..."}` |
| `GET /match/events?since_tick=0&limit=30` | bounded event history |
| `POST /match/run` | run headless to the end, returns the summary |
Policies: `aggressive, random, rule, utility, opponent, learned, llm, external, human`.

## State (returned by `/match`, `/match/step`, `/match/state`)
```json
{"schema_version":"1.0","tick":12,"elapsed_time":1.2,"game_over":false,"winner":null,"winner_id":null,"end_reason":"",
 "arena":{"width":20.0,"height":20.0,"zone_active":false,"zone_half":10.0},
 "fighters":[{"id":"F1","name":"Alpha","position":{"x":2.4,"z":2.1},"health":100.0,"max_health":100.0,"alive":true,
   "cooldown":0.0,"stamina":100.0,"guarding":false,"shield":0.0,"evade_cooldown":0.0,"shield_cooldown":0.0,"ally_id":null,
   "policy":"utility","last_action":"move_to_target","target_id":"F2","reason":"approach (0.61)","kills":0,"damage_dealt":0.0,"damage_taken":0.0}],
 "events":[]}
```
Show `policy`, `target_id`, `last_action` and `reason` in the HUD: that makes the AI's decisions visible (strategy document goal).

## Action (Unity player input, MCP agents, tests)
`{"fighter_id":"F2","type":"attack","target_id":"F3"}` - `{"type":"move","direction":{"x":1.0,"z":0.0}}` - `{"type":"wait"}`

| type | fields | rule |
|---|---|---|
| `wait` | - | nothing |
| `move` | `direction` | speed 4 u/s |
| `move_to_target` | `target_id` | walk towards the target |
| `retreat` | `target_id` (optional) | walk away from it (or from the nearest enemy) |
| `attack` | `target_id` | attacker and target alive, in range (2.0), cooldown (1.0 s) ready |
| `defend` | `direction` (optional slow creep) | damage x0.25, speed x0.4, drains stamina, needs stamina >= 10 |
| `evade` | `direction` (optional) | dash 3 units, cooldown 5 s |
| `gadget` | `gadget:"shield"` | absorbs 30 damage for 5 s, cooldown 12 s |
| `ally` | `target_id` | mutual offer within 6 s forms a 40 s alliance; attacking an ally is a betrayal |
Illegal actions are rejected with a reason (counted as `invalid_actions`) and replaced by `wait`. Invalid JSON never crashes the match.

## Events (`type`, `actor`, `target`, `amount`, `x,z` of the actor, `x2,z2` of the target, `time`, `tick`, `text`)
`attack, shield_hit, shield_up, evade, eliminated, ally_offer, alliance, alliance_end, betrayal, zone_start, end, invalid_action`.
Use them to trigger animations, sounds and floating damage numbers.

## Rules the game developer should mirror visually (numbers are in `app/engine/config.py`)
20x20 arena, 4-6 fighters, health 100, attack 10 dmg / range 2.0 / cooldown 1.0 s, physical collision radius 0.5 (collision never damages),
danger zone starts at 20 s and shrinks a safe square (3 HP/s outside), match ends at one fighter left or 100 s (highest health wins).
Recommended step: `delta_time = 0.1` (10 simulation steps per second); Unity can request several steps per frame to speed up playback.
