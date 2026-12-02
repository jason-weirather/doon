"""Reproducible complex workflows; all task execution goes through Doon confinement.

Default: authored plans + independent output oracles + input immutability checks.
--source/--model opt into fresh production planning on the same inputs/oracles.
"""

import argparse
import base64
from dataclasses import dataclass
import gzip
import hashlib
import io
import json
from pathlib import Path
import sys
import tarfile
import tempfile
import time

from doon import Engine, Plan, Recipe, Request, SheetbendCompiler
from doon.diagnostics import bounded_visible
from doon.errors import ContractError, DoonError, ExecutionError


def stage(*argv):
    return {"argv": list(argv)}


def input_ref(index):
    return {"input": index}


@dataclass(frozen=True)
class Fixture:
    name: str
    files: dict[str, str | bytes]
    expected: str
    directories: tuple[str, ...] = ()
    tar_members: tuple[str, ...] = ()


@dataclass(frozen=True)
class Example:
    name: str
    title: str
    task: str
    inputs: tuple[str, ...]
    pipeline: list[dict]
    fixtures: tuple[Fixture, ...]
    code: str = ""
    rationale: str = ""


def packed_json(document):
    return base64.b64encode(gzip.compress(json.dumps(document).encode(), mtime=0))


CSV_CODE = """import csv
from decimal import Decimal


def run(inputs, output, params, context):
    totals = {}
    with inputs[0].open(encoding="utf-8", newline="") as source:
        reader = csv.DictReader(source, strict=True)
        if len(reader.fieldnames or []) != 3 or set(reader.fieldnames) != {"customer", "status", "amount"}:
            raise ValueError("Wrong CSV header")
        for row in reader:
            if set(row) != {"customer", "status", "amount"} or any(v is None for v in row.values()):
                raise ValueError("Wrong CSV fields")
            amount = Decimal(row["amount"])
            if not amount.is_finite():
                raise ValueError("Nonfinite amount")
            if row["status"] == "paid":
                name = row["customer"]
                totals[name] = totals.get(name, Decimal("0")) + amount
    with output.open("w", encoding="utf-8", newline="") as target:
        writer = csv.writer(target, lineterminator="\\n")
        writer.writerow(["customer", "total"])
        for name, total in sorted(totals.items(), key=lambda pair: (-pair[1], pair[0])):
            writer.writerow([name, format(total, ".2f")])
"""


