"""test_guards_sync.py — lazyel-others 동기화 가드(markdown_structure_guard, stop_claim_guard, legal_factuality_guard) 검증."""

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
NODE = "node"


def run_node_script(script_name, args=(), stdin_payload=None, env=None, cwd=None):
    e = os.environ.copy()
    if env:
        e.update(env)
    return subprocess.run(
        [NODE, str(ROOT / "scripts" / script_name), *args],
        input=stdin_payload,
        text=True, encoding="utf-8", errors="replace",
        capture_output=True,
        env=e,
        cwd=str(cwd or ROOT),
    )


def test_markdown_structure_guard_blocks_unclosed_evidence(tmp_path):
    f = tmp_path / "broken_evidence.md"
    f.write_text("# 문서\n<evidence>열기만 함\n", encoding="utf-8")
    proc = run_node_script("markdown_structure_guard.mjs", ["--check", str(f)])
    assert proc.returncode == 1
    assert "unclosed_evidence_tag" in proc.stderr


def test_markdown_structure_guard_blocks_empty_evidence(tmp_path):
    f = tmp_path / "empty_evidence.md"
    f.write_text("# 문서\n<evidence></evidence>\n", encoding="utf-8")
    proc = run_node_script("markdown_structure_guard.mjs", ["--check", str(f)])
    assert proc.returncode == 1
    assert "empty_evidence_block" in proc.stderr


def test_markdown_structure_guard_blocks_broken_citation(tmp_path):
    f = tmp_path / "broken_cite.md"
    f.write_text("# 문서\n본문【F:source.pdf†L50】인용\n", encoding="utf-8")
    proc = run_node_script("markdown_structure_guard.mjs", ["--check", str(f)])
    assert proc.returncode == 1
    assert "broken_citation_token" in proc.stderr


def test_stop_claim_guard_blocks_unsupported_claim():
    payload = json.dumps({
        "hook_event_name": "Stop",
        "last_assistant_message": "법률 문서 작성을 완료했습니다.",
    })
    proc = run_node_script("stop_claim_guard.mjs", stdin_payload=payload)
    assert proc.returncode == 0
    data = json.loads(proc.stdout)
    assert data.get("decision") == "block"


def test_stop_claim_guard_passes_strict_abstention():
    payload = json.dumps({
        "hook_event_name": "Stop",
        "last_assistant_message": "[INSUFFICIENT_DATA] 사실관계 추가 확인 필요.",
    })
    proc = run_node_script("stop_claim_guard.mjs", stdin_payload=payload)
    assert proc.returncode == 0
    assert proc.stdout.strip() == "{}"


def test_stop_claim_guard_blocks_phantom_files(tmp_path):
    payload = json.dumps({
        "hook_event_name": "Stop",
        "cwd": str(tmp_path),
        "last_assistant_message": "테스트 5 pass. 산출물: draft/phantom_sojang.md 생성을 완료했습니다.",
    })
    proc = run_node_script("stop_claim_guard.mjs", stdin_payload=payload)
    assert proc.returncode == 0
    data = json.loads(proc.stdout)
    assert data.get("decision") == "block"
    assert "Fact-Retracing" in data.get("reason", "")


def test_legal_factuality_guard_blocks_fake_statute(tmp_path):
    bad = tmp_path / "소장_초안.md"
    bad.write_text("# 소장\n원고는 민법 제1500조에 기하여 청구한다.", encoding="utf-8")
    payload = json.dumps({"tool_input": {"file_path": str(bad)}})
    proc = run_node_script("legal_factuality_guard.mjs", stdin_payload=payload)
    assert proc.returncode == 1
    assert "LEGAL FACTUALITY GUARD" in proc.stderr
    assert "민법" in proc.stderr


@pytest.mark.parametrize(("name", "args"), [
    ("edit_file", {"Target": "before", "Path": "draft.md", "Replacement": "after"}),
    ("multi_replace_file_content", {"TargetFile": "draft.md", "ReplacementChunks": [{"ReplacementContent": "after"}]}),
])
def test_guard_reads_native_edit_target_in_event_workspace(tmp_path, name, args):
    (tmp_path / "draft.md").write_text("민법 제1500조", encoding="utf-8")
    payload = {"cwd": str(tmp_path), "toolCall": {"name": name, "args": args}}
    proc = run_node_script("legal_factuality_guard.mjs", stdin_payload=json.dumps(payload))
    assert proc.returncode == 1 and "민법" in proc.stderr


