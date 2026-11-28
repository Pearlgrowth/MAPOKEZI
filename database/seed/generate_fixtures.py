"""Fictional seed data. Owner: Abdi. Run from repo root:
    python database/seed/generate_fixtures.py --seed 42

FICTIONAL DATA ONLY. Use fictional phone numbers.
TODO(abdi):
  - 300 fictional patients, names from many Kenyan communities
    (Kikuyu, Luo, Luhya, Kamba, Kalenjin, Somali, Punjabi Sikh, coastal)
  - 4 clinics + queue lanes from config/queue.yaml, 6 counters, 2 weeks of slots
  - staff for every role with demo PINs (1111 reception ... 5555 admin), PINs hashed
  - Wanjiru's demo story (README section 26)
"""
import argparse
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()
    random.seed(args.seed)
    # from backend.app.db import SessionLocal
    # from backend.app import models
    raise SystemExit("TODO(abdi): generate fixtures")


if __name__ == "__main__":
    main()
