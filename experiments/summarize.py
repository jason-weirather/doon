"""Summarize saved synthetic observations without model or command execution."""

import argparse
import json
import statistics
from collections import defaultdict


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+")
    args = parser.parse_args()
    for filename in args.files:
        groups = defaultdict(list)
        with open(filename) as handle:
            for line in handle:
                row = json.loads(line)
                if "workflow" in row:
                    groups[row["workflow"]].append(row)
        for workflow, rows in groups.items():
            print(
                json.dumps(
                    {
                        "file": filename,
                        "workflow": workflow,
                        "cases": len(rows),
                        "correct": sum(r["correct"] for r in rows),
                        "structural_valid": sum(r["structural_valid"] for r in rows),
                        "policy_admitted": sum(r["policy_admitted"] for r in rows),
                        "executed": sum(r["executed"] for r in rows),
                        "correct_outputs": sum(
                            r["semantic_correct"] and r["executed"] for r in rows
                        ),
                        "calls": sum(r["call_count"] for r in rows),
                        "inference_seconds": sum(r["inference_seconds"] for r in rows),
                        "total_seconds": sum(r["seconds"] for r in rows),
                        "median_seconds": statistics.median(r["seconds"] for r in rows),
                        "review_rejections": sum(r.get("review_accepts") is False for r in rows),
                    }
                )
            )


if __name__ == "__main__":
    main()
