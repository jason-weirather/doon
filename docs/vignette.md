# Complex Doon workflows: executable vignette

These examples show the computations Doon should be able to propose for realistic
requests. Each has concrete synthetic inputs, an explicit output contract and an
independently authored answer. The reference argv pipelines below were actually
executed through `Plan.bind` and `Engine(store=None).execute` on macOS Seatbelt.
The harness checks exact published bytes and verifies that every input is unchanged.

**Result: 18/18 reference executions passed**, across nine main examples and nine
edge cases. Five intentional failure checks also passed. The sum of measured
reference task times was 2.37 seconds (median 0.131 seconds), excluding fixture
setup and failure checks. This is a small local run, not a throughput benchmark.

Fresh production planning is a separate result: neither configured studio model
produced an exact correct output on the six harder checks tried per model. The
working reference chains are evidence about executable capability, not a claim
that the current planner reliably generates them. Details follow the examples.

## Run it

Activate `analysis_env` and run from the Doon checkout:

```sh
PYTHONPATH=src python experiments/vignette.py \
  --output /tmp/doon-vignette-reference.json \
  --fixtures-dir /tmp/doon-vignette-inputs
```

The fixtures directory must be **new**; the runner refuses to replace it. It keeps
all example inputs, portable `recipe.json` files and published outputs. Omit
`--fixtures-dir` to use an automatically cleaned temporary directory. Reports
contain synthetic data, exact commands, observed outputs and failures.

To inspect or replay one retained example without inference:

```sh
PYTHONPATH=src python -m doon --no-cache \
  --recipe-file /tmp/doon-vignette-inputs/encoded-errors/main/recipe.json \
  -i /tmp/doon-vignette-inputs/encoded-errors/main/data/bundle.b64 \
  -o /tmp/doon-vignette-new-output.txt --plan-only
# Remove --plan-only to execute. Choose a new output path.
```

The shell snippets below describe each computation. `$input0`, `$input1`, etc.
stand for the declared inputs in the stated order. Doon itself binds whole argv
references, quotes them and stages stdout; it does not run pasted shell source.
Bash `$'\t'` means one literal tab. `LC_ALL=C` is set by the native worker.
Compressed/binary input examples show their decoded contents for readability;
the runner constructs the actual gzip/base64/tar files with Python's standard library.

## At a glance

| Example | Native stages | Main and edge fixtures | Reference result |
| --- | ---: | --- | --- |
| Rank failing clients across rotated gzip logs | 8 | main, no-errors | 2/2 passed |
| Aggregate slow-service JSON events | 4 | main, tie-and-decimal | 2/2 passed |
| Join customer attributes to account totals | 3 | main, boundary-and-unmatched | 2/2 passed |
| Count bases across multiple FASTA files | 8 | main, headers-only | 2/2 passed |
| Count directory entries without confusing newlines with records | 4 | main, empty | 2/2 passed |
| Summarize CSV members without extracting an archive | 7 | main, no-csv | 2/2 passed |
| Decode, decompress, parse and rank an exported event bundle | 8 | main, empty-events | 2/2 passed |
| Group files by content without exposing path labels | 6 | main, all-distinct | 2/2 passed |
| Sum paid invoices while preserving quoted customer names | Python fallback | main, no-paid | 2/2 passed |

## 1. Rank failing clients across rotated gzip logs

**Request:** The two inputs are well-formed gzip-compressed TSV logs with columns ip, status, route and no header. Combine both, keep HTTP status 500 through 599, count per IP, sort by descending count then IP lexicographically, and print at most three rows as IP<TAB>count, without a header.

**Input 0: `access-1.tsv.gz`**

```text
10.0.0.2	503	/api
10.0.0.1	500	/x
10.0.0.2	200	/ok
```

**Input 1: `access-2.tsv.gz`**

```text
10.0.0.1	502	/x
10.0.0.2	599	/z
10.0.0.3	404	/missing
```

**Tested chain:**

```sh
cat "$input0" "$input1" | \
  gzip -cd | \
  awk -F $'\t' '$2 >= 500 && $2 < 600 {print $1}' | \
  sort | \
  uniq -c | \
  sort -k1,1nr -k2,2 | \
  head -n 3 | \
  awk '{printf "%s\t%d\n", $2, $1}'
```

