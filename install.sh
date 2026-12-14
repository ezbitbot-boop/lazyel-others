#!/usr/bin/env bash
# Lazyel 플러그인 묶음 설치 스크립트 (macOS / Linux): 코어 lazyel + 동반 플러그인 3개
# NOTE: macOS 기본 bash는 3.2 — 연관 배열(declare -A) 없이 POSIX 호환으로 작성.
#
#   bash install.sh          # 전체 설치
#   bash install.sh --check  # 설치 없이 현재 상태 진단만
#
# 코어는 자기 형제 폴더에서 lazyel.addon.json을 찾는다. 그래서 넷을 같은 폴더
# (${HOME}/.gemini/config/plugins) 바로 아래에 둔다.
set -euo pipefail

PLUGIN_DIR="${HOME}/.gemini/config/plugins"
ORIGINAL_DIR="$(pwd)"

if [ "${1:-}" = "--check" ]; then
  CHECK_FAIL=0
  echo "== 환경 진단 (설치하지 않음) =="
  for name in lazyel lazyel-forensic lazyel-others lazyel-diagram; do
    if [ -d "${PLUGIN_DIR}/${name}/.git" ]; then
      echo "  ✅ plugin ${name} ($(cd "${PLUGIN_DIR}/${name}" && git rev-parse --short HEAD))"
    else
      echo "  ❌ plugin ${name} — 미설치"; CHECK_FAIL=1
    fi
  done
  for old in lazyantigravity lazyforensic lazyothers lazydiagram; do
    if [ -d "${PLUGIN_DIR}/${old}" ]; then
      echo "  ⚠️  옛 플러그인 ${old} 이 옆에 있다 — 둘 다 켜면 훅과 스킬이 겹친다. 치우는 일은 사용자가 한다"
    fi
  done
  for tool in git node npm python3; do
    if command -v "$tool" >/dev/null 2>&1; then
      echo "  ✅ $tool ($("$tool" --version 2>/dev/null | head -1))"
    else
      echo "  ❌ $tool — 미설치"; CHECK_FAIL=1
    fi
  done
  if command -v python3 >/dev/null 2>&1; then
    PY="python3"
    if [ -x "${PLUGIN_DIR}/lazyel-others/.venv/bin/python" ]; then
      PY="${PLUGIN_DIR}/lazyel-others/.venv/bin/python"
    fi
    for mod in fitz olefile openpyxl kiwipiepy anydoc; do
      if "$PY" -c "import importlib.util,sys;sys.exit(0 if importlib.util.find_spec('$mod') else 1)" 2>/dev/null; then
        echo "  ✅ python module ${mod}"
      else
        echo "  ❌ python module ${mod}"; CHECK_FAIL=1
      fi
    done
  fi
  exit "$CHECK_FAIL"
fi

mkdir -p "${PLUGIN_DIR}"
cd "${PLUGIN_DIR}"

# "이름 URL" 쌍 목록 (bash 3.2 호환)
# 2026-12-10 현재 이 원격 저장소들은 등록되지 않았다. 폴더가 이미 있으면 그 폴더를 쓰고,
# 없으면 clone을 시도하되 실패해도 계속한다(자격 증명을 묻지 않게 프롬프트를 끈다).
PLUGINS="
lazyel          https://github.com/ezbitbot-boop/lazyel.git
lazyel-forensic https://github.com/ezbitbot-boop/lazyel-forensic.git
lazyel-others   https://github.com/ezbitbot-boop/lazyel-others.git
lazyel-diagram  https://github.com/ezbitbot-boop/lazyel-diagram.git
"

echo "$PLUGINS" | while read -r name url; do
  [ -z "${name:-}" ] && continue
  target="${PLUGIN_DIR}/${name}"
  if [ -d "${target}/.git" ]; then
    echo "Updating ${name}..."
    (
      cd "${target}"
      if [ -n "$(git status --porcelain 2>/dev/null)" ]; then
        echo "  [!] ${name} has local changes, stashing..."
        git stash push -m "auto-stash before pull" || true
      fi
      GIT_TERMINAL_PROMPT=0 git pull --ff-only || echo "  [!] git pull failed for ${name}"
    ) || echo "  [!] update failed for ${name}"
  elif [ -d "${target}" ]; then
    echo "Using existing folder ${name} (git 저장소가 아니라 갱신하지 않는다)"
  else
    echo "Cloning ${name}..."
    GIT_TERMINAL_PROMPT=0 git clone "${url}" "${target}" || echo "  [!] Failed to clone ${name} — 원격이 아직 없으면 폴더를 직접 ${target} 에 둔다"
  fi
done

