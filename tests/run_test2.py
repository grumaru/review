import re
"""스크린샷 + 구글 시트 옮기기(가짜 앱스크립트) + 교사 미리보기 점검"""
import json, pathlib, sys
from urllib.parse import urlparse, parse_qs
from playwright.sync_api import sync_playwright
sys.path.insert(0, str(pathlib.Path(__file__).parent))

ROOT = pathlib.Path(__file__).resolve().parent.parent
HTML = (ROOT / "site/index.html").read_text(encoding="utf-8")
HTML = HTML.replace('apiKey: "PASTE_API_KEY"', 'apiKey: "test-key"').replace('projectId: "PASTE_PROJECT"', 'projectId: "grumaru-test"')
HTML = re.sub(r'TEACHER_EMAIL: "[^"]*"', 'TEACHER_EMAIL: "teacher@example.com"', HTML)  # 테스트용 교사 계정
HTML = HTML.replace("REQUIRE_ROSTER: true", "REQUIRE_ROSTER: false").replace("<head>", "<head><script>window.__MOCK_OPEN=true</script>", 1)  # 명단 로그인은 run_test.py에서 검사
MOCK = {n: (ROOT / "tests/mock" / n).read_text(encoding="utf-8") for n in ["firebase-app.js", "firebase-auth.js", "firebase-firestore.js"]}
TW = (ROOT / "tests/tw.css").read_text(encoding="utf-8")
TWJS = "(function(){var s=document.createElement('style');s.textContent=" + json.dumps(TW) + ";document.head.appendChild(s);})();"
SAMPLE = json.loads((ROOT / "samples/sample_g1.json").read_text(encoding="utf-8"))
SHOTS = ROOT / "tests/shots"; SHOTS.mkdir(exist_ok=True)

# 가짜 앱스크립트 v6.1
G3 = json.loads(json.dumps(SAMPLE)); G3["grade"] = 3; G3["weekKey"] = "g3-11월1주차"; G3["weekLabel"] = "11월 1주차"; G3["reviewSet"]["id"] = "g3-11월1주차"
for q in G3["reviewSet"]["qs"]: q["id"] = q["id"].replace("g1-", "g3-")
GAS_WEEKS = [{"weekKey": "g3-11월1주차", "grade": 3, "weekLabel": "11월 1주차", "track": "청람중 내신", "seq": 7, "show": True, "hasReview": True, "hasClinic": True},
             {"weekKey": "g1-10월4주차", "grade": 1, "weekLabel": "10월 4주차", "track": "3분기 정규", "seq": 5, "show": False, "hasReview": True, "hasClinic": True}]
def gas(params):
    a = params.get("action")
    if a == "ping": return {"ok": True, "version": "v6.1", "features": ["v6"], "weeks": 2}
    if a == "auth": return {"ok": True, "valid": params.get("key") == "oldpw"}
    if a == "init": return {"ok": True, "weeks": GAS_WEEKS}
    if a == "loadWeek": return {"ok": True, "data": G3 if params["weekKey"].startswith("g3") else SAMPLE}
    if a == "dash":
        if params.get("key") != "oldpw": return {"ok": False, "error": "BAD_KEY"}
        return {"ok": True, "wrongInput": [{"name": "정하늘", "id": "", "wrong": "1, 3, 5"}, {"name": "윤도현", "id": "700601", "wrong": "없음"}]}
    if a == "board":
        g = int(params["grade"])
        if g != 3: return {"ok": True, "weeks": [], "roster": {"auto": True, "count": 0, "names": []}}
        return {"ok": True, "roster": {"auto": False, "count": 3, "names": [{"name": "정하늘", "id": ""}, {"name": "윤도현", "id": "700601"}, {"name": "한별", "id": ""}]},
                "weeks": [{"weekKey": "g3-11월1주차", "weekLabel": "11월 1주차", "kinds": [{"kind": "복습", "groups": {"done1": [{"name": "윤도현", "info": "", "first": 100}], "done": [], "retry": [{"name": "정하늘", "info": "남은 2", "first": 50}], "r1": [], "none": [{"name": "한별"}]}}]}]}
    if a == "reviewWrong":
        if params["name"] == "정하늘": return {"ok": True, "items": {"g3-1027-01": {"last": "X", "ever": True, "n": 1}, "g3-1027-02": {"last": "O", "ever": True, "n": 2}, "g3-1027-02-T": {"last": "O", "ever": False, "n": 1}}}
        return {"ok": True, "items": {}}
    return {"ok": False, "error": "unknown"}

errors = []
def route(r):
    u = r.request.url
    if "gstatic.com/firebasejs" in u: return r.fulfill(status=200, content_type="application/javascript", body=MOCK[u.rsplit("/", 1)[1]])
    if "cdn.tailwindcss.com" in u: return r.fulfill(status=200, content_type="application/javascript", body=TWJS)
    if "jsdelivr" in u: return r.fulfill(status=200, content_type="text/css", body="")
    if u.startswith("https://script.google.com/macros/s/TEST/exec"):
        params = {k: v[0] for k, v in parse_qs(urlparse(u).query).items()}
        return r.fulfill(status=200, content_type="application/json", headers={"Access-Control-Allow-Origin": "*"}, body=json.dumps(gas(params), ensure_ascii=False))
    if u.startswith("https://grumaru.test/"):
        path = u.split("https://grumaru.test/", 1)[1].split("?")[0] or "index.html"
        if path == "index.html": return r.fulfill(status=200, content_type="text/html", body=HTML)
        return r.fulfill(status=404, body="")
    return r.abort()


DEBUG = False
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


def shot(page, name): page.screenshot(path=str(SHOTS / (name + ".png")), full_page=False)

