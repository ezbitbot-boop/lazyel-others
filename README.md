# Lazyel Others (v0.6.0)

라젤 아더스(Lazyel Others)는 Lazyel 코어 옆에 두는 동반 플러그인이다. 한국어 법률 문서 도구를 묶었다. 0.5.2까지의 이름은 `lazyothers`였다 (옮기는 법은 아래 "옛 이름에서 옮기기").

**필요할 때만 활성화하세요 (enable only as needed).** 사용하지 않는 프로필에서는 호스트에서 이 플러그인을 끄고, 코어가 탐색하는 형제 폴더에서도 제외하세요(예: 필요한 플러그인만 둔 전용 프로필·`LAZYEL_ADDONS_DIR`). 호스트를 끄면 이 플러그인의 훅·스킬이 빠지지만 코어가 여전히 발견하면 세션에 안내 한 줄이 남습니다.

`lazyel-workspace`와 함께 쓸 때도 이 플러그인의 스킬 12개는 이름이 그대로입니다. 예를 들어 `/legal-draft-builder`는 이 플러그인의 법률 초안 도구이고 `/ws-legal-draft-builder`는 Workspace 쪽입니다. 겹치던 스킬은 Workspace 쪽만 `ws-`가 붙었으므로 Workspace 스킬을 직접 호출하던 명령에서만 접두사를 붙이세요.

