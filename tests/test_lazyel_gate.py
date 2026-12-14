"""완료 관문 시험 — lazyel-others check / report.

확인됨 0, 실패 1, 쓰는 법이 틀림 2, 판정불가 3. 판정은 영수증과 지금 파일 해시에서만 나온다.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import generate_legal_draft as gld  # noqa: E402
import lazyel_gate as gate  # noqa: E402

DRAFT = {
    "type": "준비서면",
    "case_info": {"court": "서울중앙지방법원", "plaintiff": "가상원고", "defendant": "가상피고"},
    "claims": ["대여금 반환"],
    "facts": [{"heading": "1. 사실", "paragraphs": ["원고는 피고에게 금원을 빌려주었다(갑 제1호증). 민법 제750조."]}],
    "evidence_list": [{"label": "갑 제1호증", "title": "차용증"}],
}


@pytest.fixture()
def work(tmp_path, monkeypatch):
    monkeypatch.setenv("LAZYEL_OTHERS_STATE_DIR", str(tmp_path / "state"))
    return tmp_path


def _draft(work, name="draft.md", text=None):
    path = work / name
    path.write_text(text if text is not None else gld.generate(DRAFT), encoding="utf-8")
    return path


def _receipt(work):
    receipts = sorted((work / "state" / "receipts").glob("*Z.json"))
    return json.loads(receipts[-1].read_text(encoding="utf-8"))


def test_generated_draft_is_confirmed_with_a_receipt(work, capsys):
    doc = _draft(work)
    assert gate.main(["check", str(doc)]) == 0
    out = capsys.readouterr().out
    assert "확인됨: 확인 2개가 모두 종료 0" in out and "법률 판단은 변호사 몫" in out
    receipt = _receipt(work)
    assert [c["name"] for c in receipt["checks"]] == ["notice:draft.md", "factuality:draft.md"]
    assert [c["exit"] for c in receipt["checks"]] == [0, 0]
    assert receipt["checks"][1]["command"][-2:] == [str(doc), "--strict"]
    assert receipt["files"] == {str(doc): gate.sha256(str(doc))}
    for check in receipt["checks"]:
        assert (work / "state" / "receipts" / check["log"]).is_file()
    assert gate.main(["report"]) == 0


def test_fabricated_statute_fails(work, capsys):
    doc = _draft(work, text=gld.generate(DRAFT).replace("민법 제750조", "민법 제1500조"))
    assert gate.main(["check", str(doc)]) == 1
    out = capsys.readouterr().out
    assert "실패: 통과하지 못했다: factuality:draft.md (종료 1)" in out
    log = work / "state" / "receipts" / _receipt(work)["checks"][1]["log"]
    assert "제1500조" in log.read_text(encoding="utf-8")


@pytest.mark.parametrize("drop, label", [
    ("AI 생성", "AI 생성 표시"),
    ("변호사", "변호사 검토"),
])
def test_missing_notice_fails(work, capsys, drop, label):
    text = gld.generate(DRAFT).replace(drop, "")
    assert drop not in text
    doc = _draft(work, text=text)
    assert gate.main(["check", str(doc)]) == 1
    assert "notice:draft.md (종료 1)" in capsys.readouterr().out
    log = work / "state" / "receipts" / _receipt(work)["checks"][0]["log"]
    assert label in log.read_text(encoding="utf-8")


def test_editing_after_the_check_makes_the_report_inconclusive(work, capsys):
    doc = _draft(work)
    assert gate.main(["check", str(doc)]) == 0
    with open(doc, "a", encoding="utf-8") as f:
        f.write("\n덧붙인 문단\n")
    assert gate.main(["report"]) == 3
    assert "판정불가: 확인한 뒤에 바뀌었거나 없다: draft.md" in capsys.readouterr().out


def test_source_file_is_passed_on_and_vouched_for(work):
    doc = _draft(work)
    source = work / "facts.txt"
    source.write_text("원고는 피고에게 금원을 빌려주었다. 민법 제750조.", encoding="utf-8")
    gate.main(["check", str(doc), "--source", str(source)])
    receipt = _receipt(work)
    assert receipt["checks"][1]["command"][-2:] == ["--source", str(source)]
    assert set(receipt["files"]) == {str(doc), str(source)}
    source.write_text("바뀐 사실관계", encoding="utf-8")
    assert gate.main(["report"]) == 3


def test_no_receipt_is_inconclusive_and_unreadable_receipt_too(work, capsys):
    assert gate.main(["report"]) == 3
    assert "영수증이 없다" in capsys.readouterr().out
    receipts = work / "state" / "receipts"
    receipts.mkdir(parents=True)
    (receipts / "20991231T000000000000Z.json").write_text("{broken", encoding="utf-8")
    assert gate.main(["report"]) == 3
    assert "읽지 못했다" in capsys.readouterr().out


def test_timeout_and_missing_program_are_inconclusive(work):
    doc = _draft(work)
    slow = [sys.executable, "-c", "import time; time.sleep(5)"]
    receipt = gate.run_checks([str(doc)], str(work / "state"), checks=[("slow", slow, str(doc))], timeout=0.5)
    assert gate.verdict(receipt)[0] == gate.UNKNOWN
    missing = [str(work / "no-such-program")]
    receipt = gate.run_checks([str(doc)], str(work / "state"), checks=[("gone", missing, str(doc))])
    word, reason = gate.verdict(receipt)
    assert word == gate.UNKNOWN and "gone" in reason


def test_usage_errors_exit_2(work, capsys):
    assert gate.main([]) == 2
    assert gate.main(["check"]) == 2
    assert gate.main(["check", str(work / "absent.md")]) == 2
    binary = work / "scan.pdf"
    binary.write_bytes(b"%PDF-1.7\xff\xfe\x00")
    assert gate.main(["check", str(binary)]) == 2
    assert "UTF-8 텍스트 문서만" in capsys.readouterr().err
    assert not (work / "state" / "receipts").exists()  # 쓰는 법이 틀리면 영수증을 남기지 않는다


@pytest.mark.skipif(os.name == "nt", reason="POSIX sh 래퍼 시험")
def test_command_wrapper_runs_check_and_report_in_the_working_folder(work):
    doc = _draft(work)
    env = {k: v for k, v in os.environ.items() if k != "LAZYEL_OTHERS_STATE_DIR"}
    env.update(LAZYEL_OTHERS_PYTHON=sys.executable, PYTHONIOENCODING="utf-8")
    run = lambda *a: subprocess.run(["sh", str(ROOT / "bin" / "lazyel-others"), *a], cwd=work, env=env,  # noqa: E731
                                    capture_output=True, text=True, encoding="utf-8", timeout=120)
    done = run("check", doc.name)
    assert done.returncode == 0, done.stdout + done.stderr
    assert (work / ".lazyel-others" / "receipts").is_dir()
    assert run("report").returncode == 0
    doc.write_text("민법 제1500조", encoding="utf-8")
    assert run("report").returncode == 3
    assert run("check", doc.name).returncode == 1
