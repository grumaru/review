/* =========================================================================
   그루마루 클리닉 시트 → 복습 앱 연동
   -------------------------------------------------------------------------
   '2026 그루마루 클리닉' 스프레드시트의 '중등 클리닉' 탭을 읽어서 앱에 넘겨 줍니다.
   시트는 읽기만 하고, 아무것도 고치지 않습니다.

   ① 자동 반영 (12/20 추가) — 시트 피드백 칸에 틀린 번호를 적으면 5분 안에
      학년별 '가장 최근 클리닉 주차'의 오답으로 앱에 저장돼요. 교사 센터를 열 필요 없음.
      · 이 스크립트를 켠 뒤에 새로 적거나 고친 칸만 반영해요 (지난주 번호가 새 주차로 넘어가지 않게).
      · 범위 밖 번호(예: 2532)·글자 메모·빈칸은 건너뛰고, 교사 센터 🔗 카드에 ⚠️로 보여 줘요.
      · 최근 클리닉 주차가 10일보다 오래됐으면(이번 주 JSON이 아직 안 올라왔으면) 기다렸다가
        이번 주 클리닉이 올라오면 그때 반영해요.
   ② 교사 센터 [📥 시트에서 바로 가져오기] (예전 방식, 그대로 사용 가능) — doGet 웹 앱

   ■ 처음 한 번 (Firebase 프로젝트 주인 구글 계정으로)
     1) script.google.com → 새 프로젝트 → 이 코드를 통째로 붙여넣기
     2) ⚙️ 프로젝트 설정 → "appsscript.json 매니페스트 파일 표시" 체크
        → 편집기의 appsscript.json 내용을 저장소의 apps-script/appsscript.json 으로 바꾸기
     3) 위쪽 함수 선택에서 setupAuto → [실행] → 권한 허용
        (지금 시트 상태를 기준으로 삼고, 5분마다 도는 자동 반영을 켭니다)
     4) (선택) ②도 쓰려면 SYNC_KEY를 바꾸고 배포 → 새 배포 → 웹 앱 → 실행: 나 · 액세스: 모든 사용자
   ■ 끄기: stopAuto 실행   ■ 바로 한 번 돌리기: syncNow 실행
   ========================================================================= */
const SHEET_ID = '1nNKlIwSXWiT1G7fbwgloVZYe4hN2ga-bSdLOs1ptvH8';
const TAB = '중등 클리닉';
const SYNC_KEY = '여기에_비밀번호';   // ② 웹 앱을 쓸 때만 바꾸기 (앱에 같은 비밀번호를 넣어요)
const PROJECT = 'grumaru-review';    // Firebase 프로젝트 ID
const FRESH_DAYS = 10;               // 이보다 오래된 클리닉 주차에는 자동으로 넣지 않음
const EVERY_MIN = 5;                 // 자동 반영 간격(분): 1, 5, 10, 15, 30 중 하나

/* ───────── ② 웹 앱 (교사 센터 [시트에서 바로 가져오기]) ───────── */
function doGet(e) {
  const p = (e && e.parameter) || {};
  let out;
  try {
    if (!SYNC_KEY || SYNC_KEY.indexOf('여기에') === 0) out = { ok: false, error: 'NO_KEY' };
    else if (String(p.key || '') !== SYNC_KEY) out = { ok: false, error: 'BAD_KEY' };
    else out = { ok: true, tab: TAB, at: new Date().toISOString(), values: readGrid_() };
  } catch (err) {
    out = { ok: false, error: String((err && err.message) || err) };
  }
  const json = JSON.stringify(out);
  if (p.callback) {
    return ContentService.createTextOutput(String(p.callback).replace(/[^\w$.]/g, '') + '(' + json + ');')
      .setMimeType(ContentService.MimeType.JAVASCRIPT);
  }
  return ContentService.createTextOutput(json).setMimeType(ContentService.MimeType.JSON);
}

/** 예전 이름 그대로 둠: 권한 허용용 */
function authorizeOnce() {
  Logger.log(SpreadsheetApp.openById(SHEET_ID).getName() + ' 읽기 권한 확인 완료');
}

function readGrid_() {
  const sh = SpreadsheetApp.openById(SHEET_ID).getSheetByName(TAB);
  if (!sh) throw new Error("'" + TAB + "' 탭을 찾지 못했어요");
  return sh.getRange(1, 1, Math.max(1, sh.getLastRow()), Math.max(1, sh.getLastColumn())).getDisplayValues();
}