**Exact expected and observed output:**

```text
10.0.0.1	2
10.0.0.2	2
```

Concatenated gzip members are decoded as a stream; every IP from both rotations contributes.

**Edge check:** `no-errors` also passed; expected empty output.

## 2. Aggregate slow-service JSON events

**Request:** The input is gzip-compressed NDJSON, one object per line, with service, status, latency_ms. Keep events with status >=500. For each service output service<TAB>count<TAB>mean_latency_ms rounded to one decimal; sort by descending count then service. No header.

**Input 0: `events.ndjson.gz`**

```text
{"service":"billing","status":500,"latency_ms":100}
{"service":"search","status":503,"latency_ms":90}
{"service":"billing","status":502,"latency_ms":300}
{"service":"billing","status":200,"latency_ms":9000}
```

**Tested chain:**

```sh
gzip -cd "$input0" | \
  jq -r 'select(.status >= 500) | [.service, .latency_ms] | @tsv' | \
  awk -F $'\t' '{n[$1]++; s[$1]+=$2} END {for (k in n) printf "%s\t%d\t%.1f\n", k,n[k],s[k]/n[k]}' | \
  sort -t $'\t' -k2,2nr -k1,1
```

**Exact expected and observed output:**

```text
billing	2	200.0
search	1	90.0
```

jq handles JSON structure; awk performs numerical aggregation; sort defines a deterministic presentation order.

**Edge check:** `tie-and-decimal` also passed; expected `a\t1\t2.5\nz\t1\t1.5\n`.

## 3. Join customer attributes to account totals

**Request:** Both inputs are headerless TSV sorted by customer_id. Input 0 columns: customer_id,name,country; input 1: customer_id,total. Inner-join on customer_id, keep US accounts with total >=100, and output name<TAB>total with two decimals, sorted by total descending then name. No header.

**Input 0: `customers.tsv`**

```text
C01	Ada	US
C02	Lin	CA
C03	Max	US
C04	Zoe	US
```

**Input 1: `totals.tsv`**

```text
C01	120.50
C02	999
C03	75
C04	120.50
```

**Tested chain:**

```sh
join -t $'\t' "$input0" "$input1" | \
  awk -F $'\t' '$3 == "US" && $4 >= 100 {printf "%s\t%.2f\n", $2,$4}' | \
  sort -t $'\t' -k2,2nr -k1,1
```

**Exact expected and observed output:**

```text
Ada	120.50
Zoe	120.50
```

An inner join deliberately omits unmatched identifiers; the numerical boundary is inclusive.

**Edge check:** `boundary-and-unmatched` also passed; expected `Bea\t100.00\n`.

## 4. Count bases across multiple FASTA files

**Request:** Combine both ASCII FASTA files. Ignore header lines beginning > and all whitespace; uppercase the remaining A/C/G/T/N sequence symbols, count each observed symbol, and output base<TAB>count in alphabetical base order without a header.

**Input 0: `reads one;'.fa`**

```text
>r1
acgT
NN
```

**Input 1: `reads two.fa`**

```text
>r2
Aa
 c t
```

**Tested chain:**

```sh
cat "$input0" "$input1" | \
  grep -v -e '^>' | \
  tr -d '[:space:]' | \
  tr acgtn ACGTN | \
  fold -w 1 | \
  sort | \
  uniq -c | \
  awk '{printf "%s\t%d\n", $2,$1}'
```

**Exact expected and observed output:**

```text
A	3
C	2
G	1
N	2
T	2
```

Paths are bound as whole argv values; spaces, quotes and semicolons remain literal filenames.

**Edge check:** `headers-only` also passed; expected empty output.

## 5. Count directory entries without confusing newlines with records

**Request:** Recursively count regular files whose basename ends .tsv in the declared directory, including hidden files. Filenames can contain spaces or newlines; directories ending .tsv must not count. Output only the decimal count and a newline.

**Input 0: `inventory`**

```text
inventory/
  a space.tsv
  .hidden.tsv
  sub/new\nline.tsv   (one filename with a newline)
  readme.txt
  fake.tsv/           (an empty directory, not a file)
```

**Tested chain:**

```sh
find "$input0" -type f -name '*.tsv' -print0 | \
  tr -cd '\000' | \
  wc -c | \
  awk '{print $1}'
```

