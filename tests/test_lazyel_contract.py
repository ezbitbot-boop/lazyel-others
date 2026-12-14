"""적합성 시험 — Lazyel 코어의 코드로 이 애드온을 읽어 본다.

애드온은 실행 중에 코어를 읽지 않는다. 이 시험만 코어 체크아웃이 있을 때 코어의 registry,
classify, 완료 확인 검사(screenDoneCommand)를 불러, 코어가 이 폴더를 지금 모습 그대로
받아들이는지 본다. 코어는 LAZYEL_OTHERS_CORE 또는 형제 폴더(plugin.json의
extensions.lazyel.role이 core)에서 찾는다. 코어나 node가 없으면 건너뛴다.
"""

import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
ID = "lazyel-others"


def _find_core():
    named = os.environ.get("LAZYEL_OTHERS_CORE")
    candidates = [Path(named)] if named else sorted(p for p in ROOT.resolve().parent.iterdir() if p.is_dir())
    for path in candidates:
        try:
            meta = json.loads((path / "plugin.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        role = (meta.get("extensions") or {}).get("lazyel", {}).get("role")
        if role == "core" and (path / "lib" / "registry.mjs").is_file():
            return path
    return None


CORE = _find_core()
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(
    CORE is None or NODE is None,
    reason="Lazyel 코어 체크아웃(LAZYEL_OTHERS_CORE 또는 형제 폴더)이나 node가 없다",
)

EXPECTED = {
    "가상 사건 소장 초안을 써 줘": f"{ID}.legal_draft",
    "이 판결문에서 쟁점표를 만들어 줘": f"{ID}.ruling",
    "민법 제750조 법령 조회해서 원문을 붙여 줘": f"{ID}.legal_lookup",
    "준비서면 초안의 조문 검증을 돌려 줘": f"{ID}.legal_check",
    "갑호증 PDF에 증거 표찰을 찍어 줘": f"{ID}.court_bundle",
    "hwpx 공문서 본문을 뽑아 줘": f"{ID}.korean_doc",
    "제출본 개인정보 마스킹 해 줘": f"{ID}.pii",
    "이 글을 자연스러운 한국어로 윤문해 줘": f"{ID}.humanize",
    "게시물 캡처로 웹 채증 남겨 줘": f"{ID}.evidence_capture",
    "계좌 이체 내역으로 자금 흐름을 그려 줘": f"{ID}.financial_flow",
}
OTHERS = ["실패하는 테스트를 고치고 통과 로그를 남겨 줘", "README의 설치 절차를 확인해 줘", "fix the login bug"]
DONE_COMMANDS = [
    "lazyel-others check 준비서면_초안.md",
    "lazyel-others check 소장_초안.md --source 사실관계.txt",
    "python3 scripts/lazyel_gate.py report",
    "python scripts/lazyel_doctor.py",
]

PROBE = """
import { pathToFileURL } from 'node:url';
const [core, parent, home, workspace, input] = process.argv.slice(2);
const load = (rel) => import(pathToFileURL(`${core}/lib/${rel}`).href);
const { discoverAddons } = await load('registry.mjs');
const { loadConfig } = await load('config.mjs');
const { classify } = await load('classify.mjs');
const { runDoctor } = await load('doctor.mjs');
const { screenDoneCommand } = await load('run.mjs');
const { readSkills } = await load('budget.mjs');
const { sessionBlock } = await load('hooks.mjs');
const { tasks, done } = JSON.parse(input);
const registry = discoverAddons({ coreRoot: core, parent });
const config = loadConfig({ root: core, home });
const skills = readSkills(`${parent}/lazyel-others`).map(({ fields }) => fields);
const session = addons => sessionBlock({ root: core, home, cwd: workspace, modelName: 'gemini-4-neon', addons });
const sessionBytes = Buffer.byteLength(session(registry.addons)) - Buffer.byteLength(session([]));
const classified = Object.fromEntries(tasks.map((t) => {
  const c = classify(t, { config, registry });
  return [t, { kinds: c.kinds, role: c.role, tier: c.tier, delegation: c.delegation, protected: c.protected.is }];
}));
const screened = Object.fromEntries(done.map((cmd) => {
  try { screenDoneCommand(cmd, { workspace }); return [cmd, 'accepted']; }
  catch (error) { return [cmd, `refused: ${error.message}`]; }
}));
const doctor = runDoctor({ root: core, home, workspace, env: { LAZYEL_ADDONS_DIR: parent } });
console.log(JSON.stringify({ registry, configOk: config.ok, classified, screened, skills, sessionBytes,
  doctorAddons: doctor.checks.filter(row => row.id === 'addons') }));
"""


@pytest.fixture(scope="module")
def core_view(tmp_path_factory):
    scratch = tmp_path_factory.mktemp("core")
    parent = scratch / "plugins"
    parent.mkdir()
    (parent / ID).symlink_to(ROOT, target_is_directory=True)
    (scratch / "home").mkdir()
    probe = scratch / "probe.mjs"
    probe.write_text(PROBE, encoding="utf-8")
    payload = json.dumps({"tasks": [*EXPECTED, *OTHERS], "done": DONE_COMMANDS}, ensure_ascii=False)
    done = subprocess.run(
        [NODE, str(probe), str(CORE), str(parent), str(scratch / "home"), str(ROOT), payload],
        capture_output=True, text=True, encoding="utf-8", timeout=60,
        env=dict(os.environ, HOME=str(scratch / "home"), LAZYEL_HOME=str(scratch / "home")),
    )
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def _json(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def test_core_finds_the_add_on_in_a_sibling_folder_without_problems(core_view):
    registry = core_view["registry"]
    assert registry["problems"] == []
    [addon] = registry["addons"]
    manifest = _json("lazyel.addon.json")
    assert (addon["id"], addon["version"]) == (ID, manifest["version"])
    assert addon["rulesBytes"] == 0
    assert addon["sessionLine"] == manifest["alwaysOn"]["sessionLine"]  # 코어의 주입 검사를 통과해 실린다
    assert addon["state"] == {"dir": ".lazyel-others", "env": "LAZYEL_OTHERS_"}
    assert registry["providers"] == {cap: ID for cap in manifest["provides"]}
    assert addon["protected"]["kinds"] == [f"{ID}.{kind}" for kind in manifest["protected"]["kinds"]]


def test_real_catalog_and_core_session_fit_the_idle_budget(core_view):
    skills = core_view["skills"]
    expected = {
        "court-evidence-stamper", "court-pdf-binder", "court-ruling-analyzer",
        "evidence-integrity-audit", "financial-flow-tracer", "humanize-korean",
        "korean-doc-parser", "korean-pii-masker", "legal-case-search",
        "legal-draft-builder", "sqlite-evidence-query", "web-evidence-capture",
    }
    assert len(skills) == len(expected) and {s["name"] for s in skills} == expected
    assert all(s["description"].strip() for s in skills)
    rules = sum(p.stat().st_size for p in (ROOT / "rules").rglob("*") if p.is_file())
    catalog = sum(len((s["name"] + s["description"]).encode("utf-8")) for s in skills)
    assert core_view["sessionBytes"] > 0   # count the core's rendered add-on line, not just the manifest string
    assert rules + catalog + core_view["sessionBytes"] <= 600


def test_core_takes_every_role_with_its_tier_and_rule(core_view):
    [addon] = core_view["registry"]["addons"]
    fragment = _json("lazyel/routing.json")
    assert sorted(addon["kinds"]) == sorted(f"{ID}.{kind}" for kind in fragment["task_kinds"])
    for name, spec in fragment["roles"].items():
        role = addon["roles"][f"{ID}.{name}"]
        assert (role["tier"], role["level"]) == (spec["tier"], spec["level"])
        assert role["rule"] == spec["rule"]
        assert role["delegation"] == spec.get("delegation", "allowed")
        assert role["neverTiers"] == spec.get("never_tiers", [])


def test_core_classifier_sends_legal_work_here_and_nothing_else(core_view):
    assert core_view["configOk"] is True
    classified = core_view["classified"]
    for task, kind in EXPECTED.items():
        assert kind in classified[task]["kinds"], (task, classified[task])
    for task in OTHERS:
        assert not any(k.startswith(f"{ID}.") for k in classified[task]["kinds"]), task


def test_legal_judgment_stays_with_this_session(core_view):
    classified = core_view["classified"]
    for task in ("가상 사건 소장 초안을 써 줘", "이 판결문에서 쟁점표를 만들어 줘", "제출본 개인정보 마스킹 해 줘"):
        c = classified[task]
        assert c["delegation"] == "forbidden" and c["protected"] is True and c["tier"] == "pro", (task, c)
    assert classified["이 글을 자연스러운 한국어로 윤문해 줘"]["delegation"] == "allowed"


def test_core_accepts_the_gate_as_a_done_check(core_view):
    assert core_view["screened"] == {command: "accepted" for command in DONE_COMMANDS}


def test_core_doctor_recognizes_the_addon(core_view):
    [row] = core_view["doctorAddons"]
    assert row["level"] == "PASS" and f"{ID} {_json('lazyel.addon.json')['version']}" in row["message"]


@pytest.mark.skipif(os.name == "nt", reason="POSIX CLI wrapper")
def test_core_done_check_captures_a_real_failed_document_receipt(tmp_path):
    doc = tmp_path / "draft.md"
    doc.write_text("AI 생성 초안. 변호사 검토 필요. 민법 제1500조.", encoding="utf-8")
    probe = """
import { pathToFileURL } from 'node:url';
const { screenDoneCommand, shellExec, judgeExit } = await import(pathToFileURL(process.argv[1]).href);
const command = 'lazyel-others check draft.md';
screenDoneCommand(command, { workspace: process.cwd() });
const result = shellExec(command, { cwd: process.cwd(), timeoutMs: 30000 });
console.log(JSON.stringify({ ...result, verdict: judgeExit(result, 0, 30)[0] }));
"""
    env = dict(os.environ, HOME=str(tmp_path), LAZYEL_OTHERS_STATE_DIR=str(tmp_path / "state"),
               LAZYEL_OTHERS_PYTHON=sys.executable, PATH=str(ROOT / "bin") + os.pathsep + os.environ["PATH"])
    done = subprocess.run([NODE, "--input-type=module", "-e", probe, str(CORE / "lib/run.mjs")],
                          cwd=tmp_path, env=env, capture_output=True, text=True, encoding="utf-8", timeout=40)
    assert done.returncode == 0, done.stderr
    result = json.loads(done.stdout)
    assert (result["exit"], result["verdict"]) == (1, "failed"), result
    [receipt_path] = (tmp_path / "state" / "receipts").glob("*Z.json")
    assert str(receipt_path) in result["output"]
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    assert receipt["files"] == {str(doc): hashlib.sha256(doc.read_bytes()).hexdigest()}
    assert [c["exit"] for c in receipt["checks"]] == [0, 1]


def test_contract_copies_match_the_core_byte_for_byte():
    for name in _json("lazyel/contract/PIN.json")["sha256"]:
        ours = hashlib.sha256((ROOT / "lazyel" / "contract" / name).read_bytes()).hexdigest()
        core = hashlib.sha256((CORE / "contract" / name).read_bytes()).hexdigest()
        assert ours == core, name
