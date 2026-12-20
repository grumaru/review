import re
import json, pathlib, re
from playwright.sync_api import sync_playwright
ROOT = pathlib.Path(__file__).resolve().parent.parent
HTML = (ROOT/"site/index.html").read_text(encoding="utf-8").replace('apiKey: "PASTE_API_KEY"','apiKey: "k"').replace('projectId: "PASTE_PROJECT"','projectId: "p"')
HTML = re.sub(r'TEACHER_EMAIL: "[^"]*"', 'TEACHER_EMAIL: "teacher@example.com"', HTML)  # 테스트용 교사 계정
HTML = HTML.replace("REQUIRE_ROSTER: true", "REQUIRE_ROSTER: false").replace("<head>", "<head><script>window.__MOCK_OPEN=true</script>", 1)  # 명단 로그인은 run_test.py에서 검사
MOCK = {n:(ROOT/"tests/mock"/n).read_text(encoding="utf-8") for n in ["firebase-app.js","firebase-auth.js","firebase-firestore.js"]}
S = json.loads((ROOT/"samples/sample_g1.json").read_text(encoding="utf-8"))
def wk(label):
    d = json.loads(json.dumps(S)); d["weekLabel"]=label; d["weekKey"]="g1-"+label.replace(" ",""); d["reviewSet"]["id"]=d["weekKey"]; d["reviewSet"]["title"]=label+" 복습"; d["clinic"]["title"]=label+" 클리닉"
    for q in d["reviewSet"]["qs"]: q["id"]=d["weekKey"]+q["id"][-3:]
    return d
def route(r):
    u=r.request.url
    if "gstatic.com/firebasejs" in u: return r.fulfill(status=200,content_type="application/javascript",body=MOCK[u.rsplit("/",1)[1]])
    if u.startswith("https://grumaru.test/") and u.split("?")[0].endswith(("/","index.html")): return r.fulfill(status=200,content_type="text/html",body=HTML)
    if "tailwind" in u: return r.fulfill(status=200,content_type="application/javascript",body="")
    return r.fulfill(status=404,body="")
errs=[]
with sync_playwright() as p:
    b=p.chromium.launch(); pg=b.new_context().new_page(); pg.on("pageerror",lambda e: errs.append(str(e))); pg.on("dialog",lambda d:d.accept())
    pg.context.route("**/*",route)
    pg.goto("https://grumaru.test/index.html"); pg.wait_for_timeout(300)
    pg.fill("#loginId","000000"); pg.fill("#loginKey","teachpw"); pg.click("#loginBtn"); pg.wait_for_selector("#view-teacher:not(.hidden)")
    for lab in ["11월 1주차","11월 2주차","12월 2주차"]:
        pg.fill("#tJsonInput", json.dumps(wk(lab),ensure_ascii=False)); pg.click("#tCheckBtn"); pg.click("#tSaveBtn"); pg.wait_for_timeout(500)
    pg.click("#tGradeTabs button:nth-child(1)"); pg.wait_for_timeout(500)
    print("BOARD default:", re.findall(r"\d+월 \d주차", pg.inner_text("#tBoard")))
    pg.click("#tBoardMore"); pg.wait_for_timeout(500)
    print("BOARD all:", re.findall(r"\d+월 \d주차 ·", pg.inner_text("#tBoard")))
    print("QW select:", pg.eval_on_selector_all("#tQwWeek option","os=>os.map(o=>o.textContent.slice(0,9))"))
    pg.click("#tLogout"); pg.wait_for_selector("#view-login:not(.hidden)")
    pg.goto("https://grumaru.test/index.html?g=1"); pg.wait_for_timeout(300)
    pg.fill("#loginName","김철수"); pg.click("#loginBtn"); pg.wait_for_selector("#view-home:not(.hidden)")
    print("HOME:", pg.inner_text("#homeReviewSub"), "/", pg.inner_text("#homeClinicSub"))
    pg.click("#homeReviewBtn"); print("REVIEW LIST:", [x.split("\n")[0] for x in pg.eval_on_selector_all("#rsetList button","bs=>bs.map(b=>b.innerText)")])
    pg.click(".backHome >> nth=0"); pg.click("#homeClinicBtn"); print("CLINIC LIST:", [x.split("\n")[0] for x in pg.eval_on_selector_all("#csetList button","bs=>bs.map(b=>b.innerText)")])
    b.close()
print("ERR", errs)
