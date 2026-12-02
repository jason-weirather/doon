# Command catalog

`doon.catalog.CATALOG` owns capability names, modes, accepted flags for additions,
operand bounds, ordinary successful exit statuses and implementation notes. The
[generated table](tool-catalog-table.md) lists every entry. Run with analysis_env:

```sh
PYTHONPATH=src python experiments/catalog_docs.py --write
PYTHONPATH=src python experiments/catalog_docs.py
```

The public schema enums and table are derived artifacts, not independently edited
allowlists. `load_schema()` also specializes annotated command fields directly from
the catalog. `validate_pipeline`, reference binding and the renderer enforce the
same capability policy. Unknown commands and manual-only entries cannot execute.

## What discovery establishes

`discover_commands()` returns all known tools, including manual-only tools; explicit
lookups remain limited to 32 names. It checks executable locations using absolute
PATH entries, without invoking candidate binaries. Each record distinguishes:

- `known`: the catalog describes the tool.
- `available`: an executable was located, including for a manual-only tool.
- `supported` and `pipeline_allowed`: an automatic invocation mode is implemented.
- `mode` and `capability`: that mode's grammar and implementation notes.
- `features_verified=false`: version, flags and sandbox readiness are unprobed.

Installed does not imply usable in confinement. Python entry points may need masked
site-packages; `file` may need a magic database; `iconv` needs conversion modules.
No installation tree or data directory is granted merely to make a tool work.
Missing dependencies and unsupported platform flags fail without publication. Tool
identity freezing and rechecking still apply. Bash is a trusted runtime, never a
model-selectable command. PATH and configured model IDs remain machine-specific.

## Supported invocation semantics

Added file-mode utilities read stdin or explicit file operands and emit stdout.
Their positive grammar accepts only listed flags as separate arguments, listed
value flags followed by one value, and bounded operands. Combined/long/GNU-only
forms are rejected unless expressly listed. References are checked again after
binding, including references resolving to flags or invalid numeric limits. A `--`
ends option parsing; utilities that lack that spelling may reject it at runtime.
A supported grammar describes admitted calls, not a certification of every version.

Compression tools admit only `-cd`/`-dc` with zero or one file operand (`bzip2` is
stdin-only): decompression
to stdout, never input removal or replacement. `tar` admits only `-tf INPUT` for
member inspection. `zipinfo` lists members. No extraction, creation, overwrite,
external helper, or recursive child invocation mode is added. Checksum tools only
generate digests; checksum-list verification is deferred because it introduces
indirect reads. `base64` consumes stdin in the portable mode: `cat INPUT | base64`;
GNU `-d` and BSD `-D` decoding remain implementation choices.

`diff` and `cmp` status 1 means differences and is successful comparison output;
status 2 remains failure. All other additions require status 0. An exit status does
not establish semantic correctness. Resource limits remain the production sandbox's
CPU, wall time, process, memory, scratch and output controls; these are not per-tool
aggregate guarantees. Utilities may buffer, map large files, recurse deeply or print
sandbox-visible filenames. Choose budgets and output labels deliberately.

The original expression tools retain their existing conservative effect checks,
not a complete positive grammar. In particular awk, sed, jq and Miller programs
remain untrusted; passing structural admission is not proof of their effects or
meaning. They still require OS confinement. No expanded grammar authorizes shell
wrappers, unrestricted execution, writes to inputs, or host administration.

## Tree and xargs

`tree` has an automatic read-only stdout mode, optional `-L` depth from 1 through
32, selected display flags, and explicit input operands. File-output flags, symlink
following, HTML and external-command modes are rejected. It is optional locally;
metadata discovery does not certify a particular version's `-0` support. Default
traversal without `-L` is still subject to the global execution/output budgets.

`xargs` is known and discoverable but manual-only. A safe implementation needs a
new structured child-command object, not a string nested in the outer argv. It
must freeze child executable identities, validate child flags and effects using
the same catalog, require NUL-delimited paths, validate each dynamic operand against
read grants without option injection, and bound total items, argument bytes,
children and total execution time. Empty input must run no child on both BSD and
GNU. Child statuses 1..125, 126/127, signals and xargs-specific 123..125 need explicit
failure semantics; partial output must never publish on failure. Neither `-I` nor
an arbitrary shell child is an acceptable shortcut. These prerequisites are not
implemented, so even an installed xargs cannot be automatically admitted.

## Extending a capability

Add or revise one catalog entry, with input/output forms, operand bounds, effect
limits, implementation differences, ordinary statuses and resource considerations.
For a new grammar family implement its positive parser in `validate_added`; check
before and after binding. Do not infer effect safety from an executable name.
Regenerate the enums/table, add adversarial invocation tests and independently
expected output tests through the production sandbox, and record untested platforms
and unavailable optional utilities. Prefer manual-only until confinement dependencies
or dynamic invocation semantics can be established. Do not silently install tools.