/* ───────── ① 자동 반영 ───────── */
function setupAuto() {
  stopAuto();
  const grid = readGrid_();
  const rows = parseClinicGrid_(grid);
  saveSnap_(snapOf_(rows));                       // 지금 적혀 있는 번호는 '이미 처리됨'으로
  listWeeks_();                                    // Firebase 권한 확인
  ScriptApp.newTrigger('autoSync').timeBased().everyMinutes(EVERY_MIN).create();
  writeStatus_({ mode: 'on', at: Date.now(), atText: kstNow_(), applied: [], warnings: [], waiting: [],
    note: '자동 반영을 켰어요. 지금부터 시트에 새로 적는 번호가 ' + EVERY_MIN + '분 안에 앱에 들어가요. (학생 ' + rows.length + '명 확인)' });
  Logger.log('✅ 자동 반영 켜짐 · 학생 ' + rows.length + '명 기준 저장 · ' + EVERY_MIN + '분마다');
}
function stopAuto() {
  ScriptApp.getProjectTriggers().forEach(function (t) { if (t.getHandlerFunction() === 'autoSync') ScriptApp.deleteTrigger(t); });
  Logger.log('자동 반영 꺼짐');
}
function syncNow() { Logger.log(JSON.stringify(autoSync(), null, 1)); }

/** 5분마다: 시트에서 바뀐 피드백 칸 → 학년별 최근 클리닉 주차의 오답(wrongs)으로 저장 */
function autoSync() {
  const lock = LockService.getScriptLock();
  if (!lock.tryLock(20000)) return { skipped: 'busy' };
  try { return syncCore_(parseClinicGrid_(readGrid_()), Date.now()); }
  finally { lock.releaseLock(); }
}

function syncCore_(rows, now) {
  let snap = loadSnap_();
  if (!snap) { saveSnap_(snapOf_(rows)); return { baseline: rows.length }; }
  const changed = rows.filter(function (r) { return snap[r.grade + '|' + r.name] !== r.fb; });
  if (!changed.length) return { changed: 0 };

  const weeks = listWeeks_().filter(function (w) { return w.hasClinic && w.clinicMeta; });
  const target = {};
  [1, 2, 3].forEach(function (g) {
    const ws = weeks.filter(function (w) { return Number(w.grade) === g; })
      .sort(function (a, b) { return ((b.show !== false) - (a.show !== false)) || (Number(b.seq || 0) - Number(a.seq || 0)); });
    target[g] = ws[0] || null;
  });
  const exCache = {};
  const writes = [], applied = [], warnings = [], waiting = [];
  changed.forEach(function (r) {
    const key = r.grade + '|' + r.name, meta = target[r.grade];
    if (!meta) { waiting.push(gl_(r.grade) + ' ' + r.name + ': 클리닉 주차 없음'); return; }
    if (now - Number(meta.ver || 0) > FRESH_DAYS * 864e5) { waiting.push(gl_(r.grade) + ' ' + r.name + ': 최근 클리닉(' + meta.weekLabel + ')이 오래됨 → 이번 주 JSON을 올리면 반영'); return; }
    const c = classifyFb_(r.fb, Number(meta.clinicMeta.total || 0));
    snap[key] = r.fb;                               // 처리함(빈칸·메모·경고 포함) — 다시 고치면 또 처리
    if (c.kind === 'empty' || c.kind === 'note') return;
    if (c.kind === 'warn') { warnings.push(gl_(r.grade) + ' ' + r.name + ' "' + r.fb + '" → ' + c.warn); return; }
    if (!exCache[meta.weekKey]) exCache[meta.weekKey] = wrongsOf_(meta.weekKey);
    const ex = exCache[meta.weekKey].filter(function (w) { return normName_(w.name) === r.name; }).pop();
    if (ex && JSON.stringify(ex.wrong || []) === JSON.stringify(c.nums)) return;
    const id = ex ? ex._id : docId_([meta.weekKey, r.name, '-'].join('__'));
    writes.push({ id: id, data: { weekKey: meta.weekKey, grade: r.grade, name: r.name, id: ex ? (ex.id || '') : '',
      wrong: c.nums, raw: c.nums.join(', ') || '없음', memo: '시트 자동 ' + kstNow_(now), updatedAt: now } });
    applied.push({ grade: r.grade, weekLabel: meta.weekLabel, name: r.name, nums: c.nums.join(', ') || '없음', was: ex ? ((ex.wrong || []).join(', ') || '없음') : '' });
  });
  for (let i = 0; i < writes.length; i += 400) commitWrongs_(writes.slice(i, i + 400));
  saveSnap_(snap);
  if (applied.length || warnings.length || waiting.length) {
    writeStatus_({ mode: 'on', at: now, atText: kstNow_(now), applied: applied, warnings: warnings, waiting: waiting });
  }
  return { changed: changed.length, applied: applied.length, warnings: warnings, waiting: waiting };
}

