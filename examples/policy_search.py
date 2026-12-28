"""Look up a fictional policy. Supply a Model to select among retrieved passages."""

from myndrex_agents.models import Model
from myndrex_agents.retrieval import Index, Passage

INDEX = Index(
    [
        Passage("TR-4", "Travel receipts must be submitted within 14 days."),
        Passage("HR-2", "Annual leave requests require 5 days of notice."),
        Passage("HR-2-AR", "يجب تقديم طلب الإجازة السنوية قبل خمسة أيام."),
    ],
    aliases={"السفر": "travel", "إيصالات": "receipts"},
)


def main(model: Model | None = None) -> None:
    for query in ("annual leave", "الإجازة السنوية", "إيصالات السفر", "parking permits"):
        hit = INDEX.answer(query, model=model)
        print(f"[{hit.source}] {hit.text}" if hit else "No supporting passage")


if __name__ == "__main__":
    main()
