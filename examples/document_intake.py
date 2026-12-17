"""Route a fictional packing slip through one of two registered tools."""

from myndrex_agents import Agent, Offline, Policy, Runner, Step, Tool


def main() -> None:
    shipping = Tool("shipping", lambda d: {"queue": "dispatch", "ref": d["ref"]})
    other = Tool("other", lambda d: {"queue": "manual review", "ref": d["ref"]})
    route = Step(
        "destination",
        shipping,
        reads=("title", "ref"),
        alternatives=(other,),
        instruction="Select shipping for packing slips and other for all other documents.",
    )
    agent = Agent("intake", (route,), Policy(automatic=("shipping", "other")))
    # A fixed answer makes the routing test reproducible without a provider.
    with Runner(agent, model=Offline("shipping")) as runner:
        run = runner.start({"title": "Packing slip", "ref": "PS-108"})
        result = run.data["destination"]
        print(f"{run.status} | {result['ref']} | {result['queue']}")


if __name__ == "__main__":
    main()