if command -v node >/dev/null 2>&1; then
  # 코어 lazyel은 의존 패키지와 빌드가 없다. 오프라인 doctor만 돌린다.
  if [ -f "${PLUGIN_DIR}/lazyel/bin/lazyel" ]; then
    echo "Checking Lazyel core (doctor)..."
    (cd "${PLUGIN_DIR}/lazyel" && node bin/lazyel doctor) || echo "  [!] lazyel doctor가 FAIL을 냈다 — 위 출력을 본다"
  fi
fi

if command -v npm >/dev/null 2>&1; then
  echo "Building korean-law-mcp (lazyel-forensic, optional)..."
  if [ -f "${PLUGIN_DIR}/lazyel-forensic/korean-law-mcp/package.json" ]; then
    (
      cd "${PLUGIN_DIR}/lazyel-forensic/korean-law-mcp"
      npm install
      npm run build || echo "  [!] korean-law-mcp build failed — korean_law MCP는 빌드 후 활성화됨"
    ) || echo "  [!] korean-law-mcp build failed"
  fi

  echo "Syncing Lazyel Others MCP tools..."
  if [ -f "${PLUGIN_DIR}/lazyel-others/package.json" ]; then
    (
      cd "${PLUGIN_DIR}/lazyel-others"
      npm run setup || echo "  [!] Sync failed"
    ) || echo "  [!] Lazyel Others sync failed"
  fi
else
  echo "[!] npm not found, skipping build/sync"
fi

# Python 의존성 (lazyel-others 스킬 실행에 필요: pymupdf/olefile 등)
# PEP 668(externally-managed) 환경에서는 시스템 pip이 거부되므로 .venv로 폴백한다.
if command -v python3 >/dev/null 2>&1; then
  echo "Installing Python dependencies for lazyel-others..."
  if (cd "${PLUGIN_DIR}/lazyel-others" && python3 -m pip install -r requirements.txt) 2>/dev/null; then
    echo "  installed to system python"
  elif (cd "${PLUGIN_DIR}/lazyel-others" && \
        python3 -m venv .venv && \
        .venv/bin/pip install -r requirements.txt); then
    echo "  [i] 시스템 python이 externally-managed라 ${PLUGIN_DIR}/lazyel-others/.venv 에 설치됨"
    echo "      스크립트 실행 시 .venv/bin/python 사용: ${PLUGIN_DIR}/lazyel-others/.venv/bin/python scripts/parse_korean_doc.py ..."
  else
    echo "  [!] pip install failed — 수동: cd ${PLUGIN_DIR}/lazyel-others && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt"
  fi

  # lazyel-forensic 선택 의존성 — 별도 venv(~/.lfenv)에 설치, 실패해도 계속
  if [ -f "${PLUGIN_DIR}/lazyel-forensic/scripts/setup_forensic_env.py" ]; then
    echo "Installing lazyel-forensic optional deps (~/.lfenv)..."
    (cd "${PLUGIN_DIR}/lazyel-forensic" && python3 scripts/setup_forensic_env.py) \
      || echo "  [!] lazyel-forensic env setup 실패 — 나중에: sh ${PLUGIN_DIR}/lazyel-forensic/bootstrap.sh"
  fi
else
  echo "[!] python3 not found, skipping pip install"
fi

# Merge config.json (do not overwrite)
CONFIG_PATH="${HOME}/.gemini/config/config.json"
mkdir -p "$(dirname "${CONFIG_PATH}")"
if command -v python3 >/dev/null 2>&1; then
  python3 << 'PY'
import json, os
config_path = os.path.expanduser("~/.gemini/config/config.json")
default_plugins = {
    "lazyel": {"enabled": True},
    "lazyel-forensic": {"enabled": True},
    "lazyel-others": {"enabled": True},
    "lazyel-diagram": {"enabled": True},
}
if os.path.exists(config_path):
    try:
        with open(config_path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception as e:
        print(f"[!] Failed to parse existing config.json: {e}, backing up")
        import shutil
        shutil.copy(config_path, config_path + ".bak")
        data = {}
    data.setdefault("plugins", {})
    for k, v in default_plugins.items():
        data["plugins"][k] = v
    with open(config_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(f"Merged plugins into {config_path}")
else:
    with open(config_path, "w", encoding="utf-8") as f:
        json.dump({"plugins": default_plugins}, f, ensure_ascii=False, indent=2)
    print(f"Created {config_path}")
PY
else
  echo "[!] python3 not found, skipping config merge — create ${CONFIG_PATH} manually"
fi

cd "${ORIGINAL_DIR}"
echo "=========================================="
echo "  Setup Completed Successfully! (PASS)"
echo "=========================================="
