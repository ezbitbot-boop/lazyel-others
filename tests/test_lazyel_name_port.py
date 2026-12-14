"""이름 이식 시험 — lazyothers에서 lazyel-others로 (0.6.0).

문서는 Lazyel, 명령·패키지·매니페스트는 소문자 lazyel. 옛 명령 lazyothers와 옛 환경변수
LO_PYTHON은 0.6 한 버전 동안 stderr로 새 이름을 알린 뒤 같은 일을 한다.
"""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
BIN = ROOT / "bin"
NEW, OLD = "lazyel-others", "lazyothers"

SKIP_DIRS = {".git", ".venv", "venv", "__pycache__", ".pytest_cache", "node_modules", ".lazyel-others"}
TEXT_SUFFIXES = {".py", ".mjs", ".js", ".md", ".json", ".yml", ".yaml", ".txt", ".sh", ".ps1", ".cmd", ""}
# 옛 이름을 적어도 되는 곳: 옮기는 법을 설명하거나(README, CHANGELOG), 옛 이름 그 자체인 별칭과
# 별칭을 등록하는 패키지 파일, 옛 폴더가 남았는지 보는 설치 스크립트와 doctor, 그리고 이 시험.
EXPLAINS = {
    ROOT / "README.md",
    ROOT / "CHANGELOG.md",
    BIN / OLD,
    BIN / f"{OLD}.cmd",
    BIN / f"{OLD}.ps1",
    ROOT / "package.json",
    ROOT / "package-lock.json",
    ROOT / "install.sh",
    ROOT / "install.ps1",
    ROOT / "scripts" / "lazyel_doctor.py",  # 옛 폴더가 옆에 남았는지 본다
    Path(__file__).resolve(),
}

posix_only = pytest.mark.skipif(os.name == "nt", reason="POSIX sh 래퍼 시험")


def _our_text_files():
    for base, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for name in files:
            path = Path(base, name)
            if path.suffix in TEXT_SUFFIXES and path.stat().st_size < 2_000_000:
                try:
                    path.read_text(encoding="utf-8")
                except UnicodeDecodeError:
                    continue
                yield path


