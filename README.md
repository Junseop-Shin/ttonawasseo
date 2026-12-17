# 또 나왔어?! (`ttonawasseo`)

어제도 나오고 오늘도 나오는 AI 신기능·모델·툴 타임라인.
과장 없이 사람이 5초 만에 훑어볼 수 있는 한국어 AI 출시 아카이브입니다.

## 구조

- `site/`: Astro + Tailwind CSS 정적 웹사이트 (Cloudflare Pages 배포)
  - 사람 중심 타임라인 UI + 검색·카테고리·제공사·기간·굵직한 출시 필터 + 다크모드
  - 뒷단 GEO/AIO 자동 생성: `/r/<id>/`, `/category/<slug>/`, `/vendor/<slug>/`, `/llms.txt`, `/llms-full.txt`, `/rss.xml`, `/releases.json`, `/sitemap-index.xml`, `/robots.txt`
- `data/`:
  - `sources.json`: 추적할 RSS / GitHub Releases / HN / Product Hunt 소스 설정
  - `releases/YYYY-MM.json`: 검수 완료된 월별 발행 데이터
  - `drafts/pending.json`: 수집기가 모아둔 검수 대기 후보
  - `seen.json`: 중복 수집 방지 이력
- `collector/`:
  - `collect.py`: Python 표준 라이브러리 전용 경량 수집기 (외부 패키지 불필요)
  - `review_prompt.md`: 오르카봇 자동 검수·요약·배포 규칙

## 로컬 실행

```bash
cd site
npm run dev       # http://localhost:4321
npm run build     # 정적 빌드 (site/dist/)
```

수집기 수동 테스트:

```bash
python3 collector/collect.py --dry-run
```

## Cloudflare Pages 배포 설정

- **Root directory**: `site`
- **Build command**: `npm ci && npm run build`
- **Build output directory**: `dist`
- **Environment variable** (커스텀 도메인 연결 시): `SITE_URL=https://<your-domain>`

## Orca 자동화 파이프라인

하루 4회 (`0 0,6,12,18 * * *`, `Asia/Seoul`):
1. `--precheck`: `python3 collector/collect.py` 실행 (새 후보 0건이면 exit 1 → 에이전트 호출 없이 즉시 스킵)
2. 새 후보가 있으면 전용 오르카봇(Antigravity Carbon)이 `collector/review_prompt.md` 기준으로 검수·요약·중복 병합 → `site/` 빌드 검증 → `git push` → 봇 채팅방에 결과 리포트 게시
