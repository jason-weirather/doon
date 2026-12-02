"""Independent reference outputs and actual confinement; no private model configuration."""

import os
from pathlib import Path
import runpy

import pytest

from doon import Sandbox
from doon.errors import DoonError


VIGNETTE = runpy.run_path(str(Path(__file__).parents[1] / "experiments/vignette.py"))
EXAMPLES = VIGNETTE["examples"]()


@pytest.fixture(scope="module")
def boundary():
    try:
        Sandbox().doctor()
    except (DoonError, OSError) as error:
        if os.environ.get("DOON_REQUIRE_SANDBOX") == "1":
            pytest.fail(str(error))
        pytest.skip(str(error))


@pytest.mark.parametrize("example", EXAMPLES, ids=lambda example: example.name)
def test_vignette_plans_have_explicit_admitted_contracts(example):
    recipe = VIGNETTE["recipe_for"](example)
    assert len(recipe.to_dict()["inputs"]) == len(example.inputs)
    assert all(fixture.expected is not None for fixture in example.fixtures)


@pytest.mark.sandbox
@pytest.mark.parametrize(
    "example,fixture",
    [(item, fixture) for item in EXAMPLES for fixture in item.fixtures],
    ids=[
        item.name + "-" + fixture.name for item in EXAMPLES for fixture in item.fixtures
    ],
)
def test_vignette_reference_results(example, fixture, tmp_path, boundary):
    row = VIGNETTE["run_example"](example, fixture, tmp_path)
    assert row["ok"], row
    assert row["published"] and row["inputs_unchanged"]
    assert row["backend"] in {"macos-seatbelt", "bubblewrap-seccomp"}


@pytest.mark.sandbox
def test_vignette_failures_never_publish(tmp_path, boundary):
    rows = VIGNETTE["guardrails"](tmp_path)
    assert len(rows) == 5
    assert all(row["ok"] for row in rows), rows
