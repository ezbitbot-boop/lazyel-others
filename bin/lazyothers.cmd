@echo off
rem lazyothers.cmd — 옛 이름 별칭. 0.6 한 버전 동안만 남긴다 (0.7에서 지운다).
echo [lazyel-others] `lazyothers`는 옛 이름이다. `lazyel-others`로 바꾼다 (이 별칭은 0.7에서 없어진다). 1>&2
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0lazyel-others.ps1" %*
exit /b %ERRORLEVEL%
