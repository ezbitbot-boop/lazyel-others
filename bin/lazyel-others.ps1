# lazyel-others.ps1 — bin/lazyel-others의 Windows 네이티브 판 (PowerShell)
# 사용: PATH에 이 bin\ 디렉터리를 추가하면 cmd/PowerShell 어디서든:
#   lazyel-others doc <파일>           (cmd shim: lazyel-others.cmd 경유)
#   powershell -File bin\lazyel-others.ps1 doc <파일>
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent (Split-Path -Parent $PSCommandPath)

# 우선순위: $LAZYEL_OTHERS_PYTHON > install.ps1 폴백이 만든 lazyel-others\.venv > ~/.lfenv > python > py
# 옛 이름 $LO_PYTHON은 0.6 한 버전 동안만 읽고, 쓸 때마다 새 이름을 알린다.
if ($env:LAZYEL_OTHERS_PYTHON) {
    $Py = $env:LAZYEL_OTHERS_PYTHON
} elseif ($env:LO_PYTHON) {
    [Console]::Error.WriteLine('[lazyel-others] LO_PYTHON은 옛 이름이다. LAZYEL_OTHERS_PYTHON으로 바꾼다 (0.7에서 읽지 않는다).')
    $Py = $env:LO_PYTHON
} elseif (Test-Path "$Root\.venv\Scripts\python.exe") {
    $Py = "$Root\.venv\Scripts\python.exe"
} elseif (Test-Path "$env:USERPROFILE\.lfenv\Scripts\python.exe") {
    $Py = "$env:USERPROFILE\.lfenv\Scripts\python.exe"
} elseif (Get-Command python -ErrorAction SilentlyContinue) {
    $Py = "python"
} elseif (Get-Command py -ErrorAction SilentlyContinue) {
    $Py = "py"
} else {
    Write-Error "python을 찾을 수 없습니다. python.org에서 3.11+ 설치 후 재시도하세요."
    exit 2
}

function Usage {
    Write-Host @"
lazyel-others - 법률/문서 스크립트 CLI 래퍼 (로컬 전용, Windows)

  lazyel-others doc <파일>            HWP/HWPX/PDF 문서 텍스트 추출
  lazyel-others sheet <evidence.json> 증거설명서 생성 (lazyel-forensic export 출력 호환)
  lazyel-others stamp <pdf>           증거 표찰 스탬핑
  lazyel-others bind <evidence.json>  표찰 PDF 병합 바인더 (ECFS 용량 분할)
  lazyel-others draft                 법률 문서 초안 (변호사 검토 전제)
  lazyel-others pii <파일>            한국어 개인정보 마스킹
  lazyel-others ruling <파일>         판결문 구조 분석
  lazyel-others flow <파일>           금융 거래 흐름 추적
  lazyel-others db <쿼리>             증거 DB 조회
  lazyel-others integrity <대상>      증거 무결성 감사
  lazyel-others certify <파일>        증거 파일 인증
  lazyel-others morph <파일>          Kiwi 형태소 그라운딩
  lazyel-others doctor                설치 상태와 Lazyel 애드온 계약 검사 (오프라인)
  lazyel-others check <문서>... [--source <사실관계>]
                                      완료 확인: 고지·사실성 검사를 돌리고 영수증을 남긴다
  lazyel-others report                최근 영수증으로 확인됨(0) / 실패(1) / 판정불가(3)
"@
}

if ($args.Count -lt 1) { Usage; exit 2 }
$cmd = $args[0]
$rest = @($args | Select-Object -Skip 1)

switch ($cmd) {
    "doc"       { $script = "parse_korean_doc.py" }
    "sheet"     { $script = "generate_evidence_doc.py" }
    "stamp"     { $script = "stamp_evidence.py" }
    "bind"      { $script = "bind_court_pdf.py" }
    "draft"     { $script = "generate_legal_draft.py" }
    "pii"       { $script = "mask_korean_pii.py" }
    "ruling"    { $script = "analyze_court_ruling.py" }
    "flow"      { $script = "trace_financial_flow.py" }
    "db"        { $script = "query_evidence_db.py" }
    "integrity" { $script = "audit_evidence_integrity.py" }
    "certify"   { $script = "certify_evidence_file.py" }
    "morph"     { $script = "korean_morph_grounding.py" }
    "doctor"    { $script = "lazyel_doctor.py" }
    "check"     { $script = "lazyel_gate.py"; $rest = @("check") + $rest }
    "report"    { $script = "lazyel_gate.py"; $rest = @("report") + $rest }
    { $_ -in @("-h", "--help", "help") } { Usage; exit 0 }
    default { Write-Error "알 수 없는 명령: $cmd"; Usage; exit 2 }
}

& $Py (Join-Path $Root "scripts\$script") @rest
exit $LASTEXITCODE