def test_legal_factuality_guard_passes_clean_legal_doc(tmp_path):
    clean = tmp_path / "소장_초안.md"
    clean.write_text("# 소장\n원고는 민법 제750조에 기하여 청구한다. 변호사 검토 필수.", encoding="utf-8")
    payload = json.dumps({"tool_input": {"file_path": str(clean)}})
    proc = run_node_script("legal_factuality_guard.mjs", stdin_payload=payload)
    assert proc.returncode == 0


@pytest.mark.parametrize(("intended", "written", "extra", "loads_audit", "status"), [
    pytest.param("일정 정리\n", "일정 정리\n", {}, False, 0, id="plain"),
    pytest.param("일정 정리\n", "민법 제1500조\n", {}, True, 1, id="stale-input"),
    pytest.param("민법 제1500조\n", "민법 제1500조\n", {}, True, 1, id="trigger-in-body"),
    pytest.param("일정 정리\n", "일정 정리\n", {"output": "other.txt"}, True, 0, id="ambiguous"),
])
def test_write_scope_uses_the_real_file(tmp_path, intended, written, extra, loads_audit, status):
    target = tmp_path / "minutes.txt"
    target.write_bytes(written.encode("utf-8"))
    args = {"TargetFile": str(target), "CodeContent": intended, **extra}
    payload = json.dumps({"cwd": str(tmp_path), "toolCall": {"name": "write_file", "args": args}})
    coverage = tmp_path / "coverage"
    proc = run_node_script("legal_factuality_guard.mjs", stdin_payload=payload,
                           env={"NODE_V8_COVERAGE": str(coverage)})
    assert (proc.returncode, proc.stdout) == (status, ""), proc.stderr
    if status:
        assert "FAIL_CLOSED" in proc.stderr and "민법" in proc.stderr
    else:
        assert proc.stderr == ""
    modules = {r["url"].rsplit("/", 1)[-1] for file in coverage.glob("*.json")
               for r in json.loads(file.read_text(encoding="utf-8"))["result"]}
    assert "legal_factuality_guard.mjs" in modules
    assert ("legal_factuality_audit.mjs" in modules) == loads_audit


def test_imported_handler_returns_the_cli_verdict_without_exiting(tmp_path):
    (tmp_path / "notes.md").write_text("민법 제1500조\n", encoding="utf-8")
    event = {"toolCall": {"name": "edit_file", "args": {"Path": "notes.md", "Target": "old"}}}
    module = (ROOT / "scripts" / "legal_factuality_guard.mjs").as_uri()
    probe = """
const { runLegalPostToolUse } = await import(process.argv[1]);
const result = await runLegalPostToolUse(JSON.parse(process.argv[2]), { cwd: process.argv[3] });
console.log(JSON.stringify(result));
"""
    in_process = subprocess.run([NODE, "--input-type=module", "-e", probe, module,
                                 json.dumps(event), str(tmp_path)], input="", text=True,
                                encoding="utf-8", capture_output=True, cwd=ROOT)
    cli = run_node_script("legal_factuality_guard.mjs", stdin_payload=json.dumps(event), cwd=tmp_path)
    assert in_process.returncode == 0 and in_process.stderr == ""
    assert cli.returncode == 1 and "민법" in cli.stderr
    assert json.loads(in_process.stdout) == {"status": cli.returncode, "stdout": cli.stdout, "stderr": cli.stderr}


def test_post_tool_use_dispatches_legal_guard_once():
    groups = json.loads((ROOT / "hooks.json").read_text(encoding="utf-8"))["lazyel-others"]["PostToolUse"]

    def commands(tool):
        return [h["command"] for g in groups if re.search(g["matcher"], tool) for h in g["hooks"]]

    for name in ("write_file", "write_to_file", "replace_file_content", "edit_file", "multi_replace_file_content",
                 "WriteToFile", "WriteFile", "MultiEdit", "SearchReplace", "Bash", "bash", "Shell", "shell",
                 "run_command", "execute_command", "generate_document", "fill_form", "mcp__legal__query",
                 "mcp__legal__generate_document", "docs_fill_form_v2"):
        assert commands(name) == ["node ./scripts/legal_factuality_guard.mjs"], name
    for name in ("read_file", "view_file", "invoke_subagent", "edit_file_metadata"):
        assert commands(name) == [], name


def test_mcp_config_covers_bundled_servers(tmp_path):
    config = json.loads((ROOT / "mcp_config.json").read_text(encoding="utf-8"))
    registered = set(config.get("mcpServers", {}))
    bundled = {entry.name for entry in (ROOT / "mcp").iterdir() if entry.is_dir()}
    for tool in bundled:
        assert tool in registered

