"""Lazyel 애드온 시험 — 매니페스트, 라우팅 조각, 계약 사본, doctor.

코어 없이 돈다. 코어의 코드로 읽어 보는 적합성 시험은 test_lazyel_contract.py에 있다.
"""

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import lazyel_doctor as doctor  # noqa: E402
from lazyel_schema import validate  # noqa: E402


def _json(rel, root=ROOT):
    return json.loads((root / rel).read_text(encoding="utf-8"))


def _rows(root=ROOT):
    return {name: (level, detail) for level, name, detail in doctor.run(str(root))}


@pytest.fixture()
def copy_root(tmp_path):
    """doctor가 읽는 파일만 옮긴 사본. 고쳐 보며 FAIL을 확인한다."""
    dest = tmp_path / "lazyel-others"
    for rel in ("plugin.json", "package.json", "lazyel.addon.json", "hooks.json"):
        (dest / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / rel, dest / rel)
    for rel in ("lazyel", "skills", "scripts"):
        shutil.copytree(ROOT / rel, dest / rel, ignore=shutil.ignore_patterns("__pycache__"))
    return dest


# ── 매니페스트 ──────────────────────────────────────────────────────

def test_manifest_matches_the_contract_and_the_plugin():
    addon, plugin = _json("lazyel.addon.json"), _json("plugin.json")
    assert validate(_json("lazyel/contract/addon.schema.json"), addon) == []
    assert validate(_json("lazyel/contract/plugin.schema.json"), plugin) == []
    assert (addon["id"], addon["version"]) == (plugin["name"], plugin["version"]) == ("lazyel-others", _json("package.json")["version"])
    assert plugin["extensions"]["lazyel"] == {"contract": 1, "role": "addon", "manifest": "./lazyel.addon.json"}
    assert addon["state"] == {"dir": ".lazyel-others", "env": "LAZYEL_OTHERS_"}
    assert addon["alwaysOn"]["rulesBytes"] == 0 and not (ROOT / "rules").exists()
    assert len(addon["alwaysOn"]["sessionLine"].encode("utf-8")) <= doctor.SESSION_LINE_BYTES_MAX


def test_capabilities_do_not_collide_with_the_workspace_add_on():
    # lazyel-workspace가 legal.draft, doc.parse 등을 이미 낸다. 같은 이름을 내면 코어가 경고한다.
    taken = {"legal.draft", "legal.ruling", "court.bundle", "doc.parse", "pii.mask", "writing.humanize", "case.mode"}
    provides = set(_json("lazyel.addon.json")["provides"])
    assert provides and not provides & taken
    assert not any(cap.startswith(("forensic.", "diagram.", "radar.", "pixel.")) for cap in provides)


def test_contract_copies_match_their_pin():
    pin = _json("lazyel/contract/PIN.json")
    assert set(pin["sha256"]) == {"addon.schema.json", "plugin.schema.json", "routing.schema.json"}
    for name, want in pin["sha256"].items():
        assert hashlib.sha256((ROOT / "lazyel" / "contract" / name).read_bytes()).hexdigest() == want, name


# ── 라우팅 ──────────────────────────────────────────────────────────

def test_routing_fragment_asks_for_tiers_only():
    fragment = _json("lazyel/routing.json")
    assert validate(_json("lazyel/contract/routing.schema.json"), fragment) == []
    text = json.dumps(fragment, ensure_ascii=False)
    assert not doctor.MODEL_WORDS.search(text)
    # 코어 등급표의 원소 이름도 자유 글에 없다.
    free = " ".join(
        [*fragment["task_kinds"], *fragment["roles"]]
        + [w for k in fragment["task_kinds"].values() for w in k["signals"].get("keywords", []) + k["signals"].get("patterns", [])]
        + [r.get("rule", "") for r in fragment["roles"].values()]
    )
    assert not re.search(r"\b(neon|hydrogen|carbon|argon|lite|gluon|cobalt|krypton|ultra)\b", free, re.I)
    for kind in fragment["task_kinds"].values():
        assert kind["role"] in fragment["roles"]


def test_legal_judgment_is_protected_and_never_delegated():
    addon, fragment = _json("lazyel.addon.json"), _json("lazyel/routing.json")
    kinds, roles = fragment["task_kinds"], fragment["roles"]
    for kind in ("legal_draft", "ruling", "legal_check", "court_bundle", "pii", "evidence_capture", "financial_flow"):
        assert kind in addon["protected"]["kinds"], kind
        assert roles[kinds[kind]["role"]]["delegation"] == "forbidden", kind
    for role in ("draft", "ruling"):
        assert roles[role]["tier"] == "pro" and roles[role]["level"] == "high"
        assert {"flash", "flash-lite"} <= set(roles[role]["never_tiers"])
    draft = roles["draft"]["rule"]
    assert "초안" in draft and "변호사 검토" in draft and "AI 생성 표시" in draft
    assert "lazyel-others check" in draft and "종료 코드 0" in draft
    assert {"고소장", "준비서면", "판결문", "주민등록번호"} <= set(addon["protected"]["signals"])


# ── doctor ──────────────────────────────────────────────────────────

def test_doctor_passes_on_this_checkout():
    rows = _rows()
    fails = {name: detail for name, (level, detail) in rows.items() if level == "FAIL"}
    assert fails == {}
    for name in ("contract.pin", "plugin.schema", "addon.schema", "routing", "routing.legal",
                 "budget.always-on", "state", "skills", "skills.host-limit", "legal.notice", "safety"):
        assert rows[name][0] == "PASS", (name, rows[name])
    # 지금 남은 경고는 알고 있는 것뿐이다: 플러그인 agent.
    warns = {name for name, (level, _detail) in rows.items() if level == "WARN"}
    assert warns <= {"agents", "core", "residue"}
    assert "agents" in warns


