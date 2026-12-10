
from app.engine.fighter import Fighter


class CombatSystem:
    """
    Handles combat interactions between fighters.
    """

    @staticmethod
    def attack(attacker: Fighter, target: Fighter) -> bool:
        """
        Attempt an attack.

        Returns True if the attack succeeds.
        """

        # Cannot attack if either fighter is eliminated
        if not attacker.is_alive or not target.is_alive:
            return False

        # Cannot attack yourself
        if attacker.fighter_id == target.fighter_id:
            return False

        # Check attack cooldown
        if attacker.cooldown_remaining > 0:
            return False

        # Check attack distance
        distance = attacker.distance_to(target)

        if distance > attacker.attack_range:
            return False

        # Apply damage
        target.health = max(
            0.0,
            target.health - attacker.attack_damage
        )

        # Start cooldown
        attacker.cooldown_remaining = attacker.attack_cooldown

        return True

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
