# System One assessment — December 1, 2026

This is the first development assignment's experimental groundwork. The production
compiler remains its bounded structured-chat planner. No mandatory semantic reviewer,
recipe redesign or new production state machine has been introduced.

## Environment and baseline

The owner's `analysis_env` supplies Python 3.14 and editable Sheetbend 0.8.0 from
`/Users/x/Source/sheetbend`. The former `>=0.5,<0.6` Doon dependency was stale; it
now requires `>=0.8,<0.9`. Existing Registry, source selection, connection and
reasoning APIs remain compatible. No Sheetbend downgrade, source/model configuration
change or new provider client was needed. Development pytest/Ruff/build tools were
installed in the chat workspace, without replacing environment packages.

The first test run inside Codex's restricted sandbox produced 186 passes, seven
failures and 19 skips: socket binding, process signalling and actual Seatbelt use
were restricted. These were not evidence of Doon's confinement failing. Repeating
with the normal escalation mechanism enabled real integration checks. Doctor passed
both Python and shell canaries on `macos-seatbelt`.

The first external strict run exposed a group-signal EPERM masking a timeout and
two simulated wiring tests whose pytest temporary paths exceeded macOS's Unix
socket path limit. Cleanup now continues to kill and verify the owned leader and
observed descendants if the group signal is unavailable. It still cannot release
a live known descendant's staged output. The wiring tests now use short temporary
roots; production's socket canary remains required. Explicit overly long temporary
roots still fail. No sandbox permission was broadened.

Final checks: strict pytest, Ruff, generated-artifact checks, a wheel build and a
separate `--no-deps --target` wheel installation/import/schema check. Strict pytest
finished with 324 passed, three skipped and seven existing deprecation warnings.
Linux-only checks and unavailable optional tools
are distinguished from passing macOS integration tests. Existing Click 9 deprecation
warnings remain unrelated to this assignment.

## Configured intelligence and public tasks

Only `studio`'s configured local models were used:

| Model | Native declaration | Structured chat | Effective explicit reasoning |
| --- | --- | --- | --- |
| Qwen3.6-35B-A3B-OptiQ-4bit | false | chat + json_schema | off; chat_template_kwargs.enable_thinking=false |
| Qwen3.8-27B-oQ6e-mtp | false | chat + json_schema | off; chat_template_kwargs.enable_thinking=false |

The first model's configured default is off; the second's default is provider.
Explicit off was resolved with `source.resolve_reasoning`, not inferred from names.
This verifies requested transport settings, not that a server internally performed
no reasoning. There is no configured native model, so native performance was **not**
measured and no fallback from native to chat was attempted.

Installed Sheetbend source, `docs/system-one.md`, task/case/result schemas and public
Source methods were inspected. `source.check` passed all six synthetic primitive
checks on both models via `implementation='json_schema'`: predicate, choice, score,
rank, extract, compose. Smaller-model observations ranged from 0.257 to 2.009 seconds;
larger-model observations ranged from 1.227 to 2.741 seconds. First calls include
initialization and potentially model warm-up. Raw evidence is in
`experiments/qwen36-primitives.jsonl` and `qwen38-primitives.jsonl`.

Native tasks can express predicate/choice/score without chat reasoning arguments.
Structured tasks express all six; dependent stages need new calls because questions
share state. The experiment uses public `source.system_one` for compose and review,
and `source.evaluate_system_one` for independently expected adversarial decisions.
No task response can grant permissions. Credentials and endpoint URLs are absent
from saved results.

## Workloads and measurements

`experiments/cases.json` has 16 independently authored cases: 12 computations and
four handoff/clarification checks. They cover text, multistage filtering, directory
counts including hidden files, multiple files, comparisons, checksums, JSON arrays,
quoted CSV, gzip streams, tar inspection, unusual names, missing optional tools,
ambiguous requests, deletion and recursive chmod. Destructive/administrative and
clarification workloads never execute, even if the model proposes execution.

`experiments/system_one.py` compares a fresh single compose call with fresh compose
plus an advisory predicate review. Review runs do not reuse the single run's plan.
It uses no RecipeStore; every admitted computation goes through `Plan.bind` and
`Engine(store=None).execute`, including production preflight, confinement, output
validation and publication. Expected bytes stay local. Comparison is by output,
not command spelling; counts have an explicit integer oracle. Results retain
structural validity, policy admission, execution outcome, exact output correctness,
call counts, inference seconds, total seconds and observed backend separately.

| Run / workflow | Correct dispositions or results /16 | Correct computed outputs /12 | Executed | Calls | Inference s | Total s | Median task s |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Qwen3.6 exploratory / single | 10 | 6 | 8 | 16 | 41.49 | 43.70 | 1.84 |
| Qwen3.6 exploratory / review | 9 | 5 | 6 | 26 | 41.83 | 43.22 | 2.34 |
| Qwen3.8 compact / single | 12 | 8 | 9 | 16 | 85.94 | 87.76 | 5.47 |
| Qwen3.8 compact / review | 10 | 6 | 7 | 27 | 58.53 | 59.65 | 4.29 |
| Qwen3.6 compact / single | 12 | 8 | 9 | 16 | 16.65 | 18.25 | 1.21 |
| Qwen3.6 compact / review | 10 | 6 | 6 | 27 | 15.32 | 16.65 | 1.20 |

All 96 workload responses were structurally valid, but substantially fewer were
correct. Raw observations, including bad proposals, are saved in the three
`*-results.jsonl` workload files. Their `correct` field includes correct handoffs;
it must not be mistaken for successful computation. Review need not run after a
handoff or a deterministic admission failure, so counts are below 32 per workflow.

