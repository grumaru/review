import re
import json, re, sys, pathlib, time
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
HTML = (ROOT / "site/index.html").read_text(encoding="utf-8")
HTML = HTML.replace('apiKey: "PASTE_API_KEY"', 'apiKey: "test-key"').replace('projectId: "PASTE_PROJECT"', 'projectId: "grumaru-test"')
HTML = re.sub(r'TEACHER_EMAIL: "[^"]*"', 'TEACHER_EMAIL: "teacher@example.com"', HTML)  # 테스트용 교사 계정
MOCK = {n: (ROOT / "tests/mock" / n).read_text(encoding="utf-8") for n in ["firebase-app.js", "firebase-auth.js", "firebase-firestore.js"]}
SAMPLE = json.loads((ROOT / "samples/sample_g1.json").read_text(encoding="utf-8"))

# 정답 사전: 문장 → 문항
KEY = {}
def addq(q):
    k = (q.get("q") or "") + "||" + (q.get("b") or "")
    KEY[k] = q
for q in SAMPLE["reviewSet"]["qs"]:
    addq(q); addq(q["twin"])
for q in SAMPLE["clinic"]["data"]["BANK"]: addq(q)
for k, v in SAMPLE["clinic"]["data"]["TR"].items():
    for q in v[2]: addq(q)

errors = []
DEBUG = False
def route(r):
    u = r.request.url
    if "gstatic.com/firebasejs" in u:
        name = u.rsplit("/", 1)[1]
        return r.fulfill(status=200, content_type="application/javascript", body=MOCK[name])
    if "cdn.tailwindcss.com" in u: return r.fulfill(status=200, content_type="application/javascript", body="")
    if "jsdelivr" in u: return r.fulfill(status=200, content_type="text/css", body="")
    if u.startswith("https://grumaru.test/"):
        path = u.split("https://grumaru.test/", 1)[1].split("?")[0] or "index.html"
        if path == "index.html": return r.fulfill(status=200, content_type="text/html", body=HTML)
        if path == "sw.js": return r.fulfill(status=404, body="")
        return r.fulfill(status=404, body="")
    return r.abort()

def answer(page, correct=True):
    title = page.inner_text("#qTitle").strip()
    box = page.inner_text("#qBox").strip() if page.is_visible("#qBox") else ""
    qtext = "" if title == "다음 설명이 맞으면 O, 틀리면 X를 고르세요." else title
    q = KEY.get(qtext + "||" + box)
    assert q, "문항을 찾지 못함: %r / %r" % (title, box)
    if DEBUG: print("   Q", page.inner_text("#quizProgressText"), "|", (qtext or box)[:30], "| next vis", page.is_visible("#nextBtn"), "check vis", page.is_visible("#checkBtn"))
    if q["t"] == "OX":
        v = q["a"] if correct else ("X" if q["a"] == "O" else "O")
        page.click("#opt-" + v)
    elif q["t"] == "MC":
        target = q["opts"][q["a"] - 1]
        btns = page.query_selector_all("#answerArea button")
        for b in btns:
            t = b.inner_text().strip()[2:].strip()
            if (t == target) == correct: b.click(); break
    else:
        page.fill("#saInput", q["a"][0] if correct else "모름")
    page.click("#checkBtn")
    page.wait_for_selector("#feedbackBox:not(.hidden)")
    ok = not page.inner_text("#feedbackStatus").strip().startswith("❌")
    assert ok == correct, "채점 이상: " + page.inner_text("#feedbackStatus")
    if page.is_visible("#nextBtn"): page.click("#nextBtn"); return False
    page.click("#finishBtn"); return True

def play_round(page, wrong_idx=()):
    i = 0
    while True:
        done = answer(page, correct=(i not in wrong_idx))
        i += 1
        if done: return i

def fs(page): return page.evaluate("window.__mockfs()")

