"""Name -> agent factory. Add your own policy by registering it here."""
from app.agents.external import ExternalAgent, HumanAgent
from app.agents.llm_agent import LLMStrategistAgent, heuristic_llm
from app.agents.opponent_aware import OpponentAwareAgent
from app.agents.strategies import AggressiveAgent, RandomAgent, RuleBasedAgent
from app.agents.utility_agent import LearnedUtilityAgent, UtilityAgent

AGENT_CLASSES = {
    "aggressive": AggressiveAgent,
    "random": RandomAgent,
    "rule": RuleBasedAgent,
    "utility": UtilityAgent,
    "opponent": OpponentAwareAgent,
    "learned": LearnedUtilityAgent,
    "external": ExternalAgent,
    "human": HumanAgent,
}


def make_agent(policy: str, fighter_id: str, seed: int = 0):
    if policy == "llm":
        return LLMStrategistAgent(fighter_id, seed, llm=heuristic_llm)   # demo model; plug a real one in here
    if policy not in AGENT_CLASSES:
        raise ValueError(f"unknown policy {policy!r}; choose from {available_policies()}")
    return AGENT_CLASSES[policy](fighter_id, seed)


def available_policies() -> list[str]:
    return sorted(list(AGENT_CLASSES) + ["llm"])