with sync_playwright() as p:
    br = p.chromium.launch()
    ctx = br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, accept_downloads=True)
    page = ctx.new_page()
    page.on("pageerror", lambda e: errors.append("pageerror: " + str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" and "404" not in m.text and "bad HTTP" not in m.text else None)
    page.on("dialog", lambda d: d.accept())
    ctx.route("**/*", route)
    page.goto("https://grumaru.test/index.html"); page.wait_for_timeout(400)
    shot(page, "01_login")
    # 교사 → 옮기기
    page.fill("#loginId", "000000"); page.fill("#loginKey", "teachpw"); page.click("#loginBtn")
    page.wait_for_selector("#view-teacher:not(.hidden)"); page.wait_for_timeout(400)
    page.evaluate("document.querySelector('#tMigWrap').open = true")
    page.fill("#tMigUrl", "https://script.google.com/macros/s/TEST/exec"); page.fill("#tMigKey", "oldpw")
    page.click("#tMigBtn"); page.wait_for_function("document.querySelector('#tMigLog').textContent.includes('끝') || document.querySelector('#tMigLog').textContent.includes('멈춤')", timeout=20000)
    print(page.inner_text("#tMigLog"))
    d = page.evaluate("window.__mockfs()")
    print("weeks:", {k: (v["grade"], v["show"], v["seq"]) for k, v in d["weeks"].items()})
    print("wrongs:", {k: v["wrong"] for k, v in d["wrongs"].items()})
    print("rosters:", d.get("rosters"))
    print("learn:", {k: v["code"] for k, v in d["learn"].items()})
    print("rw:", {k: v["summary"] for k, v in d["rw"].items()})
    page.wait_for_timeout(500)
    shot(page, "02_teacher_top")
    page.evaluate("window.scrollTo(0, document.querySelector('#tBoard').getBoundingClientRect().top + scrollY - 70)"); page.wait_for_timeout(200)
    shot(page, "03_teacher_board")
    # 교사 미리보기: 복습 · 쌍둥이
    page.click("#tWeekList button:has-text('복습 미리보기')"); page.wait_for_selector("#view-rset:not(.hidden)")
    page.click("#rsetTwinBtn"); play_round(page); page.wait_for_selector("#view-result:not(.hidden)")
    print("TWIN PREVIEW:", page.inner_text("#resultTitle"))
    page.click("#resultHomeBtn"); page.click("#rsetBack"); page.wait_for_selector("#view-teacher:not(.hidden)")
    page.click("#tLogout"); page.wait_for_selector("#view-login:not(.hidden)")
    # 학생 정하늘(중3): 옮겨온 오답노트 + 클리닉
    page.goto("https://grumaru.test/index.html?g=3"); page.wait_for_timeout(300)
    page.fill("#loginName", "정하늘"); page.click("#loginBtn"); page.wait_for_selector("#view-home:not(.hidden)"); page.wait_for_timeout(400)
    shot(page, "04_home")
    page.click("#homeReviewBtn"); page.click("#rsetList button"); page.wait_for_selector("#view-rset:not(.hidden)")
    print("MIGRATED NOTE:", page.inner_text("#rsetRemainBtn"), page.inner_text("#rsetEverBtn"))
    shot(page, "05_set_home")
    page.click("#rsetStartBtn"); page.wait_for_selector("#view-quiz:not(.hidden)")
    for i in range(4): answer(page, correct=True)
    page.wait_for_timeout(300)
    shot(page, "06_quiz_combo")
    answer(page, correct=False)
    page.wait_for_timeout(100)
    # 오답 화면 찍기: 마지막 문항 직전까지
    page.go_back() if False else None
    print("COMBO after wrong:", page.is_visible("#comboBadge"))
    play_round(page)
    page.wait_for_selector("#view-result:not(.hidden)"); page.wait_for_timeout(300)
    shot(page, "07_round_summary")
    page.click("#retryBtn")
    # 틀린 문제 다시: 첫 문제는 일부러 화면 캡처
    page.wait_for_selector("#view-quiz:not(.hidden)")
    answer_title = page.inner_text("#qTitle")
    play_round(page)
    page.wait_for_selector("#view-rresult:not(.hidden)"); page.wait_for_timeout(1900)
    shot(page, "08_review_final")
    page.click("#rToSetBtn"); page.click("#rsetBack"); page.click(".backHome >> nth=0"); page.wait_for_selector("#view-home:not(.hidden)")
    page.click("#homeClinicBtn"); page.click("#csetList button"); page.wait_for_selector("#view-intro:not(.hidden)")
    print("MIGRATED CLINIC:", page.inner_text("#introBody").split("\n")[1])
    shot(page, "09_clinic_intro")
    page.click("#introStartBtn"); answer(page, correct=False)
    page.wait_for_timeout(200)
    page.evaluate("window.scrollTo(0,0)")
    shot(page, "10_quiz_wrong")
    play_round(page)
    page.click("#retryBtn"); play_round(page); page.wait_for_selector("#view-result:not(.hidden)"); page.wait_for_timeout(1900)
    shot(page, "11_clinic_final")
    page.click("#resultHomeBtn"); page.wait_for_selector("#view-home:not(.hidden)"); page.wait_for_timeout(300)
    page.click("#treeBadgeBtn"); page.wait_for_timeout(200)
    shot(page, "12_badges")
    page.click("#badgeClose")
    page.evaluate("document.querySelector('#homeRank').open = true"); page.wait_for_timeout(400)
    page.evaluate("window.scrollTo(0, document.body.scrollHeight)"); page.wait_for_timeout(200)
    shot(page, "13_home_rank")
    br.close()
print("ERRORS:", errors[:10])
