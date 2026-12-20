# 학생정보 파일로 로그인 명단 등록 → 명단 학생만 로그인 (가짜 학생 이름)
import json, pathlib, re, tempfile
from playwright.sync_api import sync_playwright
ROOT = pathlib.Path(__file__).resolve().parent.parent
HTML = (ROOT/"site/index.html").read_text(encoding="utf-8")
HTML = re.sub(r'TEACHER_EMAIL: "[^"]*"', 'TEACHER_EMAIL: "teacher@example.com"', HTML)
MOCK = {n:(ROOT/"tests/mock"/n).read_text(encoding="utf-8") for n in ["firebase-app.js","firebase-auth.js","firebase-firestore.js"]}
S = json.loads((ROOT/"samples/sample_g1.json").read_text(encoding="utf-8"))
ROWS = [("1","중1","가나다","청라중","010700"),("2","중1","라마바","청라중","123401"),("3","중2","사아자","청람중","555500"),
        ("4","중3","차카타","청라중","777701"),("5","고1","파하가","청라고","888800"),("6","중1","퇴원생","청라중","999900")]
XLS = '<html><body><table><tr><td>NO</td><td>학년</td><td>이름</td><td>학교</td><td>학번</td><td>퇴원일</td></tr>' + "".join(
    "<tr>" + "".join(f"<td>{c}</td>" for c in r) + f"<td>{'2026-11-30' if r[2]=='퇴원생' else ''}</td></tr>" for r in ROWS) + "</table></body></html>"
f = tempfile.NamedTemporaryFile("w", suffix=".xls", delete=False, encoding="utf-8"); f.write(XLS); f.close()
def route(r):
    u = r.request.url
    if "gstatic.com/firebasejs" in u: return r.fulfill(status=200, content_type="application/javascript", body=MOCK[u.rsplit("/",1)[1]])
    if u.startswith("https://grumaru.test/") and u.split("?")[0].endswith(("/","index.html")): return r.fulfill(status=200, content_type="text/html", body=HTML)
    if "tailwind" in u: return r.fulfill(status=200, content_type="application/javascript", body="")
    return r.fulfill(status=404, body="")
errs, dialogs = [], []
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_context().new_page()
    pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("dialog", lambda d: (dialogs.append(d.message), d.accept()))
    pg.context.route("**/*", route)
    pg.goto("https://grumaru.test/index.html"); pg.wait_for_timeout(300)
    pg.fill("#loginId","000000"); pg.fill("#loginKey","teachpw"); pg.click("#loginBtn"); pg.wait_for_selector("#view-teacher:not(.hidden)")
    pg.fill("#tJsonInput", json.dumps(S, ensure_ascii=False)); pg.click("#tCheckBtn"); pg.click("#tSaveBtn"); pg.wait_for_timeout(500)
    pg.click("#tGradeTabs button:nth-child(1)"); pg.wait_for_timeout(400)
    pg.evaluate("document.querySelector('#tRosterInput').closest('details').open = true")
    pg.set_input_files("#tRosterFile", f.name); pg.wait_for_timeout(800)
    print("CONFIRM:", dialogs[-1].replace("\n", " "))
    print("STATUS:", pg.inner_text("#tRosterStatus"))
    fs = pg.evaluate("window.__mockfs()")
    assert len(fs["access"]) == 4, fs["access"]
    assert "고1" in dialogs[-1] and "퇴원 1명" in dialogs[-1]
    pg.click("#tLogout"); pg.wait_for_selector("#view-login:not(.hidden)")
    pg.goto("https://grumaru.test/index.html?g=1"); pg.wait_for_timeout(300)
    for name, sid, ok in [("퇴원생","999900",False), ("가나다","10700",True)]:   # 학번 앞의 0은 빼고 써도 됨
        pg.fill("#loginName", name); pg.fill("#loginId", sid); pg.click("#loginBtn"); pg.wait_for_timeout(500)
        print("LOGIN", name, "→", "home" if pg.is_visible("#view-home") else "blocked")
        assert pg.is_visible("#view-home") == ok
    b.close()
print("ERR", errs)
assert not errs
