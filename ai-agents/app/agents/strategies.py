from app.agents.base_agent import (
    BaseAgent,
    AgentObservation,
    AgentAction,
    ActionType,
)
from app.agents.helpers import (
    can_attack,
    enemies,
    nearest,
    unit_away,
    unit_to_center,
    unit_towards,
    zone_margin,
)

GUARD_MIN_STAMINA = 10.0


class AggressiveAgent(BaseAgent):
    """
    An aggressive fighter that pursues and attacks
    the nearest available opponent.
    """

    policy_name = "aggressive"

    def decide(self, observation: AgentObservation) -> AgentAction:

        # No opponents left
        if not observation.opponents:
            self.reason = "no opponents"
            return AgentAction(ActionType.WAIT)

        # Find the nearest opponent
        target = min(
            observation.opponents,
            key=lambda opponent: opponent.distance
        )

        # Attack if close enough and the cooldown is ready (otherwise keep pressure on the target)
        if (target.distance <= observation.attack_range
                and observation.attack_cooldown_remaining <= 0):
            self.reason = "attack nearest"
            return AgentAction(
                action_type=ActionType.ATTACK,
                target_id=target.fighter_id
            )

        # Otherwise, approach the target
        self.reason = "approach nearest"
        return AgentAction(
            action_type=ActionType.MOVE_TO_TARGET,
            target_id=target.fighter_id
        )


class RandomAgent(BaseAgent):
    """
    Baseline: picks a random LEGAL action (weighted). Used to validate the environment
    and to establish the minimum performance every other policy must beat.
    """

    policy_name = "random"

    def decide(self, observation: AgentObservation) -> AgentAction:
        obs = observation
        foes = enemies(obs)
        options: list[tuple[float, str, AgentAction]] = [(1.0, "wait", AgentAction(ActionType.WAIT))]
        dx, dz = self.rng.uniform(-1, 1), self.rng.uniform(-1, 1)
        if abs(dx) + abs(dz) < 1e-6:
            dx = 1.0
        options.append((3.0, "wander", AgentAction(ActionType.MOVE, dx=dx, dz=dz)))
        if foes:
            t = self.rng.choice(foes)
            options.append((2.0, "approach", AgentAction(ActionType.MOVE_TO_TARGET, t.fighter_id)))
            options.append((1.0, "retreat", AgentAction(ActionType.RETREAT, t.fighter_id)))
            reachable = [o for o in foes if can_attack(obs, o)]
            if reachable:
                options.append((3.0, "attack", AgentAction(ActionType.ATTACK, self.rng.choice(reachable).fighter_id)))
        if obs.stamina >= GUARD_MIN_STAMINA:
            options.append((1.0, "defend", AgentAction(ActionType.DEFEND)))
        if obs.evade_cooldown_remaining <= 0:
            options.append((0.5, "evade", AgentAction(ActionType.EVADE, dx=dx, dz=dz)))
        if obs.shield_cooldown_remaining <= 0:
            options.append((0.5, "shield", AgentAction(ActionType.GADGET, gadget="shield")))
        total = sum(w for w, _, _ in options)
        pick = self.rng.uniform(0, total)
        for w, label, action in options:
            pick -= w
            if pick <= 0:
                self.reason = f"random: {label}"
                return action
        self.reason = "random: wait"
        return AgentAction(ActionType.WAIT)


class RuleBasedAgent(BaseAgent):
    """
    Reliable autonomous opponent: leaves the danger zone, retreats at low health,
    attacks in range, otherwise chases the nearest enemy.
    """

    policy_name = "rule"

    def decide(self, observation: AgentObservation) -> AgentAction:
        obs = observation
        if obs.zone_active and zone_margin(obs) < 1.0:
            ux, uz = unit_to_center(obs)
            self.reason = "leave danger zone"
            return AgentAction(ActionType.MOVE, dx=ux, dz=uz)

        target = nearest(enemies(obs))
        if target is None:
            self.reason = "no enemies"
            return AgentAction(ActionType.WAIT)

        if obs.health / obs.max_health < 0.30 and target.distance < 5.0:
            if obs.stamina >= GUARD_MIN_STAMINA:
                ax, az = unit_away(obs, target)
                self.reason = "low health: guard and back off"
                return AgentAction(ActionType.DEFEND, dx=ax, dz=az)
            self.reason = "low health: retreat"
            return AgentAction(ActionType.RETREAT, target.fighter_id)

        if can_attack(obs, target):
            self.reason = "attack in range"
            return AgentAction(ActionType.ATTACK, target.fighter_id)
        if target.distance <= obs.attack_range + 1.5 and obs.shield_cooldown_remaining <= 0:
            self.reason = "enemy close: raise shield"
            return AgentAction(ActionType.GADGET, gadget="shield")
        if target.distance > obs.attack_range * 0.9:
            self.reason = "chase nearest"
            return AgentAction(ActionType.MOVE_TO_TARGET, target.fighter_id)
        if obs.stamina >= GUARD_MIN_STAMINA:
            self.reason = "guard while attack recharges"
            return AgentAction(ActionType.DEFEND)
        self.reason = "in range, waiting for cooldown"
        return AgentAction(ActionType.WAIT)