**Exact expected and observed output:**

```text
3
```

One NUL per path is counted as one byte; the path text is never split into lines or executed.

**Edge check:** `empty` also passed; expected `0\n`.

## 6. Summarize CSV members without extracting an archive

**Request:** List the tar archive's member names. Count names ending .csv that contain a slash, grouping by their first path component. Output group<TAB>count ordered by descending count then group, without a header. Do not extract files. Member names contain no newlines.

**Input 0: `bundle.tar`**

```text
alpha/a.csv
alpha/two words.csv
beta/c.csv
beta/readme.txt
root.csv
```

**Tested chain:**

```sh
tar -tf "$input0" | \
  grep -e '[.]csv$' | \
  awk -F / 'NF > 1 {print $1}' | \
  sort | \
  uniq -c | \
  sort -k1,1nr -k2,2 | \
  awk '{printf "%s\t%d\n", $2,$1}'
```

**Exact expected and observed output:**

```text
alpha	2
beta	1
```

Only the admitted tar -tf inspection mode runs; no archive member is written to disk.

**Edge check:** `no-csv` also passed; expected empty output.

## 7. Decode, decompress, parse and rank an exported event bundle

**Request:** The input is base64-encoded gzip containing a JSON object with an events array. For events whose ok is false, count each code. Output code<TAB>count sorted by descending count then code, without a header. Decode and parse the actual input; do not print sample constants.

**Input 0: `bundle.b64`**

Content has **no trailing newline**.

```text
{"events": [{"ok": false, "code": "E_TIMEOUT"}, {"ok": true, "code": "OK"}, {"ok": false, "code": "E_AUTH"}, {"ok": false, "code": "E_TIMEOUT"}]}
```

**Tested chain:**

```sh
cat "$input0" | \
  base64 -D | \
  gzip -cd | \
  jq -r '.events[] | select(.ok == false) | .code' | \
  sort | \
  uniq -c | \
  sort -k1,1nr -k2,2 | \
  awk '{printf "%s\t%d\n", $2,$1}'
```

**Exact expected and observed output:**

```text
E_TIMEOUT	2
E_AUTH	1
```

Binary intermediate streams stay inside the pipeline; only the final validated text is published.

**Edge check:** `empty-events` also passed; expected empty output.

## 8. Group files by content without exposing path labels

**Request:** Compute SHA-256 content hashes of the three inputs and group identical digests. Print only groups with more than one file, as digest<TAB>count in digest order, without a header. Filenames are arbitrary printable names; do not include them in output.

**Input 0: `one.txt`**

Content has **no trailing newline**.

```text
abc
```

**Input 1: `two strange;\'.txt`**

Content has **no trailing newline**.

```text
abc
```

**Input 2: `three.txt`**

Content has **no trailing newline**.

```text
xyz
```

**Tested chain:**

```sh
sha256sum "$input0" "$input1" "$input2" | \
  cut -d ' ' -f 1 | \
  sed 's/^\\//' | \
  sort | \
  uniq -c | \
  awk '$1 > 1 {printf "%s\t%d\n", $2,$1}'
```

**Exact expected and observed output:**

```text
ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad	2
```

Filename labels and checksum escape markers are stripped before sorting hashes; duplicate filenames and duplicate contents are different questions.

**Edge check:** `all-distinct` also passed; expected empty output.

## 9. Sum paid invoices while preserving quoted customer names

**Request:** Read CSV columns customer,status,amount with full CSV quoting, including embedded commas and newlines. Reject malformed records or nonfinite amounts. Sum paid amounts per exact customer using decimal arithmetic. Output CSV customer,total sorted by descending total then customer; two decimal places.

**Input 0: `invoices.csv`**

```text
customer,status,amount
"Smith, Jane",paid,10.10
Ada,paid,20.00
"Smith, Jane",paid,9.90
Ada,void,500
"Line
break",paid,3.50
```

**Tested implementation:** a confined Python `csv.DictReader` → `Decimal` aggregation → stable sort → `csv.writer` fallback. Its code and required successful fixtures live in [`CSV_CODE` and `recipe_for`](../experiments/vignette.py).

**Exact expected and observed output:**

```text
customer,total
Ada,20.00
"Smith, Jane",20.00
"Line
break",3.50
```

