import re
import json, pathlib
from urllib.parse import urlparse, parse_qs
from playwright.sync_api import sync_playwright
ROOT = pathlib.Path(__file__).resolve().parent.parent
HTML = (ROOT/"site/index.html").read_text(encoding="utf-8").replace('apiKey: "PASTE_API_KEY"','apiKey: "k"').replace('projectId: "PASTE_PROJECT"','projectId: "p"')
HTML = re.sub(r'TEACHER_EMAIL: "[^"]*"', 'TEACHER_EMAIL: "teacher@example.com"', HTML)  # 테스트용 교사 계정
HTML = HTML.replace("REQUIRE_ROSTER: true", "REQUIRE_ROSTER: false").replace("<head>", "<head><script>window.__MOCK_OPEN=true</script>", 1)  # 명단 로그인은 run_test.py에서 검사
MOCK = {n:(ROOT/"tests/mock"/n).read_text(encoding="utf-8") for n in ["firebase-app.js","firebase-auth.js","firebase-firestore.js"]}
S = json.loads((ROOT/"samples/sample_g1.json").read_text(encoding="utf-8"))
def wk(g, label, total):
    d = json.loads(json.dumps(S)); d["grade"]=g; d["weekLabel"]=label; d["weekKey"]=f"g{g}-"+label.replace(" ",""); d["reviewSet"]["id"]=d["weekKey"]; d["clinic"]["total"]=total; d["clinic"]["skip"]=[]
    for q in d["reviewSet"]["qs"]: q["id"]=d["weekKey"]+q["id"][-3:]
    for q in d["clinic"]["data"]["BANK"]: q["o"]=list(range(1,total+1))
    return d
# 실제 '중등 클리닉' 탭 모양(A~R열, 2행 머리글, 오른쪽 블록은 머리글 없음)
H = ["", "이름","학교","시간","과제","어휘테스트","주간그마고사","피드백","비고 (정규수업시 확인)","","복사(Ctrl + C) 후 Ctrl + Alt + V(선택하여 붙여넣기 ➔ 서식만)"]
rows = [["      "], H,
 ["1","가나래","1 / 청라중","수 4 (30)","X","4-3강, 19/20","","평문안해옴","6308"],
 ["5","나다솔","1 / 청람중","수 4 , 금 4 ","O","4-3강, 19/20","-23","6/10/18/21/23/25/28/32/33/35/36/37/39/41/42/44/46/47/48/50/52/54/55","5/11, 20/26"],
 ["10","다라온","1 / 청람중","목 4","O","레벨 3 책정   ","","2/10/17/23/24/2532/33/38/39/41/43/44/45/46/47/48/49/50/54/55","7/11, 25/26"],
 ["11","라마루","1 / 청람중","수 4 ,목 4  ","O","3-3강, 17/20 ","","14/20/22/35/39/41/46/47/52/54/55","6/11, 24/26"],
 ["3","마바다","1 / 청람중","수 7 (30)","X","레벨 3부터 시작 "],
 ["12","바사랑","1 / 청람중","목 7","X","2-3,4강 38/40  ","-16","3/7/23/28/36/38/39/41/42/44/46/47/48/49/50/55","8/11, 21/26","   ","사아름","3 / 청람중","목 4","","단어시험","","수업결석"],
 ["13","아자람","2 / 청라중","금 4","","5-6강, 18/20 ","","직보 수업 못옴","","","자차빛","2 / 간재울증","금 5 (30)","","4-6강, 20/20","","3,12,16,23"],
 ["17","차카솜","2 / 청라중","수 7 (30) , 수 3 (30)","O","4-1강, 16/20 ","","수 8"],
 ["18","카타윤","2 / 청람중","금 3 (30)","O","","31","2/7/13/24/28/41/43/44/45/57/58/62/","11/20, 20/20"],
 ["22","타파린","2 / 청람중","금 8, 목 4 (30)","O","5-5강, 20/20 ","32","5/7/16/22/24/27/37/45/54/55/56/61/65//","14/20, 15/20"],
 ["24","파하진","2 / 청람중","목 7","O","2-10강, 17/20  ","","1/2/5/24/26/33/34/43/44/45/54/55/61/63/80","9/20, 12/20"],
 ["40","하 늘","3 / 청람중","목 8","O","6-7강, 20/20 ","","","",""],
 ["56"]]
