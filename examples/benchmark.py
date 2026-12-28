"""Small offline regression set. Evaluation queries are separate from training data."""

from myndrex_agents.classification import Classifier
from myndrex_agents.evaluation import Case, evaluate
from myndrex_agents.retrieval import Index, Passage


def main() -> None:
    classifier = Classifier(
        [
            ("invoice amount payable", "finance"),
            ("فاتورة مستحقة الدفع", "finance"),
            ("payment receipt invoice", "finance"),
            ("طلب إجازة موظف", "people"),
            ("leave request annual", "people"),
            ("employee leave absence", "people"),
        ]
    )
    routes = [
        Case("bill", "payable invoice", "finance"),
        Case("receipt", "receipt payment", "finance"),
        Case("bill-ar", "دفع فاتورة", "finance"),
        Case("time", "annual leave", "people"),
        Case("request-ar", "إجازة الموظف", "people"),
        Case("unknown", "parking permit", None),
        Case("ambiguous", "leave invoice", None),
        Case("unknown-ar", "تذكرة طيران", None),
    ]
    sources = {
        "P1": "Submit expense receipts within 14 days.",
        "P2": "Archive contracts for six years.",
        "P3": "مدة الإجازة السنوية عشرون يوماً.",
    }
    index = Index(
        [Passage(k, v) for k, v in sources.items()],
        aliases={"إيصالات": "receipts", "المصروفات": "expense"},
    )
    lookups = [
        Case("expense", "expense receipts", "P1"),
        Case("arabic", "مدة الإجازة", "P3"),
        Case("cross", "إيصالات المصروفات", "P1"),
        Case("archive", "archive contracts", "P2"),
        Case("unknown", "transit schedule", None),
        Case("unknown-ar", "رسوم التأشيرة", None),
    ]
    for label, report in [
        ("routes", evaluate(routes, lambda q: classifier.predict(q).label)),
        ("citations", evaluate(lookups, index.answer, sources=sources)),
    ]:
        print(
            f"{label}: {report.correct}/{report.total} correct, {report.abstained} abstained, {len(report.unsupported)} unsupported quotes"
        )
        if report.failures:
            raise RuntimeError(f"Regression in {report.failures}")


if __name__ == "__main__":
    main()
