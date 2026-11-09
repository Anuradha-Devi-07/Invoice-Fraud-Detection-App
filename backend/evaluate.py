"""Compare agent decisions with the ground truth in data/labels.csv.

Run from backend/ after `python cli.py data/invoices`:   python evaluate.py

An invoice counts as "flagged" when it was not auto-approved
(in_review, blocked, rejected, needs_review or failed).
"""

import csv
import sys

from app.config import settings
from app.db import database as db

RECALL_TARGET = 0.80
FPR_TARGET = 0.10


def main() -> int:
    if not settings.labels_file.exists():
        print("labels.csv not found - run `python -m app.db.seed` first.")
        return 1
    with settings.labels_file.open(encoding="utf-8") as fh:
        labels = {row["file"]: row for row in csv.DictReader(fh)}

    rows = db.fetch_all(
        "SELECT DISTINCT ON (original_name) original_name, status, invoice_number, total, risk_score "
        "FROM invoices ORDER BY original_name, id DESC"
    )
    results = {r["original_name"]: r for r in rows if r["original_name"] in labels}
    if not results:
        print("No processed invoices found - run `python cli.py data/invoices` first.")
        return 1

    tp = fp = tn = fn = 0
    by_type: dict[str, list[str]] = {}
    field_hits = field_total = 0
    for name, label in labels.items():
        r = results.get(name)
        if r is None:
            continue
        fraud = label["is_fraud"] == "1"
        flagged = r["status"] != "approved"
        tp += fraud and flagged
        fn += fraud and not flagged
        fp += (not fraud) and flagged
        tn += (not fraud) and not flagged
        if fraud:
            by_type.setdefault(label["fraud_type"], []).append(
                f"{name}: {r['status']} (risk {r['risk_score']})")
        if r["status"] not in ("failed", "needs_review"):
            field_total += 2
            field_hits += (r["invoice_number"] or "").strip() == label["invoice_number"]
            field_hits += r["total"] is not None and abs(r["total"] - float(label["total"])) < 0.01

    evaluated = tp + fp + tn + fn
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    fpr = fp / (fp + tn) if fp + tn else 0.0

    print(f"Evaluated {evaluated} of {len(labels)} labelled invoices\n")
    print("Confusion matrix          flagged   approved")
    print(f"  actual fraud            {tp:>7}   {fn:>8}")
    print(f"  actual clean            {fp:>7}   {tn:>8}\n")
    print(f"Precision            {precision:6.1%}")
    print(f"Recall               {recall:6.1%}   (target >= {RECALL_TARGET:.0%})")
    print(f"False positive rate  {fpr:6.1%}   (target <= {FPR_TARGET:.0%})")
    if field_total:
        print(f"Extraction accuracy  {field_hits / field_total:6.1%}   (invoice number + total)")
    print("\nFraud cases:")
    for fraud_type, outcomes in sorted(by_type.items()):
        for outcome in outcomes:
            print(f"  {fraud_type:<24}{outcome}")

    passed = recall >= RECALL_TARGET and fpr <= FPR_TARGET
    print(f"\n{'PASS' if passed else 'BELOW TARGET'}")
    return 0 if passed else 2


if __name__ == "__main__":
    sys.exit(main())
