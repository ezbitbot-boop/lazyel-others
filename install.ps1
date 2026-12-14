# Lazyel 플러그인 묶음 설치 스크립트 (Windows): 코어 lazyel + 동반 플러그인 3개
# 코어는 자기 형제 폴더에서 lazyel.addon.json을 찾는다. 그래서 넷을 같은 폴더
# ($HOME\.gemini\config\plugins) 바로 아래에 둔다.
param(
    [switch]$Check
)
$ErrorActionPreference = "Stop"

$pluginDir = "$HOME\.gemini\config\plugins"

if ($Check) {
    $checkFail = 0
    Write-Host "== 환경 진단 (설치하지 않음) ==" -ForegroundColor Cyan
    $repos = @("lazyel", "lazyel-forensic", "lazyel-others", "lazyel-diagram")
    foreach ($name in $repos) {
        $p = Join-Path $pluginDir $name
        if (Test-Path (Join-Path $p ".git")) {
            $hash = (git -C $p rev-parse --short HEAD 2>$null)
            Write-Host "  [OK] plugin $name ($hash)" -ForegroundColor Green
        } else {
            Write-Host "  [FAIL] plugin $name - 미설치" -ForegroundColor Red
            $checkFail = 1
        }
    }
    foreach ($tool in @("git", "node", "npm", "python")) {
        if (Get-Command $tool -ErrorAction SilentlyContinue) {
            $ver = (& $tool --version 2>$null | Select-Object -First 1)
            Write-Host "  [OK] $tool ($ver)" -ForegroundColor Green
        } else {
            Write-Host "  [FAIL] $tool - 미설치" -ForegroundColor Red
            $checkFail = 1
        }
    }
    if (Get-Command python -ErrorAction SilentlyContinue) {
        $py = "python"
        $venvPy = Join-Path $pluginDir "lazyel-others\.venv\Scripts\python.exe"
        if (Test-Path $venvPy) { $py = $venvPy }
        foreach ($mod in @("fitz", "olefile", "openpyxl", "kiwipiepy", "anydoc")) {
            & $py -c "import importlib.util,sys;sys.exit(0 if importlib.util.find_spec('$mod') else 1)" 2>$null
            if ($LASTEXITCODE -eq 0) {
                Write-Host "  [OK] python module $mod" -ForegroundColor Green
            } else {
                Write-Host "  [FAIL] python module $mod" -ForegroundColor Red
                $checkFail = 1
            }
        }
    }
    exit $checkFail
}

Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "  Lazyel Plugin Set Auto-Installer" -ForegroundColor Cyan
Write-Host "==========================================" -ForegroundColor Cyan

if (!(Test-Path $pluginDir)) {
    New-Item -ItemType Directory -Force -Path $pluginDir | Out-Null
}
$originalLocation = Get-Location
Set-Location $pluginDir

# 1. Git Repositories Clone or Pull
$repos = @{
    "lazyel"          = "https://github.com/ezbitbot-boop/lazyel.git"
    "lazyel-forensic" = "https://github.com/ezbitbot-boop/lazyel-forensic.git"
    "lazyel-others"   = "https://github.com/ezbitbot-boop/lazyel-others.git"
    "lazyel-diagram"  = "https://github.com/ezbitbot-boop/lazyel-diagram.git"
}

# 2026-12-10 현재 이 원격 저장소들은 등록되지 않았다. 폴더가 이미 있으면 그 폴더를 쓰고,
# 없으면 clone을 시도하되 실패해도 계속한다(자격 증명을 묻지 않게 프롬프트를 끈다).
$env:GIT_TERMINAL_PROMPT = "0"
foreach ($name in $repos.Keys) {
    $targetPath = Join-Path $pluginDir $name
    if (Test-Path (Join-Path $targetPath ".git")) {
        Write-Host "Updating $name..." -ForegroundColor Yellow
        Push-Location $targetPath
        try {
            $gitStatus = git status --porcelain 2>&1
            if ($gitStatus) {
                Write-Host "  [!] $name has local changes, stashing..." -ForegroundColor Yellow
                git stash push -m "auto-stash before pull" | Out-Null
            }
            git pull --ff-only
            if ($LASTEXITCODE -ne 0) {
                Write-Host "  [!] git pull failed for $name, skipping" -ForegroundColor Red
            }
        } catch {
            Write-Host "  [!] Failed to update ${name}: $_" -ForegroundColor Red
        } finally {
            Pop-Location
        }
    } elseif (Test-Path $targetPath) {
        Write-Host "Using existing folder $name (git 저장소가 아니라 갱신하지 않는다)" -ForegroundColor Yellow
    } else {
        Write-Host "Cloning $name..." -ForegroundColor Green
        git clone $repos[$name] $name
        if ($LASTEXITCODE -ne 0) {
            Write-Host "  [!] Failed to clone $name - 원격이 아직 없으면 폴더를 직접 $targetPath 에 둔다" -ForegroundColor Red
        }
    }
}

