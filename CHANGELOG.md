# Changelog

### Unreleased

- 법률 사실성 가드를 `lazyel-others` 훅 그룹에 등록한다. 호스트와 doctor가 같은 상대 경로 명령을 사용하므로 `${PLUGIN_ROOT}` 치환이 필요 없다.
- 코어 `eba8638`의 `edit_file`·`multi_replace_file_content`와 작업 폴더 기준 상대 경로를 지원한다. `generate_document`·`fill_form`의 중복 가드 호출을 없앴다. 계약 v1 스키마 세 개의 내용은 그대로다.
- 스킬 12개의 이름은 유지하고 상세 설명·트리거는 각 스킬 본문으로 옮겼다. `humanize-korean`은 복원 시 기존 0.5.2 해시를 그대로 검사한다. 법률 초안 고지와 완료 관문을 담은 코어 세션 안내는 유지한다. Workspace와 겹치던 이름은 Workspace에서만 `ws-`로 바뀐다.
- 단일 일반 텍스트 쓰기는 실제 파일과 전체 입력의 일치 및 법률 신호 부재를 확인한 뒤 도메인 모듈을 생략한다. 나머지는 기존 경로·본문 검사를 거친다. 등록된 훅 CLI와 인프로세스 `runLegalPostToolUse`가 같은 상태·출력을 반환한다.

### Added — Lazyel 애드온 구조 (0.6.0)

- `lazyel.addon.json`, `lazyel/routing.json`: 코어가 형제 폴더에서 이 플러그인을 찾는다. 업무 종류 10개, 역할 9개. 모델 이름 없이 등급과 사고 수준만 적었다. 법률 초안·판결문·사실성 검증·표찰·개인정보·웹 채증·자금 흐름은 보호 종류이고 위임 금지다. 능력 이름은 lazyel-workspace와 겹치지 않게 골랐다.
- `lazyel/contract/`: 코어 계약 스키마 사본과 `PIN.json`(코어 커밋 3950f5c).
- `lazyel-others doctor`(`scripts/lazyel_doctor.py`, 표준 라이브러리만): 계약·매니페스트·라우팅·상시 용량·스킬 크기·훅 출력·법률 고지·옛 폴더·옆 코어를 오프라인으로 검사한다. CI에서도 돈다.
- `lazyel-others check <문서>... [--source]` / `report`(`scripts/lazyel_gate.py`): 완료 관문. 고지 확인과 `verify_legal_factuality.py --strict`를 돌리고 종료 코드와 파일 SHA-256을 `.lazyel-others/receipts/`에 남긴다. 판정은 영수증에서만 나온다: 확인됨 0, 실패 1, 쓰는 법 2, 판정불가 3. 라우팅의 초안 역할과 `legal-draft-builder` 스킬이 이 명령을 완료 확인으로 쓴다.
- `plugin.json`을 공식 스키마에 맞췄다: `interface`, `hooks`, `mcpServers`, `pythonDependencies`를 빼고 `displayName`, `suggestedPrompts`, `extensions.lazyel`을 넣었다. 훅과 MCP 파일은 이름 그대로 둔다.
- 증거설명서와 판결문 구조 분석 머리에 "AI 생성 초안" 고지를 넣었다(소장 초안에는 원래 있었다). `tests/test_lazyel_legal_notice.py`, `tests/test_lazyel_addon.py`.
- `tests/test_lazyel_contract.py`: 코어 체크아웃(`LAZYEL_OTHERS_CORE` 또는 형제 폴더)과 node가 있으면 코어의 registry, classify, 완료 확인 검사로 이 폴더를 읽어 본다. 없으면 건너뛴다.
- `skills/humanize-korean/SKILL.md`를 27,712 B에서 23,515 B로 줄였다. 호스트는 스킬 파일을 24,000 B까지만 읽어 끝의 「주의 사항」·「참고 자료」가 잘리고 있었다. 버전 요약, 부분 재실행 표, 데이터 흐름 그림, 설계 노트 요약, 참고 자료 목록을 원문 그대로 `references/`로 옮기고 자리마다 가리키는 줄을 남겼다. `tests/test_lazyel_skill_split.py`가 되돌려 붙인 결과를 0.5.2 파일 해시와 비교한다.
- `humanize-korean`의 에이전트 등급 표가 세션을 모델 이름(Gemini 세션, Claude 5.5 세션)으로 가르던 것을 등급(세션이 pro 등급 아래/이상)으로 바꿨다. 넘기는 값은 그대로 `flash | pro | inherit` 힌트다.

