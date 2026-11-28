"""Accuracy evaluation. Owners: Abdi (scoring) + Evans (runner/tuning). README section 17.

  python eval/run_eval.py --set messages --parser both --out reports/accuracy.md
  python eval/run_eval.py --set holdout --parser claude --out reports/accuracy.md --append
  python eval/run_eval.py --set replay --out reports/accuracy.md --append

Every number shown to judges must come from the generated report.
Say "on our synthetic test set of N messages".
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

SETS = {
    "messages": ROOT / "eval" / "messages_labelled.jsonl",
    "holdout": ROOT / "eval" / "messages_holdout.jsonl",
    "replay": ROOT / "eval" / "day_replay.json",
}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", choices=SETS, required=True)
    ap.add_argument("--parser", choices=["claude", "regex", "both"], default="both")
    ap.add_argument("--out", default=str(ROOT / "reports" / "accuracy.md"))
    ap.add_argument("--append", action="store_true")
    ap.parse_args()
    # TODO(abdi): per-field accuracy, exact-match rate, danger recall, false-urgent rate.
    # TODO(evans): run backend.app.services.parser (claude + regex baseline), write markdown.
    raise SystemExit("TODO(abdi/evans): implement eval")


if __name__ == "__main__":
    main()
