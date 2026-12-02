"""Authoritative capability metadata and positive grammars for added native tools.

The legacy expression tools retain their separately documented checks. This catalog
is admission policy, not the OS confinement boundary. Discovery never probes tools.
"""

from dataclasses import dataclass, replace

from .errors import ContractError


@dataclass(frozen=True)
class Capability:
    family: str
    mode: str
    options: tuple[str, ...] = ()
    valued_options: tuple[str, ...] = ()
    notes: str = ""
    statuses: tuple[int, ...] = (0,)
    max_operands: int = 128

    def to_dict(self):
        return {
            "family": self.family,
            "mode": self.mode,
            "options": list(self.options),
            "valued_options": list(self.valued_options),
            "notes": self.notes,
            "statuses": list(self.statuses),
            "max_operands": self.max_operands,
        }

    @property
    def automatic(self):
        return self.mode != "manual"


CATALOG: dict[str, Capability] = {}


def _add(names, family, mode="files", options=(), valued=(), notes="", statuses=(0,), maximum=128):
    for name in names.split():
        CATALOG[name] = Capability(
            family, mode, tuple(options), tuple(valued), notes, statuses, maximum
        )


_add(
    "cat sort uniq cut wc head tail grep sed tr comm join find awk jq mlr printf",
    "legacy",
    "legacy",
    notes="Existing stdout pipeline policy; embedded expressions remain confined.",
)
_add("paste", "text", options=("-s",), valued=("-d",))
_add("rev", "text")
_add("fold", "text", options=("-b", "-s"), valued=("-w",))
_add("fmt", "text", options=("-s",), valued=("-w",))
_add("nl", "text", valued=("-b", "-n", "-s", "-v", "-w"))
_add("expand unexpand", "text", options=("-a",), valued=("-t",))
_add(
    "strings",
    "binary",
    "manual",
    notes="Apple strings invokes developer-tool selection outside current grants. A portable dependency-aware mode is deferred.",
)
_add(
    "diff",
    "comparison",
    options=("-u", "-q", "-b", "-w", "-r"),
    statuses=(0, 1),
    maximum=2,
    notes="Exit 1 reports differences; exit 2 is failure. No external diff helpers.",
)
_add("cmp", "comparison", options=("-l", "-s"), statuses=(0, 1), maximum=2)
_add("ls", "filesystem", options=("-1", "-a", "-A", "-l", "-n", "-R", "-d", "-i"))
_add("du", "filesystem", options=("-a", "-s", "-k", "-h"))
_add(
    "file",
    "filesystem",
    "manual",
    notes="Requires a magic database outside current runtime grants; exact dependency admission is deferred.",
)
_add(
    "readlink realpath",
    "filesystem",
    maximum=1,
    notes="No GNU-only flags; semantics for missing paths differ on BSD and GNU.",
)
_add(
    "tree",
    "filesystem",
    options=("-a", "-d", "-f", "-i", "-n", "--noreport", "-0"),
    valued=("-L",),
    notes="No symlink following, file output, HTML, or external commands; -L is 1..32.",
)
_add("basename", "composition", maximum=2)
_add("dirname", "composition", maximum=1)
_add("cksum", "checksum")
_add(
    "sha256sum md5sum",
    "checksum",
    options=("-b", "-t"),
    notes="Digest generation only, never --check (which introduces indirect input paths).",
)
_add(
    "shasum",
    "checksum",
    "manual",
    notes="Apple shasum is a Perl script whose interpreter is outside the selected executable set. Use sha256sum where installed.",
)
_add(
    "base64",
    "encoding",
    options=("-d", "-D"),
    maximum=0,
    notes="Stdin only: cat INPUT | base64. Decode spelling varies: GNU -d versus BSD -D.",
)
_add("od", "binary", valued=("-A", "-t"))
_add("hexdump", "binary", options=("-C", "-b", "-c", "-d", "-o", "-x"))
_add(
    "iconv",
    "encoding",
    "manual",
    notes="macOS conversion modules are unavailable under current runtime grants. No automatic execution until exact dependencies are supported.",
)
_add(
    "gzip gunzip xz zstd",
    "compression",
    "decompress",
    notes="Only -cd/-dc decompression to stdout, with at most one input; never remove/replace inputs.",
    maximum=1,
)
_add(
    "bzip2",
    "compression",
    "decompress",
    maximum=0,
    notes="Only -cd/-dc from stdin to stdout. Use cat INPUT | bzip2 -cd; direct-file mode fails under current macOS grants.",
)
_add("zcat", "compression", notes="Stdout only; BSD may append .Z. Prefer gzip -cd for gzip data.")
_add(
    "tar",
    "archive",
    "tar",
    notes="Only -tf INPUT archive listing; no extraction, helpers, or file writes.",
)
_add(
    "zipinfo",
    "archive",
    options=("-1", "-l"),
    maximum=1,
    notes="Archive listing only. No extraction.",
)
_add(
    "csvcut",
    "structured",
    valued=("-c",),
    maximum=1,
    notes="CSV-aware column selection; Python runtime dependencies may be unavailable in confinement.",
)
_add("csvsort", "structured", options=("-r",), valued=("-c",), maximum=1)
_add(
    "csvstat",
    "structured",
    options=("--count", "--min", "--max", "--mean"),
    valued=("-c",),
    maximum=1,
)
_add(
    "rg gawk stat xargs yq csvgrep unzip xxd datamash sqlite3 duckdb",
    "manual",
    "manual",
    notes="Known but no automatic invocation grammar yet; inspect manually outside Doon.",
)
CATALOG["xargs"] = Capability(
    "composition",
    "manual",
    notes=(
        "Deferred: requires a structured child argv, NUL-only paths, per-item read-grant checks, "
        "frozen child executables, aggregate byte/item/process limits and explicit empty/failure semantics. "
        "An outer xargs approval must never authorize arbitrary child commands."
    ),
)