[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-blue.svg?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![Node 20+](https://img.shields.io/badge/Node-20%2B-brightgreen.svg?style=flat-square&logo=node.js&logoColor=white)](https://nodejs.org/)

> **Korean legal document toolkit**  
> Standalone parsers for HWP/HWPX/PDF documents, automated court evidence binders, PII redaction, financial flow analysis, and Korean prose rewriting.

한국형 리걸테크(Legal-Tech), 공문서 처리(HWP/HWPX), 개인정보 마스킹, 증거 바인더 및 한국어 AI 윤문(Humanize KR) 도구 모음입니다.

## 📦 포함된 도구 및 스킬 (Bundled Skills & Tools)

### 1. 한국어 AI 티 제거 및 윤문 엔진 (Humanize KR · im-not-ai)
*   **`humanize-korean`**: LLM(ChatGPT, Claude, Gemini 등)이 작성한 한글 텍스트에서 AI 특유의 번역투, 기계적 병렬, 관용구, 접속사 남발 등 10대 카테고리 71개 패턴을 탐지하여 사실·주장·수치 등 의미는 100% 보존하고 문체와 리듬만 자연스러운 한국어로 재작성. (`scripts/prepare_monolith_input.py`, `scripts/verify_gates.py`)
    *   품질 기준선 계측: `python scripts/eval_baseline.py --k 3` (claude CLI 필요, `--dry-run`으로 계획만 출력) → `scripts/eval_compare.py 이전.json 이후.json`으로 두 스냅샷 대조. 픽스처는 `tests/fixtures.json`
*   **`humanize`**: `/humanize` 단축 명령 엔트리포인트 (Fast 모드 / 정밀 모드)
*   **`humanize-redo`**: `/humanize-redo` 2차 윤문 및 부분 조정 엔트리포인트

### 2. 리걸테크 및 공문서 파이프라인 (Legal-Tech & Documents)
*   **`korean-doc-parser`**: 한컴 오피스 무설치 환경에서 `HWPX`, `HWP 5.0`, `PDF` 본문, 표, 메타데이터 추출. (`scripts/parse_korean_doc.py`)
    *   HWPX(OWPML)는 XML 네임스페이스에 의존하지 않는 로컬 이름 매칭으로 파싱하므로 한컴 버전과 무관하게 동작합니다. 본문 `text`에서 표 셀 내용은 제외되고 `tables`로 별도 제공되어 중복이 없습니다.
    *   HWP 5.0은 `hwp-hwpx-parser` 우선. 미설치/실패 시 OLE 원시 스트림 폴백은 **휴리스틱 추출**이라 깨진 문자가 남고 표/개요 구조는 유실됩니다(결과 JSON `metadata.quality = "rough"`로 표시). 정확한 추출이 필요하면 `pip install hwp-hwpx-parser`.
    *   휴리스틱 추출(`quality="rough"`)은 기본 경고만 하고 JSON에 `quality` 필드가 항상 포함됩니다. `--strict` 지정 시 `parse_korean_doc.py`는 rough 결과를 exit 2로 거부합니다.
*   **`court-evidence-stamper`**: 대법원 전자소송(ECFS) 표준 규격 `[갑 제O호증]` / `[을 제O호증]` 증거 표찰 박스 및 Bates 번호 스탬핑, `증거설명서` 자동 생성.
    *   표찰 박스 폭은 라벨 길이에 맞춰 자동 계산되고, `--margin`으로 우측 여백을 조정할 수 있습니다(인장·전송표와 겹칠 때).
    *   증거설명서는 실제 증거 JSON 없이 생성하면 본문 머리/끝에 **"[샘플 자동 생성본 — 법원 제출 금지]"** 워터마크가 들어갑니다.
*   **`legal-case-search`**: 국가법령정보센터 Open API 및 대법원 판례 시맨틱 검색. (`lazyel-forensic` 플러그인 설치 시 활성화, optional)
*   **`korean-pii-masker`**: 주민·외국인등록번호(체크섬 검증)·전화·카드(Luhn)·계좌·이메일·여권·운전면허 자동 마스킹으로 제출본 비식별화. 날짜 오탐 방지, 처리 통계 리포트, `--vault` 가역 토큰 치환 지원. (`scripts/mask_korean_pii.py`)
*   **`court-ruling-analyzer`**: 판결문 섹션 분할(주문/이유/사실), 인용 법령 조문·선고 판례 전수 추출, 쟁점 요약표 골격 생성. (`scripts/analyze_court_ruling.py`, `--verify`, `--morph-grounding`, `--high-fidelity`)
*   **`verify-legal-factuality` & `korean-morph-grounding`**: 법률 문서 조문 상한(민법 1118조 등), 판례 연도·사건부호, 가짜 법원명칭 차단 및 Kiwi 형태소 하이브리드 어휘 일치도 감사, Local High-Fidelity 비파라메트릭 게이트(증거 태그·형태소 overlap, Vertex API 호출 없음). (`scripts/verify_legal_factuality.py`, `scripts/korean_morph_grounding.py`)

### 3. 디지털 포렌식·증거 분석 (Forensic & Evidence)
*   **`evidence-integrity-audit`**: 증거 폴더 전수 SHA-256/MD5/SHA-1 감사, 제출용 보고서 기재 해시와의 대조([일치/불일치/미측정] 판정표), 무결성 증명서(Chain of Custody Verification Sheet) 자동 생성. (`scripts/audit_evidence_integrity.py`)
*   **`web-evidence-capture`**: playwright MCP 채증 파이프라인 — 웹 게시물·SNS·기사 캡처 직후 URL·시각·SHA-256을 결합한 채증 기록 생성, 서증 표찰 연계. (`scripts/certify_evidence_file.py`)
*   **`financial-flow-tracer`**: 은행 거래내역(CSV/XLSX) 자금 흐름 분석 — 상대방별 랭킹, 단기 자금 순환(출금→재입금) 의심 감지, 입금원→출금처 홉 체인, Mermaid 흐름도. (`scripts/trace_financial_flow.py`)
*   **`sqlite-evidence-query`**: 압수 SQLite DB 읽기전용 즉석 분석 — 스키마 자동 파악, SELECT 전용 강제, 삭제 레코드 잔존 흔적(본 파일+WAL/저널) 키워드 검색. (`scripts/query_evidence_db.py`)

### 4. 법률 문서 자동화 (Legal Drafting)
*   **`legal-draft-builder`**: 사실관계 메모+증거 목록으로 소장·준비서면·고소장·내용증명 초안 생성 — 청구취지/청구원인 분리, 본문 증거 라벨 자동 인용(입증방법 결합), 변호사 검토 고지 강제. (`scripts/generate_legal_draft.py`)
*   **`court-pdf-binder`**: 표찰된 서증 PDF를 호증별 북마크 트리로 병합하고, ECFS 용량 한계(50MB) 초과 시 자동 분할. 증거설명서 evidence.json 호환. (`scripts/bind_court_pdf.py`)

### 5. 확장 MCP 도구 모음 (Bundled MCP Tools)
*   **`kordoc`**: 한국 공문서(HWP3-5/HWPX/PDF/XLSX/DOCX) 파싱, 서식 입력, 직인 날인, 비식별화(Redact) — npm [`kordoc`](https://www.npmjs.com/package/kordoc) 실제 서버 연결 (`npx -y -p kordoc@4.14.2 kordoc-mcp`, **버전 고정**). 툴 스펙: `mcp/kordoc/*.json` (15개)
*   **`context7`**: 공식 라이브러리 및 최신 프레임워크 실시간 문서 조회 — Upstash 공식 패키지 (`npx -y @upstash/context7-mcp@4.0.4`, 버전 고정)
*   **`playwright`**: 웹 자동화·채증 — 게시물·SNS·기사 스크린샷/PDF 캡처 (microsoft `@playwright/mcp@0.0.79`, 버전 고정). 캡처 직후 `certify_evidence_file.py`로 인증
*   **`sequential-thinking`**: 순차적 심층 추론 — 포렌식 인과관계 역추적·다층 쟁점 분석 (modelcontextprotocol 공식 서버 `@modelcontextprotocol/server-sequential-thinking@2026.7.4`, 버전 고정)

> MCP 등록: 호스트가 `mcp_config.json`의 4개 서버(kordoc/context7/playwright/sequential-thinking)를 직접 읽는다. 서버 이름은 `lazyel-others_<서버>`로 붙는다. `npm run setup`은 검증 + 레거시 미러만 수행.
> 주의: `npm run setup`은 풀설치가 아닙니다. Python 의존성은 `pip install -r requirements.txt`로 별도 설치해야 합니다 (setup 내 pip 시도는 실패해도 경고만 하고 exit 0).
> 최소 설치가 필요하면 `pip install olefile pymupdf`라도 실행하십시오.

---

## 🚀 빠른 시작 (Quick Start)

```bash
# 의존성
pip install -r requirements.txt   # olefile, pymupdf, pypdf 등
# 또는 최소: pip install olefile pymupdf

# 1. 한국어 AI 티 제거 및 윤문 (Humanize KR)
# 자연어 트리거: "이 글 AI 티 없애줘", "사람이 쓴 것처럼 윤문해줘", "/humanize"
python scripts/prepare_monolith_input.py --text "초안 텍스트..." --genre essay
python scripts/verify_gates.py --before 01_input.txt --after final.md --genre essay

# 2. HWPX/HWP/PDF 문서 마크다운 추출
python scripts/parse_korean_doc.py "압수문서.hwpx" --markdown --output parsed.md
python scripts/parse_korean_doc.py "계약서.hwp" --output parsed.json
python scripts/parse_korean_doc.py "판결문.pdf" --markdown --output parsed.md

# 3. 대법원 전자소송 서증 표찰 스탬핑 (기본: 전 페이지 표찰 + Bates 번호)
# 한글 폰트 없으면 기본 거부됨. 깨짐 감수 시 --allow-broken-font 명시.
python scripts/stamp_evidence.py "증거.pdf" --output "갑제1호증_증거.pdf" --label "갑 제1호증"
python scripts/stamp_evidence.py "증거.pdf" --output "갑제1호증_증거.pdf" --label "갑 제1호증" --first-only  # 첫 페이지만

# 4. 증거설명서 마크다운 생성 (파일 경로의 전체 SHA-256 자동 기재)
# 실제 증거 없이 샘플 생성 시 --allow-sample 필수 + 파일명에 _SAMPLE_ 권장.
python scripts/generate_evidence_doc.py --input-json evidence.json --output "증거설명서.md" --case-num "2024가합12345"
```

## 설치

```powershell
# Windows
powershell -ExecutionPolicy Bypass -File install.ps1

# macOS / Linux (bash 3.2 호환)
bash install.sh
```

설치 스크립트는 4개 플러그인(코어 `lazyel`, `lazyel-forensic`, `lazyel-others`, `lazyel-diagram`)을 같은 폴더(`~/.gemini/config/plugins`) 아래에 두고, 코어 doctor, korean-law-mcp 빌드, `pip install`, `config.json` 병합까지 수행합니다. 코어는 형제 폴더에서 `lazyel.addon.json`을 찾으므로 넷이 같은 폴더에 있어야 합니다.

2026-12-10 현재 `lazyel-*` 원격 저장소는 등록되지 않았습니다. 폴더를 직접 `~/.gemini/config/plugins/lazyel-others`에 두면 스크립트는 그 폴더를 그대로 씁니다(clone 실패는 경고만 내고 계속합니다).

```bash
bash install.sh --check   # 설치 없이 현재 환경 진단만
```

- 시스템 Python이 externally-managed(PEP 668)면 pip 대신 `lazyel-others/.venv`에 설치되고 안내가 출력됩니다.
- lazyel-forensic의 선택 의존성(pillow·faster-whisper·sherlock·kiwipiepy)도 `~/.lfenv`에 함께 설치됩니다.

### CLI 래퍼

```bash
export PATH="$PWD/bin:$PATH"   # 또는 bin/lazyel-others를 /usr/local/bin에 링크

lazyel-others doc <파일>          # HWP/HWPX/PDF 텍스트 추출
lazyel-others sheet <e.json>      # 증거설명서 (lazyel-forensic export 출력 호환)
lazyel-others bind <e.json>       # 표찰 PDF 병합 바인더
lazyel-others stamp|pii|ruling|flow|db|integrity|certify|morph|draft ...
```

래퍼는 `LAZYEL_OTHERS_PYTHON` > `lazyel-others/.venv` > `~/.lfenv` > 시스템 `python3` 순으로
인터프리터를 고릅니다 — install.sh가 `.venv` 폴백을 쓴 경우에도 의존성을 찾습니다.
스킬 없이 터미널에서 스크립트를 직접 부를 때 사용하세요.

**Windows**: `bin\lazyel-others.cmd`가 `lazyel-others.ps1`을 부르는 진입점입니다.
`bin\`을 PATH에 추가하면 cmd/PowerShell 어디서든 `lazyel-others doc <파일>`이
동작합니다. 인터프리터 우선순위는 `%LAZYEL_OTHERS_PYTHON%` > `.venv\Scripts\python.exe` >
`%USERPROFILE%\.lfenv` > `python` > `py`입니다.

### 옛 이름에서 옮기기

| 0.5.2까지 | 0.6.0부터 | 옛 이름은 |
|---|---|---|
| 플러그인·패키지 `lazyothers` | `lazyel-others` | 쓰지 않는다. 폴더 이름도 `lazyel-others`로 바꾼다 |
| 명령 `lazyothers …` (`.cmd`, `.ps1` 포함) | `lazyel-others …` | 0.6 한 버전 동안 별칭으로 남는다. 새 이름을 stderr로 알리고 같은 인자로 새 명령을 부른다. 0.7에서 지운다 |
| 환경변수 `LO_PYTHON` | `LAZYEL_OTHERS_PYTHON` | 0.6 한 버전 동안 읽고, 쓸 때마다 새 이름을 알린다. 0.7에서 읽지 않는다 |
| MCP 서버 `lazyothers_kordoc` 등 | `lazyel-others_kordoc` 등 | 호스트가 플러그인 이름으로 붙이는 접두사라 별칭이 없다 |

옛 `lazyothers` 폴더가 플러그인 폴더에 남아 있으면 훅과 스킬이 두 번 실린다. 치우는 일은 사용자가 한다.

### Lazyel 애드온

Lazyel 코어는 자기 형제 폴더에서 `lazyel.addon.json`을 읽어 이 플러그인을 애드온으로 찾는다. 코어는 매니페스트와 라우팅 조각만 읽고 이 플러그인의 코드를 실행하지 않는다. 코어가 없어도 이 플러그인은 그대로 돈다.

- `lazyel.addon.json`: 계약 v1. 능력은 lazyel-workspace와 겹치지 않는 것만 적었다(`legal.case_search`, `legal.factuality`, `evidence.*`). 상태 폴더 `.lazyel-others/`, 환경변수 접두사 `LAZYEL_OTHERS_`. 상시 규칙은 없다. 12개 스킬의 이름과 짧은 설명만 카탈로그에 실리고, 전체 적용 범위와 사용법은 각 `SKILL.md` 본문에 있다. 상시 예산 600 B에는 코어가 붙이는 애드온 이름·버전·줄바꿈까지 포함한다.
- `lazyel/routing.json`: 업무 종류 10개(법률 초안, 판결문, 법령 조회, 사실성 검증, 표찰·바인더, 한글 문서, 개인정보, 윤문, 웹 채증, 자금 흐름)와 역할 9개. 모델 이름 없이 등급(`pro`)과 사고 수준만 요청한다. 법률 초안·판결문·사실성 검증은 위임 금지이고 `flash`, `flash-lite` 자리를 받지 않는다. 증거·개인정보가 걸린 종류는 보호 종류로 적어 코어가 위임을 막는다.
- `lazyel/contract/`: 코어 계약 스키마 사본 3개. `PIN.json`의 SHA-256과 바이트 단위로 같아야 한다.
- `lazyel-others doctor`: 오프라인 검사. 계약 사본, `plugin.json` 공식 스키마, 매니페스트·라우팅, 상시 용량(규칙 1,500 B, 세션 한 줄 160 B), 스킬 설명 1,024자와 호스트가 읽는 24,000 B, 훅이 허용 호출에 싣는 글자(20 B 이하), 법률 산출물 고지, 옛 폴더, 옆의 코어를 본다. FAIL이 있으면 종료 코드 1이다.
- `lazyel-others check <문서>... [--source <사실관계>]`: 완료 관문. 문서마다 고지 확인(초안, 변호사 검토, AI 생성 표시)과 `verify_legal_factuality.py --strict`를 실제로 돌리고, 종료 코드와 파일 SHA-256을 `.lazyel-others/receipts/`에 영수증으로 남긴다(`LAZYEL_OTHERS_STATE_DIR`로 바꿀 수 있다). `lazyel-others report`는 가장 최근 영수증만 보고 판정한다. 종료 코드는 코어와 같다: 확인됨 0, 실패 1, 쓰는 법이 틀림 2, 판정불가 3(영수증 없음, 시간 초과, 확인한 뒤 파일이 바뀜). 형식·상한·고지만 보는 검사이고 1차 원문 대조와 법률 판단은 변호사가 한다.

  ```bash
  lazyel-others draft -i draft.json -o 준비서면_초안.md
  lazyel-others check 준비서면_초안.md --source 사실관계.txt   # lazyel brief --done 에 그대로 쓴다
  ```

코어 `eba8638`의 `edit_file`·`multi_replace_file_content`에도 쓰기 후 법률 검사를 적용한다. 셸·MCP 훅은 유지하며 `generate_document`·`fill_form`은 각각 한 번만 검사한다. 이 훅은 파일을 쓰기 전 승인을 대신하지 않으며 완료 영수증도 만들지 않는다. `--done`에는 해당 문서를 지정한 `lazyel-others check`를 쓴다. `doctor`는 설치 검사이고 `report`는 지난 검사 조회다. 코어 실행 기록 `.lazyel/`과 문서 검사 영수증 `.lazyel-others/receipts/`는 별개다.

일반 텍스트 쓰기에서는 전체 입력과 실제 작은 `.txt`·`.md` 파일의 바이트가 같고, 경로와 내용 모두에 법률 신호가 없을 때만 법률 검사 모듈을 읽지 않는다. 경로·내용 신호가 있거나, 쓰기 결과가 다르거나, 대상이 모호하거나, 편집·셸·MCP 호출이면 기존 범위 판정으로 보낸다. 이 판정은 `.txt`·`.md` 경로와 본문 앞 2,000자를 보므로 모든 형식·모든 문장에 대한 검증은 아니다.

`plugin.json`은 공식 스키마에 있는 키만 쓴다. 훅(`hooks.json`)과 MCP 서버(`mcp_config.json`)는 코어 lazyel과 같이 플러그인 폴더의 정해진 파일 이름으로 둔다.

## 요구사항

- Python >=3.12 (CI 및 지원 기준), Node.js >=18 (외부 변환기 선택 시 Node 20+ 필요)
- 한글 표찰 폰트: 시스템 폰트를 자동 탐색합니다 (macOS AppleSDGothicNeo / Windows 맑은고딕 / Linux NanumGothic). 해당 폰트가 없으면 `scripts/NotoSansKR-Regular.ttf` 또는 `.otf`를 배치하세요. 폰트가 전혀 없으면 `stamp_evidence.py`는 exit 1로 거부됩니다 (`--allow-broken-font` 명시 시에만 깨짐 감수 출력).

## 🧪 테스트

```bash
pip install pytest
pytest -q
```

GitHub Actions CI가 `.github/workflows/ci.yml`에서 push/PR마다 pytest(한글 폰트 설치 포함 — 표찰 테스트가 스킵 없이 실행됨), `sync-mcp.mjs` 검증, 전체 JSON 유효성 검사를 수행합니다.

## 🗺️ 로드맵 (다음 작업)

- [ ] `kordoc` 고급 기능 검증: `place_seal`, `redact_document`, `generate_document` 등 나머지 툴 실문서 통합 테스트
- [ ] 스캔본 PDF OCR 연동 (`docling` 등 — `requirements.txt` 주석 참조)
- [ ] 실제 HWP 5.0 바이너리 샘플 파일 기반 회귀 테스트
- 법령 상한 수동 대조 기록: `python scripts/check_statute_refresh.py` → `version: 2026.09, entries: 28` (외부망 호출 없음, law.go.kr 직접 대조용)
- 갱신 후 `python scripts/verify_legal_factuality.py --health-check` 통과 확인 (`statute_bounds.json` + `statute_subarticles.json` 함께 갱신)

## Lazyel 묶음 (레포 경계)

- `lazyel` — 코어: `/lz` 실행기, 원소 등급표, 범용 가드, doctor. 옛 `LAZYANTIGRAVITY`의 런타임 우산 자리를 대신한다(우산의 훅 집계·공유 스킬·번들 MCP는 옮기지 않았다)
- `lazyel-forensic` — 포렌식/한국법률 도메인 플러그인 (옛 `lazyforensic`)
- `lazyel-others` (본 레포) — 리걸 문서·HWP·humanize 도메인 플러그인 (옛 `lazyothers`)
- `lazyel-diagram` — 다이어그램 플러그인 (옛 `lazydiagram`, 2026-09에 이 레포에서 분리)
- [`korean-law-mcp`](https://github.com/owner-org/korean-law-mcp) — 한국법 조회 MCP 서버 (lazyel-forensic 내 번들 또는 실시간 API)

공유 자산: `scripts/coverage_audit.mjs`의 캐노니컬 사본은 lazyel-forensic(옛 lazyforensic) 쪽이다. 2026-12-10 `cmp` 대조에서
이 레포의 사본은 lazyel-forensic 사본과 14번째 줄부터 다르다. 맞추는 일은 따로 한다.