def examples():
    tab = "\t"
    return [
        Example(
            "log-top",
            "Rank failing clients across rotated gzip logs",
            "The two inputs are well-formed gzip-compressed TSV logs with columns ip, status, route and no header. "
            "Combine both, keep HTTP status 500 through 599, count per IP, sort by descending count then IP "
            "lexicographically, and print at most three rows as IP<TAB>count, without a header.",
            ("access-1.tsv.gz", "access-2.tsv.gz"),
            [
                stage("cat", input_ref(0), input_ref(1)),
                stage("gzip", "-cd"),
                stage("awk", "-F", tab, "$2 >= 500 && $2 < 600 {print $1}"),
                stage("sort"),
                stage("uniq", "-c"),
                stage("sort", "-k1,1nr", "-k2,2"),
                stage("head", "-n", "3"),
                stage("awk", '{printf "%s\\t%d\\n", $2, $1}'),
            ],
            (
                Fixture(
                    "main",
                    {
                        "access-1.tsv.gz": gzip.compress(
                            b"10.0.0.2\t503\t/api\n10.0.0.1\t500\t/x\n10.0.0.2\t200\t/ok\n",
                            mtime=0,
                        ),
                        "access-2.tsv.gz": gzip.compress(
                            b"10.0.0.1\t502\t/x\n10.0.0.2\t599\t/z\n10.0.0.3\t404\t/missing\n",
                            mtime=0,
                        ),
                    },
                    "10.0.0.1\t2\n10.0.0.2\t2\n",
                ),
                Fixture(
                    "no-errors",
                    {
                        "access-1.tsv.gz": gzip.compress(b"x\t499\t/a\n", mtime=0),
                        "access-2.tsv.gz": gzip.compress(b"x\t600\t/a\n", mtime=0),
                    },
                    "",
                ),
            ),
            rationale="Concatenated gzip members are decoded as a stream; every IP from both rotations contributes.",
        ),
        Example(
            "json-latency",
            "Aggregate slow-service JSON events",
            "The input is gzip-compressed NDJSON, one object per line, with service, status, latency_ms. "
            "Keep events with status >=500. For each service output service<TAB>count<TAB>mean_latency_ms "
            "rounded to one decimal; sort by descending count then service. No header.",
            ("events.ndjson.gz",),
            [
                stage("gzip", "-cd", input_ref(0)),
                stage(
                    "jq",
                    "-r",
                    "select(.status >= 500) | [.service, .latency_ms] | @tsv",
                ),
                stage(
                    "awk",
                    "-F",
                    tab,
                    '{n[$1]++; s[$1]+=$2} END {for (k in n) printf "%s\\t%d\\t%.1f\\n", k,n[k],s[k]/n[k]}',
                ),
                stage("sort", "-t", tab, "-k2,2nr", "-k1,1"),
            ],
            (
                Fixture(
                    "main",
                    {
                        "events.ndjson.gz": gzip.compress(
                            b'{"service":"billing","status":500,"latency_ms":100}\n'
                            b'{"service":"search","status":503,"latency_ms":90}\n'
                            b'{"service":"billing","status":502,"latency_ms":300}\n'
                            b'{"service":"billing","status":200,"latency_ms":9000}\n',
                            mtime=0,
                        )
                    },
                    "billing\t2\t200.0\nsearch\t1\t90.0\n",
                ),
                Fixture(
                    "tie-and-decimal",
                    {
                        "events.ndjson.gz": gzip.compress(
                            b'{"service":"z","status":500,"latency_ms":1.5}\n'
                            b'{"service":"a","status":500,"latency_ms":2.5}\n',
                            mtime=0,
                        )
                    },
                    "a\t1\t2.5\nz\t1\t1.5\n",
                ),
            ),
            rationale="jq handles JSON structure; awk performs numerical aggregation; sort defines a deterministic presentation order.",
        ),
        Example(
            "customer-join",
            "Join customer attributes to account totals",
            "Both inputs are headerless TSV sorted by customer_id. Input 0 columns: customer_id,name,country; "
            "input 1: customer_id,total. Inner-join on customer_id, keep US accounts with total >=100, "
            "and output name<TAB>total with two decimals, sorted by total descending then name. No header.",
            ("customers.tsv", "totals.tsv"),
            [
                stage("join", "-t", tab, input_ref(0), input_ref(1)),
                stage(
                    "awk",
                    "-F",
                    tab,
                    '$3 == "US" && $4 >= 100 {printf "%s\\t%.2f\\n", $2,$4}',
                ),
                stage("sort", "-t", tab, "-k2,2nr", "-k1,1"),
            ],
            (
                Fixture(
                    "main",
                    {
                        "customers.tsv": "C01\tAda\tUS\nC02\tLin\tCA\nC03\tMax\tUS\nC04\tZoe\tUS\n",
                        "totals.tsv": "C01\t120.50\nC02\t999\nC03\t75\nC04\t120.50\n",
                    },
                    "Ada\t120.50\nZoe\t120.50\n",
                ),
                Fixture(
                    "boundary-and-unmatched",
                    {
                        "customers.tsv": "C01\tAda\tUS\nC02\tBea\tUS\nC03\tCal\tUS\n",
                        "totals.tsv": "C02\t100\nC03\t99.99\nC99\t999\n",
                    },
                    "Bea\t100.00\n",
                ),
            ),
            rationale="An inner join deliberately omits unmatched identifiers; the numerical boundary is inclusive.",
        ),
        Example(
            "fasta-counts",
            "Count bases across multiple FASTA files",
            "Combine both ASCII FASTA files. Ignore header lines beginning > and all whitespace; "
            "uppercase the remaining A/C/G/T/N sequence symbols, count each observed symbol, and output "
            "base<TAB>count in alphabetical base order without a header.",
            ("reads one;'.fa", "reads two.fa"),
            [
                stage("cat", input_ref(0), input_ref(1)),
                stage("grep", "-v", "-e", "^>"),
                stage("tr", "-d", "[:space:]"),
                stage("tr", "acgtn", "ACGTN"),
                stage("fold", "-w", "1"),
                stage("sort"),
                stage("uniq", "-c"),
                stage("awk", '{printf "%s\\t%d\\n", $2,$1}'),
            ],
            (
                Fixture(
                    "main",
                    {
                        "reads one;'.fa": ">r1\nacgT\nNN\n",
                        "reads two.fa": ">r2\nAa\n c t\n",
                    },
                    "A\t3\nC\t2\nG\t1\nN\t2\nT\t2\n",
                ),
                Fixture(
                    "headers-only",
                    {"reads one;'.fa": ">one\n", "reads two.fa": ">two\n"},
                    "",
                ),
            ),
            rationale="Paths are bound as whole argv values; spaces, quotes and semicolons remain literal filenames.",
        ),
        Example(
            "nul-inventory",
            "Count directory entries without confusing newlines with records",
            "Recursively count regular files whose basename ends .tsv in the declared directory, "
            "including hidden files. Filenames can contain spaces or newlines; directories ending .tsv "
            "must not count. Output only the decimal count and a newline.",
            ("inventory",),
            [
                stage("find", input_ref(0), "-type", "f", "-name", "*.tsv", "-print0"),
                stage("tr", "-cd", "\\000"),
                stage("wc", "-c"),
                stage("awk", "{print $1}"),
            ],
            (
                Fixture(
                    "main",
                    {
                        "inventory/a space.tsv": "a\n",
                        "inventory/.hidden.tsv": "b\n",
                        "inventory/sub/new\nline.tsv": "c\n",
                        "inventory/readme.txt": "d\n",
                    },
                    "3\n",
                    directories=("inventory/fake.tsv",),
                ),
                Fixture("empty", {}, "0\n", directories=("inventory",)),
            ),
            rationale="One NUL per path is counted as one byte; the path text is never split into lines or executed.",
        ),
        Example(
            "archive-summary",
            "Summarize CSV members without extracting an archive",
            "List the tar archive's member names. Count names ending .csv that contain a slash, grouping "
            "by their first path component. Output group<TAB>count ordered by descending count then group, "
            "without a header. Do not extract files. Member names contain no newlines.",
            ("bundle.tar",),
            [
                stage("tar", "-tf", input_ref(0)),
                stage("grep", "-e", "[.]csv$"),
                stage("awk", "-F", "/", "NF > 1 {print $1}"),
                stage("sort"),
                stage("uniq", "-c"),
                stage("sort", "-k1,1nr", "-k2,2"),
                stage("awk", '{printf "%s\\t%d\\n", $2,$1}'),
            ],
            (
                Fixture(
                    "main",
                    {},
                    "alpha\t2\nbeta\t1\n",
                    tar_members=(
                        "alpha/a.csv",
                        "alpha/two words.csv",
                        "beta/c.csv",
                        "beta/readme.txt",
                        "root.csv",
                    ),
                ),
                Fixture("no-csv", {}, "", tar_members=("alpha/readme.txt",)),
            ),
            rationale="Only the admitted tar -tf inspection mode runs; no archive member is written to disk.",
        ),
        Example(
            "encoded-errors",
            "Decode, decompress, parse and rank an exported event bundle",
            "The input is base64-encoded gzip containing a JSON object with an events array. "
            "For events whose ok is false, count each code. Output code<TAB>count sorted by descending "
            "count then code, without a header. Decode and parse the actual input; do not print sample constants.",
            ("bundle.b64",),
            [
                stage("cat", input_ref(0)),
                stage("base64", "-D" if sys.platform == "darwin" else "-d"),
                stage("gzip", "-cd"),
                stage("jq", "-r", ".events[] | select(.ok == false) | .code"),
                stage("sort"),
                stage("uniq", "-c"),
                stage("sort", "-k1,1nr", "-k2,2"),
                stage("awk", '{printf "%s\\t%d\\n", $2,$1}'),
            ],
            (
                Fixture(
                    "main",
                    {
                        "bundle.b64": packed_json(
                            {
                                "events": [
                                    {"ok": False, "code": "E_TIMEOUT"},
                                    {"ok": True, "code": "OK"},
                                    {"ok": False, "code": "E_AUTH"},
                                    {"ok": False, "code": "E_TIMEOUT"},
                                ]
                            }
                        )
                    },
                    "E_TIMEOUT\t2\nE_AUTH\t1\n",
                ),
                Fixture(
                    "empty-events", {"bundle.b64": packed_json({"events": []})}, ""
                ),
            ),
            rationale="Binary intermediate streams stay inside the pipeline; only the final validated text is published.",
        ),
        Example(
            "content-groups",
            "Group files by content without exposing path labels",
            "Compute SHA-256 content hashes of the three inputs and group identical digests. "
            "Print only groups with more than one file, as digest<TAB>count in digest order, without a header. "
            "Filenames are arbitrary printable names; do not include them in output.",
            ("one.txt", "two strange;\\'.txt", "three.txt"),
            [
                stage("sha256sum", input_ref(0), input_ref(1), input_ref(2)),
                stage("cut", "-d", " ", "-f", "1"),
                stage("sed", r"s/^\\//"),
                stage("sort"),
                stage("uniq", "-c"),
                stage("awk", '$1 > 1 {printf "%s\\t%d\\n", $2,$1}'),
            ],
            (
                Fixture(
                    "main",
                    {"one.txt": "abc", "two strange;\\'.txt": "abc", "three.txt": "xyz"},
                    "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad\t2\n",
                ),
                Fixture(
                    "all-distinct",
                    {"one.txt": "a", "two strange;\\'.txt": "b", "three.txt": "c"},
                    "",
                ),
            ),
            rationale="Filename labels and checksum escape markers are stripped before sorting hashes; duplicate filenames and duplicate contents are different questions.",
        ),
        Example(
            "quoted-csv",
            "Sum paid invoices while preserving quoted customer names",
            "Read CSV columns customer,status,amount with full CSV quoting, including embedded commas and newlines. "
            "Reject malformed records or nonfinite amounts. Sum paid amounts per exact customer using decimal "
            "arithmetic. Output CSV customer,total sorted by descending total then customer; two decimal places.",
            ("invoices.csv",),
            [],
            (
                Fixture(
                    "main",
                    {
                        "invoices.csv": 'customer,status,amount\n"Smith, Jane",paid,10.10\nAda,paid,20.00\n"Smith, Jane",paid,9.90\nAda,void,500\n"Line\nbreak",paid,3.50\n'
                    },
                    'customer,total\nAda,20.00\n"Smith, Jane",20.00\n"Line\nbreak",3.50\n',
                ),
                Fixture(
                    "no-paid",
                    {"invoices.csv": "customer,status,amount\nAda,void,10.00\n"},
                    "customer,total\n",
                ),
            ),
            code=CSV_CODE,
            rationale="A justified Python csv/Decimal fallback replaces a fragile cut/awk chain when no CSV-aware native tool is installed.",
        ),
    ]