/* ───────── 시트 읽기 (앱의 parseClinicGrid와 같은 규칙) ───────── */
function parseClinicGrid_(grid) {
  const T = function (v) { return String(v == null ? '' : v).replace(/\u00a0/g, ' ').trim(); };
  let off = { school: 1, fb: 6 };
  for (let i = 0; i < grid.length; i++) {
    const cells = grid[i].map(T), ni = cells.indexOf('이름'), fi = cells.indexOf('피드백');
    if (ni >= 0 && fi > ni) { const si = cells.indexOf('학교'); off = { school: si > ni ? si - ni : 1, fb: fi - ni }; break; }
  }
  // 표 머리줄(이름·학교)이 여러 번 나오면 맨 위 표(이번 주)만 읽음 — 아래쪽 지난 표는 건너뜀
  const heads = [];
  grid.forEach(function (row, i) { const cells = row.map(T); if (cells.indexOf('이름') >= 0 && cells.some(function (c) { return c.indexOf('학교') >= 0; })) heads.push(i); });
  const from = heads.length ? heads[0] : 0, to = heads.length > 1 ? heads[1] : grid.length;
  const out = {};
  const order = [];
  grid.slice(from, to).forEach(function (row) {
    for (let c = 0; c < row.length; c++) {
      const name = T(row[c]).replace(/\s+/g, ''), school = T(row[c + off.school]);
      const gm = /^([1-3])\s*\/\s*\S/.exec(school);
      if (!gm || !/^[가-힣][가-힣A-Za-z0-9]{1,6}$/.test(name)) continue;
      const g = Number(gm[1]), k = g + '|' + name;
      if (!out[k]) order.push(k);
      out[k] = { grade: g, name: name, school: school.replace(/^[1-3]\s*\/\s*/, ''), fb: T(row[c + off.fb]) };
    }
  });
  return order.map(function (k) { return out[k]; });
}
function parseNumsStrict_(raw, max, warnings) {
  const nums = {};
  const s = String(raw == null ? '' : raw).trim();
  if (!s || /^(없음|완벽|다맞음|만점|0|-)$/.test(s.replace(/\s+/g, ''))) return [];
  s.split(/[\s,，、·\/／;|.]+/).forEach(function (tok) {
    if (!tok) return;
    const m = tok.match(/^(\d+)\s*[-~]\s*(\d+)$/);
    if (m) {
      let a = +m[1], b = +m[2]; if (a > b) { const t = a; a = b; b = t; }
      for (let i = a; i <= b; i++) { if (i >= 1 && (!max || i <= max)) nums[i] = 1; else warnings.push('범위 밖 번호 ' + i); }
    } else if (/^\d+$/.test(tok)) {
      const n = +tok;
      if (n >= 1 && (!max || n <= max)) nums[n] = 1; else if (n !== 0) warnings.push('범위 밖 번호 ' + n);
    } else warnings.push("확인 필요 '" + tok + "'");
  });
  return Object.keys(nums).map(Number).sort(function (a, b) { return a - b; });
}
function classifyFb_(fb, total) {
  if (!fb) return { kind: 'empty' };
  if (/^(없음|만점|다맞음|다 맞음|0)$/.test(fb)) return { kind: 'nums', nums: [] };
  if (/[가-힣]/.test(fb)) return { kind: 'note' };
  const warns = [];
  const nums = parseNumsStrict_(fb, total, warns);
  if (warns.length) return { kind: 'warn', nums: nums, warn: warns.join(', ') };
  return nums.length ? { kind: 'nums', nums: nums } : { kind: 'note' };
}