### Changed — 이름 이식: `lazyothers` → `lazyel-others` (0.6.0)

Lazy 시리즈의 다음 세대인 Lazyel(라젤)의 동반 플러그인으로 옮겼다. 이름 규칙: 문서는 `Lazyel`, 명령·패키지·매니페스트는 소문자 `lazyel`.

- `plugin.json`, `package.json`, `package-lock.json`: 이름 `lazyel-others`, 버전 0.6.0. `package.json`에 `private: true`(레지스트리 등록 방지)와 `bin`을 넣었다. 설명에서 특정 모델 이름을 뺐다.
- `bin/lazyel-others`(`.cmd`, `.ps1`)가 새 명령이다. `bin/lazyothers`(`.cmd`, `.ps1`)는 0.6 한 버전 동안 별칭으로 남는다: 새 이름을 stderr로 알리고 같은 인자로 새 명령을 부른다. 0.7에서 지운다.
- 환경변수 `LO_PYTHON` → `LAZYEL_OTHERS_PYTHON`. 옛 이름은 0.6 동안 읽고 쓸 때마다 알린다(`bin/`, `scripts/py`).
- `install.sh`, `install.ps1`: 설치 묶음이 `lazyel`, `lazyel-forensic`, `lazyel-others`, `lazyel-diagram`으로 바뀌었다. 옛 `LAZYANTIGRAVITY` 빌드 단계는 코어 `lazyel doctor`로 바뀌었다(코어는 빌드가 없다). 원격이 아직 등록되지 않아 폴더가 이미 있으면 그대로 쓰고, clone은 자격 증명을 묻지 않고 실패해도 계속한다.
- 형제 플러그인 이름을 가리키던 글을 고쳤다: `legal-case-search`, `court-ruling-analyzer`의 MCP 서버 이름은 `lazyel-forensic_korean_law`다. 오프라인 랜드마크 DB(옛 LAZYANTIGRAVITY)는 Lazyel 묶음에 없다고 적었다.
- `tests/test_install_smoke.py`: 기대 이름을 새 묶음으로 바꾸고 정규식이 하이픈 이름을 받게 했다. `tests/test_lazyel_name_port.py`가 이름 이식을 본다.
- 이 항목 아래의 기록은 옛 이름 그대로 둔다.

### Removed — 미사용 스킬·매니페스트 전용 MCP 및 korean_law_proxy 정리 (0.5.2)

- `skills/convert-documents-to-markdown`: `korean-doc-parser` 및 `kordoc`과 기능이 중복되는 외부 안내 전용 스킬 삭제.
- `skills/developer-resources`: 정적 데이터셋 의존 스킬 및 관련 스크립트(`scripts/query_dev_resources.py`), 단위 테스트(`tests/test_query_dev_resources.py`) 삭제.
- `mcp/grep_app`, `mcp/xds`: 실제 서버 패키지가 없는 매니페스트 전용 스펙 디렉터리 삭제, `plugin.json` 및 `package.json` 키워드 정리.
- `korean_law_proxy`: `mcp_config.json` 프록시 항목 및 래퍼(`scripts/korean_law_mcp_wrapper.mjs`) 제거. `legal-case-search` 스킬은 `lazyforensic_korean_law`(실시간 API)와 `lazyantigravity_korean_law_offline`(오프라인 랜드마크 DB)을 직접 호출하도록 경로 재설정.

### Changed — Claude Opus/Sonnet 5.5 및 Gemini 3.8 Flash 세션 모델 연동 대응 (0.5.1)