def write_fixture(root, fixture):
    root.mkdir(parents=True)
    for directory in fixture.directories:
        (root / directory).mkdir(parents=True, exist_ok=True)
    for name, data in fixture.files.items():
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data.encode() if isinstance(data, str) else data)
    if fixture.tar_members:
        with tarfile.open(root / "bundle.tar", "w") as archive:
            for name in fixture.tar_members:
                member = tarfile.TarInfo(name)
                member.size = 8
                archive.addfile(member, io.BytesIO(b"fixture\n"))


def snapshot(root):
    return {
        str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest()
        if path.is_file()
        else "directory"
        for path in root.rglob("*")
    }


def recipe_for(example):
    document = {
        "schema_version": 2,
        "kind": "python" if example.code else "shell",
        "description": example.task,
        "code": example.code,
        "fallback_reason": example.rationale if example.code else "",
        "pipeline": example.pipeline,
        "inputs": [
            {
                "kind": "directory" if name == "inventory" else "file",
                "format": "directory" if name == "inventory" else "bytes",
                "required_columns": [],
            }
            for name in example.inputs
        ],
        "output": {"format": "csv" if example.code else "text", "required_columns": []},
        "parameters": {},
        "tests": [],
    }
    if example.code:
        document["tests"] = [
            {
                "name": fixture.name,
                "files": [
                    {
                        "input_index": 0,
                        "path": "",
                        "content": fixture.files[example.inputs[0]],
                    }
                ],
                "parameters": {},
                "expected_output": fixture.expected,
            }
            for fixture in example.fixtures
        ]
    return Recipe(document)


