"""Train a local router, extract a fictional invoice and check its arithmetic."""

from myndrex_agents.classification import Classifier
from myndrex_agents.guardrails import ValidationError, redact
from myndrex_agents.intelligence import Field, extract
from myndrex_agents.models import Model

DOCUMENT = """Invoice
Reference: INV-27
Units: 4
Unit price: 75
Total: 300
Contact: test@example.invalid"""


def main(model: Model | None = None) -> None:
    router = Classifier(
        [
            ("Invoice reference total price units", "invoice"),
            ("Tax invoice price total", "invoice"),
            ("Delivery dispatch packing slip", "delivery"),
            ("Shipping notice dispatch tracking", "delivery"),
        ]
    )
    prediction = router.predict(DOCUMENT)
    if prediction.label != "invoice":
        print("Manual review required")
        return
    amount = Field(("Total", "المجموع"), r"\d+", minimum=1, maximum=100000)
    result = extract(
        redact(DOCUMENT),
        {
            "reference": Field(("Reference",), r"INV-\d+"),
            "units": Field(("Units",), r"\d+", minimum=1, maximum=500),
            "price": Field(("Unit price",), r"\d+", minimum=1, maximum=5000),
            "total": amount,
        },
        model=model,
    )
    data = result.values
    if int(data["units"]) * int(data["price"]) != data["total"]:
        raise ValidationError("Invoice arithmetic requires review")
    print(
        f"{prediction.label} {data['reference']} | AED {data['total']} | source line {result.lines['total']}"
    )


if __name__ == "__main__":
    main()