def gas(p):
    if p.get("key")!="sk": return {"ok":False,"error":"BAD_KEY"}
    return {"ok":True,"tab":"중등 클리닉","values":rows}
def route(r):
    u=r.request.url
    if "gstatic.com/firebasejs" in u: return r.fulfill(status=200,content_type="application/javascript",body=MOCK[u.rsplit("/",1)[1]])
    if u.startswith("https://script.google.com/macros/s/SYNC/exec"):
        return r.fulfill(status=200,content_type="application/json",headers={"Access-Control-Allow-Origin":"*"},body=json.dumps(gas({k:v[0] for k,v in parse_qs(urlparse(u).query).items()}),ensure_ascii=False))
    if u.startswith("https://grumaru.test/") and u.split("?")[0].endswith(("/","index.html")): return r.fulfill(status=200,content_type="text/html",body=HTML)
    if "tailwind" in u: return r.fulfill(status=200,content_type="application/javascript",body="")
    return r.fulfill(status=404,body="")
errs=[]
def tlogin(pg):
    pg.goto("https://grumaru.test/index.html"); pg.wait_for_timeout(300)
    pg.fill("#loginId","000000"); pg.fill("#loginKey","teachpw"); pg.click("#loginBtn"); pg.wait_for_selector("#view-teacher:not(.hidden)")
with sync_playwright() as p:
    b=p.chromium.launch(); pg=b.new_context().new_page(); pg.on("pageerror",lambda e: errs.append(str(e))); pg.on("dialog",lambda d:d.accept())
    pg.context.route("**/*",route)
    tlogin(pg)
    for d in [wk(1,"12월 2주차",55), wk(2,"12월 2주차",65)]:
        pg.fill("#tJsonInput", json.dumps(d,ensure_ascii=False)); pg.click("#tCheckBtn"); pg.click("#tSaveBtn"); pg.wait_for_timeout(500)
    pg.click("#tSyncPull"); pg.wait_for_timeout(300); print("NO CONFIG:", pg.inner_text("#tSyncStatus"))
    pg.fill("#tSyncUrl","https://script.google.com/macros/s/SYNC/exec"); pg.fill("#tSyncKey","sk"); pg.click("#tSyncSave"); pg.wait_for_timeout(400)
    pg.click("#tSyncPull"); pg.wait_for_timeout(1500)
    print("STATUS:", pg.inner_text("#tSyncStatus"))
    print(pg.inner_text("#tSyncPreview"))
    pg.click("#tSyncPreview button:has-text('중1 바뀐')"); pg.wait_for_timeout(1500)
    print("AFTER G1:", pg.inner_text("#tSyncStatus"))
    fs = pg.evaluate("window.__mockfs()")
    print("WRONGS:", {k:v["wrong"] for k,v in fs["wrongs"].items()})
    # 다시 열면 중2 변화 배너
    pg.click("#tLogout"); tlogin(pg); pg.wait_for_timeout(1500)
    print("BANNER:", pg.inner_text("#tSyncBanner") if pg.is_visible("#tSyncBanner") else "(none)")
    # 붙여넣기 경로
    tsv = "\n".join("\t".join(r) for r in rows).replace("2/10/17/23/24/2532/33","2/10/17/23/24/25/32/33")
    pg.evaluate("document.querySelector('#tSyncSetup').open=true"); pg.fill("#tSyncPaste", tsv); pg.click("#tSyncPasteBtn"); pg.wait_for_timeout(1200)
    print("PASTE 다라온 row:", [l for l in pg.inner_text("#tSyncPreview").split("\n") if "다라온" in l])
    pg.click("#tLogout"); pg.wait_for_selector("#view-login:not(.hidden)")
    pg.goto("https://grumaru.test/index.html?g=1"); pg.wait_for_timeout(300); pg.fill("#loginName","나다솔"); pg.click("#loginBtn"); pg.wait_for_selector("#view-home:not(.hidden)")
    pg.click("#homeClinicBtn"); pg.click("#csetList button"); pg.wait_for_selector("#view-intro:not(.hidden)")
    print("STUDENT INTRO:", pg.inner_text("#introBody").split("\n")[:2])
    b.close()
print("ERR", errs)