@pytest.mark.skipif(shutil.which("node") is None, reason="node가 없다")
def test_doctor_measures_the_hooks_as_quiet():
    level, detail = _rows()["hooks.quiet"]
    assert level == "PASS" and "훅 1개" in detail


def test_doctor_cli_exit_codes():
    done = subprocess.run([sys.executable, str(ROOT / "scripts" / "lazyel_doctor.py")], capture_output=True,
                          text=True, encoding="utf-8", env=dict(os.environ, PYTHONIOENCODING="utf-8"))
    assert done.returncode == 0, done.stdout
    assert re.search(r"^FAIL 0, WARN \d+$", done.stdout, re.M)
    bad = subprocess.run([sys.executable, str(ROOT / "scripts" / "lazyel_doctor.py"), "--x"],
                         capture_output=True, text=True, encoding="utf-8")
    assert bad.returncode == 2


@pytest.mark.skipif(os.name == "nt", reason="POSIX sh 래퍼 시험")
def test_doctor_runs_through_the_command():
    done = subprocess.run(["sh", str(ROOT / "bin" / "lazyel-others"), "doctor"], capture_output=True,
                          text=True, encoding="utf-8", env=dict(os.environ, LAZYEL_OTHERS_PYTHON=sys.executable))
    assert done.returncode == 0 and "PASS  addon.schema" in done.stdout


def test_doctor_fails_on_a_model_name_in_routing(copy_root):
    path = copy_root / "lazyel" / "routing.json"
    fragment = json.loads(path.read_text(encoding="utf-8"))
    fragment["roles"]["edit"]["rule"] = "gemini-3-pro로 돌린다"
    path.write_text(json.dumps(fragment, ensure_ascii=False), encoding="utf-8")
    level, detail = _rows(copy_root)["routing"]
    assert level == "FAIL" and "모델 이름" in detail


def test_doctor_fails_when_a_protected_kind_may_be_delegated(copy_root):
    path = copy_root / "lazyel" / "routing.json"
    fragment = json.loads(path.read_text(encoding="utf-8"))
    fragment["roles"]["mask"]["delegation"] = "allowed"
    path.write_text(json.dumps(fragment, ensure_ascii=False), encoding="utf-8")
    level, detail = _rows(copy_root)["routing"]
    assert level == "FAIL" and "pii" in detail


def test_doctor_fails_when_the_draft_rule_drops_the_notice(copy_root):
    path = copy_root / "lazyel" / "routing.json"
    fragment = json.loads(path.read_text(encoding="utf-8"))
    fragment["roles"]["draft"]["rule"] = "법률 문서를 쓴다."
    path.write_text(json.dumps(fragment, ensure_ascii=False), encoding="utf-8")
    assert _rows(copy_root)["routing.legal"][0] == "FAIL"


def test_doctor_fails_when_a_generator_drops_the_ai_notice(copy_root):
    path = copy_root / "scripts" / "generate_evidence_doc.py"
    path.write_text(path.read_text(encoding="utf-8").replace("AI 생성 초안", "초안"), encoding="utf-8")
    level, detail = _rows(copy_root)["legal.notice"]
    assert level == "FAIL" and "generate_evidence_doc.py" in detail


def test_doctor_fails_on_version_drift_and_pin_drift(copy_root):
    package = json.loads((copy_root / "package.json").read_text(encoding="utf-8"))
    package["version"] = "9.9.9"
    (copy_root / "package.json").write_text(json.dumps(package), encoding="utf-8")
    with open(copy_root / "lazyel" / "contract" / "routing.schema.json", "a", encoding="utf-8") as f:
        f.write("\n")
    rows = _rows(copy_root)
    assert rows["addon.schema"][0] == "FAIL" and "9.9.9" in rows["addon.schema"][1]
    assert rows["contract.pin"][0] == "FAIL" and "routing.schema.json" in rows["contract.pin"][1]


def test_doctor_fails_on_a_session_line_over_budget(copy_root):
    path = copy_root / "lazyel.addon.json"
    addon = json.loads(path.read_text(encoding="utf-8"))
    addon["alwaysOn"]["sessionLine"] = "가" * 60  # 120자 안이지만 180 B
    path.write_text(json.dumps(addon, ensure_ascii=False), encoding="utf-8")
    assert _rows(copy_root)["budget.always-on"][0] == "FAIL"


def test_doctor_warns_about_an_old_plugin_folder_next_to_it(copy_root):
    assert "residue" not in _rows(copy_root)
    [old] = doctor.OLD_NAMES
    (copy_root.parent / old).mkdir()
    level, detail = _rows(copy_root)["residue"]
    assert level == "WARN" and old in detail


def test_doctor_finds_a_core_in_a_sibling_folder(copy_root):
    assert _rows(copy_root)["core"][0] == "NOTE"
    core = copy_root.parent / "lazyel"
    core.mkdir()
    (core / "plugin.json").write_text(json.dumps({"name": "lazyel", "version": "0.1.0"}), encoding="utf-8")
    assert _rows(copy_root)["core"][0] == "PASS"
    (core / "plugin.json").write_text(json.dumps({"name": "lazyel", "version": "1.2.0"}), encoding="utf-8")
    assert _rows(copy_root)["core"][0] == "WARN"
