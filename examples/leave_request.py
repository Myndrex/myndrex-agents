"""Demonstrate rejection without changing a leave balance."""

from myndrex_agents import Agent, Approval, Policy, Runner, Step, Tool


def main() -> None:
    bookings: list[int] = []
    forecast = Tool("forecast", lambda d: d["balance"] - d["days"])
    reserve = Tool("reserve", lambda d: bookings.append(d["days"]))
    agent = Agent(
        "leave",
        (
            Step("remaining", forecast, ("balance", "days")),
            Step("booking", reserve, ("days", "remaining")),
        ),
        Policy(automatic=("forecast",), approvals=(Approval("reserve", "Sam"),)),
    )
    with Runner(agent) as runner:
        run = runner.start({"days": 5, "balance": 3})
        if run.pending is None:
            raise RuntimeError("Expected a review")
        print(f"{run.status} | Sam reviews a projected balance of {run.data['remaining']} days")
        # Simulate a refusal. The reserve callback must never run.
        result = runner.decide(
            run.id, actor="Sam", reference=run.pending.reference, approve=False
        )
        print(
            f"{result.status} | {len(bookings)} bookings | balance {result.data['balance']} days"
        )


if __name__ == "__main__":
    main()
