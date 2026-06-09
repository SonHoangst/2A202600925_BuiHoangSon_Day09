from __future__ import annotations

import argparse
import sys
from pathlib import Path

# Cấu hình in UTF-8 trên Windows
if sys.stdout.encoding != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8')

from app.graph import ShoppingAssistant


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Student scaffold CLI.")
    parser.add_argument("--question", help="Run one question through the graph.")
    parser.add_argument("--test-file", default="data/test.json")
    parser.add_argument("--trace-file", default=None)
    parser.add_argument("--batch", action="store_true")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    assistant = ShoppingAssistant()

    if args.batch:
        print(f"Running batch from {args.test_file}...")
        res = assistant.run_batch(
            test_file=Path(args.test_file),
            output_dir=Path("output_trace"),
            rebuild_index=False
        )
        print(f"Batch completed! Summary saved at {res.get('summary_file')}")
    elif args.question:
        trace_path = Path(args.trace_file) if args.trace_file else Path("output_trace/single_trace.json")
        print(f"Question: {args.question}")
        res = assistant.ask(question=args.question, trace_file=trace_path)
        print("\n=== FINAL ANSWER ===\n")
        print(res.get("final_answer"))
    else:
        print("Please provide --question or --batch.")


if __name__ == "__main__":
    main()
