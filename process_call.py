"""CLI: python process_call.py transcripts/clean_discovery.txt"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from dotenv import load_dotenv

from pipeline import process

load_dotenv()


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Sales call transcript -> CRM payload + follow-up email."
    )
    parser.add_argument("transcript", type=Path, help="Path to transcript .txt file.")
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=Path("out"),
        help="Where to write the fake CRM JSON (default: out/).",
    )
    args = parser.parse_args()

    if not args.transcript.exists():
        print(f"error: transcript not found: {args.transcript}", file=sys.stderr)
        return 1

    payload, email, written_to = process(args.transcript, args.out_dir)

    print("=" * 72)
    print("CRM PAYLOAD")
    print("=" * 72)
    print(payload.model_dump_json(indent=2))
    print()
    print("=" * 72)
    print("DRAFTED FOLLOW-UP EMAIL")
    print("=" * 72)
    print(email)
    print()
    print("=" * 72)
    print(f"Wrote CRM payload to: {written_to}")
    print("=" * 72)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