- `plugin.json`: Gemini 3.8 Flash 외 Claude Opus 5.5 / Sonnet 5.5 세션 모델 지원 명시 및 버전 패치 갱신 (0.5.1).
- `package.json`: 버전 0.5.1. `npm test`는 `scripts/run_tests.mjs`가 repo `.venv` python을 먼저 찾아 pytest를 돌린다(Windows `.venv/Scripts/python.exe` 포함). 시스템 python에 `olefile`이 없어 1건 실패하던 문제 해소.
- `skills/humanize-korean`: 서브에이전트 모델 힌트에 Claude 5.5 세션 `inherit` 및 Gemini 세션 `pro` 가이드 반영.

### Changed — Gemini 3.8 Flash session default

- `plugin.json` description and longDescription name Google Antigravity + Gemini 3.8 Flash as the session default.

### Fixed — Humanize SKILL_ROOT, hook matchers, Guard Pack sync, High-Fidelity branding

- `scripts/resolve_plugin_root.py`: Antigravity `${PLUGIN_ROOT}` / `plugin.json` walk-up. Stops at a real plugin root; never returns `C:\`.
- `hooks.json` PostToolUse matchers include `write_file`/`WriteToFile`/`Bash`/`Shell`.
- Guard Pack files resynced from canonical lazyforensic (`markdown_structure_guard`, `stop_claim_guard`, `coverage_audit`).
- `--high-fidelity` help and docs describe a local evidence-tag/morpheme gate. No Vertex API call.

### Added — Section 5.1 #3 한국사 사건/조약/학술논문 날조 차단 & Section 5.1 #4 불가능한 사법절차 차단 & Section 7-8 팩트체크 헬스체크 (100점 감사)

- `scripts/verify_legal_factuality.py`:
  * **Section 5.1 #3 한국사 사건 및 조약 날조 차단**: 한자 숫자(`四`, `五`, `二` 등) 및 한자 접두사(`第`), 한자 사건명(`甲午改革`, `乙巳條約`, `東學農民`, `壬辰倭亂` 등) 지원 및 단일 발생 사건/개혁(`을미개혁`, `을미사변`, `한일병합조약`, `조미수호통상조약`, `한일기본조약`, `남북기본합의서`, `4·19 혁명`, `5·18 민주화운동`, `6월 민주항쟁`) 2차 이상 차수 날조 전수 차단.
  * **Section 5.1 #3 학술 논문 및 저널 인용 날조 차단**: 실존하지 않는 가짜 학술지/논문집(`대한인공지능법학회지`, `한국사이버포렌식학회논문집`, `한국디지털증거법학회지` 등) 및 미래 연도(> 2026년) 학술 논문 인용 날조를 기계적으로 차단.
  * **Section 5.1 #4 불가능한 사법 절차 날조 차단**: 대한민국 실정법(형사소송법 제448조, 제246조, 헌법 제12조, 제111조 등)상 성립할 수 없는 사법 절차(`대검찰청의 약식명령 청구`, `고등검찰청의 약식기소`, `경찰의 영장 직접 청구`, `경찰의 직접 기소/공소제기`, `헌법재판소의 징역형 선고`, `민사소송에서의 징역형 선고`, `형사소송의 원고` 등)를 문장 내 장문 복문 수식어(25자 이상)와 상관없이 탐지하며, 상급 검찰청의 합법적인 수사 지휘/검토 지시 문맥은 허용하도록 음성 룩어헤드 완비.
  * **Section 7-8 종합 헬스체크 CLI (`--health-check`)**: 법령 조문, 판례 연도, 법원 명칭, 관공서 및 학술지 명칭, 역사적 사건(한자 차수 포함), 사법 절차(장문 복문 포함), Evidence-First 프로토콜 전수 10대 카테고리 기계적 테스트 및 100점 만점 판정 시스템 신설.
- `skills/legal-draft-builder/SKILL.md`: Section 5.1 #3 & #4 방어 프로토콜 및 `--health-check` 명령어 가이드, 트리거 동기화 추가.
- `tests/test_verify_legal_factuality.py`: 역사 사건 날조 차단, 한자 차수/단일 사건 차단, 사법 절차 날조 차단(장문 복문), 학술 인용 날조 차단, 종합 헬스체크 100점 검증 테스트 추가 (총 32개 전수 통과).

### Added — Section 5.1 #2 공공기관 및 폐지 부처 명칭 날조 차단 & Section 6 Legal Claim Ledger 프로토콜

- `scripts/verify_legal_factuality.py`: 가짜 법원 명칭(`FABRICATED_COURT_RE`, e.g. 서울민사지방법원, 한국연방법원 등) 및 가짜 공공기관/위원회(`FABRICATED_AGENCY_RE`, e.g. 사이버수사처, 디지털포렌식청, 개인정보보호청 등)를 한국어 조사/접미사(`와`, `과`, `도`, `만`, `은`, `는`, `이`, `가` 등) 전수 결합 경계로 완벽 탐지. 폐지된 25개 구 정부 부처명(`ABOLISHED_GOV_AGENCIES`)의 현행 승계 부처 병기 시 경고 처리 및 `--allow-historical` 플래그 지원. `verify_legal_text`에 `claim_ledger_path` 연동 직접 지원.
- `scripts/verify_claim_ledger.py`: Section 6 Legal Claim Ledger 프로토콜 검증기 신설 — 2개 이상의 독립 도메인(IPv4 직접 지원) 또는 2개 이상의 독립 법령/판례 출처(민법·형법뿐만 아니라 근로기준법, 저작권법, 특허법, 자본시장법 등 26대 법률 전수 지원), 서문/메타데이터 테이블 선행 마크다운 문서 파싱 강건화, 명시적 반증 검색(Counter-Search) / 반대 법리 검증, 1차 출처 명시, 소장/준비서면 인용 잠금(`[Claim X]`는 `VERIFIED` 상태만 인용 허용) 검증.
- `scripts/generate_legal_draft.py`: `--claim-ledger` CLI 옵션 및 `generate()` 파라미터 신설, 문자열 사실관계 목록 입력 호환성 확장.
- `scripts/legal_factuality_guard.mjs`: `claim-ledger.md` / `claim_ledger.md` 자동 탐지 시 `--claim-ledger` 연동 검증 자동 실행.
- `scripts/verify_legal_factuality.py --claim-ledger <path>`: 법률 문서 초안 검증 시 Claim Ledger 연계 검증 지원.
- 단위 테스트 신설 및 보강: `tests/test_verify_legal_claim_ledger.py` 신설(9개), `tests/test_verify_legal_factuality.py`에 날조 법원/기관 조사 결합, 역사적 부처 병기, 소장 생성기 원장 연동 테스트 추가.

### Added — Guard Pack 도입 (GUARD_PACK_VERSION 1.0.0, canonical: lazyforensic)

- `hooks.json` 신설 + `plugin.json`에 `hooks` 필드 등록 — 이 플러그인은 지금까지 훅 방어선이 전무했다.
- **markdown_structure_guard.mjs** (`scripts/`): 문서 쓰기 직후 생성 파이프라인 스트리핑(빈 링크 `[](`, 빈 불릿 `-  : `, 빈 강조, 고아 `$수식`, 미닫힘 코드펜스, 표 열 불일치)을 탐지한다. PostToolUse(문서 쓰기 + bash 리다이렉트)에 FAIL_CLOSED 배선. `--check <path…>` 일괄 검사 모드 포함.
- **coverage_audit.mjs** (`scripts/`, synced from canonical): 원문 대조 커버리지 감사 도구. `--source` 원문 파일 없이는 실행을 거부해 순환 감사를 구조적으로 차단하고, 항목별 원문 행 → 산출 위치 매핑 수신증을 남긴다.
- **stop_claim_guard.mjs** (`scripts/`): Stop/SubagentStop 에서 최종 메시지가 완료 선언(완료/전수/100%/모두 통과)인데 반증 가능한 증거(실행 명령, 테스트 수, 산출물 경로, 커밋 SHA)가 없으면 `{"decision":"block"}`으로 증거 첨부를 요구한다. `stop_hook_active` 존중(무한 루프 없음), 페이로드 판독 불가 시 no-op, 절대 non-zero로 빠지지 않는다.
- 배선 정책: 타 플러그인과 동일한 FAIL_CLOSED 원칙(문서 쓰기 가드) + Stop 가드는 정책 미기재(스크립트가 자체적으로 항상 exit 0). 훅 페이로드 규약은 lazyforensic/hallucination_guard와 Antigravity codex-hook 계약을 따른다.