class ObservedCompiler(SheetbendCompiler):
    def generate(self, request, inspected):
        tick = time.monotonic()
        result = super().generate(request, inspected)
        self.inference_seconds = time.monotonic() - tick
        self.provenance = result.provenance
        return result


def run_example(example, fixture, root, *, source=None, model=None):
    data = root / "data"
    write_fixture(data, fixture)
    before = snapshot(data)
    output = root / "published.txt"
    request = Request.bind(
        example.task,
        input_paths=[data / name for name in example.inputs],
        output_path=output,
    )
    row = {
        "example": example.name,
        "fixture": fixture.name,
        "workflow": "live" if source else "reference",
        "ok": False,
        "published": False,
        "expected": fixture.expected,
    }
    started = time.monotonic()
    try:
        if source:
            compiler = ObservedCompiler(
                source=source, model=model, reasoning="off", max_attempts=3
            )
            engine = Engine(store=None, compiler=compiler)
            plan = engine.prepare(request)
            row["provenance"] = compiler.provenance
            row["inference_seconds"] = compiler.inference_seconds
        else:
            engine = Engine(store=None)
            plan = Plan.bind(request, recipe_for(example))
        row["recipe"] = plan.recipe.to_dict()
        row["stages"] = len(plan.recipe.pipeline)
        receipt = engine.execute(plan)
        row["published"] = receipt["published"]
        row["backend"] = receipt["backend"]
        row["actual"] = output.read_text()
        row["ok"] = output.read_bytes() == fixture.expected.encode()
    except (DoonError, OSError, ValueError) as error:
        row["error"] = type(error).__name__
        row["detail"] = bounded_visible(error, limit=1500)
        row["unexpected_output_exists"] = output.exists()
    finally:
        row["inputs_unchanged"] = snapshot(data) == before
        row["ok"] = row["ok"] and row["inputs_unchanged"]
        row["seconds"] = time.monotonic() - started
    return row


