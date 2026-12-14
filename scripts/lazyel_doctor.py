#!/usr/bin/env python3
"""lazyel-others doctor: 설치 상태와 Lazyel 애드온 계약 v1을 오프라인으로 검사한다.

읽기만 한다. 네트워크를 쓰지 않고, 표준 라이브러리만 쓴다. 코어 쪽에서는 형제 폴더의
plugin.json 이름과 버전만 읽는다. FAIL이 하나라도 있으면 종료 코드 1이다.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from lazyel_schema import validate  # noqa: E402

NAME = "lazyel-others"
OLD_NAMES = ("lazyothers",)
# 코어의 상한(lib/budget.mjs, lib/registry.mjs)과 같은 값이다.
RULES_MAX = 1500
SESSION_LINE_BYTES_MAX = 160
DESCRIPTION_CHARS_MAX = 1024
DESCRIPTION_BYTES_ADVISED = 300
HOOK_QUIET_MAX = 20
# 호스트가 스킬 파일을 읽는 한도. 넘으면 뒤쪽이 말없이 잘린다.
HOST_SKILL_MAX = 24000
MIN_PYTHON = (3, 12)
# 라우팅 조각은 역할과 등급만 요청한다. 모델 이름은 코어 등급표의 몫이다.
MODEL_WORDS = re.compile(r"gemini-|claude|gpt-|\bopus\b|\bsonnet\b|\bhaiku\b", re.I)
# 위임하면 안 되는 법률 판단 역할. 초안 고지와 AI 작성 표시를 규칙에 적어야 한다.
LEGAL_ROLES = ("draft", "ruling")
# 법률 산출물에 늘 붙는 고지. 스크립트가 지우면 FAIL이다.
NOTICE_SOURCES = {
    "scripts/generate_legal_draft.py": ("AI 생성 초안", "변호사의 검토"),
    "scripts/generate_evidence_doc.py": ("AI 생성 초안", "변호사 검토"),
}


def _json(root, rel):
    with open(os.path.join(root, rel), "r", encoding="utf-8") as f:
        return json.load(f)


def _bytes(text: str) -> int:
    return len(text.encode("utf-8"))


def frontmatter(text: str) -> dict:
    """SKILL.md 머리말에서 `키: 값`과 접힌 블록(`키: >-`)만 읽는다. 코어 lib/budget.mjs와 같은 규칙."""
    match = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n?", text, re.S)
    fields, key = {}, None
    for line in match.group(1).splitlines() if match else []:
        pair = re.match(r"^([A-Za-z][\w-]*):\s*(.*)$", line)
        if pair:
            key = pair.group(1)
            value = pair.group(2)
            quoted = re.match(r"^([\"'])(.*)\1$", value)
            fields[key] = "" if re.match(r"^[>|][+-]?$", value) else (quoted.group(2) if quoted else value)
        elif key and re.match(r"^\s+\S", line):
            fields[key] = f"{fields[key]} {line.strip()}".strip()
    return fields


def satisfies(version: str, wanted: str) -> bool:
    """`>=0.1.0 <1.0.0` 꼴의 범위. 코어 registry의 satisfies와 같은 규칙이다."""
    def parse(text):
        return [int(re.match(r"\d*", part).group() or 0) for part in re.split(r"[.+-]", text)[:3]]

    have = parse(version)
    for part in wanted.split():
        match = re.match(r"^(>=|<=|>|<|=)?(\d+\.\d+\.\d+)$", part)
        if not match:
            return False
        want = parse(match.group(2))
        op = match.group(1) or "="
        ok = {">=": have >= want, "<=": have <= want, ">": have > want, "<": have < want, "=": have == want}[op]
        if not ok:
            return False
    return True


def find_cores(root):
    """형제 폴더에서 코어를 찾는다. plugin.json의 이름과 버전만 읽는다."""
    parent = os.path.dirname(os.path.realpath(root))
    found = []
    try:
        names = sorted(os.listdir(parent))
    except OSError:
        return found
    for name in names:
        try:
            meta = _json(os.path.join(parent, name), "plugin.json")
        except (OSError, ValueError):
            continue
        if isinstance(meta, dict) and meta.get("name") == "lazyel":
            found.append((name, str(meta.get("version", "?"))))
    return found


def check_contract(root, add):
    try:
        pin = _json(root, "lazyel/contract/PIN.json")
        drift = []
        for rel, want in pin["sha256"].items():
            with open(os.path.join(root, "lazyel", "contract", rel), "rb") as f:
                if hashlib.sha256(f.read()).hexdigest() != want:
                    drift.append(rel)
        if drift:
            add("FAIL", "contract.pin", f"사본이 PIN.json과 다르다: {', '.join(drift)}")
        else:
            add("PASS", "contract.pin", f"계약 사본 {len(pin['sha256'])}개가 PIN.json과 같다 (코어 {pin['core']['commit'][:7]})")
    except (OSError, ValueError, KeyError) as error:
        add("FAIL", "contract.pin", f"lazyel/contract/PIN.json을 읽지 못했다: {error}")


def check_manifests(root, add):
    plugin = addon = None
    try:
        plugin = _json(root, "plugin.json")
        errors = validate(_json(root, "lazyel/contract/plugin.schema.json"), plugin)
        if errors:
            add("FAIL", "plugin.schema", errors[0])
        else:
            add("PASS", "plugin.schema", f"plugin.json이 공식 스키마에 맞는다 ({plugin['name']} {plugin.get('version')})")
    except (OSError, ValueError) as error:
        add("FAIL", "plugin.schema", f"plugin.json: {error}")

    try:
        package = _json(root, "package.json")
    except (OSError, ValueError):
        package = {}
    try:
        addon = _json(root, "lazyel.addon.json")
        errors = validate(_json(root, "lazyel/contract/addon.schema.json"), addon)
        if errors:
            add("FAIL", "addon.schema", errors[0])
        elif plugin and (addon["id"] != plugin.get("name") or addon["version"] != plugin.get("version")):
            add("FAIL", "addon.schema", "lazyel.addon.json의 id와 version이 plugin.json의 name, version과 같아야 한다")
        elif package and package.get("version") != addon["version"]:
            add("FAIL", "addon.schema", f"package.json 버전 {package.get('version')}이 {addon['version']}과 다르다")
        elif (plugin.get("extensions") or {}).get("lazyel", {}).get("manifest") != "./lazyel.addon.json":
            add("FAIL", "addon.schema", "plugin.json extensions.lazyel.manifest가 ./lazyel.addon.json을 가리켜야 한다")
        else:
            add("PASS", "addon.schema", f"lazyel.addon.json이 계약 v{addon['contract']}에 맞는다")
    except (OSError, ValueError) as error:
        addon = None
        add("FAIL", "addon.schema", f"lazyel.addon.json: {error}")
    return addon


def check_routing(root, addon, add):
    if not addon or not addon.get("routing"):
        add("FAIL", "routing", "lazyel.addon.json에 routing이 없다")
        return
    try:
        fragment = _json(root, addon["routing"])
    except (OSError, ValueError) as error:
        add("FAIL", "routing", f"{addon['routing']}: {error}")
        return
    roles = fragment.get("roles", {})
    kinds = fragment.get("task_kinds", {})
    errors = validate(_json(root, "lazyel/contract/routing.schema.json"), fragment)
    missing = [kind for kind, spec in kinds.items() if spec.get("role") not in roles]
    pinned = MODEL_WORDS.search(json.dumps(fragment, ensure_ascii=False))
    loose = [
        kind for kind in addon.get("protected", {}).get("kinds", [])
        if kind not in kinds or roles.get(kinds[kind]["role"], {}).get("delegation") != "forbidden"
    ]
    if errors:
        add("FAIL", "routing", errors[0])
    elif missing:
        add("FAIL", "routing", f"없는 역할을 가리킨다: {', '.join(missing)}")
    elif pinned:
        add("FAIL", "routing", f'라우팅 조각에 모델 이름이 있다 ("{pinned.group()}")')
    elif loose:
        add("FAIL", "routing", f"보호 종류가 위임 금지 역할로 가지 않는다: {', '.join(loose)}")
    else:
        add("PASS", "routing", f"종류 {len(kinds)}개, 역할 {len(roles)}개가 등급만 요청한다. 모델 이름 없음")

    weak = []
    for name in LEGAL_ROLES:
        spec = roles.get(name, {})
        rule = spec.get("rule", "")
        if (spec.get("delegation") != "forbidden" or spec.get("tier") != "pro"
                or "flash" not in spec.get("never_tiers", [])):
            weak.append(f"{name}: pro 등급·위임 금지·flash 금지가 아니다")
        elif name == "draft" and not all(word in rule for word in ("초안", "변호사", "AI", "lazyel-others check")):
            weak.append(f"{name}: 규칙에 초안·변호사·AI·lazyel-others check가 없다")
    if weak:
        add("FAIL", "routing.legal", "; ".join(weak))
    else:
        add("PASS", "routing.legal", "법률 판단 역할(draft, ruling)은 pro 등급, 위임 금지. 초안 규칙이 완료 확인을 가리킨다")


def check_budget(root, addon, add):
    if not addon:
        return
    declared = addon.get("alwaysOn", {}).get("rulesBytes", 0)
    actual = 0
    rules_dir = os.path.join(root, "rules")
    if os.path.isdir(rules_dir):
        for base, _dirs, files in os.walk(rules_dir):
            actual += sum(os.path.getsize(os.path.join(base, name)) for name in files)
    line = addon.get("alwaysOn", {}).get("sessionLine", "")
    detail = f"상시 규칙 {actual} B (선언 {declared} B, 상한 {RULES_MAX} B), 세션 한 줄 {_bytes(line)} B (상한 {SESSION_LINE_BYTES_MAX} B)"
    if actual > declared or declared > RULES_MAX or _bytes(line) > SESSION_LINE_BYTES_MAX:
        add("FAIL", "budget.always-on", detail)
    else:
        add("PASS", "budget.always-on", detail)

    state = addon.get("state", {})
    if state.get("dir") == ".lazyel" or state.get("env") == "LAZYEL_":
        add("FAIL", "state", "코어의 .lazyel/ 과 LAZYEL_ 을 쓰면 안 된다")
    else:
        add("PASS", "state", f"상태 폴더 {state.get('dir')}/, 환경변수 {state.get('env')}*")


def check_skills(root, add):
    skills_dir = os.path.join(root, "skills")
    names = sorted(n for n in os.listdir(skills_dir) if os.path.isdir(os.path.join(skills_dir, n))) if os.path.isdir(skills_dir) else []
    issues, advised, over, total = [], [], [], 0
    for name in names:
        path = os.path.join(skills_dir, name, "SKILL.md")
        try:
            with open(path, "rb") as f:
                raw = f.read()
        except OSError as error:
            issues.append(f"{name}: SKILL.md를 읽지 못했다 ({error})")
            continue
        fields = frontmatter(raw.decode("utf-8"))
        description = fields.get("description", "")
        total += _bytes(fields.get("name", "")) + _bytes(description)
        if fields.get("name") != name:
            issues.append(f"{name}: name이 폴더 이름과 다르다 ({fields.get('name')})")
        if not description or len(description) > DESCRIPTION_CHARS_MAX:
            issues.append(f"{name}: description {len(description)}자 (1~{DESCRIPTION_CHARS_MAX})")
        if _bytes(description) > DESCRIPTION_BYTES_ADVISED:
            advised.append(f"{name} {_bytes(description)} B")
        if len(raw) > HOST_SKILL_MAX:
            over.append(f"{name} {len(raw)} B")
    if not names:
        issues.append("skills/ 아래에 스킬이 없다")
    if issues:
        add("FAIL", "skills", "; ".join(issues))
    else:
        add("PASS", "skills", f"스킬 {len(names)}개, name과 description이 호스트 한도 안")
    add("NOTE", "skills.description", f"세션마다 실리는 스킬 이름·설명 합계 {total} B. 권장 {DESCRIPTION_BYTES_ADVISED} B를 넘는 설명: {', '.join(advised) or '없음'}")
    if over:
        add("WARN", "skills.host-limit", f"호스트는 스킬 파일을 {HOST_SKILL_MAX} B까지만 읽는다. 넘는 것: {', '.join(over)}. 뒤쪽이 말없이 잘린다")
    else:
        add("PASS", "skills.host-limit", f"모든 SKILL.md가 호스트가 읽는 한도 {HOST_SKILL_MAX} B 안")


def check_hooks(root, add):
    """허용되는 호출에 훅이 턴에 싣는 글자 수를 잰다. 코어의 hookQuiet 상한과 같다."""
    try:
        hooks = _json(root, "hooks.json")[NAME]
    except (OSError, ValueError, KeyError) as error:
        add("FAIL", "hooks", f"hooks.json: {error}")
        return
    commands = sorted({h["command"] for groups in hooks.values() for group in groups for h in group.get("hooks", [])})
    node = shutil.which("node")
    if not node:
        add("NOTE", "hooks.quiet", f"node가 없어 훅 {len(commands)}개를 재지 않았다")
        return
    benign = [
        {"tool_name": "Bash", "tool_input": {"command": "ls"}},
        {"tool_name": "write_file", "tool_input": {"file_path": "notes.txt", "content": "hello"}},
    ]
    loud = []
    for command in commands:
        script = re.fullmatch(r"node (\./scripts/[\w-]+\.mjs)", command)
        if not script:
            loud.append(f"{command}: node 스크립트가 아니라 재지 못했다")
            continue
        for payload in benign:
            try:
                done = subprocess.run(
                    [node, script.group(1)], cwd=root, input=json.dumps(payload),
                    capture_output=True, text=True, encoding="utf-8", timeout=10,
                )
            except (OSError, subprocess.TimeoutExpired) as error:
                loud.append(f"{script.group(1)}: {error}")
                continue
            if done.returncode != 0 or _bytes(done.stdout) > HOOK_QUIET_MAX:
                loud.append(f"{script.group(1)} {payload['tool_name']}: 종료 {done.returncode}, 출력 {_bytes(done.stdout)} B")
    if loud:
        add("FAIL", "hooks.quiet", "; ".join(loud))
    else:
        add("PASS", "hooks.quiet", f"훅 {len(commands)}개가 허용되는 호출에 0~{HOOK_QUIET_MAX} B만 낸다")


def check_notices(root, add):
    missing = []
    for rel, words in NOTICE_SOURCES.items():
        try:
            with open(os.path.join(root, rel), "r", encoding="utf-8") as f:
                text = f.read()
        except OSError as error:
            missing.append(f"{rel}: {error}")
            continue
        missing += [f"{rel}: '{word}'" for word in words if word not in text]
    if missing:
        add("FAIL", "legal.notice", f"법률 산출물 고지가 빠졌다: {', '.join(missing)}")
    else:
        add("PASS", "legal.notice", "초안·변호사 검토·AI 생성 고지가 소장 초안과 증거설명서 생성기에 있다")


def check_safety(root, add):
    # agy 실행은 계정 안전 기본값을 깬다. Lazyel은 agy를 감싸지 않는다.
    wrappers = []
    for folder in ("bin", "scripts"):
        base = os.path.join(root, folder)
        if not os.path.isdir(base):
            continue
        for name in sorted(os.listdir(base)):
            path = os.path.join(base, name)
            if not os.path.isfile(path) or name == os.path.basename(__file__):
                continue
            with open(path, "r", encoding="utf-8", errors="replace") as f:
                if re.search(r"""["'\[ ]agy["' ]""", f.read()):
                    wrappers.append(f"{folder}/{name}")
    if wrappers:
        add("FAIL", "safety", f"agy 실행이 있다: {', '.join(wrappers)}")
    else:
        add("PASS", "safety", "agy 실행 없음")
    agents = os.path.join(root, "agents")
    if os.path.isdir(agents):
        shipped = sorted(n for n in os.listdir(agents) if n.endswith(".md"))
        add("WARN", "agents", f"플러그인 agent {len(shipped)}개를 싣는다 ({', '.join(shipped)}). 그 agent로 도는 대화는 쿼터를 4배까지 쓴 보고가 있다 (antigravity-cli #1890). /lz 일꾼은 쓰지 않는다")


def check_neighbours(root, addon, add):
    parent = os.path.dirname(os.path.realpath(root))
    old = [name for name in OLD_NAMES if os.path.isdir(os.path.join(parent, name))]
    if old:
        add("WARN", "residue", f"옛 플러그인이 옆에 있다: {', '.join(old)}. 둘 다 켜면 훅과 스킬이 두 번 실린다. 치우는 일은 사용자가 한다")
    cores = find_cores(root)
    wanted = (addon or {}).get("requires", {}).get("lazyel")
    if not cores:
        add("NOTE", "core", "형제 폴더에 Lazyel 코어가 없다. 단독 플러그인으로 돈다")
        return
    folder, version = cores[0]
    more = f" 외 {len(cores) - 1}개" if len(cores) > 1 else ""
    if wanted and not satisfies(version, wanted):
        add("WARN", "core", f"코어 lazyel {version} (폴더 {folder}{more})이 요구 범위 {wanted} 밖이다")
    else:
        add("PASS", "core", f"코어 lazyel {version} (폴더 {folder}{more}). 켜짐 여부는 호스트 화면에서 본다")


def run(root: str = ROOT) -> list:
    rows = []

    def add(level, name, detail):
        rows.append((level, name, detail))

    ok = sys.version_info >= MIN_PYTHON
    add("PASS" if ok else "WARN", "python", f"{sys.version.split()[0]} (스크립트 기준 {'.'.join(map(str, MIN_PYTHON))} 이상)")
    check_contract(root, add)
    addon = check_manifests(root, add)
    check_routing(root, addon, add)
    check_budget(root, addon, add)
    check_skills(root, add)
    check_hooks(root, add)
    check_notices(root, add)
    check_safety(root, add)
    check_neighbours(root, addon, add)
    return rows


def main(argv=None, root: str = ROOT) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv:
        print(f"{NAME} doctor: 인자를 받지 않는다", file=sys.stderr)
        return 2
    if sys.stdout and hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    rows = run(root)
    for level, name, detail in rows:
        print(f"{level:<4}  {name:<18}  {detail}")
    fails = sum(level == "FAIL" for level, _name, _detail in rows)
    warns = sum(level == "WARN" for level, _name, _detail in rows)
    print(f"FAIL {fails}, WARN {warns}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