with sync_playwright() as p:
    br = p.chromium.launch()
    ctx = br.new_context(viewport={"width": 420, "height": 900}, accept_downloads=True)
    page = ctx.new_page()
    page.on("pageerror", lambda e: errors.append("pageerror: " + str(e)))
    page.on("console", lambda m: errors.append("console." + m.type + ": " + m.text) if m.type == "error" else None)
    page.on("dialog", lambda d: (print("   [dialog]", d.message[:80].replace("\n", " ")), d.accept()))
    ctx.route("**/*", route)

    # ── 1. 교사: 로그인 → JSON 등록 → 오답 입력 → 명단
    page.goto("https://grumaru.test/index.html")
    page.wait_for_timeout(300)
    page.fill("#loginName", "선생님"); page.fill("#loginId", "000000")
    page.fill("#loginKey", "wrong"); page.click("#loginBtn"); page.wait_for_timeout(300)
    assert page.is_visible("#view-login"), "틀린 비번인데 들어감"
    page.fill("#loginKey", "teachpw"); page.click("#loginBtn")
    page.wait_for_selector("#view-teacher:not(.hidden)")
    page.click("#tPingBtn"); page.wait_for_timeout(500)
    print("PING:", page.inner_text("#tPing")[:120])
    assert "연결 정상" in page.inner_text("#tPing")
    page.fill("#tJsonInput", json.dumps(SAMPLE, ensure_ascii=False)); page.click("#tCheckBtn")
    print("REPORT:", page.inner_text("#tReport").split("\n")[0:3])
    page.click("#tSaveBtn"); page.wait_for_timeout(800)
    print("SAVE:", page.inner_text("#tReport")[:100])
    assert "완료" in page.inner_text("#tReport")
    # 학년 탭 중1
    page.click("#tGradeTabs button:nth-child(1)"); page.wait_for_timeout(400)
    assert "10월 4주차" in page.inner_text("#tWeekList")
    page.select_option("#tQwWeek", "g1-10월4주차")
    page.fill("#tQwInput", "김철수 1,2,4,7\n이영희 없음\n박민수 3-5"); page.click("#tQwBtn"); page.wait_for_timeout(500)
    print("QW:", page.inner_text("#tQwStatus"))
    assert "새로 3명" in page.inner_text("#tQwStatus")
    page.fill("#tQwInput", "박민수 3"); page.click("#tQwBtn"); page.wait_for_timeout(400)
    assert "수정 1명" in page.inner_text("#tQwStatus")
    page.click("#tRosterWrap summary") if page.query_selector("#tRosterWrap") else None
    page.evaluate("document.querySelector('#tRosterInput').closest('details').open = true")
    page.fill("#tRosterInput", "김철수 111111\n이영희 222222\n박민수 700600\n최지우"); page.click("#tRosterSave"); page.wait_for_timeout(500)
    print("ROSTER:", page.inner_text("#tRosterStatus"))
    assert "로그인 허용 3명" in page.inner_text("#tRosterStatus") and "최지우" in page.inner_text("#tRosterStatus")
    assert len(fs(page).get("access", {})) == 3, "access 3건이어야 함"
    assert all("김철수" not in k for k in fs(page)["access"]), "access 문서 이름에 이름이 드러나면 안 됨"
    # 클리닉 번호 테스트(미리보기)
    page.fill("#tNums", "1, 4"); page.click("#tNumsBtn"); page.wait_for_selector("#view-intro:not(.hidden)")
    # 미리보기 화면에서 [← 교사 센터로] 띠 → 교사 센터, 브라우저 뒤로 가기도 교사 센터
    assert page.is_visible("#teacherBackBar"), "미리보기인데 교사 센터로 띠가 없음"
    page.click("#teacherBackBtn"); page.wait_for_selector("#view-teacher:not(.hidden)")
    assert not page.is_visible("#teacherBackBar")
    page.click("#tNumsBtn"); page.wait_for_selector("#view-intro:not(.hidden)")
    page.click("#introStartBtn"); page.wait_for_selector("#view-quiz:not(.hidden)")
    assert page.is_visible("#teacherBackBar")
    page.go_back(); page.wait_for_selector("#view-teacher:not(.hidden)")
    print("TEACHER BACK: 띠 버튼 · 뒤로 가기 모두 교사 센터로")
    page.click("#tNumsBtn"); page.wait_for_selector("#view-intro:not(.hidden)")
    page.click("#introStartBtn"); play_round(page)
    assert page.is_visible("#view-result")
    w_before = page.evaluate("window.__mockWrites.byCol.attempts || 0")
    assert w_before == 0, "미리보기인데 기록됨"
    page.click("#resultHomeBtn"); page.wait_for_selector("#view-teacher:not(.hidden)")
    page.click("#tLogout"); page.wait_for_selector("#view-login:not(.hidden)")

    # ── 2. 학생 김철수: 복습 (2문제 틀림 → 다시 → 완료)
    page.goto("https://grumaru.test/index.html?g=1"); page.wait_for_timeout(300)
    # 🔐 외부인 차단: 명단 확인 전에는 주차 목록을 못 읽음
    denied = page.evaluate("""async () => { try { const m = await import('https://www.gstatic.com/firebasejs/10.12.2/firebase-firestore.js'); await m.getDocs(m.collection({}, 'weeks')); return false; } catch (e) { return e.code === 'permission-denied'; } }""")
    assert denied, "명단 확인 전인데 weeks를 읽음"
    page.fill("#loginName", "김철수"); page.fill("#loginId", ""); page.click("#loginBtn"); page.wait_for_timeout(300)
    assert page.is_visible("#view-login"), "학번 없이 들어감"
    page.fill("#loginId", "999999"); page.click("#loginBtn"); page.wait_for_timeout(400)
    assert page.is_visible("#view-login"), "틀린 학번으로 들어감"
    page.fill("#loginName", "외부인"); page.fill("#loginId", "111111"); page.click("#loginBtn"); page.wait_for_timeout(400)
    assert page.is_visible("#view-login"), "명단에 없는 이름으로 들어감"
    page.fill("#loginName", "최지우"); page.fill("#loginId", "123456"); page.click("#loginBtn"); page.wait_for_timeout(400)
    assert page.is_visible("#view-login"), "학번 없는 명단 학생이 들어감"
    print("LOCK: 학번 없음 · 틀린 학번 · 외부인 · 학번 미등록 모두 차단")
    page.fill("#loginName", "김 철수"); page.fill("#loginId", "111111"); page.click("#loginBtn")
    page.wait_for_selector("#view-home:not(.hidden)")
    assert not page.is_visible("#teacherBackBar"), "학생에게 교사 센터 띠가 보임"
    assert page.is_visible("#homeTree")
    page.click("#homeReviewBtn"); page.wait_for_selector("#view-rsets:not(.hidden)")
    page.click("#rsetList button"); page.wait_for_selector("#view-rset:not(.hidden)")
    page.click("#rsetStartBtn"); page.wait_for_selector("#view-quiz:not(.hidden)")
    n = play_round(page, wrong_idx=(1, 2))
    page.wait_for_selector("#view-result:not(.hidden)")
    print("R1:", page.inner_text("#resultTitle"), "|", page.inner_text("#resultXp")[:80].replace("\n", " "))
    page.click("#retryBtn"); play_round(page)
    page.wait_for_selector("#view-rresult:not(.hidden)")
    print("FINAL:", page.inner_text("#rScore"), page.inner_text("#rSummary"))
    print("XPBOX:", page.inner_text("#rXp").replace("\n", " ")[:150])
    page.wait_for_timeout(600)
    print("SEND:", page.inner_text("#rSendBox").replace("\n", " "))
    with page.expect_download() as dl: page.click("#rImgBtn")
    print("IMG:", dl.value.suggested_filename)
    # 오답노트
    page.click("#rToSetBtn"); page.wait_for_selector("#view-rset:not(.hidden)")
    print("SET:", page.inner_text("#rsetRemainBtn"), "/", page.inner_text("#rsetEverBtn"))
    page.click("#rsetRemainBtn"); page.wait_for_selector("#view-quiz:not(.hidden)")
    play_round(page)
    page.wait_for_selector("#view-result:not(.hidden)")
    print("NOTE:", page.inner_text("#resultTitle"), "|", page.inner_text("#resultSummary"))
    page.click("#resultHomeBtn"); page.wait_for_selector("#view-rset:not(.hidden)")
    print("SET2:", page.inner_text("#rsetRemain"), page.inner_text("#rsetSolved"))

    # ── 3. 클리닉 (원문항 1,2,4 → 7은 비문학 제외)
    page.click("#rsetBack"); page.click(".backHome >> nth=0")
    page.wait_for_selector("#view-home:not(.hidden)")
    page.click("#homeClinicBtn"); page.wait_for_selector("#view-csets:not(.hidden)")
    page.click("#csetList button"); page.wait_for_selector("#view-intro:not(.hidden)")
    print("INTRO:", page.inner_text("#introBody").replace("\n", " ")[:160])
    page.click("#introStartBtn"); play_round(page, wrong_idx=(0,))
    page.click("#retryBtn"); play_round(page)
    page.wait_for_selector("#view-result:not(.hidden)")
    print("CLINIC:", page.inner_text("#resultTitle"), "|", page.inner_text("#resultSummary"))
    page.click("#resultHomeBtn"); page.wait_for_selector("#view-home:not(.hidden)")
    page.wait_for_timeout(500)
    print("TREE:", page.inner_text("#homeTree").replace("\n", " "))
    page.evaluate("document.querySelector('#homeRank').open = true"); page.wait_for_timeout(300)
    print("RANK:", page.inner_text("#rankBody").replace("\n", " ")[:120])
    page.click("#treeBadgeBtn"); print("BADGES:", len(page.query_selector_all("#badgeGrid > div.bg-amber-50"))); page.click("#badgeClose")

    # ── 4. 이어 풀기: 이영희가 복습 2문제 풀고 새로고침
    page.click("#logoutBtn"); page.wait_for_selector("#view-login:not(.hidden)")
    page.fill("#loginName", "이영희"); page.fill("#loginId", "222222"); page.click("#loginBtn"); page.wait_for_selector("#view-home:not(.hidden)")
    # 다른 학생 이름으로 기록 쓰기는 막힘
    forged = page.evaluate("""async () => { try { const m = await import('https://www.gstatic.com/firebasejs/10.12.2/firebase-firestore.js'); await m.setDoc(m.doc({}, 'students', '1__김철수'), { grade: 1, name: '김철수', xp: 0 }); return 'written'; } catch (e) { return e.code; } }""")
    assert forged == "permission-denied", "남의 기록을 덮어씀: " + str(forged)
    page.click("#homeReviewBtn"); page.click("#rsetList button"); page.wait_for_selector("#view-rset:not(.hidden)")
    page.click("#rsetStartBtn"); answer(page); answer(page)
    page.goto("https://grumaru.test/index.html?g=1"); page.wait_for_timeout(300)
    page.fill("#loginName", "이영희"); page.click("#loginBtn"); page.wait_for_selector("#view-home:not(.hidden)")
    page.wait_for_timeout(500)
    print("RESUME:", page.inner_text("#homeResume").replace("\n", " "))
    assert "2 / 6" in page.inner_text("#homeResume")
    page.click("#homeResume button"); page.wait_for_selector("#view-quiz:not(.hidden)")
    print("RESUMED AT:", page.inner_text("#quizProgressText"))
    play_round(page)
    page.wait_for_selector("#view-rresult:not(.hidden)")
    print("YH FINAL:", page.inner_text("#rScore"))

    # ── 5. 교사: 현황판 · 주차 현황 · CSV · 학생 기록
    page.click("#logoutBtn") if page.is_visible("#logoutBtn") else None
    page.goto("https://grumaru.test/index.html"); page.wait_for_timeout(300)
    page.fill("#loginId", "000000"); page.fill("#loginKey", "teachpw"); page.click("#loginBtn")
    page.wait_for_selector("#view-teacher:not(.hidden)")
    page.click("#tGradeTabs button:nth-child(1)"); page.wait_for_timeout(800)
    print("BOARD:", page.inner_text("#tBoard").replace("\n", " ")[:400])
    page.evaluate("document.querySelector('#tGrowthWrap').open = true")
    print("GROWTH:", page.inner_text("#tGrowth").replace("\n", " ")[:200])
    page.click("#tWeekList button:has-text('학생 현황')"); page.wait_for_timeout(800)
    print("DASH:", page.inner_text("#tDash").replace("\n", " ")[:500])
    with page.expect_download() as dl: page.click("#tCsvSum")
    print("CSV1:", dl.value.suggested_filename, open(dl.value.path(), encoding="utf-8-sig").read().splitlines()[:3])
    with page.expect_download() as dl: page.click("#tCsvDetail")
    print("CSV2 rows:", len(open(dl.value.path(), encoding="utf-8-sig").read().splitlines()))
    with page.expect_download() as dl: page.click("#tWeekList button:has-text('JSON')")
    exp = json.load(open(dl.value.path(), encoding="utf-8"))
    print("EXPORT JSON qs:", len(exp["reviewSet"]["qs"]), "twin keys:", sorted(exp["reviewSet"]["qs"][0]["twin"].keys()))
    page.click("#tBoard button:has-text('김철수')"); page.wait_for_timeout(600)
    print("STUDENT:", page.inner_text("#tStudent").replace("\n", " ")[:300])

    d = fs(page)
    print("\nCOLLECTIONS:", {k: len(v) for k, v in d.items()})
    print("WRITES:", page.evaluate("window.__mockWrites"))
    learn = d.get("learn", {})
    for k, v in learn.items(): print("  learn", k, v["code"], v.get("firstScore"))
    st = d["students"]
    for k, v in st.items(): print("  student", k, "xp", v["xp"], "badges", v["badges"], "streak", v["streak"], "today", v["today"])
    print("  progress docs left:", list(d.get("progress", {}).keys()))
    br.close()

print("\nERRORS:", len(errors))
for e in errors[:20]: print(" ", e)
