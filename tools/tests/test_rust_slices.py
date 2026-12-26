"""Tests for the sizes in rustbuild.slice and agents.slice, and hyperi-build-slice."""

import argparse
import importlib.machinery
import importlib.util
import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROLE = Path(__file__).resolve().parents[2] / "ansible/roles/developer-rust"
RAM = os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE")

PLAYBOOK = """
- hosts: localhost
  gather_facts: false
  vars_files:
    - {role}/defaults/main.yml
    - {role}/vars/main.yml
  tasks:
    - ansible.builtin.template:
        src: "{role}/templates/{{{{ item }}}}.j2"
        dest: "{out}/{{{{ item }}}}"
        mode: "0644"
      loop: [rustbuild.slice, agents.slice]
"""


@pytest.fixture(scope="module")
def tool():
    loader = importlib.machinery.SourceFileLoader(
        "hyperi_build_slice", str(ROLE / "files/hyperi-build-slice")
    )
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


def limits(path):
    """Return the memory and task limits a slice file sets."""
    pairs = (
        line.split("=", 1) for line in path.read_text(encoding="utf-8").splitlines()
    )
    return {
        p[0]: p[1] for p in pairs if p[0] in {"MemoryHigh", "MemoryMax", "TasksMax"}
    }


@pytest.mark.skipif(
    shutil.which("ansible-playbook") is None, reason="needs ansible-playbook"
)
@pytest.mark.parametrize(
    ("ram_mb", "vcpus", "role", "extra", "rust", "agents"),
    [
        pytest.param(
            16384,
            8,
            "local",
            {},
            ("4423M", "5406M"),
            ("2048M", "2048M", "8192"),
            id="converged_small_host_hits_the_agents_floor",
        ),
        pytest.param(
            8192,
            4,
            "local",
            {"agents_memory_high_pct": 80},
            ("3072M", "4096M"),
            ("2048M", "1638M", "4096"),
            id="converged_tiny_host_hits_every_floor",
        ),
        pytest.param(
            128000,
            32,
            "target",
            {},
            ("64000M", "76800M"),
            ("12800M", "12800M", "32768"),
            id="converged_build_target",
        ),
        pytest.param(
            16384,
            4,
            "target",
            {"developer_rust_image_build": True},
            ("50%", "60%"),
            ("10%", "10%", "10%"),
            id="image_for_build_targets",
        ),
        pytest.param(
            8192,
            4,
            "local",
            {"developer_rust_image_build": True},
            ("27%", "33%"),
            ("37%", "37%", "10%"),
            id="image_for_desktops_ignores_the_floors",
        ),
        pytest.param(
            16384,
            4,
            "client",
            {"developer_rust_image_build": True},
            ("27%", "33%"),
            ("37%", "37%", "10%"),
            id="image_for_clients_takes_shares_too",
        ),
        pytest.param(
            16384,
            4,
            "target",
            {"developer_rust_image_build": True, "rust_governor_enabled": False},
            ("50%", "60%"),
            ("70%", "70%", "10%"),
            id="image_without_the_governor_leaves_builds_no_share",
        ),
        pytest.param(
            16384,
            4,
            "local",
            {
                "developer_rust_image_build": True,
                "rust_governor_memory_max_pct": 20,
                "agents_memory_high_pct": 80,
            },
            ("20%", "20%"),
            ("50%", "40%", "10%"),
            id="image_high_never_passes_max",
        ),
    ],
)
def test_slice_limits(tmp_path, ram_mb, vcpus, role, extra, rust, agents):
    playbook = tmp_path / "render.yml"
    playbook.write_text(PLAYBOOK.format(role=ROLE, out=tmp_path), encoding="utf-8")
    variables = {
        "ansible_facts": {"memtotal_mb": ram_mb, "processor_vcpus": vcpus},
        "developer_rust_build_role": role,
        "user_home": str(tmp_path),
        "actual_user_uid": 1000,
        **extra,
    }
    result = subprocess.run(
        ["ansible-playbook", "-i", "localhost,", "-c", "local", str(playbook)]
        + ["-e", json.dumps(variables)],
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr

    assert limits(tmp_path / "rustbuild.slice") == dict(
        zip(("MemoryHigh", "MemoryMax"), rust, strict=True)
    )
    assert limits(tmp_path / "agents.slice") == dict(
        zip(("MemoryMax", "MemoryHigh", "TasksMax"), agents, strict=True)
    )


@pytest.mark.parametrize(
    ("text", "want"),
    [
        pytest.param("8G", 8 * 1024**3, id="gib"),
        pytest.param("6144M", 6 * 1024**3, id="mib"),
        pytest.param("60%", int(RAM * 60 / 100), id="share_of_ram"),
        pytest.param("%", None, id="share_without_a_number"),
        pytest.param("60%G", None, id="share_with_a_unit"),
        pytest.param("", None, id="empty"),
    ],
)
def test_parse_size(tool, text, want):
    if want is None:
        with pytest.raises(argparse.ArgumentTypeError):
            tool.parse_size(text)
    else:
        assert tool.parse_size(text) == want


@pytest.mark.parametrize(
    ("agents_high", "want_high"),
    [
        pytest.param(40, 34, id="high_equals_max"),
        pytest.param(20, 17, id="high_is_half_of_max"),
        pytest.param(None, 34, id="no_high"),
    ],
)
def test_raise_keeps_the_agents_high_share(tool, monkeypatch, agents_high, want_high):
    limits_now = {
        (tool.BUILD, "MemoryMax"): 10 * tool.GIB,
        (tool.AGENTS, "MemoryMax"): 40 * tool.GIB,
        (tool.AGENTS, "MemoryHigh"): agents_high and agents_high * tool.GIB,
        (tool.AGENTS, "MemoryCurrent"): 8 * tool.GIB,
    }
    applied = {}
    monkeypatch.setattr(tool, "live", lambda unit, prop: limits_now[unit, prop])
    monkeypatch.setattr(
        tool,
        "apply",
        lambda unit, high, maximum: applied.update({unit: (high, maximum)}),
    )
    monkeypatch.setattr(tool, "show", lambda: 0)
    assert tool.raise_build(16 * tool.GIB) == 0
    assert applied[tool.AGENTS] == (want_high * tool.GIB, 34 * tool.GIB)


def test_converged_reads_a_share_from_the_unit_file(tool, tmp_path, monkeypatch):
    """`reset` puts a mule back to the share its image set."""
    (tmp_path / tool.BUILD).write_text("[Slice]\nMemoryMax=60%\n", encoding="utf-8")
    monkeypatch.setattr(tool, "UNIT_DIR", tmp_path)
    assert tool.converged(tool.BUILD, "MemoryMax") == int(RAM * 60 / 100)
