"""Three specialists share only declared results. All orders are fictional."""

from myndrex_agents import Agent, Approval, Policy, Runner, Step, Tool
from myndrex_agents.orchestration import Specialist, team
from myndrex_agents.workflow import Data


def recommend(data: Data) -> str:
    eligible = set(data["eligible"])
    ranked = [(cost, ref) for ref, cost in data["costs"].items() if ref in eligible]
    if not ranked:
        raise ValueError("No eligible quote")
    return str(min(ranked)[1])


def main() -> None:
    pricing = Agent(
        "pricing",
        (
            Step(
                "costs",
                Tool(
                    "total_cost",
                    lambda d: {ref: sum(parts) for ref, parts in d["quotes"].items()},
                ),
                ("quotes",),
            ),
        ),
        Policy(("total_cost",)),
    )
    checks = Agent(
        "compliance",
        (
            Step(
                "eligible",
                Tool("screen", lambda d: [k for k, v in d["valid"].items() if v is True]),
                ("valid",),
            ),
        ),
        Policy(("screen",)),
    )
    buyer = Agent(
        "buyer",
        (
            Step("choice", Tool("rank", recommend), ("costs", "eligible")),
            Step(
                "receipt",
                Tool("submit", lambda d: f"Simulated order for {d['choice']}"),
                ("choice", "costs"),
            ),
        ),
        Policy(("rank",), (Approval("submit", "Mira"),)),
    )
    plan = team(
        "procurement",
        Specialist(pricing, inputs=("quotes",), exports=("costs",)),
        Specialist(checks, inputs=("valid",), exports=("eligible",)),
        Specialist(buyer),
    )
    with Runner(plan) as runner:
        run = runner.start(
            {
                "quotes": {"Q1": [100, 20], "Q2": [80, 10], "Q3": [115, 15]},
                "valid": {"Q1": True, "Q2": False, "Q3": True},
            }
        )
        if not run.pending:
            raise RuntimeError("Review expected")
        print(run.status, run.pending.person, run.pending.arguments)
        # A real application authenticates the reviewer before deciding.
        done = runner.decide(
            run.id, actor="Mira", reference=run.pending.reference, approve=True
        )
        print(done.data["receipt"])


if __name__ == "__main__":
    main()