/* ───────── Firestore REST (선생님 구글 계정 권한) ───────── */
function fsBase_() { return 'https://firestore.googleapis.com/v1/projects/' + PROJECT + '/databases/(default)/documents'; }
function fsCall_(method, url, body) {
  const res = UrlFetchApp.fetch(url, {
    method: method, contentType: 'application/json', muteHttpExceptions: true,
    payload: body ? JSON.stringify(body) : undefined,
    headers: { Authorization: 'Bearer ' + ScriptApp.getOAuthToken(), 'X-Goog-User-Project': PROJECT }
  });
  const code = res.getResponseCode(), text = res.getContentText();
  if (code >= 300) throw new Error('Firestore ' + code + ': ' + text.slice(0, 300));
  return text ? JSON.parse(text) : {};
}
function listWeeks_() {
  const out = [];
  let token = '';
  do {
    const r = fsCall_('get', fsBase_() + '/weeks?pageSize=300' + (token ? '&pageToken=' + encodeURIComponent(token) : ''));
    (r.documents || []).forEach(function (d) { out.push(fromDoc_(d)); });
    token = r.nextPageToken || '';
  } while (token);
  return out;
}
function wrongsOf_(weekKey) {
  const r = fsCall_('post', fsBase_() + ':runQuery', { structuredQuery: { from: [{ collectionId: 'wrongs' }],
    where: { fieldFilter: { field: { fieldPath: 'weekKey' }, op: 'EQUAL', value: { stringValue: weekKey } } } } });
  return (r || []).filter(function (x) { return x.document; }).map(function (x) { return fromDoc_(x.document); })
    .sort(function (a, b) { return Number(a.updatedAt || 0) - Number(b.updatedAt || 0); });
}
function commitWrongs_(items) {
  const root = 'projects/' + PROJECT + '/databases/(default)/documents/';
  fsCall_('post', fsBase_() + ':commit', { writes: items.map(function (it) {
    return { update: { name: root + 'wrongs/' + it.id, fields: toFields_(it.data) } };
  }) });
}
function writeStatus_(obj) {
  const root = 'projects/' + PROJECT + '/databases/(default)/documents/';
  fsCall_('post', fsBase_() + ':commit', { writes: [{ update: { name: root + 'config/clinicSync', fields: toFields_(obj) } }] });
}
function toValue_(v) {
  if (v === null || v === undefined) return { nullValue: null };
  if (typeof v === 'boolean') return { booleanValue: v };
  if (typeof v === 'number') return Number.isInteger(v) ? { integerValue: String(v) } : { doubleValue: v };
  if (typeof v === 'string') return { stringValue: v };
  if (Array.isArray(v)) return { arrayValue: { values: v.map(toValue_) } };
  return { mapValue: { fields: toFields_(v) } };
}
function toFields_(o) { const f = {}; Object.keys(o).forEach(function (k) { if (o[k] !== undefined) f[k] = toValue_(o[k]); }); return f; }
function fromValue_(v) {
  if ('stringValue' in v) return v.stringValue;
  if ('integerValue' in v) return Number(v.integerValue);
  if ('doubleValue' in v) return Number(v.doubleValue);
  if ('booleanValue' in v) return v.booleanValue;
  if ('nullValue' in v) return null;
  if ('timestampValue' in v) return v.timestampValue;
  if ('arrayValue' in v) return (v.arrayValue.values || []).map(fromValue_);
  if ('mapValue' in v) return fromFields_(v.mapValue.fields || {});
  return null;
}
function fromFields_(f) { const o = {}; Object.keys(f || {}).forEach(function (k) { o[k] = fromValue_(f[k]); }); return o; }
function fromDoc_(d) { const o = fromFields_(d.fields || {}); o._id = decodeURIComponent(String(d.name).split('/').pop()); return o; }

/* ───────── 작은 도우미 ───────── */
function snapOf_(rows) { const s = {}; rows.forEach(function (r) { s[r.grade + '|' + r.name] = r.fb; }); return s; }
function loadSnap_() { const v = PropertiesService.getScriptProperties().getProperty('SNAP'); return v ? JSON.parse(v) : null; }
function saveSnap_(s) { PropertiesService.getScriptProperties().setProperty('SNAP', JSON.stringify(s)); }
function normName_(s) { return String(s || '').replace(/\s+/g, ''); }
function docId_(s) { return String(s).replace(/\//g, '∕').slice(0, 600); }
function gl_(g) { return '중' + g; }
function kstNow_(ms) { return new Date((ms || Date.now()) + 9 * 3600e3).toISOString().slice(0, 16).replace('T', ' '); }
