# kospimap

관심종목 60개·17개 섹터 히트맵. 매주 금요일 18:00(한국시간) GitHub Actions가
최신 종가(수정주가)와 20일선을 받아 `index.html`을 다시 만들고 커밋하면,
이 저장소에 연결된 Netlify 사이트(kospimap)가 자동으로 배포한다.

- 종목·섹터 목록: `stocks.json` (종목을 바꾸려면 이 파일만 고치면 됨)
- 화면 틀: `template.html`
- 생성 스크립트: `scripts/build.py`
- 수동 실행: GitHub 저장소 → Actions → "kospimap 주간 업데이트" → Run workflow
