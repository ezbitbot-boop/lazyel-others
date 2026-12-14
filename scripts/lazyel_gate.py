#!/usr/bin/env python3
"""완료 관문. 법률 산출물이 끝났다는 말은 영수증에서만 나온다.

check <문서>... [--source 사실관계]
    문서마다 두 확인을 실제로 돌린다.
      notice      초안, 변호사 검토, AI 생성(작성) 표시가 문서에 있는가
      factuality  scripts/verify_legal_factuality.py <문서> --strict 의 종료 코드
    종료 코드와 그때의 파일 SHA-256을 영수증으로 남긴다.
report
    가장 최근 영수증만 보고 확인됨 / 실패 / 판정불가 중 하나를 낸다.

결과 낱말과 종료 코드는 Lazyel 코어의 것을 따른다: 확인됨 0, 실패 1, 쓰는 법이 틀림 2, 판정불가 3.
영수증이 없거나, 확인이 시간을 넘겼거나 돌지 못했거나, 확인한 뒤에 파일이 바뀌었으면 판정불가다.
형식·상한·로컬 대조만 보는 검사다. 1차 원문 대조와 법률 판단은 변호사가 한다.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
NAME = "lazyel-others"
CONFIRMED, FAILED, UNKNOWN = "확인됨", "실패", "판정불가"
EXIT_CODES = {CONFIRMED: 0, FAILED: 1, UNKNOWN: 3}
USAGE_ERROR = 2
TIMEOUT_SECONDS = 120

NOTICE_MARKS = (
    ("초안", re.compile(r"초안")),
    ("변호사 검토", re.compile(r"(변호사|자격\s*있는\s*법률가)[^\n]{0,12}검토")),
    ("AI 생성 표시", re.compile(r"AI\s*(생성|작성)")),
)


def state_dir() -> str:
    return os.environ.get("LAZYEL_OTHERS_STATE_DIR") or os.path.join(os.getcwd(), ".lazyel-others")


def sha256(path: str):
    try:
        with open(path, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    except OSError:
        return None


def missing_notices(text: str) -> list:
    return [label for label, pattern in NOTICE_MARKS if not pattern.search(text)]


def default_checks(document: str, source=None) -> list:
    """(이름, 명령 또는 None). None은 이 파일 안에서 도는 고지 확인이다."""
    factuality = [sys.executable, os.path.join(HERE, "verify_legal_factuality.py"), document, "--strict"]
    if source:
        factuality += ["--source", source]
    base = os.path.basename(document)
    return [(f"notice:{base}", None), (f"factuality:{base}", factuality)]


def _run_one(name, command, document, log_path, timeout):
    started = time.monotonic()
    timed_out = False
    with open(log_path, "wb") as log:
        if command is None:
            with open(document, "r", encoding="utf-8") as f:
                missing = missing_notices(f.read())
            log.write(("빠진 고지: " + ", ".join(missing) if missing else "고지 3개가 있다").encode("utf-8") + b"\n")
            code = 1 if missing else 0
        else:
            try:
                code = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, timeout=timeout,
                                      env=dict(os.environ, PYTHONIOENCODING="utf-8")).returncode
            except subprocess.TimeoutExpired:
                code, timed_out = None, True
            except OSError as error:
                log.write(f"실행하지 못했다: {error}\n".encode("utf-8"))
                code = 127
    return {
        "name": name,
        "command": command or ["(내장) 고지 확인", document],
        "exit": code,
        "timed_out": timed_out,
        "seconds": round(time.monotonic() - started, 2),
        "log": os.path.basename(log_path),
    }


def run_checks(documents, state, source=None, checks=None, timeout: float = TIMEOUT_SECONDS) -> dict:
    """확인 명령을 차례로 돌리고 영수증을 쓴 뒤 돌려준다."""
    receipts = os.path.join(state, "receipts")
    os.makedirs(receipts, exist_ok=True)
    now = datetime.now(timezone.utc)
    receipt_id = now.strftime("%Y%m%dT%H%M%S%fZ")
    documents = [os.path.abspath(d) for d in documents]
    source = os.path.abspath(source) if source else None
    plan = checks if checks is not None else [
        (name, command, document) for document in documents for name, command in default_checks(document, source)
    ]
    results = []
    for index, (name, command, document) in enumerate(plan, 1):
        log_path = os.path.join(receipts, f"{receipt_id}.{index:02d}.log")
        results.append(_run_one(name, command, document, log_path, timeout))
    vouched = [*documents, *([source] if source else [])]
    receipt = {
        "version": 1,
        "tool": NAME,
        "id": receipt_id,
        "checked_at": now.strftime("%Y-%m-%d %H:%M:%S UTC"),
        "checks": results,
        "files": {path: sha256(path) for path in vouched},
    }
    with open(os.path.join(receipts, f"{receipt_id}.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(receipt, f, ensure_ascii=False, indent=2)
        f.write("\n")
    return receipt


def latest_receipt(state: str):
    """(영수증, 읽지 못한 이유). 영수증이 없으면 (None, None)."""
    receipts = os.path.join(state, "receipts")
    try:
        names = sorted(name for name in os.listdir(receipts) if name.endswith("Z.json"))
    except OSError:
        return None, None
    if not names:
        return None, None
    try:
        with open(os.path.join(receipts, names[-1]), "r", encoding="utf-8") as f:
            receipt = json.load(f)
        if not isinstance(receipt.get("checks"), list) or not isinstance(receipt.get("files"), dict):
            raise ValueError("checks 또는 files가 없다")
        return receipt, None
    except (OSError, ValueError, AttributeError) as error:
        return None, f"최근 영수증 {names[-1]}을 읽지 못했다 ({error})"


def verdict(receipt, unreadable=None) -> tuple:
    """(결과 낱말, 이유). 영수증과 지금 파일 해시에서만 나온다."""
    if unreadable:
        return UNKNOWN, unreadable
    if receipt is None:
        return UNKNOWN, f"영수증이 없다. {NAME} check <문서>를 먼저 돌린다"
    changed = [os.path.basename(path) for path, digest in receipt["files"].items() if digest is None or sha256(path) != digest]
    if changed:
        return UNKNOWN, f"확인한 뒤에 바뀌었거나 없다: {', '.join(changed)}. {NAME} check를 다시 돌린다"
    checks = receipt["checks"]
    if not checks:
        return UNKNOWN, "영수증에 확인이 하나도 없다"
    stuck = [check["name"] for check in checks if check.get("timed_out") or check.get("exit") in (None, 126, 127)]
    if stuck:
        return UNKNOWN, f"시간을 넘겼거나 돌지 못했다: {', '.join(stuck)}"
    failed = [f"{check['name']} (종료 {check.get('exit')})" for check in checks if check.get("exit") != 0]
    if failed:
        return FAILED, f"통과하지 못했다: {', '.join(failed)}"
    return CONFIRMED, f"확인 {len(checks)}개가 모두 종료 0 (형식·상한·고지 검사. 법률 판단은 변호사 몫)"


def print_report(receipt, state: str, unreadable=None) -> int:
    word, reason = verdict(receipt, unreadable)
    if receipt:
        for check in receipt["checks"]:
            outcome = "시간 초과" if check.get("timed_out") else f"종료 {check.get('exit')}"
            print(f"  {check['name']}: {outcome} ({check.get('seconds')}초, 로그 {check.get('log')})")
        print(f"영수증: {os.path.join(state, 'receipts', receipt['id'] + '.json')} ({receipt.get('checked_at')})")
    print(f"{word}: {reason}")
    return EXIT_CODES[word]


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if sys.stdout and hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog=NAME, description="법률 산출물 완료 관문 (영수증)")
    sub = parser.add_subparsers(dest="command")
    check = sub.add_parser("check", help="문서를 확인하고 영수증을 남긴다")
    check.add_argument("documents", nargs="+", help="확인할 텍스트 문서 (.md, .txt)")
    check.add_argument("--source", help="사실관계 원문. 주면 verify_legal_factuality.py에 --source로 넘긴다")
    sub.add_parser("report", help="최근 영수증으로 확인됨 / 실패 / 판정불가를 낸다")
    try:
        args = parser.parse_args(argv)
    except SystemExit as exit_:
        return USAGE_ERROR if exit_.code else 0
    if args.command is None:
        parser.print_usage(sys.stderr)
        return USAGE_ERROR
    state = state_dir()
    if args.command == "report":
        receipt, unreadable = latest_receipt(state)
        return print_report(receipt, state, unreadable)
    for path in [*args.documents, *([args.source] if args.source else [])]:
        if not os.path.isfile(path):
            print(f"{NAME} check: 파일이 없다: {path}", file=sys.stderr)
            return USAGE_ERROR
    for path in args.documents:
        try:
            with open(path, "r", encoding="utf-8") as f:
                f.read()
        except UnicodeDecodeError:
            print(f"{NAME} check: UTF-8 텍스트 문서만 확인한다: {path}", file=sys.stderr)
            return USAGE_ERROR
    return print_report(run_checks(args.documents, state, source=args.source), state)


if __name__ == "__main__":
    sys.exit(main())
