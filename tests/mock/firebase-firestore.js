// 메모리 Firestore 흉내 (localStorage에 보관) + firestore.rules 핵심 검사
const KEY = "__mockfs";
let S = {}; try { S = JSON.parse(localStorage.getItem(KEY) || "{}"); } catch (e) {}
const persist = () => localStorage.setItem(KEY, JSON.stringify(S));
window.__mockfs = () => S;
window.__mockWrites = window.__mockWrites || { n: 0, byCol: {} };
const TEACHER = "teacher@example.com";
function user() { try { return JSON.parse(localStorage.getItem("__mockauth") || "null"); } catch (e) { return null; } }
function isTeacher() { const u = user(); return !!(u && u.email && u.email.toLowerCase() === TEACHER); }
function deny(msg) { const e = new Error("Missing or insufficient permissions. " + msg); e.code = "permission-denied"; throw e; }
function checkVal(v, inArr) {
  if (Array.isArray(v)) { if (inArr) throw Object.assign(new Error("Nested arrays are not supported"), { code: "invalid-argument" }); v.forEach(x => checkVal(x, true)); }
  else if (v && typeof v === "object") Object.values(v).forEach(x => checkVal(x, false));
}
function rule(op, col, data, old, id) {
  const u = user(); if (!u) deny("no auth");
  const g = data && [1, 2, 3].includes(data.grade);
  const T = isTeacher();
  // firestore.rules와 같게: 명단(access) 확인을 통과해 sessions/{uid}가 있는 기기만 학생으로 인정
  const sess = (S.sessions || {})[u.uid];
  const student = window.__MOCK_OPEN ? true : !!sess;
  const member = T || student;
  const mine = (d) => student && g && (window.__MOCK_OPEN || (d.grade === sess.grade && d.name === sess.name));
  const teacherWrite = ["weeks", "weekData", "wrongs", "config"];
  if (op === "write") {
    if (teacherWrite.includes(col) || col === "rosters" || col === "access") { if (!T) deny(col); return; }
    if (col === "sessions") {
      if (data === null) { if (!(T || id === u.uid)) deny("del session"); return; }
      const a = (S.access || {})[data.key];
      if (id !== u.uid || !a || a.grade !== data.grade || a.name !== data.name) deny("session");
      return;
    }
    if (T) return;
    if (col === "progress") { if (data === null) { if (!(student && (window.__MOCK_OPEN || (old && old.name === sess.name && old.grade === sess.grade)))) deny("del progress"); return; } if (!mine(data)) deny("progress"); return; }
    if (col === "learn" || col === "rw" || col === "attempts") { if (data === null) deny("del " + col); if (!mine(data)) deny(col + " not mine"); return; }
    if (col === "students") { if (data === null) deny("del"); if (!mine(data) || typeof data.xp !== "number") deny("students"); if (data.xp > (old ? old.xp : 0) + 2000) deny("xp jump"); return; }
    deny("unknown col " + col);
  } else {
    if (col === "access") { if (op === "list" && !T) deny("access list"); return; }
    if (col === "sessions") { if (!(T || (op === "get" && id === u.uid))) deny("sessions read"); return; }
    if (col === "rosters" && !T) deny("rosters read");
    if (col === "attempts" && !T) deny("attempts read");
    if ((col === "learn" || col === "rw") && op === "list" && !T) deny(col + " list");
    if (!member) deny(col + " read (명단 확인 전)");
  }
}
export function initializeFirestore() { return {}; }
export function persistentLocalCache() { return {}; }
export function persistentMultipleTabManager() { return {}; }
export function memoryLocalCache() { return {}; }
export function collection(db, name) { return { col: name, type: "col" }; }
export function doc(db, col, id) { return { col, id, type: "doc" }; }
export function where(f, op, v) { return { f, v }; }
export function query(c, ...w) { return { col: c.col, wheres: w }; }
const tick = () => new Promise(r => setTimeout(r, 2));
function snap(col, id) { const d = (S[col] || {})[id]; return { id, exists: () => d !== undefined, data: () => d === undefined ? undefined : JSON.parse(JSON.stringify(d)) }; }
export async function getDoc(r) { await tick(); rule("get", r.col, null, null, r.id); return snap(r.col, r.id); }
export async function getDocs(q) {
  await tick(); rule("list", q.col, null);
  const all = S[q.col] || {};
  const ids = Object.keys(all).filter(id => (q.wheres || []).every(w => all[id][w.f] === w.v));
  return { size: ids.length, docs: ids.map(id => snap(q.col, id)) };
}
function write(r, data, merge) {
  const old = (S[r.col] || {})[r.id];
  if (data === null) { rule("write", r.col, null, old, r.id); if (S[r.col]) delete S[r.col][r.id]; }
  else {
    checkVal(data, false);
    const d = JSON.parse(JSON.stringify(data));
    const next = merge && old ? Object.assign({}, old, d) : d;
    rule("write", r.col, next, old, r.id);
    if (JSON.stringify(next).length > 1000000) throw Object.assign(new Error("doc too big"), { code: "invalid-argument" });
    (S[r.col] = S[r.col] || {})[r.id] = next;
  }
  window.__mockWrites.n++; window.__mockWrites.byCol[r.col] = (window.__mockWrites.byCol[r.col] || 0) + 1;
}
export async function setDoc(r, data, opt) { await tick(); write(r, data, opt && opt.merge); persist(); }
export async function updateDoc(r, data) { await tick(); if (!(S[r.col] || {})[r.id]) throw Object.assign(new Error("not found"), { code: "not-found" }); write(r, data, true); persist(); }
export async function deleteDoc(r) { await tick(); write(r, null); persist(); }
export async function addDoc(c, data) { await tick(); const id = "a" + Date.now().toString(36) + Math.random().toString(36).slice(2, 7); write({ col: c.col, id }, data); persist(); return { id }; }
export function writeBatch() {
  const ops = [];
  return { set(r, d, o) { ops.push([r, d, o && o.merge]); }, delete(r) { ops.push([r, null]); },
    async commit() { await tick(); const backup = JSON.stringify(S); try { ops.forEach(([r, d, m]) => write(r, d, m)); persist(); } catch (e) { S = JSON.parse(backup); throw e; } } };
}
