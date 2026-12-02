"""Independently authored admission and real confined output checks for added tools."""

import io
import json
import runpy
from pathlib import Path

import pytest

from doon import Engine, Plan, Recipe, Request
from doon.catalog import CATALOG, COMMANDS
from doon.command_plan import discover_commands, validate_pipeline, resolve_pipeline
from doon.compiler import _materialize_shell_proposal
from doon.errors import ContractError


@pytest.mark.parametrize("name", COMMANDS)
def test_every_automatic_mode_has_a_positive_grammar(name):
    capability = CATALOG[name]
    if capability.mode == "legacy":
        return
    args = (
        ["-cd"]
        if capability.mode == "decompress"
        else ["-tf", {"input": 0}]
        if capability.mode == "tar"
        else []
    )
    validate_pipeline([{"argv": [name, *args]}], 1, {})
    with pytest.raises(ContractError):
        validate_pipeline([{"argv": [name, "--doon-unknown-side-effect"]}], 1, {})
    json.dumps(discover_commands([name]))


@pytest.mark.parametrize("name", [n for n in CATALOG if n not in COMMANDS])
def test_manual_is_discoverable_but_never_automatically_admitted(name):
    found = discover_commands([name])[name]
    assert found["known"] and not found["pipeline_allowed"] and found["mode"] == "manual"
    with pytest.raises(ContractError):
        validate_pipeline([{"argv": [name]}], 1, {})


@pytest.mark.parametrize(
    "argv",
    [
        ["gzip", "input.gz"],
        ["gzip", "-d", "input.gz"],
        ["gzip", "-cd", "a", "b"],
        ["xz", "-cd", "--files=hidden"],
        ["tar", "-xf", "archive"],
        ["tar", "-tf", "archive", "--checkpoint-action=exec=bad"],
        ["tree", "-o", "output"],
        ["tree", "-L", "0"],
        ["tree", "-L", "33"],
        ["tree", "-l"],
        ["shasum", "-c", "checksums"],
        ["shasum", "-a", "999"],
        ["base64", "-o", "output"],
        ["iconv", "-o", "output"],
        ["diff", "--output=elsewhere"],
        ["basename", "a", "b", "c"],
        ["zipinfo", "a", "b"],
        ["xargs", "-0", "rm"],
    ],
)
def test_effects_wrappers_and_unsupported_modes_are_rejected(argv):
    with pytest.raises(ContractError):
        validate_pipeline([{"argv": argv}], 1, {})


def test_dynamic_options_cannot_bypass_catalog():
    with pytest.raises(ContractError):
        resolve_pipeline(
            [{"argv": ["tree", {"param": "flag"}]}],
            [],
            {"flag": "-o"},
            {},
            {"tree": {"available": True, "path": "/usr/bin/tree"}},
        )
    with pytest.raises(ContractError):
        resolve_pipeline(
            [{"argv": ["tree", "-L", {"param": "depth"}]}],
            [],
            {"depth": 99},
            {},
            {"tree": {"available": True, "path": "/usr/bin/tree"}},
        )


def test_expanded_default_discovery_keeps_explicit_lookup_bound():
    assert len(CATALOG) == len(discover_commands()) > 32
    assert "tree" in COMMANDS and "xargs" not in COMMANDS
    assert all(CATALOG[name].automatic for name in COMMANDS)
    with pytest.raises(ContractError):
        discover_commands(["cat"] * 33)


def test_experimental_case_contracts_and_independent_expectations():
    from sheetbend.tasks import validate_task

    namespace = runpy.run_path(str(Path(__file__).parents[1] / "experiments/system_one.py"))
    validate_task(namespace["proposal_task"]({"catalog": discover_commands()}))
    validate_task(namespace["review_task"]({}, {"pipeline": []}))
    assert namespace["equivalent"](b" 3\n", {"expected": "3", "comparison": "integer"})
    assert not namespace["equivalent"](b"1 a\n", {"expected": "a\n"})


@pytest.mark.sandbox
@pytest.mark.parametrize(
    "command,args,source,expected",
    [
        ("rev", [], "abc\n", b"cba\n"),
        ("paste", ["-s", "-d", ","], "a\nb\n", b"a,b\n"),
        ("fold", ["-w", "2"], "abcd\n", b"ab\ncd\n"),
        ("expand", ["-t", "4"], "a\tb\n", b"a   b\n"),
        ("base64", ["-d"], "YWJj", b"abc"),
        ("basename", [], "", None),
    ],
)
def test_added_tools_execute_only_through_production_confinement(
    tmp_path, command, args, source, expected
):
    # Reuse the strict fixture from test_shell_sandbox via an explicit doctor here.
    import os
    from doon import Sandbox
    from doon.errors import DoonError

    sandbox = Sandbox()
    try:
        sandbox.doctor()
    except (DoonError, OSError) as error:
        if os.environ.get("DOON_REQUIRE_SANDBOX") == "1":
            pytest.fail(str(error))
        pytest.skip(str(error))
    if not discover_commands([command])[command]["available"]:
        pytest.skip(f"{command} is optional and not installed")
    path = tmp_path / "a strange;name.txt"
    path.write_text(source)
    request = Request.bind("authored test", input_paths=[path], output_path="-")
    proposal = {
        "kind": "shell",
        "pipeline": [{"argv": [command, *args, {"input": 0}]}],
        "output": {"format": "text"},
    }
    if command == "base64":
        proposal["pipeline"] = [{"argv": ["cat", {"input": 0}]}, {"argv": [command, *args]}]
    recipe = Recipe(_materialize_shell_proposal(proposal, request))
    output = io.BytesIO()
    Engine(sandbox=sandbox, store=None).execute(Plan.bind(request, recipe), stdout=output)
    assert output.getvalue() == (expected if expected is not None else path.name.encode() + b"\n")


def test_derived_schema_enums_and_catalog_table_are_current():
    namespace = runpy.run_path(str(Path(__file__).parents[1] / "experiments/catalog_docs.py"))
    for path, expected in namespace["generated_files"]():
        assert path.read_text() == expected, str(path)
