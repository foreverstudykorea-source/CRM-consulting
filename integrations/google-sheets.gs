const FOREVER_HEADERS = {
  external_id: "external_id", row_id: "external_id", name: "name", ism: "name", ism_sharif: "name",
  phone: "phone", telefon: "phone", source: "source", manba: "source", service: "service", xizmat: "service",
  note: "note", izoh: "note", owner_email: "owner_email", operator_email: "owner_email",
  lead_kelgan_sana: "created_time", sana: "created_time", created_time: "created_time",
  yosh: "age", degree: "degree", "ielts_/_topik_/_ska": "certificate",
  qiziqish_darajasi: "interest", status: "stage", keyingi_aloqa_sanasi_va_vaqti: "callback_text"
};


function foreverCrmStage(value) {
  const stage = String(value || "").trim().toLowerCase();
  if (stage === "shartnoma qildi") return "shartnoma-qildi";
  if (["meeting bo'ldi", "meeting belgilandi", "ofisga kelmoqchi"].includes(stage)) return "meeting";
  if (stage === "qilmaydigan bo'ldi") return "kerak-emas";
  return "yangi";
}

function foreverCrmDate(value) {
  if (value instanceof Date && !isNaN(value.getTime())) return value.toISOString();
  const match = String(value || "").trim().match(/^(\d{1,2})\.(\d{1,2})\.(\d{4})$/);
  if (!match) return "";
  return new Date(Date.UTC(Number(match[3]), Number(match[2]) - 1, Number(match[1]), 7)).toISOString();
}

function foreverCrmNote(raw) {
  return [
    ["Yosh", raw.age],
    ["IELTS / TOPIK / SKA", raw.certificate],
    ["Degree", raw.degree],
    ["Qiziqish darajasi", raw.interest],
    ["Keyingi aloqa", raw.callback_text],
    ["Izoh", raw.note]
  ].filter(([label, value]) => String(value || "").trim()).map(([label, value]) => `${label}: ${String(value).trim()}`).join("\n");
}

function setupForeverCrmSync() {
  const properties = PropertiesService.getScriptProperties();
  if (!properties.getProperty("CRM_WEBHOOK_URL") || !properties.getProperty("CRM_WEBHOOK_SECRET")) {
    throw new Error("CRM_WEBHOOK_URL va CRM_WEBHOOK_SECRET Script Properties’ga kiriting");
  }
  const triggers = ScriptApp.getProjectTriggers();
  if (!triggers.some(trigger => trigger.getHandlerFunction() === "syncForeverCrmLeads")) {
    ScriptApp.newTrigger("syncForeverCrmLeads").timeBased().everyMinutes(1).create();
  }
}

function syncForeverCrmLeads() {
  const lock = LockService.getScriptLock();
  if (!lock.tryLock(5000)) return;
  try {
    const properties = PropertiesService.getScriptProperties();
    const sheetId = properties.getProperty("SHEET_ID") || SpreadsheetApp.getActive().getId();
    const sheetName = properties.getProperty("SHEET_NAME") || "Leads";
    const sheet = SpreadsheetApp.openById(sheetId).getSheetByName(sheetName);
    if (!sheet) throw new Error(`Sheet topilmadi: ${sheetName}`);
    const values = sheet.getDataRange().getValues();
    if (values.length < 2) return;
    const headers = values[0].map(value => String(value).trim().toLowerCase().replace(/[‘’' ]/g, "_"));
    const firstNewRow = Number(properties.getProperty("LAST_PROCESSED_ROW") || 2);
    const rows = [];
    let lastRow = firstNewRow - 1;
    for (let index = Math.max(1, firstNewRow - 1); index < values.length && rows.length < 100; index++) {
      const raw = {};
      headers.forEach((header, column) => { if (FOREVER_HEADERS[header]) raw[FOREVER_HEADERS[header]] = values[index][column]; });
      if (!raw.name && !raw.phone) continue;
      rows.push({
        external_id: String(raw.external_id || `${sheetId}_${index + 1}`),
        name: String(raw.name || "Noma’lum lead"),
        phone: String(raw.phone || ""),
        source: String(raw.source || "Sayt"),
        service: String(raw.service || raw.degree || "Konsultatsiya"),
        stage: foreverCrmStage(raw.stage),
        note: foreverCrmNote(raw),
        owner_email: String(raw.owner_email || properties.getProperty("OWNER_EMAIL") || ""),
        created_time: foreverCrmDate(raw.created_time)
      });
      lastRow = index + 1;
    }
    if (!rows.length) {
      properties.setProperty("LAST_PROCESSED_ROW", String(values.length));
      return;
    }
    const response = UrlFetchApp.fetch(properties.getProperty("CRM_WEBHOOK_URL"), {
      method: "post",
      contentType: "application/json",
      payload: JSON.stringify({ rows }),
      headers: { "X-Webhook-Secret": properties.getProperty("CRM_WEBHOOK_SECRET") },
      muteHttpExceptions: true
    });
    const result = JSON.parse(response.getContentText());
    if (response.getResponseCode() !== 200 || (result.errors && result.errors.length)) {
      throw new Error(`CRM sync xatosi: ${response.getResponseCode()} ${response.getContentText()}`);
    }
    properties.setProperty("LAST_PROCESSED_ROW", String(lastRow + 1));
    console.log(`CRM: ${result.imported.length} import, ${result.duplicates.length} dublikat`);
  } finally {
    lock.releaseLock();
  }
}
