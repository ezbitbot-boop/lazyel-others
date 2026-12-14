# 버전 요약 (v2.3.0~v2.3.3)

SKILL.md 「Humanize Korean」 절에서 원문 그대로 옮겼다. 호스트가 스킬 파일을 24,000 B까지만 읽어서다. 「§」·「절」은 SKILL.md를 가리킨다.

> **v2.3.3** — Antigravity `PLUGIN_ROOT` / `plugin.json` 기준 루트 해석. `.claude-plugin`만 찾다 `C:\`로 붕괴하던 경로를 차단.
> **v2.3.2** — 플러그인 스킬을 관례 위치(루트 `skills/`)로 이동. 마켓플레이스 설치에서 shim·진단이 조용히 누락되던 경로 문제 해소.
> **v2.3.1** — 경로 해석·런타임 경계·계약 정합 수정 회차(외부 제보 반영). 기능 변경 없음.
> **v2.3.0** — 구조 수렴 게이트(`verify_gates.py` 4축: 목표달성·대구 전멸·수치·golden) + 진단 슬림 인덱스(`diagnosis-rules.md`, taxonomy 83%↓). (v2.2: route_hint 3경로 + 단일 콜 우선)
