# Working on Doon

Doon translates natural-language requests into ordinary command-line computations.
The goal is a fast, useful CLI and reusable Python library, not a general-purpose
shell agent. Grow its knowledge of tools rather than a collection of generated
scripts. Prefer simple, maintainable implementations over speculative abstractions.

## Local development resources

On the owner's development machine, the Mamba environment `analysis_env` already
has a working Sheetbend installation and a configured inference source named
`studio`. Use these resources freely for Doon development, experiments, debugging,
tests, and benchmarks. Real local inference is encouraged, not just mocked calls.

Activate the environment or use `mamba run -n analysis_env` for each command:

```bash
mamba run -n analysis_env python -c 'import sys, sheetbend; print(sys.executable, sheetbend.__version__, sheetbend.__file__)'
mamba run -n analysis_env sheetbend --help
mamba run -n analysis_env sheetbend check --help
```

Verify the imported Doon checkout and Sheetbend version before testing. The
current dependency range targets Sheetbend 0.8 and its portable task API. Do not
downgrade or replace the working Sheetbend installation to satisfy a stale pin. For initial source-tree
checks, use `PYTHONPATH=src python -m doon` from the activated environment.
Avoid unrelated dependency/configuration changes, new model downloads, and system
package installation without approval. Keep credentials and private data out of
prompts, logs, fixtures, and commits. Use synthetic data for live-model tests.

## Sheetbend and System One

Use Sheetbend's configuration, source selection, reasoning controls, and public
APIs rather than creating a second provider client. Inspect the installed API and
its `docs/system-one.md` in the Sheetbend checkout if available. A small smoke
probe for the portable task interface (introduced in Sheetbend 0.8):

```python
from sheetbend import Registry

source = Registry.from_file().source("studio", allowed_scopes=("local",))
task = {
    "schema_version": 1,
    "state": {"request": "Sort lines and remove duplicates."},
    "questions": {
        "operation": {
            "type": "choice",
            "instructions": "Choose the requested operation.",
            "criteria": ["sort_unique", "count", "filter"],
        },
    },
}
result = source.system_one(task, application="doon", tool="probe")
print(result["answers"]["operation"]["value"])
```

Discover actual configured model IDs and capabilities; the example uses the source's
default. Select a suitable model explicitly when needed. Native System One supports
`predicate`, `choice`, and `score`; structured chat also supports `rank`, `extract`,
and `compose`. Use `compose` with a compact JSON Schema to propose a computation.
Native tasks can use `implementation="native"` only with a compatible model, with
no chat reasoning argument. For `implementation="json_schema"`, request
`reasoning="off"` when supported and compare with other reasoning settings when
useful. A System One task is not necessarily a native or non-thinking request.
Use `source.evaluate_system_one` and task/case validation helpers where appropriate.
Questions in one task share state; dependent decisions require explicit new calls.

Do not force the entire job into one inference call. Explore bounded stages for
intent, tool selection, composition, semantic review, test-case design, and repair.
Use deterministic checks wherever possible. Additional model calls should have a
clear purpose; compare correctness, call count, and end-to-end latency. Keep model
roles configurable, with finite call/time budgets and no silent transport retries
or privacy-scope fallback. `studio` is a development resource, not a hard-coded
production default. Model calls belong in the coordinator, never confined workers.

## Catalog and experiments

`src/doon/catalog.py` is authoritative. Regenerate derived public enums and the
capability table with `PYTHONPATH=src python experiments/catalog_docs.py --write`;
check them without `--write`. Known/installed/manual-only are separate states.
See `docs/tool-catalog.md` and `docs/system-one-assessment.md` before extending
modes or choosing a production intelligence workflow. Live experiment runners in
`experiments/` use synthetic inputs, fresh proposals, no recipe store and the actual
production confinement path. They are opt-in and separate from ordinary pytest.

## Product direction and boundaries

- Expand the command catalog substantially, including common Unix and structured
  data tools. Distinguish known, installed, supported, and manual-only capabilities.
  Describe argument roles, input/output forms, platform differences, effects, and
  exit statuses in a common source of truth. Validate actual invocations, not just
  executable names. Give `tree`, controlled `xargs` fan-out, and format-aware tools
  particular attention; child commands and dynamic operands need the same policy.
- Prefer a transient validated plan. Recipe persistence, semantic lookup, and RAG
  are deferred; they must not be prerequisites for ordinary use. The current CLI
  still caches by default: use `--no-cache` for development and fresh inference
  experiments until the workflow changes. Existing recipe code is not a design
  commitment, but do not delete users' saved state as part of a redesign.
- Never overwrite by default. `--overwrite` permits replacing exactly the declared
  regular output file; `--modify` permits staged replacement of the exact input
  also declared as output. Directory inputs are read grants, not write grants.
  No blanket directory replacement, destructive operations, recursive permission
  changes, raw-device writes, or general host administration. Unsupported effects
  require a clear non-success result and, where appropriate, a safe inspection
  command and a manual handoff with established targets and explicit limitations.
- Model judgments are advisory, not authority. Deterministic policy must validate
  the concrete bound plan before running it. Keep OS confinement, bounded resources,
  staged output, and trusted publication. No unrestricted fallback or worker
  networking. Review `docs/security.md` before changing execution boundaries.
  Do not confuse Codex's own sandbox restrictions with failures in Doon's sandbox;
  use the normal approval mechanism for necessary local integration tests.

## Engineering and verification

Keep the CLI thin, library stages independently usable, JSON contracts in schemas,
and the version authored only in `pyproject.toml`. Preserve unrelated changes.
Keep stdout for task output; diagnostics and handoffs go to stderr. Preserve a
non-executing inspection path (`--plan-only` / `--dry-run` or its successor).

For code changes, run relevant tests, `ruff check .`, and a wheel build. Use
`doon --doctor` and the strict gates when exercising the actual runtime:

```bash
DOON_REQUIRE_SANDBOX=1 DOON_REQUIRE_INFERENCE=1 python -m pytest
```

Ordinary tests must not depend on private local configuration. Keep deterministic,
loopback-protocol, actual confinement, and opt-in live-model evidence distinct.
Use independently authored expected outputs, adversarial proposals, and synthetic
files; generated tests and model reviews are not proofs of correctness or security.
Report failures/skips and measurements honestly. Do not weaken gates to pass tests.
Update public docs and these instructions when decisions change; keep task-specific
plans and experimental results out of this file.
