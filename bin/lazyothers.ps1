# lazyothers.ps1 — 옛 이름 별칭. 0.6 한 버전 동안만 남긴다 (0.7에서 지운다).
# 새 이름을 stderr로 알리고 같은 인자로 lazyel-others.ps1을 부른다. 종료 코드는 그대로 넘긴다.
[Console]::Error.WriteLine('[lazyel-others] `lazyothers`는 옛 이름이다. `lazyel-others`로 바꾼다 (이 별칭은 0.7에서 없어진다).')
& (Join-Path (Split-Path -Parent $PSCommandPath) "lazyel-others.ps1") @args
exit $LASTEXITCODE
