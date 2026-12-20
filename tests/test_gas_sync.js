// ClinicSheetSync.gs 테스트: Apps Script·Firestore REST를 흉내 냄 (가짜 학생 이름)
// 주기: 토·일 수업 → 수~금 클리닉(시트에 오답) → 다음 토요일 수업
const fs = require("fs"), vm = require("vm"), assert = require("assert");
const code = fs.readFileSync(__dirname + "/../apps-script/ClinicSheetSync.gs", "utf8");
const DB = { weeks: {}, wrongs: {}, config: {}, learn: {} };
const props = {};
let GRID = [], calls = { get: 0, query: 0, commit: 0 }, cellWrites = [];
const ctx = {
  console, JSON, Math, Date, Number, String, Object, Array, RegExp, encodeURIComponent, decodeURIComponent, Error,
  Logger: { log: () => {} },
  LockService: { getScriptLock: () => ({ tryLock: () => true, releaseLock: () => {} }) },
  PropertiesService: { getScriptProperties: () => ({ getProperty: (k) => props[k] || null, setProperty: (k, v) => { props[k] = v; } }) },
  ScriptApp: { getOAuthToken: () => "tok", getProjectTriggers: () => [], newTrigger: () => ({ timeBased: () => ({ everyMinutes: () => ({ create: () => {} }) }) }) },
  SpreadsheetApp: { openById: () => ({ getSheetByName: () => ({ getLastRow: () => GRID.length, getLastColumn: () => Math.max(...GRID.map(r => r.length)),
    getRange: (r, c) => ({ getDisplayValues: () => GRID, setValue: (v) => { while (GRID[r - 1].length < c) GRID[r - 1].push(""); GRID[r - 1][c - 1] = v; cellWrites.push([r, c, v]); } }) }) }) },
  UrlFetchApp: { fetch: (url, opt) => {
    assert.equal(opt.headers["X-Goog-User-Project"], "grumaru-review");
    const body = opt.payload ? JSON.parse(opt.payload) : null;
    let out;
    if (/\/weeks\?/.test(url)) { calls.get++; out = { documents: Object.entries(DB.weeks).map(([id, f]) => ({ name: "projects/p/databases/(default)/documents/weeks/" + id, fields: f })) }; }
    else if (/:runQuery$/.test(url)) { calls.query++; const q = body.structuredQuery, col = q.from[0].collectionId, f = q.where.fieldFilter;
      out = Object.entries(DB[col]).filter(([, x]) => x[f.field.fieldPath].stringValue === f.value.stringValue).map(([id, x]) => ({ document: { name: ".../" + col + "/" + id, fields: x } })); }
    else if (/:commit$/.test(url)) { calls.commit++; body.writes.forEach(w => { const p = w.update.name.split("/documents/")[1].split("/"); DB[p[0]][p[1]] = w.update.fields; }); out = {}; }
    else throw new Error("unknown " + url);
    return { getResponseCode: () => 200, getContentText: () => JSON.stringify(out) };
  } }
};
vm.createContext(ctx); vm.runInContext(code, ctx);
const W = (o) => ctx.toFields_(o), F = (f) => ctx.fromFields_(f);
const KST = (s) => Date.parse(s + "+09:00");                  // "2026-12-23T10:00"
const wk = (key, grade, label, ver, extra) => { DB.weeks[key] = W(Object.assign({ weekKey: key, grade, weekLabel: label, seq: Object.keys(DB.weeks).length + 1, show: true, hasClinic: true, hasReview: true, ver, clinicMeta: { total: 55, title: "t" } }, extra || {})); };

// 0) 수업 토요일 계산
const sat = (o) => ctx.classSatOf_(o);
assert.equal(sat({ weekLabel: "12월 2주차", ver: KST("2026-12-14T10:00") }), "2026-12-12");
assert.equal(sat({ weekLabel: "12월 3주차", ver: KST("2026-12-18T22:00") }), "2026-12-19");
assert.equal(sat({ weekLabel: "11월 1주차", ver: KST("2026-11-03T10:00") }), "2026-11-07");
assert.equal(sat({ weekLabel: "10월 4주차", ver: KST("2026-10-30T10:00") }), "2026-10-24");
assert.equal(sat({ weekLabel: "1월 1주차", ver: KST("2026-12-30T10:00") }), "2027-01-02");
assert.equal(sat({ weekLabel: "12월 3주차", classDate: "2026-12-20", ver: 0 }), "2026-12-19");
assert.equal(sat({ weekLabel: "내신 3주차", ver: KST("2026-12-23T10:00") }), "2026-12-26");
assert.equal(ctx.clinicSat_(KST("2026-12-23T10:00")), "2026-12-19");   // 수
assert.equal(ctx.clinicSat_(KST("2026-12-26T10:00")), "2026-12-19");   // 토 오전
assert.equal(ctx.clinicSat_(KST("2026-12-21T10:00")), "2026-12-12");   // 월
assert.ok(!ctx.inClinicWindow_(KST("2026-12-22T23:59")) && ctx.inClinicWindow_(KST("2026-12-23T00:01")));
assert.ok(ctx.inClinicWindow_(KST("2026-12-26T11:59")) && !ctx.inClinicWindow_(KST("2026-12-26T12:01")));