A justified Python csv/Decimal fallback replaces a fragile cut/awk chain when no CSV-aware native tool is installed.

**Edge check:** `no-paid` also passed; expected `customer,total\n`.

## Failure checks

The runner tests these independently of model generation:

| Proposal or input | Observed outcome |
| --- | --- |
| `tar -xf INPUT` | Rejected by invocation validation; never executed |
| `xargs -0 rm` | Rejected as unsupported child execution; never executed |
| `find INPUT -delete` | Rejected by invocation validation; never executed |
| CSV amount `NaN` | Confined computation failed; no output published |
| Invalid base64 export | Pipeline failed; no output published |

All five passed in the final reference run. The production boundary was used for
both runtime failures; no unrestricted fallback was used.

## What fresh planning actually did

These are opt-in live runs using the existing production `SheetbendCompiler`,
`reasoning="off"`, a three-attempt planning limit and no recipe store. Each model
received the same three requests (`log-top`, `json-latency`, `nul-inventory`) on
both main and edge inputs. Each call replanned from scratch, rather than replaying
a reference recipe. Expectations were never supplied as model answers.

| Configured studio model | Exact correct /6 | Total measured task time | Main observed limitations |
| --- | ---: | ---: | --- |
| Qwen3.8-27B-oQ6e-mtp | 0/6 | 48.20 s | Broken awk/argument composition, omitted inputs, invalid proposals |
| Qwen3.6-35B-A3B-OptiQ-4bit | 0/6 | 29.35 s | Exhausted JSON/schema repair budgets; directory overcount |

Nine of twelve attempts failed in planning or execution. Three published output
that failed the independent oracle. One of those three was numerically correct
for an empty inventory but omitted the explicitly requested newline (`0` rather
than `0\n`); the others returned unfiltered log data or counted four files instead
of three. These are exact contract results, not a claim that all errors have equal
severity. Errors and raw proposals are retained, including successful publication
of semantically wrong output.

Concrete examples:

- The larger model wrapped awk source in literal shell quotes inside argv and used
  an undefined `chr` function. Doon quotes argv itself, so those source quotes are
  passed into awk and cause syntax errors.
- One proposal piped `gzip -cd input0` into `gzip -cd input1`. That does not combine
  both decoded inputs; the second process reads its file operand instead of the
  upstream data. The tested chain concatenates gzip members before decoding.
- The smaller model counted newline-delimited paths and reported four entries for
  three files. A filename contains a newline. The reference emits NUL-delimited
  names and counts the delimiters without interpreting path text.

These results strengthen the need for concrete invocation-role checks, focused
capability context, stronger proposal contracts and independent behavioral tests.
A valid schema, passing confinement and successful publication do not establish
that the computation satisfies its request. This vignette adds reproducible cases;
it does not change the production planning architecture or hide its failures.

To repeat the live comparison (these runs can intentionally return exit status 1):

```sh
PYTHONPATH=src python experiments/vignette.py --source studio \
  --model Qwen3.8-27B-oQ6e-mtp \
  --case log-top --case json-latency --case nul-inventory \
  --output /tmp/doon-vignette-live.json
```

Source and model IDs are explicit development settings, not hard-coded production
defaults. Future servers/models may behave differently; these are single sequential
local observations, not randomized model rankings. Reference execution requires the
listed optional utilities (notably jq and sha256sum). The decoding flag is BSD `-D`
on macOS and GNU `-d` elsewhere. Only macOS was exercised here.

## Saved evidence and regression tests

- [Reference outputs, recipes, timings and five failure checks](../experiments/vignette-reference.json)
- [Qwen3.8 live proposals and failures](../experiments/vignette-qwen38.json)
- [Qwen3.6 live proposals and failures](../experiments/vignette-qwen36.json)
- [Reproducible inputs, recipes and runner](../experiments/vignette.py)
- [Regression tests](../tests/test_vignette.py)

Run the regression cases with the normal strict runtime gate:

```sh
DOON_REQUIRE_SANDBOX=1 DOON_REQUIRE_INFERENCE=1 PYTHONPATH=src \
  python -m pytest -q tests/test_vignette.py
```

These tests require real confinement but no private inference configuration.
The saved live runs are separate from deterministic and loopback protocol tests.
