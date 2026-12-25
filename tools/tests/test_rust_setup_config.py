"""Tests for the linker section hyperi-rust-setup writes to the Cargo config."""

import importlib.machinery
import importlib.util
import tomllib
from pathlib import Path

import pytest

SCRIPT = (
    Path(__file__).resolve().parents[2]
    / "ansible/roles/developer-rust/files/hyperi-rust-setup"
)


@pytest.fixture(scope="module")
def setup():
    loader = importlib.machinery.SourceFileLoader("hyperi_rust_setup", str(SCRIPT))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


@pytest.mark.parametrize(
    ("tools", "configured"),
    [
        (("clang", "ld.mold", "mold"), True),
        # The linker drivers look for ld.mold, so mold without it breaks every build.
        (("clang", "mold"), False),
        (("ld.mold", "mold"), False),
    ],
)
def test_mold_is_named_and_only_where_the_drivers_find_it(
    setup, monkeypatch, tmp_path, tools, configured
):
    for name in tools:
        (tmp_path / name).write_text("#!/bin/sh\n", encoding="utf-8")
        (tmp_path / name).chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path))
    monkeypatch.setattr(setup, "target_triple", lambda: "aarch64-unknown-linux-gnu")
    text, _ = setup.build_config(
        "debian", setup.Reporter(), build_dir=None, carried=setup.Carried("", "")
    )
    target = tomllib.loads(text).get("target", {})
    assert bool(target) is configured
    if configured:
        section = target["aarch64-unknown-linux-gnu"]
        assert section["linker"] == str(tmp_path / "clang")
        assert section["rustflags"] == ["-C", "link-arg=-fuse-ld=mold"]


@pytest.mark.parametrize(
    ("tools", "message"),
    [
        (("clang", "ld.mold"), "already present: mold, clang"),
        (("clang", "mold"), "[check] would install: mold"),
    ],
)
def test_the_mold_package_is_missing_without_ld_mold(
    setup, monkeypatch, capsys, tools, message
):
    monkeypatch.setattr(
        setup, "packaged_tool", lambda name: name if name in tools else None
    )
    setup.install_packages("debian", dry_run=True, rep=setup.Reporter())
    assert message in capsys.readouterr().out


def test_verify_reports_a_mold_without_ld_mold(setup, monkeypatch, capsys, tmp_path):
    for name in ("clang", "mold"):
        (tmp_path / name).write_text("#!/bin/sh\necho 1.0\n", encoding="utf-8")
        (tmp_path / name).chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path))
    monkeypatch.setenv("CARGO_HOME", str(tmp_path / "cargo"))
    monkeypatch.setattr(setup, "shell_env_file", lambda family: tmp_path / "none.sh")
    setup.verify("debian", setup.Reporter())
    output = capsys.readouterr()
    assert "ld.mold: not on PATH" in output.out + output.err
