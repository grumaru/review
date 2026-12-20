// ClinicSheetSync.gs 자동 반영 테스트: Apps Script·Firestore REST를 흉내 냄 (가짜 학생 이름)
const fs = require("fs"), vm = require("vm"), assert = require("assert");
const code = fs.readFileSync(__dirname + "/../apps-script/ClinicSheetSync.gs", "utf8");
const DB = { weeks: {}, wrongs: {}, config: {} };
const props = {};
let GRID = [], calls = { get: 0, query: 0, commit: 0 };
const toF = (o) => JSON.parse(JSON.stringify(o)); // stored as REST fields
const ctx = {
  console, JSON, Math, Date, Number, String, Object, Array, RegExp, encodeURIComponent, decodeURIComponent, Error,
  Logger: { log: () => {} },
  LockService: { getScriptLock: () => ({ tryLock: () => true, releaseLock: () => {} }) },
  PropertiesService: { getScriptProperties: () => ({ getProperty: (k) => props[k] || null, setProperty: (k, v) => { props[k] = v; } }) },
  ScriptApp: { getOAuthToken: () => "tok", getProjectTriggers: () => [], newTrigger: () => ({ timeBased: () => ({ everyMinutes: () => ({ create: () => {} }) }) }) },
  SpreadsheetApp: { openById: () => ({ getSheetByName: () => ({ getLastRow: () => GRID.length, getLastColumn: () => GRID[0].length, getRange: () => ({ getDisplayValues: () => GRID }) }) }) },
  UrlFetchApp: { fetch: (url, opt) => {
    assert.equal(opt.headers["X-Goog-User-Project"], "grumaru-review");
    const body = opt.payload ? JSON.parse(opt.payload) : null;
    let out;
    if (/\/weeks\?/.test(url)) { calls.get++; out = { documents: Object.entries(DB.weeks).map(([id, f]) => ({ name: "projects/p/databases/(default)/documents/weeks/" + id, fields: f })) }; }
    else if (/:runQuery$/.test(url)) { calls.query++; const wk = body.structuredQuery.where.fieldFilter.value.stringValue;
      out = Object.entries(DB.wrongs).filter(([, f]) => f.weekKey.stringValue === wk).map(([id, f]) => ({ document: { name: ".../wrongs/" + id, fields: f } })); }
    else if (/:commit$/.test(url)) { calls.commit++; body.writes.forEach(w => { const parts = w.update.name.split("/documents/")[1].split("/"); DB[parts[0]][parts[1]] = w.update.fields; }); out = {}; }
    else throw new Error("unknown " + url);
    return { getResponseCode: () => 200, getContentText: () => JSON.stringify(out) };
  } }
};
vm.createContext(ctx); vm.runInContext(code, ctx);
const W = (o) => ctx.toFields_(o);
const DAY = 864e5, NOW = Date.UTC(2026, 11, 20, 7, 0);
DB.weeks["g1-12월2주차"] = W({ weekKey: "g1-12월2주차", grade: 1, weekLabel: "12월 2주차", seq: 6, show: true, hasClinic: true, ver: NOW - 8 * DAY, clinicMeta: { total: 55, title: "t" } });
DB.weeks["g2-12월2주차"] = W({ weekKey: "g2-12월2주차", grade: 2, weekLabel: "12월 2주차", seq: 5, show: true, hasClinic: true, ver: NOW - 8 * DAY, clinicMeta: { total: 40, title: "t" } });
const head = ["", "이름", "학년 / 학교", "시간", "과제", "어휘", "그마고사", "피드백", "비고"];
const row = (n, s, fb) => ["", n, s, "", "", "", "", fb, ""];
GRID = [head, row("가나다", "1 / 청라중", "3,5"), row("라마바", "1 / 청라중", "결석"), row("사아자", "2 / 청람중", "")];
const R = (now) => ctx.syncCore_(ctx.parseClinicGrid_(GRID), now);

// 1) 처음: 기준만 잡고 아무것도 안 씀 (지난주 번호가 넘어가지 않게)
let r = R(NOW); assert.deepEqual(r, { baseline: 3 }); assert.equal(Object.keys(DB.wrongs).length, 0);
// 2) 바뀐 게 없으면 Firebase를 읽지도 않음
r = R(NOW); assert.equal(r.changed, 0); assert.equal(calls.get, 0);
// 3) 새 번호 적기 → 반영, 범위 밖은 경고
GRID[2][7] = "2/7/10-12"; GRID[3][7] = "4, 2532";
r = R(NOW);
assert.equal(r.applied, 1); assert.equal(r.warnings.length, 1);
const w = ctx.fromFields_(DB.wrongs["g1-12월2주차__라마바__-"]);
assert.deepEqual(w.wrong, [2, 7, 10, 11, 12]); assert.equal(w.grade, 1); assert.equal(w.name, "라마바");
const st = ctx.fromFields_(DB.config.clinicSync); assert.equal(st.applied[0].name, "라마바"); assert.ok(/2532/.test(st.warnings[0]));
// 4) 같은 값이면 다시 안 씀, 고치면 같은 문서를 고침
const c0 = calls.commit; r = R(NOW); assert.equal(calls.commit, c0);
GRID[2][7] = "2,7"; r = R(NOW + 60e3);
assert.deepEqual(ctx.fromFields_(DB.wrongs["g1-12월2주차__라마바__-"]).wrong, [2, 7]); assert.equal(Object.keys(DB.wrongs).length, 1);
// 5) 클리닉 주차가 오래됐으면 기다렸다가, 새 주차가 오면 그때 반영
GRID[1][7] = "1,9"; r = R(NOW + 3 * DAY);
assert.equal(r.applied, 0); assert.equal(r.waiting.length, 1);
DB.weeks["g1-12월3주차"] = W({ weekKey: "g1-12월3주차", grade: 1, weekLabel: "12월 3주차", seq: 7, show: true, hasClinic: true, ver: NOW + 3 * DAY, clinicMeta: { total: 30, title: "t" } });
r = R(NOW + 3 * DAY + 60e3);
assert.equal(r.applied, 1); assert.deepEqual(ctx.fromFields_(DB.wrongs["g1-12월3주차__가나다__-"]).wrong, [1, 9]);
// 6) 선생님이 이미 넣은 학생(학번 있음)은 그 문서를 고침 · "다맞음"은 오답 없음
DB.wrongs["g1-12월3주차__라마바__123401"] = W({ weekKey: "g1-12월3주차", grade: 1, name: "라마바", id: "123401", wrong: [5], updatedAt: 1 });
GRID[2][7] = "다맞음"; r = R(NOW + 3 * DAY + 120e3);
assert.deepEqual(ctx.fromFields_(DB.wrongs["g1-12월3주차__라마바__123401"]).wrong, []);
assert.equal(ctx.fromFields_(DB.wrongs["g1-12월3주차__라마바__123401"]).id, "123401");
console.log("calls", calls);
console.log("✅ 클리닉 시트 자동 반영 테스트 통과");
// 7) 아래쪽에 지난 표(머리줄 다시 나옴)가 있으면 맨 위 표만 읽음
const G2 = [head, row("가나다", "1 / 청라중", "1,2"), ["", ""], head, row("가나다", "1 / 청라중", "9,9,9"), row("옛학생", "2 / 청람중", "3")];
const p2 = ctx.parseClinicGrid_(G2);
assert.equal(p2.length, 1); assert.equal(p2[0].fb, "1,2");
console.log("✅ 맨 위 표만 읽기 통과");
