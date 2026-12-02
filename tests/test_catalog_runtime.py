"""Authored output oracles for installed added modes, through real confinement."""

import bz2
import gzip
import hashlib
import io
import lzma
import os
import tarfile
import zipfile

import pytest

from doon import Sandbox
from doon.command_plan import discover_commands
from doon.errors import DoonError


@pytest.fixture(scope="module")
def boundary():
    sandbox = Sandbox()
    try:
        sandbox.doctor()
    except (DoonError, OSError) as error:
        if os.environ.get("DOON_REQUIRE_SANDBOX") == "1":
            pytest.fail(str(error))
        pytest.skip(str(error))
    return sandbox


@pytest.mark.sandbox
@pytest.mark.parametrize(
    "name",
    [
        "fmt",
        "nl",
        "unexpand",
        "diff",
        "cmp",
        "ls",
        "du",
        "readlink",
        "realpath",
        "tree",
        "dirname",
        "cksum",
        "sha256sum",
        "md5sum",
        "od",
        "hexdump",
        "gzip",
        "gunzip",
        "bzip2",
        "xz",
        "tar",
        "zipinfo",
    ],
)
def test_installed_added_capabilities(boundary, tmp_path, name):
    if not discover_commands([name])[name]["available"]:
        pytest.skip(f"Optional utility {name} not installed")
    path = tmp_path / "source.txt"
    path.write_bytes(b"abc\n")
    other = tmp_path / "other.txt"
    other.write_bytes(b"xyz\n")
    directory = tmp_path / "folder"
    directory.mkdir()
    (directory / "child.txt").write_bytes(b"abc\n")
    args = [name, {"input": 0}]
    inputs = [path]
    expected = None
    contains = None
    if name == "fmt":
        expected = b"abc\n"
    elif name == "nl":
        contains = b"1\tabc\n"
    elif name == "unexpand":
        expected = b"abc\n"
    elif name in {"diff", "cmp"}:
        args += [{"input": 1}]
        inputs.append(other)
        contains = b"1"
    elif name == "ls":
        args = [name, "-1", {"input": 0}]
        inputs = [directory]
        expected = b"child.txt\n"
    elif name == "du":
        args = [name, "-s", {"input": 0}]
        inputs = [directory]
        contains = b"folder"
    elif name == "readlink":
        # A symlink inside an explicitly declared directory, not a new read grant.
        (directory / "link").symlink_to("child.txt")
        inputs = [directory]
        # References cannot interpolate child paths. find readlink is deferred;
        # use the already granted absolute child operand in this authored test.
        args = [name, str(directory / "link")]
        expected = b"child.txt\n"
    elif name == "realpath":
        expected = str(path.resolve()).encode() + b"\n"
    elif name == "tree":
        inputs = [directory]
        args = [name, "-i", "--noreport", "-L", "2", {"input": 0}]
        contains = b"child.txt\n"
    elif name == "dirname":
        expected = str(path.parent).encode() + b"\n"
    elif name == "cksum":
        contains = b" 4 "
    elif name == "sha256sum":
        contains = hashlib.sha256(b"abc\n").hexdigest().encode()
    elif name == "md5sum":
        contains = hashlib.md5(b"abc\n").hexdigest().encode()
    elif name == "od":
        args = [name, "-A", "n", "-t", "x1", {"input": 0}]
        contains = b"61 62 63 0a"
    elif name == "hexdump":
        args = [name, "-C", {"input": 0}]
        contains = b"61 62 63 0a"
    elif name in {"gzip", "gunzip", "bzip2", "xz"}:
        compressed = tmp_path / "source.compressed"
        compressed.write_bytes(
            (bz2.compress if name == "bzip2" else lzma.compress if name == "xz" else gzip.compress)(
                b"abc\n"
            )
        )
        inputs = [compressed]
        args = [name, "-cd", {"input": 0}]
        expected = b"abc\n"
    elif name == "tar":
        archive_path = tmp_path / "data.tar"
        with tarfile.open(archive_path, "w") as archive:
            member = tarfile.TarInfo("hello.txt")
            member.size = 4
            archive.addfile(member, io.BytesIO(b"abc\n"))
        inputs = [archive_path]
        args = [name, "-tf", {"input": 0}]
        expected = b"hello.txt\n"
    elif name == "zipinfo":
        archive_path = tmp_path / "data.zip"
        with zipfile.ZipFile(archive_path, "w") as archive:
            archive.writestr("hello.txt", b"abc\n")
        inputs = [archive_path]
        args = [name, "-1", {"input": 0}]
        expected = b"hello.txt\n"
    pipeline = [{"argv": args}]
    if name == "bzip2":
        pipeline = [{"argv": ["cat", {"input": 0}]}, {"argv": [name, "-cd"]}]
    with boundary.execute_shell(
        pipeline, inputs=inputs, parameters={}, context={}, output_suffix=".bin"
    ) as result:
        actual = result.path.read_bytes()
    if expected is not None:
        # Linux maps inputs to private names; path-printing operations have their own contract.
        if name in {"dirname", "realpath"} and os.sys.platform.startswith("linux"):
            assert actual.startswith(b"/inputs/")
        else:
            assert actual == expected
    elif name == "od":
        assert actual.split() == b"61 62 63 0a".split()
    else:
        assert contains in actual
