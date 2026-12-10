from dataclasses import dataclass

from app.engine.fighter import Fighter

GUARD_DAMAGE_MULT = 0.25   # default damage multiplier while guarding (overridden by SimConfig in Simulation)


@dataclass(frozen=True)
class AttackResult:
    """What an accepted attack did. Damage is applied here, never by a visual effect."""

    raw_damage: float
    prevented_by_guard: float
    absorbed_by_shield: float
    health_lost: float
    killed: bool


class CombatSystem:
    """
    Handles combat interactions between fighters.
    """

    @staticmethod
    def can_attack(attacker: Fighter, target: Fighter) -> bool:
        """Legality check only (alive, not self, cooldown ready, in range)."""

        if not attacker.is_alive or not target.is_alive:
            return False

        if attacker.fighter_id == target.fighter_id:
            return False

        if attacker.cooldown_remaining > 0:
            return False

        return attacker.distance_to(target) <= attacker.attack_range

    @staticmethod
    def resolve_attack(attacker: Fighter, target: Fighter,
                       guard_mult: float = GUARD_DAMAGE_MULT) -> AttackResult | None:
        """
        Attempt an attack and return a detailed result, or None if the attack is illegal.
        """

        if not CombatSystem.can_attack(attacker, target):
            return None

        raw = attacker.attack_damage
        damage = raw
        prevented = 0.0

        if target.is_guarding:
            damage = raw * guard_mult
            prevented = raw - damage

        absorbed = 0.0
        if target.shield > 0:
            absorbed = min(target.shield, damage)
            target.shield -= absorbed
            damage -= absorbed

        lost = min(damage, target.health)
        target.health = max(0.0, target.health - damage)

        target.damage_taken += lost
        attacker.damage_dealt += lost

        killed = target.health <= 0
        if killed:
            attacker.kills += 1

        # Start cooldown
        attacker.cooldown_remaining = attacker.attack_cooldown

        return AttackResult(raw, prevented, absorbed, lost, killed)

    @staticmethod
    def attack(attacker: Fighter, target: Fighter) -> bool:
        """
        Attempt an attack.

        Returns True if the attack succeeds.
        """

        return CombatSystem.resolve_attack(attacker, target) is not None

    @staticmethod
    def environment_damage(target: Fighter, amount: float) -> float:
        """Damage from the danger zone: ignores guard and shield."""

        if not target.is_alive or amount <= 0:
            return 0.0

        lost = min(amount, target.health)
        target.health = max(0.0, target.health - amount)
        target.damage_taken += lost
        return lost

    @staticmethod
    def update_cooldowns(fighters: list[Fighter], delta_time: float) -> None:
        """
        Reduce remaining cooldowns as simulation time passes.
        """

        if delta_time < 0:
            raise ValueError("delta_time cannot be negative.")

        for fighter in fighters:
            fighter.cooldown_remaining = max(
                0.0,
                fighter.cooldown_remaining - delta_time
            )
            fighter.evade_cooldown_remaining = max(
                0.0, fighter.evade_cooldown_remaining - delta_time
            )
            fighter.shield_cooldown_remaining = max(
                0.0, fighter.shield_cooldown_remaining - delta_time
            )
