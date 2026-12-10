import math
import random
import time
from math import hypot

from app.engine.arena import Arena
from app.engine.combat import CombatSystem
from app.engine.config import SCHEMA_VERSION, SimConfig
from app.engine.fighter import Fighter
from app.agents.base_agent import (
    BaseAgent,
    AgentObservation,
    OpponentObservation,
    AgentAction,
    ActionType,
)


class Simulation:
    """
    Authoritative, headless, deterministic match simulation.

    * Agents only return an AgentAction; this class validates it and applies it.
    * The same seed (and the same agents) always reproduces the same match.
    * Every important thing that happens is written to an event log.
    """

    def __init__(self, arena: Arena, seed: int = 0, config: SimConfig | None = None):
        self.arena = arena
        self.config = config or SimConfig()
        self.seed = seed
        self.rng = random.Random(seed)
        self.agents: dict[str, BaseAgent] = {}
        self.elapsed_time = 0.0
        self.tick = 0
        self.events: list[dict] = []
        self._fresh: list[dict] = []
        self.finished = False
        self.end_reason = ""
        self.winner_id: str | None = None
        self.offers: dict[str, dict[str, float]] = {}   # proposer -> {target: time of offer}

    # ------------------------------------------------------------------ setup
    def add_agent(self, agent: BaseAgent) -> None:
        if agent.fighter_id not in self.arena.fighters:
            raise ValueError("Agent fighter does not exist.")

        if agent.fighter_id in self.agents:
            raise ValueError("Agent already registered.")

        self.agents[agent.fighter_id] = agent
        self.arena.fighters[agent.fighter_id].policy = getattr(agent, "policy_name", "unknown")

    # ------------------------------------------------------------------ events
    def _event(self, type_: str, actor: str = "", target: str = "", amount: float = 0.0,
               text: str = "", pos: tuple = (0.0, 0.0), pos2: tuple = (0.0, 0.0)) -> None:
        e = {"tick": self.tick, "time": round(self.elapsed_time, 2), "type": type_,
             "actor": actor, "target": target, "amount": round(amount, 2), "text": text,
             "x": round(pos[0], 2), "z": round(pos[1], 2), "x2": round(pos2[0], 2), "z2": round(pos2[1], 2)}
        self.events.append(e)
        self._fresh.append(e)
        if len(self.events) > self.config.event_history:
            self.events = self.events[-self.config.event_history:]

    def pop_new_events(self) -> list[dict]:
        out, self._fresh = self._fresh, []
        return out

    # ------------------------------------------------------------ observation
    def _observe(self, fighter_id: str) -> AgentObservation:

        fighter = self.arena.get_fighter(fighter_id)
        cfg = self.config

        opponents = [
            OpponentObservation(
                fighter_id=opponent.fighter_id,
                x=opponent.x,
                z=opponent.z,
                health=opponent.health,
                distance=fighter.distance_to(opponent),
                max_health=opponent.max_health,
                is_guarding=opponent.is_guarding,
                has_shield=opponent.shield > 0,
                allied=opponent.fighter_id == fighter.ally_id,
                cooldown_remaining=opponent.cooldown_remaining,
            )
            for opponent in self.arena.get_alive_fighters()
            if opponent.fighter_id != fighter_id
        ]

        offers = tuple(
            p for p, targets in self.offers.items()
            if fighter_id in targets
            and self.elapsed_time - targets[fighter_id] <= cfg.alliance_offer_ttl
            and self.arena.fighters[p].is_alive
        )
        recent = tuple(
            e for e in self.events
            if self.elapsed_time - e["time"] <= cfg.obs_event_window and e["type"] != "invalid_action"
        )[-cfg.obs_event_limit:]

        return AgentObservation(
            fighter_id=fighter.fighter_id,
            x=fighter.x,
            z=fighter.z,
            health=fighter.health,
            max_health=fighter.max_health,
            attack_range=fighter.attack_range,
            opponents=opponents,
            tick=self.tick,
            time=self.elapsed_time,
            attack_cooldown_remaining=fighter.cooldown_remaining,
            attack_damage=fighter.attack_damage,
            movement_speed=fighter.movement_speed,
            stamina=fighter.stamina,
            is_guarding=fighter.is_guarding,
            shield=fighter.shield,
            evade_cooldown_remaining=fighter.evade_cooldown_remaining,
            shield_cooldown_remaining=fighter.shield_cooldown_remaining,
            arena_width=self.arena.width,
            arena_height=self.arena.height,
            zone_active=self.arena.zone_active,
            zone_half=self.arena.zone_half,
            ally_id=fighter.ally_id,
            alliance_offers=offers,
            recent_events=recent,
            alive_count=len(self.arena.get_alive_fighters()),
        )

    def observe(self, fighter_id: str) -> AgentObservation:
        """Public access used by the API / MCP server."""
        return self._observe(fighter_id)

    # ------------------------------------------------------------- validation
    def validate_action(self, fighter: Fighter, action: AgentAction) -> str | None:
        """Return None if the action is legal right now, otherwise a clear error message."""

        cfg = self.config
        if not fighter.is_alive:
            return "fighter is eliminated"
        t = action.action_type

        if t == ActionType.WAIT:
            return None
        if t == ActionType.MOVE:
            if not (action.dx or action.dz):
                return "move needs a non-zero direction"
            return None

        if t in (ActionType.ATTACK, ActionType.MOVE_TO_TARGET, ActionType.ALLY) or (
                t == ActionType.RETREAT and action.target_id):
            if not action.target_id:
                return f"{t.value} needs target_id"
            target = self.arena.fighters.get(action.target_id)
            if target is None:
                return f"unknown target {action.target_id!r}"
            if not target.is_alive:
                return "target is eliminated"
            if target.fighter_id == fighter.fighter_id:
                return "cannot target yourself"
            if t == ActionType.ATTACK:
                if fighter.cooldown_remaining > 0:
                    return "attack is on cooldown"
                if fighter.distance_to(target) > fighter.attack_range:
                    return "target is out of attack range"
            if t == ActionType.ALLY and (fighter.ally_id or target.ally_id):
                return "already allied"
            return None

        if t == ActionType.RETREAT:
            return None
        if t == ActionType.DEFEND:
            if fighter.stamina < cfg.guard_min_stamina:
                return "not enough stamina to defend"
            return None
        if t == ActionType.EVADE:
            if fighter.evade_cooldown_remaining > 0:
                return "evade is on cooldown"
            return None
        if t == ActionType.GADGET:
            if action.gadget != "shield":
                return f"unknown gadget {action.gadget!r}; available: ['shield']"
            if fighter.shield_cooldown_remaining > 0:
                return "shield is on cooldown"
            return None
        return "unhandled action"

    def submit_action(self, fighter_id: str, action: AgentAction) -> tuple[bool, str | None]:
        """Queue an action for an externally controlled fighter (human / MCP). Validated immediately."""

        agent = self.agents.get(fighter_id)
        if agent is None or not hasattr(agent, "submit"):
            return False, "fighter is not externally controlled"
        fighter = self.arena.get_fighter(fighter_id)
        error = self.validate_action(fighter, action)
        if error:
            return False, error
        agent.submit(action)
        return True, None

    # --------------------------------------------------------------- movement
    def _move_vector(self, fighter: Fighter, dx: float, dz: float, distance: float) -> None:
        length = hypot(dx, dz)
        if length < 1e-9 or distance <= 0:
            return
        fighter.x += dx / length * distance
        fighter.z += dz / length * distance
        fighter.x, fighter.z = self.arena.clamp(fighter.x, fighter.z)

    def _move_towards(self, fighter_id: str, target_id: str, delta_time: float) -> None:

        fighter = self.arena.get_fighter(fighter_id)
        target = self.arena.get_fighter(target_id)

        if not fighter.is_alive or not target.is_alive:
            return

        dx = target.x - fighter.x
        dz = target.z - fighter.z

        distance = hypot(dx, dz)

        if distance == 0:
            return

        movement = min(
            fighter.movement_speed * delta_time,
            distance
        )
        self._move_vector(fighter, dx, dz, movement)

    def _nearest_enemy(self, fighter: Fighter) -> Fighter | None:
        best, best_d = None, float("inf")
        for other in self.arena.get_alive_fighters():
            if other.fighter_id == fighter.fighter_id or other.fighter_id == fighter.ally_id:
                continue
            d = fighter.distance_to(other)
            if d < best_d:
                best, best_d = other, d
        return best

    def _separate_fighters(self) -> None:
        """Physical collision only (no damage): push overlapping fighters apart."""

        alive = self.arena.get_alive_fighters()
        minimum = 2 * self.config.fighter_radius
        for _ in range(2):
            for i in range(len(alive)):
                for j in range(i + 1, len(alive)):
                    a, b = alive[i], alive[j]
                    d = hypot(a.x - b.x, a.z - b.z)
                    if d >= minimum:
                        continue
                    if d < 1e-6:
                        ux, uz = 1.0, 0.0
                    else:
                        ux, uz = (a.x - b.x) / d, (a.z - b.z) / d
                    push = (minimum - d) / 2
                    a.x += ux * push; a.z += uz * push
                    b.x -= ux * push; b.z -= uz * push
        for f in alive:
            f.x, f.z = self.arena.clamp(f.x, f.z)

    # ---------------------------------------------------------------- actions
    def _break_alliance(self, a: Fighter, b: Fighter, betrayal: bool = False) -> None:
        a.ally_id = b.ally_id = None
        a.ally_time_remaining = b.ally_time_remaining = 0.0
        self._event("betrayal" if betrayal else "alliance_end", a.fighter_id, b.fighter_id,
                    text=(f"{a.name} betrayed {b.name}!" if betrayal else f"Alliance {a.name}-{b.name} ended"))

    def _execute_action(self, fighter_id: str,
                        action: AgentAction,
                        delta_time: float) -> None:

        fighter = self.arena.get_fighter(fighter_id)
        if not fighter.is_alive:
            return
        cfg = self.config
        t = action.action_type

        if t == ActionType.WAIT:
            return

        if t == ActionType.MOVE:
            speed = fighter.movement_speed * delta_time
            self._move_vector(fighter, action.dx, action.dz, speed)

        elif t == ActionType.MOVE_TO_TARGET:
            self._move_towards(fighter_id, action.target_id, delta_time)

        elif t == ActionType.RETREAT:
            threat = self.arena.fighters.get(action.target_id) if action.target_id else None
            if threat is None or not threat.is_alive:
                threat = self._nearest_enemy(fighter)
            if threat is not None:
                self._move_vector(fighter, fighter.x - threat.x, fighter.z - threat.z,
                                  fighter.movement_speed * delta_time)

        elif t == ActionType.ATTACK:
            target = self.arena.get_fighter(action.target_id)
            if fighter.ally_id == target.fighter_id:
                self._break_alliance(fighter, target, betrayal=True)
            result = CombatSystem.resolve_attack(fighter, target, cfg.guard_damage_mult)
            if result is None:
                return
            pos, pos2 = (fighter.x, fighter.z), (target.x, target.z)
            self._event("attack", fighter_id, target.fighter_id, result.health_lost, pos=pos, pos2=pos2,
                        text="guarded" if result.prevented_by_guard else "")
            if result.absorbed_by_shield > 0:
                self._event("shield_hit", fighter_id, target.fighter_id, result.absorbed_by_shield, pos=pos2)
            if result.killed:
                target.death_time = self.elapsed_time
                self._clear_alliance_of(target)
                self._event("eliminated", fighter_id, target.fighter_id, pos=pos2,
                            text=f"{target.name} eliminated by {fighter.name}")

        elif t == ActionType.DEFEND:
            # guard flag and stamina drain were applied before the actions; optional slow creep
            if action.dx or action.dz:
                self._move_vector(fighter, action.dx, action.dz,
                                  fighter.movement_speed * delta_time * cfg.guard_speed_mult)

        elif t == ActionType.EVADE:
            dx, dz = action.dx, action.dz
            if not (dx or dz):
                threat = self._nearest_enemy(fighter)
                if threat is not None:
                    dx, dz = fighter.x - threat.x, fighter.z - threat.z
                else:
                    dx, dz = self.arena.center[0] - fighter.x, self.arena.center[1] - fighter.z
            old = (fighter.x, fighter.z)
            self._move_vector(fighter, dx, dz, cfg.evade_distance)
            fighter.evade_cooldown_remaining = cfg.evade_cooldown
            self._event("evade", fighter_id, amount=cfg.evade_distance, pos=old, pos2=(fighter.x, fighter.z))

        elif t == ActionType.GADGET:
            fighter.shield = cfg.shield_absorb
            fighter.shield_time_remaining = cfg.shield_duration
            fighter.shield_cooldown_remaining = cfg.shield_cooldown
            self._event("shield_up", fighter_id, amount=cfg.shield_absorb, pos=(fighter.x, fighter.z))

        elif t == ActionType.ALLY:
            target = self.arena.get_fighter(action.target_id)
            reverse = self.offers.get(target.fighter_id, {}).get(fighter_id)
            if reverse is not None and self.elapsed_time - reverse <= cfg.alliance_offer_ttl:
                fighter.ally_id, target.ally_id = target.fighter_id, fighter_id
                fighter.ally_time_remaining = target.ally_time_remaining = cfg.alliance_duration
                self.offers.get(target.fighter_id, {}).pop(fighter_id, None)
                self._event("alliance", fighter_id, target.fighter_id,
                            text=f"{fighter.name} and {target.name} formed an alliance")
            else:
                self.offers.setdefault(fighter_id, {})[target.fighter_id] = self.elapsed_time
                self._event("ally_offer", fighter_id, target.fighter_id,
                            text=f"{fighter.name} offers an alliance to {target.name}")

    def _clear_alliance_of(self, dead: Fighter) -> None:
        if dead.ally_id:
            other = self.arena.fighters.get(dead.ally_id)
            if other:
                other.ally_id, other.ally_time_remaining = None, 0.0
            dead.ally_id, dead.ally_time_remaining = None, 0.0

    # ------------------------------------------------------------------- step
    def step(self, delta_time: float = 0.1) -> None:

        if delta_time <= 0:
            raise ValueError("delta_time must be positive.")

        if self.arena.is_game_over or self.finished:
            return

        cfg = self.config
        self.tick += 1
        self.elapsed_time += delta_time

        fighters = self.arena.get_alive_fighters()

        CombatSystem.update_cooldowns(fighters, delta_time)

        # timers: guard flag reset, stamina, shield, alliances, offers
        for f in fighters:
            f.is_guarding = False
            f.stamina = min(f.max_stamina, f.stamina + cfg.stamina_regen * delta_time)
            if f.shield_time_remaining > 0:
                f.shield_time_remaining = max(0.0, f.shield_time_remaining - delta_time)
                if f.shield_time_remaining == 0:
                    f.shield = 0.0
            if f.ally_id:
                f.ally_time_remaining -= delta_time
                other = self.arena.fighters[f.ally_id]
                if f.ally_time_remaining <= 0 and f.fighter_id < other.fighter_id:
                    self._break_alliance(f, other)
        for proposer in list(self.offers):
            self.offers[proposer] = {t: ts for t, ts in self.offers[proposer].items()
                                     if self.elapsed_time - ts <= cfg.alliance_offer_ttl}

        # 1) every agent decides from the SAME snapshot
        decisions: list[tuple[str, AgentAction]] = []

        for fighter_id, agent in self.agents.items():

            fighter = self.arena.get_fighter(fighter_id)

            if not fighter.is_alive:
                continue

            observation = self._observe(fighter_id)
            t0 = time.perf_counter()
            try:
                action = agent.decide(observation)
            except Exception as exc:               # a crashing policy must never crash the match
                action = AgentAction(ActionType.WAIT)
                agent.reason = f"agent error: {exc}"[:80]
            fighter.decision_ms += (time.perf_counter() - t0) * 1000.0
            fighter.actions += 1

            if not isinstance(action, AgentAction):
                action = AgentAction(ActionType.WAIT)
            error = self.validate_action(fighter, action)
            if error:
                fighter.invalid_actions += 1
                self._event("invalid_action", fighter_id, text=error)
                action = AgentAction(ActionType.WAIT)

            fighter.last_action = action.action_type.value if not action.gadget else f"gadget:{action.gadget}"
            fighter.target_id = action.target_id
            fighter.reason = str(getattr(agent, "reason", ""))[:80]
            decisions.append((fighter_id, action))

        # 2) guard flags first, so defence is fair regardless of execution order
        for fighter_id, action in decisions:
            if action.action_type == ActionType.DEFEND:
                f = self.arena.get_fighter(fighter_id)
                f.is_guarding = True
                f.stamina = max(0.0, f.stamina - cfg.guard_stamina_drain * delta_time)
                f.stamina = max(0.0, f.stamina - cfg.stamina_regen * delta_time)   # no regeneration while guarding

        # 3) execute in a seeded random order (fair, reproducible)
        order = list(decisions)
        self.rng.shuffle(order)
        for fighter_id, action in order:
            self._execute_action(fighter_id, action, delta_time)

        # 4) physical collision and boundaries
        self._separate_fighters()

        # 5) shrinking danger zone
        if self.elapsed_time >= cfg.zone_start:
            if not self.arena.zone_active:
                self.arena.zone_active = True
                self._event("zone_start", text="The danger zone starts to shrink")
            self.arena.zone_half = max(cfg.zone_min_half, self.arena.zone_half - cfg.zone_shrink_rate * delta_time)
        if self.arena.zone_active:
            for f in self.arena.get_alive_fighters():
                if not self.arena.in_safe_zone(f.x, f.z):
                    CombatSystem.environment_damage(f, cfg.zone_damage * delta_time)
                    if not f.is_alive:
                        f.death_time = self.elapsed_time
                        self._clear_alliance_of(f)
                        self._event("eliminated", "", f.fighter_id, pos=(f.x, f.z),
                                    text=f"{f.name} eliminated by the danger zone")

        # 6) final duel: no alliances when two fighters remain
        alive = self.arena.get_alive_fighters()
        if len(alive) <= 2:
            for f in alive:
                if f.ally_id:
                    self._break_alliance(f, self.arena.fighters[f.ally_id])

        self._check_end()

    def _check_end(self) -> None:
        if self.finished:
            return
        alive = self.arena.get_alive_fighters()
        if len(alive) <= 1:
            self.finished = True
            self.winner_id = alive[0].fighter_id if alive else None
            self.end_reason = "last_standing" if alive else "draw"
        elif self.elapsed_time >= self.config.max_time:
            best = max(alive, key=lambda f: f.health)
            self.finished = True
            self.winner_id = best.fighter_id
            self.end_reason = "time_up"
        else:
            return
        name = self.arena.fighters[self.winner_id].name if self.winner_id else "nobody"
        self._event("end", self.winner_id or "", text=f"Match over - winner: {name} ({self.end_reason})")

    def run(self, delta_time: float = 0.1, max_steps: int | None = None) -> dict:
        """Run headless until the match ends. Returns the summary."""
        limit = max_steps or int(self.config.max_time / delta_time) + 5
        for _ in range(limit):
            if self.finished or self.arena.is_game_over:
                break
            self.step(delta_time)
        self._check_end()
        return self.summary()

    # ----------------------------------------------------------------- output
    @property
    def game_over(self) -> bool:
        return self.finished or self.arena.is_game_over

    def get_state(self, include_events: bool = False) -> dict:

        winner = self.arena.fighters.get(self.winner_id) if self.winner_id else self.arena.winner
        return {
            "schema_version": SCHEMA_VERSION,
            "tick": self.tick,
            "elapsed_time": round(self.elapsed_time, 2),
            "game_over": self.game_over,
            "winner": winner.name if winner else None,
            "winner_id": winner.fighter_id if winner else None,
            "end_reason": self.end_reason,
            "seed": self.seed,
            "arena": {
                "width": self.arena.width, "height": self.arena.height,
                "zone_active": self.arena.zone_active, "zone_half": round(self.arena.zone_half, 3),
            },
            "fighters": [
                {
                    "id": fighter.fighter_id,
                    "name": fighter.name,
                    "position": {
                        "x": round(fighter.x, 3),
                        "z": round(fighter.z, 3)
                    },
                    "health": round(fighter.health, 2),
                    "max_health": fighter.max_health,
                    "alive": fighter.is_alive,
                    "cooldown": round(fighter.cooldown_remaining, 2),
                    "stamina": round(fighter.stamina, 1),
                    "guarding": fighter.is_guarding,
                    "shield": round(fighter.shield, 1),
                    "evade_cooldown": round(fighter.evade_cooldown_remaining, 2),
                    "shield_cooldown": round(fighter.shield_cooldown_remaining, 2),
                    "ally_id": fighter.ally_id,
                    "policy": fighter.policy,
                    "last_action": fighter.last_action,
                    "target_id": fighter.target_id,
                    "reason": fighter.reason,
                    "kills": fighter.kills,
                    "damage_dealt": round(fighter.damage_dealt, 1),
                    "damage_taken": round(fighter.damage_taken, 1),
                }
                for fighter in self.arena.fighters.values()
            ],
            "events": self.pop_new_events() if include_events else [],
        }

    def summary(self) -> dict:
        winner = self.arena.fighters.get(self.winner_id) if self.winner_id else self.arena.winner
        return {
            "seed": self.seed, "ticks": self.tick, "duration": round(self.elapsed_time, 2),
            "winner_id": winner.fighter_id if winner else None,
            "end_reason": self.end_reason or ("last_standing" if winner else ""),
            "fighters": [
                {
                    "id": f.fighter_id, "name": f.name, "policy": f.policy, "alive": f.is_alive,
                    "health": round(f.health, 1),
                    "survival_time": round(f.death_time if f.death_time is not None else self.elapsed_time, 2),
                    "damage_dealt": round(f.damage_dealt, 1), "damage_taken": round(f.damage_taken, 1),
                    "kills": f.kills, "actions": f.actions, "invalid_actions": f.invalid_actions,
                    "decision_ms": round(f.decision_ms / max(1, f.actions), 4),
                }
                for f in self.arena.fighters.values()
            ],
        }
