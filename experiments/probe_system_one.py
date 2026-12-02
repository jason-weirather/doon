"""Opt-in live public-API probe; prints only synthetic answers and model metadata."""

import argparse
import json
import time

from sheetbend import Registry


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True)
    parser.add_argument("--model", action="append")
    parser.add_argument("--reasoning", default="off")
    args = parser.parse_args()
    source = Registry.from_file().source(args.source, allowed_scopes=("local",))
    rows = []
    for model in args.model or source.model_names:
        definition = source.to_dict()["models"][model]
        rows.append(
            {
                "model": model,
                "capabilities": definition["capabilities"],
                "reasoning": source.resolve_reasoning(args.reasoning, model=model).to_dict(),
            }
        )
        for primitive in ("predicate", "choice", "score", "rank", "extract", "compose"):
            tick = time.monotonic()
            result = source.check(
                test=primitive, model=model, implementation="json_schema", reasoning=args.reasoning
            )
            row = {
                "model": model,
                "primitive": primitive,
                "seconds": time.monotonic() - tick,
                "check": result.to_dict(),
            }
            rows.append(row)
            print(json.dumps(row), flush=True)
    print(json.dumps({"metadata": rows[:1]}), flush=True)


if __name__ == "__main__":
    main()
