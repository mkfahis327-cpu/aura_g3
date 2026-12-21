from backend.app.agents.registry import registry

class AgentOrchestrator:
    """A safe, inspectable coordinator. It does not execute shell commands or arbitrary code."""
    def plan(self, goal: str) -> dict:
        if not goal.strip(): raise ValueError("Goal cannot be empty.")
        chosen = "planner" if any(w in goal.lower() for w in ("plan","build","implement","steps")) else "coordinator"
        agent = registry.get(chosen)
        return {"goal":goal,"agent":agent.name,"capability":agent.capability,
                "steps":[{"id":1,"task":"Clarify the desired outcome and constraints","status":"pending"},
                         {"id":2,"task":"Gather required context and available tools","status":"pending"},
                         {"id":3,"task":"Prepare a proposed action for user review","status":"pending"},
                         {"id":4,"task":"Execute only approved, permitted actions","status":"blocked_until_approval"}]}
orchestrator = AgentOrchestrator()
