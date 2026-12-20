# 그루마루 복습 · 오답 클리닉 (v7, Firebase)

그루마루 국어학원 중1~중3 학생용 **수업 복습 · 오답 클리닉** 웹앱입니다.
한 문제씩 풀고 바로 해설 → 틀린 문제만 모아 다시 → 모두 맞힐 때까지 반복하는 방식이고, 매주 바뀌는 것은 주차 JSON(`grumaru-app/v6`) 하나뿐입니다.

- 주소: **https://grumaru.github.io/review/** (GitHub Pages · `site/` 폴더가 main에 올릴 때마다 자동 배포)
- 저장소: Firebase Firestore + Authentication (프로젝트 `grumaru-review`)
- 학생 링크: `https://grumaru.github.io/review/?g=1` · `?g=2` · `?g=3`
- 교사 센터: 학번 `000000` + Firebase 교사 계정 비밀번호
- 🔐 학생 로그인: 교사 센터에 등록한 명단의 학년 · 이름 · 학번이 맞아야 들어옴 (외부인 차단, 안내서 16절)

## 폴더 구성

| 경로 | 내용 |
|---|---|
| `site/` | **웹에 게시되는 폴더** (아래 파일 + icons) |
| `site/index.html` | 앱 전체 (화면 + 동작). 맨 위 `CONFIG`에서 Firebase 설정·교사 이메일·하루 목표 등을 바꿈 |
| `site/sw.js` · `site/manifest.json` | 홈 화면 앱(PWA)·캐시 설정 |
| `site/icons/` | 학원 로고 아이콘 (링크트리와 같은 나무 네트워크 로고) |
| `firebase/firestore.rules` | Firestore 보안 규칙 (콘솔 → Firestore → 규칙에 붙여넣고 게시) |
| `apps-script/ClinicSheetSync.gs` | '2026 그루마루 클리닉' 시트 → 앱 오답 연동용 앱스크립트 (읽기 전용). `SYNC_KEY`는 저장소에 올리지 말고 앱스크립트에서만 바꾸기 |
| `.github/workflows/pages.yml` | `site/`만 GitHub Pages로 배포 (테스트·규칙 파일은 웹에 올라가지 않음) |
| `docs/SETUP_GUIDE.md` | 처음 설치 · 시트 옮기기 · 시트 연동 · 운영 · 문제 해결 안내서 |
| `samples/sample_g1.json` | 주차 JSON 예시 |
| `tests/` | 가짜 Firebase로 학생·교사 흐름을 끝까지 돌려 보는 브라우저 테스트 |

## 주요 기능

**학생**
- 📘 수업 복습 · 📕 오답노트(쌍둥이 문항) · 🎯 오답 클리닉 (내 틀린 번호와 연결된 문항만)
- 한 문제마다 진행 저장 → 다른 기기에서도 이어 풀기, 인터넷이 끊겨도 기기에 저장 후 자동 전송
- 🌳 나의 나무(레벨 10단계) · XP · 🔥 콤보 · 연속 학습 · 오늘 목표 · 🏅 배지 15개 · 🏆 이번 주 노력왕
- 학생에게는 가장 최근 주차만 보임 (`CONFIG.LATEST_ONLY`)

**교사**
- 주차 JSON 검사·저장·숨기기·삭제·JSON 내려받기
- 🔗 클리닉 시트 피드백 칸 → 이번 주 클리닉 오답 자동 반영 (미리보기 후 바뀐 학생만 저장)
- 📊 주차별 현황(🏆/✅/🟠/🔵/⚪) · 학생별 기록 · 🌳 학생 성장표 · 📥 CSV 내려받기
- 🧳 예전 구글 시트(앱스크립트 v6) 데이터 한 번에 옮기기

## Firestore 컬렉션

| 컬렉션 | 문서 키 | 내용 |
|---|---|---|
| `weeks` | weekKey | 주차 목록 정보(학년, 이름, 보이기, 순서) |
| `weekData` | weekKey__0,1,… | 주차 문항 JSON (20만 자씩 나눠 저장) |
| `wrongs` | weekKey__이름__학번 | 교사가 넣은 학생별 틀린 원문항 번호 |
| `progress` | 학년__이름__weekKey__mode | 이어 풀기 상태 |
| `learn` | weekKey__kind__학년__이름 | 현황판 상태 코드 (r1 / retry / done / done1) |
| `rw` | 학년__이름__weekKey | 복습 문항별 마지막 결과 (오답노트 계산) |
| `attempts` | 자동 | 회차마다 제출 기록 (CSV의 원본) |
| `students` | 학년__이름 | 레벨·XP·연속 학습·배지 |
| `rosters` | g1·g2·g3 | 학생 명단 |
| `config` | ping · clinicSheet | 연결 점검 · 시트 연동 주소 |

## 고친 뒤 확인하기 (테스트)

```bash
pip install playwright && python -m playwright install chromium
python tests/run_test.py    # 교사 등록 → 학생 복습·오답노트·클리닉 → 이어 풀기 → 현황·CSV
python tests/run_test2.py   # 구글 시트에서 옮기기 + 화면 캡처(tests/shots/)
python tests/run_test3.py   # 학생에게 이번 주만 보이기
python tests/run_test4.py   # 클리닉 시트 연동 (가짜 학생 이름)
python tests/run_test5.py # 학생정보 파일로 명단 등록 → 명단 학생만 로그인
```

테스트는 Firebase·앱스크립트를 흉내 낸 가짜(`tests/mock/`)로 돌아가서 실제 데이터에는 손대지 않습니다.

## 배포 (GitHub Pages)

1. 저장소 **Settings → Pages → Build and deployment → Source: GitHub Actions**
2. `main`에 `site/` 안의 파일을 올리면 1~2분 뒤 자동 배포 (Actions 탭에서 진행 확인)
3. 주소: `https://grumaru.github.io/review/` (조직 `grumaru`의 저장소 `review`라서 이 주소가 됨)
4. Firebase 승인된 도메인 추가는 필요 없음 (익명·이메일/비밀번호 로그인만 사용)

- 무료 조직은 **공개(Public) 저장소만** Pages를 쓸 수 있어요.
- GitHub Pages는 파일을 최대 10분까지 캐시해서, 고친 화면이 바로 안 보이면 잠시 뒤 새로고침하면 돼요.