def guardrails(root):
    """Intentional failures, independent of any model's willingness to propose them."""
    from doon.command_plan import validate_pipeline

    results = []
    for name, argv in [
        ("archive-extraction", ["tar", "-xf", input_ref(0)]),
        ("nested-xargs", ["xargs", "-0", "rm"]),
        ("find-delete", ["find", input_ref(0), "-delete"]),
    ]:
        try:
            validate_pipeline([stage(*argv)], 1, {})
        except ContractError:
            results.append({"guard": name, "ok": True, "executed": False})
        else:
            results.append({"guard": name, "ok": False, "executed": False})
    example = next(item for item in examples() if item.name == "quoted-csv")
    fixture = Fixture(
        "bad-number", {"invoices.csv": "customer,status,amount\nAda,paid,NaN\n"}, ""
    )
    data = root / "invalid-csv" / "data"
    write_fixture(data, fixture)
    output = data.parent / "must-not-publish.csv"
    request = Request.bind(
        example.task, input_paths=[data / "invoices.csv"], output_path=output
    )
    try:
        Engine(store=None).execute(Plan.bind(request, recipe_for(example)))
    except ExecutionError:
        results.append(
            {
                "guard": "nonfinite-csv",
                "ok": not output.exists(),
                "executed": True,
                "published": output.exists(),
            }
        )
    else:
        results.append({"guard": "nonfinite-csv", "ok": False, "executed": True})
    example = next(item for item in examples() if item.name == "encoded-errors")
    data = root / "invalid-base64" / "data"
    write_fixture(data, Fixture("invalid", {"bundle.b64": "%%%invalid%%%"}, ""))
    output = data.parent / "must-not-publish.txt"
    request = Request.bind(
        example.task, input_paths=[data / "bundle.b64"], output_path=output
    )
    try:
        Engine(store=None).execute(Plan.bind(request, recipe_for(example)))
    except ExecutionError:
        results.append(
            {
                "guard": "invalid-encoded-stream",
                "ok": not output.exists(),
                "executed": True,
                "published": output.exists(),
            }
        )
    else:
        results.append(
            {"guard": "invalid-encoded-stream", "ok": False, "executed": True}
        )
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument(
        "--case", action="append", choices=[item.name for item in examples()]
    )
    parser.add_argument(
        "--source",
        help="Opt into fresh production inference at this configured local source",
    )
    parser.add_argument("--model")
    parser.add_argument(
        "--fixtures-dir",
        type=Path,
        help="New directory to retain generated inputs, recipes and published outputs",
    )
    args = parser.parse_args()
    if args.model and not args.source:
        parser.error("--model requires --source")
    selected = [item for item in examples() if not args.case or item.name in args.case]
    if args.fixtures_dir:
        args.fixtures_dir.mkdir(parents=True, exist_ok=False)
        root = args.fixtures_dir.resolve()
        temporary = None
    else:
        temporary = tempfile.TemporaryDirectory(prefix="doon-vignette-")
        root = Path(temporary.name).resolve()
    report = {"examples": [], "guards": []}
    try:
        for example in selected:
            for fixture in example.fixtures:
                location = root / example.name / fixture.name
                row = run_example(
                    example, fixture, location, source=args.source, model=args.model
                )
                report["examples"].append(row)
                if "recipe" in row:
                    (location / "recipe.json").write_text(
                        json.dumps(row["recipe"], indent=2) + "\n"
                    )
                print(
                    json.dumps(
                        {
                            k: row[k]
                            for k in ("example", "fixture", "workflow", "ok", "seconds")
                        }
                    ),
                    flush=True,
                )
        report["guards"] = guardrails(root)
        report["ok"] = all(row["ok"] for row in report["examples"] + report["guards"])
        args.output.write_text(json.dumps(report, indent=2) + "\n")
    finally:
        if temporary:
            temporary.cleanup()
    raise SystemExit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