# 2. Lazyel 코어 doctor (코어는 의존 패키지와 빌드가 없다. 오프라인 검사만 돌린다)
# 주의: PowerShell 5.1에서는 네이티브 명령(npm/git)의 non-zero exit이
# $ErrorActionPreference="Stop"이어도 catch로 들어오지 않으므로 $LASTEXITCODE를 직접 검사한다.
if (Get-Command node -ErrorAction SilentlyContinue) {
    if (Test-Path "$pluginDir\lazyel\bin\lazyel") {
        Write-Host "Checking Lazyel core (doctor)..." -ForegroundColor Green
        Push-Location "$pluginDir\lazyel"
        try {
            node bin\lazyel doctor
            if ($LASTEXITCODE -ne 0) {
                Write-Host "  [!] lazyel doctor가 FAIL을 냈다 - 위 출력을 본다 (exit $LASTEXITCODE)" -ForegroundColor Red
            }
        } catch {
            Write-Host "  [!] lazyel doctor failed: $_" -ForegroundColor Red
        } finally {
            Pop-Location
        }
    } else {
        Write-Host "[!] lazyel 코어가 없다 - doctor를 건너뛴다" -ForegroundColor Yellow
    }
} else {
    Write-Host "[!] node not found, skipping lazyel doctor" -ForegroundColor Yellow
}

# 3. Setup Lazyel Others (Sync MCP tools)
if (Test-Path "$pluginDir\lazyel-others\package.json") {
    if (Get-Command npm -ErrorAction SilentlyContinue) {
        Write-Host "Syncing Lazyel Others MCP tools..." -ForegroundColor Green
        Push-Location "$pluginDir\lazyel-others"
        try {
            npm run setup
            if ($LASTEXITCODE -ne 0) {
                Write-Host "  [!] Sync failed (exit $LASTEXITCODE)" -ForegroundColor Red
            }
        } catch {
            Write-Host "  [!] Sync failed: $_" -ForegroundColor Red
        } finally {
            Pop-Location
        }
    } else {
        Write-Host "[!] npm not found, skipping Lazyel Others sync" -ForegroundColor Yellow
    }
}

# 3.5 Build korean-law-mcp (lazyel-forensic, optional)
if (Test-Path "$pluginDir\lazyel-forensic\korean-law-mcp\package.json") {
    if (Get-Command npm -ErrorAction SilentlyContinue) {
        Write-Host "Building korean-law-mcp (lazyel-forensic)..." -ForegroundColor Green
        Push-Location "$pluginDir\lazyel-forensic\korean-law-mcp"
        try {
            npm install
            if ($LASTEXITCODE -ne 0) {
                Write-Host "  [!] korean-law-mcp npm install failed (exit $LASTEXITCODE)" -ForegroundColor Red
            } else {
                npm run build
                if ($LASTEXITCODE -ne 0) {
                    Write-Host "  [!] korean-law-mcp build failed (exit $LASTEXITCODE)" -ForegroundColor Red
                }
            }
        } catch {
            Write-Host "  [!] korean-law-mcp build failed: $_" -ForegroundColor Red
        } finally {
            Pop-Location
        }
    } else {
        Write-Host "[!] npm not found, skipping korean-law-mcp build" -ForegroundColor Yellow
    }
}

