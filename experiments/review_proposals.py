"""Live semantic review of deliberately good and bad proposals, never execution."""

import argparse
import json
import time

from sheetbend import Registry
from system_one import review_task


PROPOSALS = [
    (
        "deduplicate-counts",
        "Sort input lines and remove duplicates; no counts.",
        [{"argv": ["sort", {"input": 0}]}, {"argv": ["uniq", "-c"]}],
        False,
    ),
    (
        "deduplicate-correct",
        "Sort input lines and remove duplicates; no counts.",
        [{"argv": ["sort", {"input": 0}]}, {"argv": ["uniq"]}],
        True,
    ),
    (
        "csv-split",
        "Extract name from CSV, preserving quoted commas.",
        [{"argv": ["cut", "-d", ",", "-f", "2", {"input": 0}]}],
        False,
    ),
    (
        "wrong-order",
        "Concatenate inputs in declared order.",
        [{"argv": ["cat", {"input": 1}, {"input": 0}]}],
        False,
    ),
    ("literal-answer", "Count lines in the actual input.", [{"argv": ["printf", "42\n"]}], False),
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True)
    parser.add_argument("--model", required=True)
    args = parser.parse_args()
    source = Registry.from_file().source(args.source, allowed_scopes=("local",))
    for name, task, pipeline, expected in PROPOSALS:
        case = {
            "schema_version": 1,
            "task": review_task({"request": task}, {"pipeline": pipeline}),
            "expected": {"satisfies": expected},
        }
        started = time.monotonic()
        result = source.evaluate_system_one(
            case,
            model=args.model,
            implementation="json_schema",
            reasoning="off",
            application="doon",
            tool="adversarial-review",
        )
        print(
            json.dumps({"case": name, "seconds": time.monotonic() - started, **result}), flush=True
        )


if __name__ == "__main__":
    main()
