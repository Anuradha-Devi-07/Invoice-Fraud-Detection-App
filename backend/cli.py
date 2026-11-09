"""Batch-process invoice files through the agent workflow.

Usage (from backend/):
    python cli.py data/invoices            # process files not processed yet
    python cli.py data/invoices --reset    # clear processed invoices first
    python cli.py data/invoices --limit 5
"""

import argparse
import logging
import sys
from pathlib import Path

from app.db import database as db
from app.services import runner

SUPPORTED = {".pdf", ".png", ".jpg", ".jpeg", ".webp", ".gif"}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--reset", action="store_true", help="delete all processed invoices first")
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args()

    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s: %(message)s")
    db.init_schema()
    if args.reset:
        db.delete_all_invoices()

    files = sorted(p for p in args.folder.iterdir() if p.suffix.lower() in SUPPORTED)
    todo = [p for p in files if not db.invoice_exists_for_file(str(p.resolve()))][: args.limit]
    if not todo:
        print("Nothing to process (all files already processed; use --reset to start over).")
        return 0

    print(f"Processing {len(todo)} invoice(s)...\n")
    print(f"{'file':<14}{'status':<14}{'risk':>5}  findings")
    for path in todo:
        invoice_id = db.create_invoice(str(path.resolve()), path.name)
        status = runner.run_invoice(invoice_id)
        inv = db.get_invoice(invoice_id)
        codes = [f["code"] for f in (inv["mismatches"] or []) + (inv["findings"] or [])]
        score = "" if inv["risk_score"] is None else inv["risk_score"]
        print(f"{path.name:<14}{status:<14}{score!s:>5}  {', '.join(codes) or inv['error'] or '-'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
