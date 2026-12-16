const A = { user: null, cbs: [] };
try { A.user = JSON.parse(localStorage.getItem("__mockauth") || "null"); } catch (e) {}
function save() { localStorage.setItem("__mockauth", JSON.stringify(A.user)); }
function notify() { A.cbs.slice().forEach(cb => cb(A.user)); }
export function getAuth() { return { get currentUser() { return A.user; } }; }
export function onAuthStateChanged(auth, cb) { A.cbs.push(cb); setTimeout(() => cb(A.user), 5); return () => { A.cbs = A.cbs.filter(x => x !== cb); }; }
export async function signInAnonymously() { if (window.__MOCK_NO_ANON) { const e = new Error("disabled"); e.code = "auth/admin-restricted-operation"; throw e; } A.user = { uid: "anon" + Math.random().toString(36).slice(2), isAnonymous: true, email: null }; save(); setTimeout(notify, 1); return { user: A.user }; }
export async function signInWithEmailAndPassword(auth, email, pw) {
  if (pw !== "teachpw") { const e = new Error("bad"); e.code = "auth/invalid-credential"; throw e; }
  A.user = { uid: "teacher", email, isAnonymous: false }; save(); setTimeout(notify, 1); return { user: A.user };
}
export async function signOut() { A.user = null; save(); }
