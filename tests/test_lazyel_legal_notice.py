"""법률 산출물 고지 시험 — 초안, 변호사 검토, AI 생성 표시가 산출물마다 붙는다.

Lazyel 규칙: 법률 산출물은 초안이고 자격자 검토를 전제하며 AI가 만든 것임을 밝힌다.
"""

import json
import re
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPT_DIR))

import analyze_court_ruling as acr  # noqa: E402
import generate_evidence_doc as ged  # noqa: E402
import generate_legal_draft as gld  # noqa: E402

AI_MARK = re.compile(r"AI 생성 초안")
REVIEW = re.compile(r"변호사(의)? 검토")

DRAFT = {
    "type": "준비서면",
    "case_info": {"court": "서울중앙지방법원", "plaintiff": "가상원고", "defendant": "가상피고"},
    "claims": ["대여금 반환"],
    "facts": [{"heading": "1. 사실", "paragraphs": ["원고는 피고에게 금원을 빌려주었다(갑 제1호증)."]}],
    "evidence_list": [{"label": "갑 제1호증", "title": "차용증"}],
}


def _marked(text):
    head = text[:400]  # 문서 머리에서 바로 보여야 한다
    return bool(AI_MARK.search(head)) and bool(REVIEW.search(head)) and "초안" in head


def test_legal_draft_opens_with_the_ai_draft_notice():
    md = gld.generate(DRAFT)
    assert md.startswith(gld.DISCLAIMER)
    assert _marked(md)
    assert "본 초안은 AI 생성물입니다" in md  # 꼬리 고지도 남는다


def test_evidence_sheet_opens_with_the_ai_draft_notice(tmp_path):
    manifest = tmp_path / "evidence.json"
    manifest.write_text(json.dumps({"evidence_list": [{"sha256": "abc"}]}), encoding="utf-8")
    out = tmp_path / "sheet.md"
    ged.main(["-i", str(manifest), "-o", str(out), "--output-json", str(tmp_path / "r.json")])
    text = out.read_text(encoding="utf-8")
    assert text.startswith("# 증 거 설 명 서\n\n" + ged.NOTICE + "\n")
    assert _marked(text)


def test_sample_evidence_sheet_keeps_both_the_notice_and_the_ban(tmp_path):
    out = tmp_path / "sample.md"
    ged.main(["-o", str(out), "--allow-sample"])
    text = out.read_text(encoding="utf-8")
    assert _marked(text) and "법원 제출 금지" in text


def test_ruling_analysis_says_it_is_not_a_legal_judgment(tmp_path):
    ruling = tmp_path / "판결문.txt"
    ruling.write_text("【주 문】\n원고의 청구를 기각한다.\n\n【이 유】\n민법 제750조를 본다.\n", encoding="utf-8")
    out = tmp_path / "r.md"
    assert acr.main([str(ruling), "-o", str(out)]) == 0
    text = out.read_text(encoding="utf-8")
    assert text.startswith("# 판결문 구조 분석\n\n" + acr.NOTICE)
    assert _marked(text) and "법률 판단이 아닙니다" in text