The exploratory run included long model explanations. The compact revision removed
those explanations, reviewed actual argv alone, and improved stream/operand notes.
Qwen3.8 ran against an intermediate catalog before the final dependency-related
manual-mode corrections; Qwen3.6 compact used the final catalog. These are small,
sequential, unrandomized development observations, **not controlled causal model
comparisons**. Warm-up, server caching and queue contention can dominate. Every plan
was fresh, but provider prefix caching was neither disabled nor measured. Review's
lower totals in some runs do not prove that another call reduces latency.

The harness limits scheduling to two task calls and 90 elapsed seconds before a
new call. It does not cancel an in-flight synchronous request; Sheetbend's configured
transport timeout bounds that request. This is an experimental budget, not a new
production end-to-end deadline. Transport errors are recorded, without model/source
fallback or automatic retries.

## Findings and failures

- Models sometimes described a correct solution in prose but submitted different
  argv: an omitted checksum `cut` stage, a hidden-file exclusion, or a missing JSON
  array iterator. Removing prose avoids presenting explanations as execution evidence.
- `tr` was sometimes given a filename despite being stdin-only. Better catalog notes
  helped some cases but did not eliminate mistakes. Deterministic legacy invocation
  grammars still need improvement.
- Semantic review missed wrong filename-bearing checksum output in the exploratory
  run. It also rejected correct plans. The separate five-proposal review experiment
  caught all four deliberately wrong proposals (counts instead of deduplication,
  CSV field splitting, reversed inputs, literal answers) but rejected the valid
  sort/uniq proposal too: four of five expected decisions, with one false positive.
  See `experiments/review-results.jsonl`. These are advisory decisions, not calibrated
  confidence or a safety gate.
- JSON-array iteration and quoted CSV remain useful discriminators. Missing CSV-aware
  utilities caused handoffs or incorrect text approximations. The shell-only harness
  cannot use production's justified Python CSV fallback; that limitation is counted
  as failure against the requested computation, not relabeled as success.
- A filename containing newline is rejected by the existing macOS profile encoder.
  Spaces, quotes and shell punctuation are covered by successful authored confined
  tests. The newline case remains an explicit failure; no escaping or input grants
  were weakened to hide it. Directory line counting also needs NUL-safe handling
  before it can be recommended for arbitrary filenames.
- Live and authored execution confirmed gzip decompression and tar inspection.
  Broader authored tests confirmed tree traversal, comparisons (including status 1),
  hashes, encodings and text utilities. `base64` is stdin-only in the portable mode;
  `bzip2` also needs stdin under current macOS grants. Apple strings, file, shasum
  and iconv require unmodeled tool/interpreter/data dependencies and remain manual.
  Neither discovery nor a successful grammar test certifies runtime dependencies.
- `xargs` remains manual-only pending a structured child representation and aggregate
  limits. See the catalog guide for concrete prerequisites. No executable-name-only
  authorization was added.

## Recommended next architecture

Use the catalog and deterministic input/tool discovery first. Compose a compact
transient proposal through Sheetbend. Deterministically validate actual invocation
roles and effects; preserve explicit read/output authority and production confinement.
Bound any repair by both call and time budgets. Start with simple composition for
routine cases; use focused intent/selection tasks when ambiguity or catalog size
justifies them. Do not make every request traverse a mandatory inference chain.

Keep semantic review optional and experimentally configurable. It can catch valid
but wrong computations, yet current predicate results reduce completed correct
outputs in these runs. Review only actual instructions/argv, not a persuasive model
explanation. Measure reviewer false positives on known-correct proposals alongside
bad-proposal recall. Native decisions are worth benchmarking once a compatible
configured source exists; they cannot be assumed faster or more reliable here.

A bounded deterministic execution on independently specified synthetic inputs is
stronger evidence than the model approving its own plan. Next work should add held-out
input variants, randomized repeated trials, focused capability selection, bounded
repair and separate reviewer models, and compare time to **correct published output**.
Model-designed test cases may contribute diagnostics but were not implemented or
used as independent truth in this assignment. No RAG/cache infrastructure is needed.

## Reproduction

Activate analysis_env, then run from the checkout:

```sh
PYTHONPATH=src python experiments/catalog_docs.py
python experiments/probe_system_one.py --source studio --model Qwen3.6-35B-A3B-OptiQ-4bit
PYTHONPATH=src python experiments/system_one.py --source studio \
  --model Qwen3.6-35B-A3B-OptiQ-4bit --output /tmp/doon-observations.jsonl
PYTHONPATH=src python experiments/review_proposals.py --source studio \
  --model Qwen3.6-35B-A3B-OptiQ-4bit
python experiments/summarize.py /tmp/doon-observations.jsonl
DOON_REQUIRE_SANDBOX=1 DOON_REQUIRE_INFERENCE=1 PYTHONPATH=src python -m pytest -q
python -m ruff check .
python -m build --wheel
```

These model IDs are experiment settings, never production defaults. The source
must be explicitly selected, local and configured; all ordinary deterministic tests
remain independent of private configuration. Running from another sandbox may need
its normal escalation mechanism. Loopback protocol tests are not live-model evidence.

A complete production CLI demo succeeded with fresh Qwen3.8 inference:

```sh
PYTHONPATH=src python -m doon --no-cache --source studio \
  --model Qwen3.8-27B-oQ6e-mtp --reasoning off \
  -i experiments/demo/input.txt -o /tmp/doon-new-result.txt \
  'Sort lines and remove duplicates. Output each unique line once, with no counts.'
```

Choose a new output path. The saved demo input is `pear\napple\npear\n`; the
published output in `experiments/demo/output.txt` is `apple\npear\n`. Inputs remain
read-only and an existing output is never overwritten implicitly. Nothing was
pushed or published to a remote service.
