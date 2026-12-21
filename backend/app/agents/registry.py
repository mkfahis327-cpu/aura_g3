from dataclasses import dataclass
from collections.abc import Callable

@dataclass(frozen=True)
class AgentSpec:
    name: str
    description: str
    capability: str

class AgentRegistry:
    def __init__(self):
        self._agents = {
            "planner": AgentSpec("planner","Break a goal into ordered, reviewable steps.","planning"),
            "research": AgentSpec("research","Structure a research question and evidence checklist.","research"),
            "vision": AgentSpec("vision","Interpret supplied visual-analysis metadata.","vision"),
            "world": AgentSpec("world","Summarize entities in the current digital twin.","spatial"),
            "coordinator": AgentSpec("coordinator","Route a request to a suitable specialist.","coordination"),
        }
    def list(self) -> list[dict]:
        return [vars(a) for a in self._agents.values()]
    def get(self, name: str) -> AgentSpec:
        if name not in self._agents: raise KeyError(f"Unknown agent: {name}")
        return self._agents[name]

registry = AgentRegistry()