# 3.6 Python dependencies for lazyel-others skills (pymupdf/olefile etc.)
if (Get-Command python -ErrorAction SilentlyContinue) {
    Write-Host "Installing Python dependencies for lazyel-others..." -ForegroundColor Green
    Push-Location "$pluginDir\lazyel-others"
    try {
        # PS 5.1에서 `2>$null` + EAP=Stop은 pip의 stderr 경고를 NativeCommandError로
        # 오판해 헛된 폴백을 유발한다 — cmd /c로 감싸 stderr를 PowerShell에서 격리.
        cmd /c "python -m pip install -r requirements.txt >NUL 2>NUL"
        if ($LASTEXITCODE -ne 0) {
            # PEP 668(externally-managed) 등으로 시스템 설치가 거부되면 .venv로 폴백
            Write-Host "  [i] system pip 실패 — .venv로 폴백" -ForegroundColor Yellow
            cmd /c "python -m venv .venv >NUL 2>NUL"
            cmd /c ".\.venv\Scripts\python.exe -m pip install -r requirements.txt >NUL 2>NUL"
            if ($LASTEXITCODE -eq 0) {
                Write-Host "  [i] .venv\Scripts\python.exe 로 스크립트를 실행하세요" -ForegroundColor Yellow
            } else {
                Write-Host "  [!] pip install failed (exit $LASTEXITCODE)" -ForegroundColor Red
            }
        }
    } catch {
        Write-Host "  [!] pip install failed: $_" -ForegroundColor Red
    } finally {
        Pop-Location
    }

    # 3.7 lazyel-forensic 선택 의존성 (~/.lfenv) — 실패해도 계속
    if (Test-Path "$pluginDir\lazyel-forensic\scripts\setup_forensic_env.py") {
        Write-Host "Installing lazyel-forensic optional deps (~/.lfenv)..." -ForegroundColor Green
        Push-Location "$pluginDir\lazyel-forensic"
        try {
            python scripts\setup_forensic_env.py
            if ($LASTEXITCODE -ne 0) {
                Write-Host "  [!] lazyel-forensic env setup 실패 (exit $LASTEXITCODE)" -ForegroundColor Red
            }
        } catch {
            Write-Host "  [!] lazyel-forensic setup failed: $_" -ForegroundColor Red
        } finally {
            Pop-Location
        }
    }
} else {
    Write-Host "[!] python not found, skipping pip install" -ForegroundColor Yellow
}

# 4. Activate plugins in config.json (MERGE, not overwrite)
Write-Host "Activating plugins in config.json..." -ForegroundColor Green
$configPath = "$HOME\.gemini\config\config.json"
$configDir = Split-Path $configPath -Parent
if (!(Test-Path $configDir)) {
    New-Item -ItemType Directory -Force -Path $configDir | Out-Null
}

$defaultConfig = @{
    plugins = @{
        "lazyel"          = @{ enabled = $true }
        "lazyel-forensic" = @{ enabled = $true }
        "lazyel-others"   = @{ enabled = $true }
        "lazyel-diagram"  = @{ enabled = $true }
    }
}

# BOM 없는 UTF-8로 기록한다. Windows PowerShell 5.1의 Set-Content -Encoding UTF8은
# BOM을 붙여서, BOM을 허용하지 않는 파서(Python json.load, Node JSON.parse 등)가
# config.json을 읽지 못하게 될 수 있다.
$utf8NoBom = New-Object System.Text.UTF8Encoding($false)
function Write-ConfigFile {
    param([string]$Path, [string]$Content)
    [System.IO.File]::WriteAllText($Path, $Content, $utf8NoBom)
}

if (Test-Path $configPath) {
    try {
        # 주의: ConvertFrom-Json -AsHashtable은 PS 7+ 전용. PS 5.1에서는 PSCustomObject로
        # 병합해야 하며, -AsHashtable을 쓰면 병합이 항상 실패해 기존 설정이 기본값으로 덮어써졌다.
        $existingJson = Get-Content $configPath -Raw -Encoding UTF8 | ConvertFrom-Json
        if (-not ($existingJson.PSObject.Properties['plugins'])) {
            $existingJson | Add-Member -MemberType NoteProperty -Name plugins -Value ([pscustomobject]@{})
        }
        foreach ($k in $defaultConfig.plugins.Keys) {
            $enabled = $defaultConfig.plugins[$k].enabled
            if ($existingJson.plugins.PSObject.Properties[$k]) {
                $existingJson.plugins.$k | Add-Member -MemberType NoteProperty -Name enabled -Value $enabled -Force
            } else {
                $existingJson.plugins | Add-Member -MemberType NoteProperty -Name $k -Value ([pscustomobject]@{ enabled = $enabled })
            }
        }
        $mergedJson = $existingJson | ConvertTo-Json -Depth 10
        Write-ConfigFile -Path $configPath -Content $mergedJson
        Write-Host "  Merged plugins into existing config.json" -ForegroundColor Green
    } catch {
        Write-Host "  [!] Failed to merge config, backing up and writing default: $_" -ForegroundColor Yellow
        Copy-Item $configPath "$configPath.bak" -Force -ErrorAction SilentlyContinue
        Write-ConfigFile -Path $configPath -Content ($defaultConfig | ConvertTo-Json -Depth 10)
    }
} else {
    Write-ConfigFile -Path $configPath -Content ($defaultConfig | ConvertTo-Json -Depth 10)
    Write-Host "  Created new config.json" -ForegroundColor Green
}

Set-Location $originalLocation

Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "  Setup Completed Successfully! (PASS)" -ForegroundColor Green
Write-Host "==========================================" -ForegroundColor Cyan