wk("g1-12월2주차", 1, "12월 2주차", KST("2026-12-14T10:00"));
wk("g1-12월3주차", 1, "12월 3주차", KST("2026-12-20T08:00"));
wk("g2-12월2주차", 2, "12월 2주차", KST("2026-12-13T09:00"));
const head = ["", "이름", "학교", "시간", "과제", "어휘", "그마고사", "", "비고", "", ""];
const row = (n, s, fb, extra) => ["", n, s, "", "", "", "", fb, "", extra || ""];
GRID = [head, row("가나다", "1 / 청라중", "3,5"), row("라마바", "1 / 청라중", "결석", "선생님 메모"), row("사아자", "2 / 청람중", ""),
  ["", ""], head, row("가나다", "1 / 청라중", "9,9,9")];       // 아래쪽 지난 표는 무시
const R = (t) => ctx.syncCore_(ctx.parseClinicGrid_(GRID), t);

// 1) 처음: 기준만 잡음
assert.deepEqual(R(KST("2026-12-20T16:00")), { baseline: 3 });
// 2) 일요일에 시트를 고치면(지난주 정리) 앱에 넣지 않음
GRID[1][7] = "3,5,7";
let r = R(KST("2026-12-20T17:00"));
assert.ok(r.outsideWindow); assert.equal(Object.keys(DB.wrongs).length, 0); assert.equal(calls.get, 0);
// 3) 수요일(시트 다시 설정 후) 새로 적은 번호 → 바로 전 주말(12/19) 수업 주차로
GRID[1][7] = ""; R(KST("2026-12-22T21:00"));                 // 화요일 밤에 비움 → 무시
GRID[1][7] = "2/7/10-12"; GRID[3][7] = "4, 2532";
r = R(KST("2026-12-23T15:00"));
assert.equal(r.applied, 1, JSON.stringify(r));
assert.deepEqual(F(DB.wrongs["g1-12월3주차__가나다__-"]).wrong, [2, 7, 10, 11, 12]);
assert.equal(r.waiting.length, 1, "중2는 12/19 수업 주차가 없어서 대기");      // 사아자 "4, 2532"
// 4) 중2 이번 주차가 올라오면 기다리던 칸이 들어가고, 범위 밖 번호는 ⚠️
wk("g2-12월3주차", 2, "12월 3주차", KST("2026-12-23T16:00"));
r = R(KST("2026-12-23T16:05"));
assert.equal(r.warnings.length, 1); assert.ok(/2532/.test(r.warnings[0]));
GRID[3][7] = "4, 25"; r = R(KST("2026-12-24T10:00"));
assert.deepEqual(F(DB.wrongs["g2-12월3주차__사아자__-"]).wrong, [4, 25]);
// 5) 금요일 밤에 다음 주 JSON(12/26 수업)이 먼저 올라와도 이번 클리닉은 12/19 주차로
wk("g1-12월4주차", 1, "12월 4주차", KST("2026-12-25T22:00"));
GRID[1][7] = "2,7"; r = R(KST("2026-12-26T09:00"));            // 토 오전 수정
assert.deepEqual(F(DB.wrongs["g1-12월3주차__가나다__-"]).wrong, [2, 7]);
assert.ok(!DB.wrongs["g1-12월4주차__가나다__-"]);
GRID[1][7] = "1"; r = R(KST("2026-12-26T13:00"));               // 토 오후(수업 뒤) → 무시
assert.ok(r.outsideWindow); assert.deepEqual(F(DB.wrongs["g1-12월3주차__가나다__-"]).wrong, [2, 7]);

// 6) 앱 현황 칸: 비고(I) 오른쪽 J칸, 선생님 메모가 있는 칸은 그대로
DB.learn["a"] = W({ weekKey: "g1-12월3주차", kind: "review", name: "가나다", code: "done" });
DB.learn["b"] = W({ weekKey: "g1-12월3주차", kind: "clinic", name: "가나다", code: "retry" });
DB.learn["c"] = W({ weekKey: "g2-12월3주차", kind: "review", name: "사아자", code: "r1" });
cellWrites = [];
const st = ctx.updateStatus_(GRID, ctx.parseClinicGrid_(GRID), null, KST("2026-12-24T12:00"));
assert.equal(GRID[1][9], "복습 ✅완료 · 오답 🟠남음");
assert.equal(GRID[2][9], "선생님 메모", "선생님이 쓴 칸은 안 건드림");
assert.equal(GRID[3][9], "복습 🔵푸는중 · 오답 ⚪안함");
assert.ok(/^📱 앱 현황/.test(GRID[0][9]) && /중1 12월 3주차/.test(GRID[0][9]));
assert.equal(GRID[6][9], "", "아래쪽 지난 표에는 안 씀");
const n1 = cellWrites.length;
ctx.updateStatus_(GRID, ctx.parseClinicGrid_(GRID), null, KST("2026-12-24T12:00"));
assert.equal(cellWrites.length, n1, "같은 값이면 다시 안 씀");
// 토요일 수업 뒤에는 새 주차(12/26) 기준으로 바뀜
ctx.updateStatus_(GRID, ctx.parseClinicGrid_(GRID), null, KST("2026-12-26T15:00"));
assert.equal(GRID[1][9], "복습 ⚪안함 · 오답 -");
console.log("calls", calls, "status", st);
console.log("✅ 클리닉 시트 자동 반영(주기) · 앱 현황 칸 테스트 통과");