def _json(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def _run(*argv, env=None, cwd=None):
    base = {k: v for k, v in os.environ.items() if k not in ("LO_PYTHON", "LAZYEL_OTHERS_PYTHON")}
    return subprocess.run(
        [str(a) for a in argv], capture_output=True, text=True, encoding="utf-8",
        cwd=cwd or ROOT, env=dict(base, **(env or {})), timeout=60,
    )


@pytest.fixture()
def fake_python(tmp_path):
    """인자를 그대로 찍는 가짜 인터프리터. 래퍼가 무엇을 부르는지만 본다."""
    path = tmp_path / "fakepy"
    path.write_text('#!/bin/sh\nprintf "FAKEPY %s\\n" "$*"\n', encoding="utf-8")
    path.chmod(0o755)
    return path


# ── 표기 ────────────────────────────────────────────────────────────

def test_brand_is_spelled_lazyel_everywhere():
    # 대문자 꼴은 계약이 허용한 환경변수 접두사(LAZYEL_…)뿐이다.
    wrong = re.compile("Lazy" + "El|LAZY" + "EL(?!_)")
    hits = [
        f"{path.relative_to(ROOT)}:{n}"
        for path in _our_text_files()
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        if wrong.search(line)
    ]
    assert hits == []


def test_old_name_survives_only_where_the_move_is_explained():
    hits = [
        f"{path.relative_to(ROOT)}:{n}"
        for path in _our_text_files() if path not in EXPLAINS
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        if re.search(OLD, line, re.I)
    ]
    assert hits == []
    assert not re.search("Lazy" + "Others", (ROOT / "README.md").read_text(encoding="utf-8"))


def test_manifests_carry_the_new_name_and_one_version():
    plugin, package, lock = _json("plugin.json"), _json("package.json"), _json("package-lock.json")
    assert plugin["name"] == package["name"] == lock["name"] == lock["packages"][""]["name"] == NEW
    assert plugin["version"] == package["version"] == lock["version"] == lock["packages"][""]["version"]
    assert plugin["displayName"] == "Lazyel Others"
    assert package["private"] is True  # 레지스트리 등록을 막는다
    assert package["bin"] == {NEW: f"bin/{NEW}", OLD: f"bin/{OLD}"}
    assert lock["packages"][""]["bin"] == package["bin"]
    # 특정 모델을 고정하지 않는다.
    blob = json.dumps(plugin, ensure_ascii=False)
    assert not re.search(r"gemini[- ]\d|claude|opus|sonnet|gpt-", blob, re.I)


def test_hook_status_lines_use_the_new_display_name():
    hooks = (ROOT / "hooks.json").read_text(encoding="utf-8")
    messages = re.findall(r'"statusMessage":\s*"([^"]+)"', hooks)
    assert messages and all(m.startswith("Lazyel Others: ") for m in messages)


# ── 명령 ────────────────────────────────────────────────────────────

@posix_only
def test_new_command_prints_usage_and_rejects_unknown_commands():
    done = _run("sh", BIN / NEW, "--help")
    assert done.returncode == 0 and done.stderr == ""
    assert f"{NEW} doc <파일>" in done.stdout and f"{NEW} draft" in done.stdout
    assert re.search(rf"\b{OLD}\b", done.stdout) is None

    assert _run("sh", BIN / NEW).returncode == 2
    bad = _run("sh", BIN / NEW, "nosuch")
    assert bad.returncode == 2 and "알 수 없는 명령: nosuch" in bad.stderr


@posix_only
def test_old_command_points_at_the_new_one_then_runs_it():
    new = _run("sh", BIN / NEW, "--help")
    old = _run("sh", BIN / OLD, "--help")
    assert old.returncode == 0
    assert old.stdout == new.stdout  # 같은 명령을 그대로 돌린다
    assert f"`{OLD}`는 옛 이름이다" in old.stderr and f"`{NEW}`로 바꾼다" in old.stderr
    assert "0.7" in old.stderr
    assert OLD not in old.stdout.replace(NEW, "")  # 안내는 stderr에만


@posix_only
def test_old_command_passes_arguments_and_exit_code_through(fake_python):
    env = {"LAZYEL_OTHERS_PYTHON": str(fake_python)}
    done = _run("sh", BIN / OLD, "doc", "a b.hwp", "--json", env=env)
    assert done.returncode == 0
    assert done.stdout == f"FAKEPY {ROOT}/scripts/parse_korean_doc.py a b.hwp --json\n"
    bad = _run("sh", BIN / OLD, "nosuch")
    assert bad.returncode == 2
    assert f"`{OLD}`는 옛 이름이다" in bad.stderr and "알 수 없는 명령: nosuch" in bad.stderr


@posix_only
def test_old_command_works_through_a_symlink(tmp_path):
    link = tmp_path / OLD
    link.symlink_to(BIN / OLD)
    done = _run(link, "--help", cwd=tmp_path)
    assert done.returncode == 0 and f"{NEW} doc <파일>" in done.stdout
    assert f"`{NEW}`로 바꾼다" in done.stderr


@posix_only
def test_python_env_new_name_wins_and_old_name_is_announced(fake_python, tmp_path):
    missing = tmp_path / "no-such-python"
    both = _run("sh", BIN / NEW, "pii", "x.txt", env={"LAZYEL_OTHERS_PYTHON": str(fake_python), "LO_PYTHON": str(missing)})
    assert both.returncode == 0 and both.stdout.startswith("FAKEPY ") and both.stderr == ""

    old = _run("sh", BIN / NEW, "pii", "x.txt", env={"LO_PYTHON": str(fake_python)})
    assert old.returncode == 0
    assert old.stdout == f"FAKEPY {ROOT}/scripts/mask_korean_pii.py x.txt\n"
    assert "LO_PYTHON은 옛 이름이다" in old.stderr and "LAZYEL_OTHERS_PYTHON" in old.stderr


@posix_only
def test_skill_python_resolver_reads_both_names(fake_python):
    new = _run("sh", ROOT / "scripts" / "py", "-c", "1", env={"LAZYEL_OTHERS_PYTHON": str(fake_python)})
    assert new.stdout == "FAKEPY -c 1\n" and new.stderr == ""
    old = _run("sh", ROOT / "scripts" / "py", "-c", "1", env={"LO_PYTHON": str(fake_python)})
    assert old.stdout == "FAKEPY -c 1\n" and "LO_PYTHON은 옛 이름이다" in old.stderr


def test_windows_aliases_announce_on_stderr_and_forward_to_the_new_script():
    cmd = (BIN / f"{OLD}.cmd").read_text(encoding="utf-8")
    assert "1>&2" in cmd and f"%~dp0{NEW}.ps1" in cmd and "%*" in cmd and "exit /b %ERRORLEVEL%" in cmd
    ps1 = (BIN / f"{OLD}.ps1").read_text(encoding="utf-8")
    assert "[Console]::Error.WriteLine(" in ps1
    assert f'"{NEW}.ps1") @args' in ps1 and "exit $LASTEXITCODE" in ps1
    new_ps1 = (BIN / f"{NEW}.ps1").read_text(encoding="utf-8")
    assert "$env:LAZYEL_OTHERS_PYTHON" in new_ps1 and "LO_PYTHON은 옛 이름이다" in new_ps1
    new_cmd = (BIN / f"{NEW}.cmd").read_text(encoding="utf-8")
    assert f"%~dp0{NEW}.ps1" in new_cmd


# ── 설치 ────────────────────────────────────────────────────────────

@posix_only
def test_install_check_warns_about_old_plugin_folders(tmp_path):
    plugins = tmp_path / ".gemini" / "config" / "plugins"
    (plugins / OLD).mkdir(parents=True)
    (plugins / NEW).mkdir()
    done = _run("bash", ROOT / "install.sh", "--check", env={"HOME": str(tmp_path)})
    assert done.returncode == 1  # 새 묶음이 아직 git 저장소로 설치되지 않았다
    assert f"옛 플러그인 {OLD} 이 옆에 있다" in done.stdout
    assert f"plugin {NEW} — 미설치" in done.stdout
    assert "옛 플러그인 lazyforensic" not in done.stdout  # 없는 폴더는 알리지 않는다
