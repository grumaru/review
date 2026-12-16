/* =========================================================================
   그루마루 클리닉 시트 → 복습 앱 연동 (읽기 전용)
   -------------------------------------------------------------------------
   '2026 그루마루 클리닉' 스프레드시트의 '중등 클리닉' 탭을 읽어서
   앱 교사 센터의 [📥 시트에서 바로 가져오기]에 넘겨 줍니다.
   시트는 읽기만 하고, 아무것도 고치지 않습니다.

   ■ 처음 한 번
     1) script.google.com → 새 프로젝트 → 이 코드를 통째로 붙여넣기
     2) 아래 SYNC_KEY를 아무 비밀번호로 바꾸고 저장
     3) 위쪽 함수 선택에서 authorizeOnce → [실행] → 권한 허용
     4) 배포 → 새 배포 → 유형: 웹 앱 → 실행: 나 · 액세스: 모든 사용자 → 배포
     5) 나온 주소(…/exec)와 SYNC_KEY를 앱 교사 센터 → 🔗 클리닉 시트 → ⚙️ 연동 설정에 넣기
   ========================================================================= */
const SHEET_ID = '1nNKlIwSXWiT1G7fbwgloVZYe4hN2ga-bSdLOs1ptvH8';
const TAB = '중등 클리닉';
const SYNC_KEY = '여기에_비밀번호';   // ← 바꾸기 (앱에 같은 비밀번호를 넣어요)

function doGet(e) {
  const p = (e && e.parameter) || {};
  let out;
  try {
    if (!SYNC_KEY || SYNC_KEY.indexOf('여기에') === 0) out = { ok: false, error: 'NO_KEY' };
    else if (String(p.key || '') !== SYNC_KEY) out = { ok: false, error: 'BAD_KEY' };
    else {
      const sh = SpreadsheetApp.openById(SHEET_ID).getSheetByName(TAB);
      if (!sh) out = { ok: false, error: "'" + TAB + "' 탭을 찾지 못했어요" };
      else {
        const values = sh.getRange(1, 1, Math.max(1, sh.getLastRow()), Math.max(1, sh.getLastColumn())).getDisplayValues();
        out = { ok: true, tab: TAB, at: new Date().toISOString(), values: values };
      }
    }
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

/** 처음 한 번 실행해서 시트 읽기 권한을 허용하는 용도 */
function authorizeOnce() {
  Logger.log(SpreadsheetApp.openById(SHEET_ID).getName() + ' 읽기 권한 확인 완료');
}