# Operand/stream semantics are exposed from this same source to planners and docs.
_LEGACY_NOTES = {
    "cat": "Concatenate input file operands in order, or consume stdin. Stdout only.",
    "sort": "Sort stdin or file operands. No -o, temporary directory or external compressor.",
    "uniq": "Consume stdin or one input file; never supply an output file. -c counts, -d duplicates only.",
    "cut": "Select text fields/characters using -f/-c, -d separator. Not a quoted CSV parser.",
    "wc": "Count stdin or input files; file operands also print labels. Use stdin for a bare count.",
    "head": "Finite prefix of stdin/files; upstream SIGPIPE accepted only for successful early consumers.",
    "tail": "Finite suffix only; no follow mode.",
    "grep": "Pattern via -e then input files, or stdin. Exit 1 is empty success, 2 error.",
    "sed": "Script argument then files or stdin. No in-place mode. Embedded programs remain confined.",
    "tr": "STDIN ONLY: cat INPUT | tr SET1 SET2. Never append a file operand.",
    "comm": "Two already sorted file operands. -12 emits common lines, without indentation.",
    "join": "Two sorted file operands. Whitespace fields by default, not general CSV.",
    "find": "Explicit input directory operand then predicates. Includes hidden files. No exec/delete/file-output actions. Newlines in names invalidate line-count inventories.",
    "awk": "Program then file operands or stdin; -F sets separator, not CSV parsing. No extension/include options. Embedded programs remain confined.",
    "jq": "Filter then files or stdin. Arrays require .[] iteration; -r emits raw strings. Not installed everywhere.",
    "mlr": "CSV-aware verbs. No in-place mode. Optional executable.",
    "printf": "Format string then values, no file reads. All shell metacharacters are literal.",
}
for _name, _note in _LEGACY_NOTES.items():
    CATALOG[_name] = replace(CATALOG[_name], notes=_note)
CATALOG["grep"] = replace(CATALOG["grep"], statuses=(0, 1))

COMMANDS = tuple(name for name, capability in CATALOG.items() if capability.automatic)


def validate_added(command, arguments):
    """Validate an added command both before and after reference binding.

    References are operands, never option values until resolved. Unknown flags,
    combined flags, implicit output operands and invocation wrappers are rejected.
    """
    capability = CATALOG[command]
    if capability.mode == "legacy":
        return
    if not capability.automatic:
        raise ContractError(f"{command}: manual-only capability.")
    args = list(arguments)
    if capability.mode == "decompress":
        if not args or args.pop(0) not in ("-cd", "-dc"):
            raise ContractError(f"{command}: only -cd stdout decompression is supported.")
    elif capability.mode == "tar":
        if len(args) != 2 or args.pop(0) != "-tf":
            raise ContractError("tar: only -tf INPUT archive inspection is supported.")
    operands = 0
    after_separator = False
    index = 0
    while index < len(args):
        value = args[index]
        index += 1
        if not after_separator and value == "--":
            after_separator = True
            continue
        if (
            not after_separator
            and isinstance(value, str)
            and value.startswith("-")
            and value != "-"
        ):
            if value in capability.valued_options:
                if index == len(args):
                    raise ContractError(f"{command}: {value} requires one value.")
                option_value = args[index]
                index += 1
                if isinstance(option_value, str):
                    if option_value.startswith("-"):
                        raise ContractError(f"{command}: invalid option value.")
                    if command == "tree" and (
                        not option_value.isdecimal() or not 1 <= int(option_value) <= 32
                    ):
                        raise ContractError("tree: -L must be between 1 and 32.")
            elif value not in capability.options:
                raise ContractError(
                    f"{command}: option {value!r} is outside the supported stdout mode."
                )
        else:
            operands += 1
    if operands > capability.max_operands:
        raise ContractError(f"{command}: too many operands for the supported stdout mode.")
