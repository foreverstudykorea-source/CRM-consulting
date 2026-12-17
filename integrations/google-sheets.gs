const FOREVER_HEADERS = {
  external_id: "external_id", row_id: "external_id", name: "name", ism: "name", ism_sharif: "name", "f.i.sh.": "name",
  phone: "phone", telefon: "phone", telefon_raqami: "phone", source: "source", manba: "source", service: "service", xizmat: "service",
  note: "note", izoh: "note", owner_email: "owner_email", operator_email: "owner_email", operator: "operator_name",
  lead_kelgan_sana: "created_time", sana: "created_time", created_time: "created_time",
  yosh: "age", degree: "degree", "ielts_/_topik_/_ska": "certificate",
  qiziqish_darajasi: "interest", status: "stage", keyingi_aloqa_sanasi_va_vaqti: "callback_text",
  keyingi_bog‘lanish_sanasi: "callback_text", rejalashtirilgan_qabul_davri: "planned_period",
  tayyorlanishi_kerak_bo‘lgan_hujjatlar: "documents"
};

function foreverCrmStage(value, sheetName) {
  const stage = String(value || "").trim().toLowerCase();
  if (stage === "shartnoma qildi") return "shartnoma-qildi";
  if (["meeting bo'ldi", "meeting belgilandi", "ofisga kelmoqchi"].includes(stage)) return "meeting";
  if (stage === "qilmaydigan bo'ldi") return "kerak-emas";
  if (stage.includes("kuzgi") || stage.includes("kuzga")) return "kuzga";
  const tab = String(sheetName || "").toLowerCase();
  if (tab.includes("kuzga")) return "kuzga";
  if (tab.includes("shartnoma")) return "shartnoma-qildi";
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
    ["Qabul davri", raw.planned_period],
    ["Hujjatlar", raw.documents],
    ["Keyingi aloqa", raw.callback_text],
    ["Izoh", raw.note]
  ].filter(([label, value]) => String(value || "").trim()).map(([label, value]) => `${label}: ${String(value).trim()}`).join("\n");
}

function foreverCrmHeader(value) {
  return String(value || "").trim().toLowerCase().replace(/[‘’' ]/g, "_");
}

function foreverCrmSheets(properties) {
  const sheetId = properties.getProperty("SHEET_ID") || SpreadsheetApp.getActive().getId();
  const sheetName = properties.getProperty("SHEET_NAME") || "";
  const spreadsheet = SpreadsheetApp.openById(sheetId);
  const sheets = sheetName ? [spreadsheet.getSheetByName(sheetName)].filter(Boolean) : spreadsheet.getSheets();
  return { sheetId, sheets };
}

function foreverCrmHeaderRow(values) {
  let result = { index: 0, headers: [], score: 0 };
  for (let index = 0; index < Math.min(values.length, 20); index++) {
    const headers = values[index].map(foreverCrmHeader);
    const score = headers.filter(header => FOREVER_HEADERS[header]).length;
    if (score > result.score) result = { index, headers, score };
  }
  return result;
}

function setupForeverCrmSync() {
  const properties = PropertiesService.getScriptProperties();
  if (!properties.getProperty("CRM_WEBHOOK_URL")) throw new Error("CRM_WEBHOOK_URL Script Properties’ga kiriting");
  if (!properties.getProperty("CRM_WEBHOOK_SECRET") && (!properties.getProperty("ADMIN_EMAIL") || !properties.getProperty("ADMIN_PASSWORD"))) {
    throw new Error("CRM_WEBHOOK_SECRET yoki ADMIN_EMAIL va ADMIN_PASSWORD kiriting");
  }
  const { sheets } = foreverCrmSheets(properties);
  if (!sheets.length) throw new Error("Google Sheet tab’i topilmadi");
  sheets.forEach(sheet => {
    const key = `LAST_PROCESSED_ROW_${sheet.getSheetId()}`;
    if (!properties.getProperty(key)) properties.setProperty(key, String(sheet.getLastRow() + 1));
  });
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
    const { sheetId, sheets } = foreverCrmSheets(properties);
    if (!sheets.length) throw new Error("Google Sheet tab’i topilmadi");
    sheets.forEach(sheet => {
      const propertyKey = `LAST_PROCESSED_ROW_${sheet.getSheetId()}`;
      const values = sheet.getDataRange().getValues();
      const headerRow = foreverCrmHeaderRow(values);
      if (!headerRow.score) return;
      const firstNewRow = Math.max(Number(properties.getProperty(propertyKey) || headerRow.index + 2), headerRow.index + 2);
      const rows = [];
      let lastRow = firstNewRow - 1;
      for (let index = Math.max(headerRow.index + 1, firstNewRow - 1); index < values.length && rows.length < 100; index++) {
        const raw = {};
        headerRow.headers.forEach((header, column) => { if (FOREVER_HEADERS[header]) raw[FOREVER_HEADERS[header]] = values[index][column]; });
        if (!raw.name && !raw.phone) continue;
        rows.push({
          external_id: String(raw.external_id || `${sheetId}_${sheet.getSheetId()}_${index + 1}`),
          name: String(raw.name || "Noma’lum lead"),
          phone: String(raw.phone || ""),
          source: String(raw.source || "Sayt"),
          service: String(raw.service || raw.degree || "Konsultatsiya"),
          stage: foreverCrmStage(raw.stage, sheet.getName()),
          note: foreverCrmNote(raw),
          owner_email: String(raw.owner_email || properties.getProperty("OWNER_EMAIL") || ""),
          created_time: foreverCrmDate(raw.created_time)
        });
        lastRow = index + 1;
      }
      if (!rows.length) {
        properties.setProperty(propertyKey, String(Math.max(firstNewRow, values.length + 1)));
        return;
      }
      const response = UrlFetchApp.fetch(properties.getProperty("CRM_WEBHOOK_URL"), {
        method: "post",
        contentType: "application/json",
        payload: JSON.stringify({ rows }),
        headers: properties.getProperty("CRM_WEBHOOK_SECRET") ? {
          "X-Webhook-Secret": properties.getProperty("CRM_WEBHOOK_SECRET")
        } : {
          "X-Admin-Email": properties.getProperty("ADMIN_EMAIL"),
          "X-Admin-Password": properties.getProperty("ADMIN_PASSWORD")
        },
        muteHttpExceptions: true
      });
      const result = JSON.parse(response.getContentText());
      if (response.getResponseCode() !== 200 || (result.errors && result.errors.length)) {
        throw new Error(`CRM sync xatosi (${sheet.getName()}): ${response.getResponseCode()} ${response.getContentText()}`);
      }
      properties.setProperty(propertyKey, String(lastRow + 1));
      console.log(`${sheet.getName()}: ${result.imported.length} import, ${result.duplicates.length} dublikat`);
    });
  } finally {
    lock.releaseLock();
  }
}
