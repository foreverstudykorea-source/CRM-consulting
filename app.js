const icon = (name, className = "") => `<svg class="icon ${className}" aria-hidden="true"><use href="#i-${name}"/></svg>`;
const monthNames = ["Yanvar", "Fevral", "Mart", "Aprel", "May", "Iyun", "Iyul", "Avgust", "Sentabr", "Oktabr", "Noyabr", "Dekabr"];
const monthShort = ["Yan", "Fev", "Mar", "Apr", "May", "Iyun", "Iyul", "Avg", "Sen", "Okt", "Noy", "Dek"];
const stages = [
  { key: "yangi", label: "Yangi leadlar", className: "stage-yangi" },
  { key: "kotarmadi", label: "Ko‘tarmaganlar", className: "stage-kotarmadi" },
  { key: "band", label: "Band ekan", className: "stage-band" },
  { key: "qiziqdi", label: "Qiziqdi", className: "stage-qiziqdi" },
  { key: "oylab-koradi", label: "O‘ylab ko‘radi", className: "stage-oylab-koradi" },
  { key: "meeting", label: "Meeting belgilandi", className: "stage-meeting" },
  { key: "qayta-aloqa", label: "Qayta aloqa", className: "stage-qayta-aloqa" },
  { key: "shartnoma", label: "Shartnoma qilmoqchi", className: "stage-shartnoma" },
  { key: "shartnoma-qildi", label: "Shartnoma qildi", className: "stage-shartnoma-qildi" },
  { key: "kuzga", label: "Kuzga qilishi mumkin", className: "stage-kuzga" },
  { key: "kerak-emas", label: "Kerak emas", className: "stage-kerak-emas" },
  { key: "sifatsiz", label: "Sifatsiz lead", className: "stage-sifatsiz" }
];
const stageLabels = Object.fromEntries(stages.map(stage => [stage.key, stage.label]));
const intentOptions = [
  { key: "korea-education", label: "Consulting Korea", subtitle: "Koreya va universitet dasturlari", visual: "🇰🇷", className: "intent-korea" },
  { key: "work-travel", label: "Work and Travel", subtitle: "Germaniya va xalqaro dasturlar", visual: "🇩🇪", className: "intent-work" },
  { key: "korean-language", label: "Koreys tili", subtitle: "Koreys tili va TOPIK", visual: "book", className: "intent-language" }
];
function setIntentFilter(intent) {
  if (!intentOptions.some(option => option.key === intent) && intent !== "all") return;
  state.intentFilter = intent;
  try { localStorage.setItem("forever-crm-intent-filter", intent); } catch { /* Storage can be disabled in the browser. */ }
}
function normalizeIntent(intent) { return intent === "consulting" ? "korea-education" : intent || "korea-education"; }
function intentInfo(intent) { return intentOptions.find(option => option.key === normalizeIntent(intent)) || intentOptions[0]; }
function intentVisual(intent) {
  const key = normalizeIntent(intent);
  if (key === "korea-education") return `<svg class="flag-icon" viewBox="0 0 32 22" aria-label="Koreya bayrog‘i"><rect width="32" height="22" rx="3" fill="#fff"/><circle cx="16" cy="11" r="5" fill="#cd2e3a"/><path d="M16 6a5 5 0 0 0 0 10Z" fill="#0047a0"/><path d="M16 6a5 5 0 0 1 0 10Z" fill="#cd2e3a"/><path d="M5 5l4 3M4 6l4 3M23 16l4 3M22 17l4 3M24 4l4 3M4 16l4 3" stroke="#111" stroke-width="1"/></svg>`;
  if (key === "work-travel") return `<svg class="flag-icon" viewBox="0 0 32 22" aria-label="Germaniya bayrog‘i"><rect width="32" height="22" rx="3" fill="#fff"/><path d="M0 0h32v7.3H0z" fill="#111"/><path d="M0 7.3h32v7.4H0z" fill="#d62828"/><path d="M0 14.7h32V22H0z" fill="#f4c430"/></svg>`;
  return icon("book");
}

function intentFilteredLeads(items) { return state.intentFilter === "all" ? items : items.filter(lead => normalizeIntent(lead.intent) === state.intentFilter); }
function intentTabs() {
  const items = scopedLeads();
  return `<div class="intent-tabs">${intentOptions.map(option => {
    const count = items.filter(lead => normalizeIntent(lead.intent) === option.key).length;
    return `<button class="intent-tab ${option.className} ${state.intentFilter === option.key ? "active" : ""}" data-intent-filter="${option.key}" aria-label="${option.label}: barcha sanalardagi ${count} ta lead"><span class="intent-tab-visual">${intentVisual(option.key)}</span><span><strong>${option.label}</strong><small>${option.subtitle}</small></span><b title="Barcha sanalar bo‘yicha">${count}</b></button>`;
  }).join("")}</div>`;
}
const avatarColors = ["avatar-blue", "avatar-green", "avatar-purple", "avatar-amber", "avatar-red", "avatar-cyan", "avatar-gray"];
const ownerNames = ["Madina Karimova", "Dilnoza Rahimova", "Jasur Toshpo‘latov", "Nilufar Qosimova"];
function localISO(date) {
  const local = new Date(date.getTime() - date.getTimezoneOffset() * 60000);
  return local.toISOString().slice(0, 10);
}
function daysFromNow(days, hour = 9, minute = 0) {
  const date = new Date();
  date.setDate(date.getDate() + days);
  date.setHours(hour, minute, 0, 0);
  return date;
}
const defaultSettings = {
  company: "Forever Study Consulting", admin: "Azizbek Aliyev", email: "info@foreverstudy.uz", phone: "+998 71 200 00 00", address: "Toshkent shahri, Mirzo Ulug‘bek tumani",
  notifications: { newLead: true, callback: true, dailyReport: false }
};
let leads = [];
let operators = [];
let settings = { ...defaultSettings, notifications: { ...defaultSettings.notifications } };
const now = new Date();
const state = {
  view: "dashboard", pipelineMode: "kanban", leadSearch: "", leadStage: "all", leadSource: "all", leadPage: 1, pageSize: 10,
  callbackFilter: "all", intentFilter: "korea-education", settingsTab: "company", dateRange: { start: localISO(new Date(now.getFullYear(), now.getMonth(), 1)), end: localISO(new Date(now.getFullYear(), now.getMonth() + 1, 0)) },
  notificationsRead: false,
  studentsData: null, studentsLoading: false, studentsError: null, studentSection: "registration",
  reportPeriod: "weekly", reportAnchor: null, reportData: null, reportLoading: false, reportError: null
};
try {
  state.notificationsRead = localStorage.getItem("forever-crm-notifications-read") === "true";
  const savedIntent = localStorage.getItem("forever-crm-intent-filter");
  if (intentOptions.some(option => option.key === savedIntent) || savedIntent === "all") state.intentFilter = savedIntent;
} catch { /* Storage can be disabled in the browser. */ }
let draggedLeadId = null;
let suppressLeadCardClick = false;
let pendingFollowup = null;
let activeReminderId = null;
let viewHistory = [];
let pendingAdminUnlockLeadId = null;
const unlockedSensitiveLeads = new Set();
const mainContent = document.getElementById("main-content");
const modalRoot = document.getElementById("modal-root");
const authRoot = document.getElementById("auth-root");
const Auth = window.ForeverAuth;
const API = window.ForeverAPI;

async function reloadData() {
  const data = await API.bootstrap();
  leads = data.leads;
  operators = data.operators;
  settings = { ...defaultSettings, ...data.settings, notifications: { ...defaultSettings.notifications, ...data.settings.notifications } };
  Auth.refresh(operators, settings.admin);
  return data;
}
async function saveData(lead = null, action = "edit") {
  if (lead) await API.updateLead(lead.id, { ...lead, action });
  await reloadData();
}
async function saveSettings() { await API.updateSettings(settings); await reloadData(); }
function handleAsyncError(error) {
  console.error(error);
  if (error?.status === 401) { Auth.clearSession(); showLogin(); showToast(error.message || "Sessiya tugagan", "error"); return; }
  showToast(error?.message || "Server bilan aloqa xatosi", "error");
}

function scopedLeads() { return Auth.visibleLeads(leads); }
function findVisibleLead(id) { return scopedLeads().find(lead => lead.id === Number(id)); }
function canAccessView(view) { return !["operators", "settings"].includes(view) || Auth.isAdmin(); }
function denyAccess(message = "Bu amal sizning rolingizda mavjud emas") { showToast(message, "error"); }

function escapeHtml(value = "") { return String(value).replace(/[&<>'"]/g, char => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", "'": "&#39;", '"': "&quot;" })[char]); }
function initials(name) { return name.trim().split(/\s+/).slice(0, 2).map(part => part[0]).join("").toUpperCase(); }
function avatar(name, color = "avatar-blue", size = "") { return `<span class="avatar ${color} ${size}">${escapeHtml(initials(name))}</span>`; }
function formatNumber(value) { return String(Math.round(value)).replace(/\B(?=(\d{3})+(?!\d))/g, " "); }
function maskPhone(phone) { const parts = phone.split(" "); return parts.length >= 4 ? `${parts[0]} ${parts[1]} *** ${parts.at(-2)} ${parts.at(-1)}` : phone; }
function telegramUsername(phone) {
  const text = String(phone || "").trim();
  let match = text.match(/@([A-Za-z][A-Za-z0-9_]{2,31})/i) || text.match(/t\.me\/([A-Za-z][A-Za-z0-9_]{2,31})/i) || text.match(/(?:tgdan|telegram)\s+([A-Za-z][A-Za-z0-9_]{2,31})/i);
  if (match) return match[1];
  return /^[A-Za-z][A-Za-z0-9_]{2,31}$/i.test(text) ? text : "";
}
function leadContactUrl(phone) {
  const username = telegramUsername(phone);
  return username ? `https://t.me/${username}` : `tel:${String(phone || "").replace(/[^\d+]/g, "")}`;
}
function statusPill(stage) { return `<span class="status-pill status-${stage}">${stageLabels[stage] || stage}</span>`; }
function sourceIcon(source, mini = false) {
  const config = source === "Instagram" ? ["instagram", "instagram"] : source === "Telegram" ? ["send", "telegram"] : source === "Facebook" ? ["users", "facebook"] : ["globe", "website"];
  return `<span class="${mini ? "source-mini" : "source-icon"} source-${config[1]}" title="${source}">${icon(config[0])}</span>`;
}
function formatDate(value, short = false) {
  const date = new Date(value);
  return `${date.getDate()} ${short ? monthShort[date.getMonth()] : monthNames[date.getMonth()]} ${date.getFullYear()}`;
}
function formatShortDate(value) {
  const date = new Date(`${value}T00:00:00`);
  return `${String(date.getDate()).padStart(2, "0")} ${monthShort[date.getMonth()]} ${date.getFullYear()}`;
}
function relativeTime(value) {
  const diff = Math.max(0, Date.now() - new Date(value).getTime());
  const minutes = Math.floor(diff / 60000);
  if (minutes < 1) return "Hozir";
  if (minutes < 60) return `${minutes} daqiqa oldin`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours} soat oldin`;
  const days = Math.floor(hours / 24);
  return days === 1 ? "Kecha" : `${days} kun oldin`;
}
function dateRangeLabel() { return `${formatShortDate(state.dateRange.start)} – ${formatShortDate(state.dateRange.end)}`; }
function inDateRange(lead) {
  const created = localISO(new Date(lead.createdAt));
  return created >= state.dateRange.start && created <= state.dateRange.end;
}
function dateFilteredLeads() { return scopedLeads().filter(inDateRange); }
function sourceCounts(items) {
  return ["Instagram", "Telegram", "Sayt", "Facebook"].map(source => ({ source, count: items.filter(lead => lead.source === source).length }));
}
function sourceRows(items) {
  const counts = sourceCounts(items);
  const total = Math.max(1, items.length);
  return counts.map(({ source, count }) => {
    const percent = Math.round(count / total * 100);
    return `<div class="source-row source-compact" title="${source}: ${count} ta lead">${sourceIcon(source)}<span class="source-value">${percent}%</span></div>`;
  }).join("");
}
function pageHead(title, accent, subtitle, actions = "", titleContent = "") {
  const backButton = state.view === "dashboard" ? "" : `<button class="btn btn-secondary" data-go-back>${icon("chevron-left")} Orqaga</button>`;
  return `<div class="page-head"><div class="page-heading-group"><div class="page-title-wrap"><h1>${title}${accent ? ` <span>${accent}</span>` : ""}</h1>${subtitle ? `<p>${subtitle}</p>` : ""}</div>${titleContent}</div><div class="page-actions">${backButton}${actions}</div></div>`;
}
function dateButton() { return `<button class="date-button" data-open-date>${icon("calendar")}<span>${dateRangeLabel()}</span>${icon("chevron-down")}</button>`; }
function newLeadButton() { return `<button class="btn btn-primary" data-open-lead>${icon("plus")} Yangi lead</button>`; }
function statCard(title, value, trend, caption, iconName, tone, filter) {
  return `<article class="stat-card ${tone}" data-stat-filter="${filter}" role="button" tabindex="0" aria-label="${title} bo‘yicha leadlarni ko‘rish"><div class="stat-title">${icon(iconName)}<span>${title}</span></div><div class="stat-number">${formatNumber(value)}<span class="stat-trend">${icon("trend")} ${trend}</span></div><div class="stat-caption">${caption}</div></article>`;
}
function openStatLeads(filter) {
  const today = localISO(new Date());
  const baseItems = intentFilteredLeads(filter === "today" ? scopedLeads() : dateFilteredLeads());
  const titles = { all: "Jami leadlar", today: "Bugungi leadlar", qiziqdi: "Qiziqdi", shartnoma: "Shartnoma qilmoqchi", "shartnoma-qildi": "Shartnoma qildi" };
  const items = baseItems.filter(lead => {
    if (filter === "today") return localISO(new Date(lead.createdAt)) === today;
    if (["qiziqdi", "shartnoma", "shartnoma-qildi"].includes(filter)) return lead.stage === filter;
    return true;
  }).sort((a, b) => new Date(b.createdAt) - new Date(a.createdAt));
  const content = items.length ? `<div class="stat-lead-list">${items.map(lead => `<button type="button" class="stat-lead-row" data-lead-detail="${lead.id}"><div class="stat-lead-main">${avatar(lead.name, lead.color, "avatar-sm")}<div><strong>${escapeHtml(lead.name)}</strong><small>${escapeHtml(lead.phone)} · ${escapeHtml(lead.service)}</small></div></div><div class="stat-lead-meta">${statusPill(lead.stage)}<small>${escapeHtml(lead.owner)} · ${escapeHtml(lead.source)} · ${formatDate(lead.createdAt, true)}</small></div></button>`).join("")}</div>` : `<div class="empty-state">${icon("list")}<strong>Bu bo‘limda leadlar yo‘q</strong></div>`;
  openModal(`${modalHeader(titles[filter] || titles.all, `${items.length} ta lead`)}<div class="modal-body">${content}</div><div class="modal-footer"><button class="btn btn-secondary" data-close-modal>Yopish</button></div>`, true);
}
function leadCard(lead) {
  const options = Object.entries(stageLabels).map(([key, label]) => `<option class="status-${key}" value="${key}" ${lead.stage === key ? "selected" : ""}>${label}</option>`).join("");
  const ownerOptions = `<option value="0" ${!lead.ownerId || Number(lead.ownerId) === 0 ? "selected" : ""}>Taqsimlanmagan</option>` + operators.map(operator => `<option value="${operator.id}" ${Number(lead.ownerId) === Number(operator.id) ? "selected" : ""}>${escapeHtml(operator.name)}</option>`).join("");
  const ownerControl = Auth.isAdmin()
    ? `<select class="lead-owner" data-lead-owner="${lead.id}" aria-label="${escapeHtml(lead.name)} mas’ul operatorini o‘zgartirish">${ownerOptions}</select>`
    : `<span class="lead-owner-name">${escapeHtml(lead.owner || "Taqsimlanmagan")}</span>`;
  return `<article class="lead-card" draggable="true" data-lead-drag="${lead.id}" data-lead-card="${lead.id}" role="button" tabindex="0" aria-label="${escapeHtml(lead.name)} haqida batafsil"><div class="lead-card-head">${avatar(lead.name, lead.color, "avatar-sm")}<div class="lead-main"><button class="lead-name" data-lead-detail="${lead.id}">${escapeHtml(lead.name)}</button><div class="lead-phone">${icon("phone")}<span>${maskPhone(lead.phone)}</span></div></div><button type="button" class="lead-note-button" data-note-lead="${lead.id}" title="Izoh qoldirish" aria-label="${escapeHtml(lead.name)} uchun izoh qoldirish">${icon("edit")}</button></div>${lead.adName ? `<div class="lead-ad" title="${escapeHtml(lead.adName)}"><span>${escapeHtml(lead.adName)}</span></div>` : ""}<div class="lead-time">${relativeTime(lead.createdAt)}</div><div class="lead-card-footer"><select class="lead-status status-${lead.stage}" data-lead-status="${lead.id}" aria-label="${escapeHtml(lead.name)} statusini o‘zgartirish">${options}</select>${ownerControl}</div></article>`;
}
function pipelineBoard(items) {
  return `<div class="pipeline-board" style="--stage-count:${stages.length}">${stages.map(stage => {
    const stageLeads = items.filter(lead => lead.stage === stage.key).sort((a, b) => new Date(b.createdAt) - new Date(a.createdAt));
    return `<section class="pipeline-column ${stage.className}" data-drop-stage="${stage.key}"><div class="column-head"><strong title="${stage.label}">${stage.label}</strong><span class="column-badge">${stageLeads.length}</span></div><div class="lead-stack">${stageLeads.map(leadCard).join("")}${stageLeads.length === 0 ? `<div class="empty-state" style="padding:10px 4px;font-size:14px">Leadni shu yerga tashlang</div>` : ""}</div></section>`;
  }).join("")}</div>`;
}

function callbackItems() { return scopedLeads().filter(lead => lead.callback).sort((a, b) => new Date(`${a.callback.date}T${a.callback.time}`) - new Date(`${b.callback.date}T${b.callback.time}`)); }
function todayCallbacks() { return callbackItems().filter(lead => lead.callback.date === localISO(new Date())); }
function callbackRow(lead, compact = false) {
  const callback = lead.callback;
  return `<div class="${compact ? "callback-item" : "callback-row"}"><button class="checkbox-button ${callback.done ? "checked" : ""}" data-callback-toggle="${lead.id}" aria-label="Qayta aloqani bajarilgan deb belgilash">${icon("check-circle")}</button><span class="callback-phone">${icon("phone")}</span><div class="callback-info"><strong>${escapeHtml(lead.name)}</strong><small>${escapeHtml(lead.service)}</small></div>${compact ? "" : `<button class="table-name" data-lead-detail="${lead.id}">Batafsil</button>`}<span class="callback-time">${compact ? callback.time : `<small>${formatShortDate(callback.date)}</small>${callback.time}`}</span><button class="callback-edit" data-followup-lead="${lead.id}" title="Qayta aloqa vaqtini tahrirlash" aria-label="Qayta aloqa vaqtini tahrirlash">${icon("edit")}</button></div>`;
}
function recentTable(items) {
  const sorted = [...items].sort((a, b) => new Date(b.createdAt) - new Date(a.createdAt)).slice(0, 5);
  return `<div class="table-wrap"><table class="data-table"><thead><tr><th>#</th><th>Ism-sharif</th><th>Telefon</th><th>Manba</th><th>Status</th><th>Vaqt</th></tr></thead><tbody>${sorted.map((lead, index) => `<tr><td>${index + 1}</td><td><button class="table-name" data-lead-detail="${lead.id}">${escapeHtml(lead.name)}</button></td><td>${maskPhone(lead.phone)}</td><td>${sourceIcon(lead.source, true)}</td><td>${statusPill(lead.stage)}</td><td>${relativeTime(lead.createdAt)}</td></tr>`).join("")}</tbody></table></div>`;
}
function conversionPanel(items) {
  const total = Math.max(1, items.length);
  const contracted = items.filter(lead => lead.stage === "shartnoma-qildi").length;
  const percent = (contracted / total * 100).toFixed(1);
  const coveredStages = new Set(["shartnoma-qildi", "shartnoma", "qiziqdi", "band", "yangi"]);
  const conversionStages = [
    ["Shartnoma qildi", contracted, "#55c973"], ["Shartnoma qilmoqchi", items.filter(lead => lead.stage === "shartnoma").length, "#72b9e8"],
    ["Qiziqdi", items.filter(lead => lead.stage === "qiziqdi").length, "#f27782"], ["Band ekan", items.filter(lead => lead.stage === "band").length, "#f1ca56"],
    ["Yangi lead", items.filter(lead => lead.stage === "yangi").length, "#a5b5c5"], ["Boshqalar", items.filter(lead => !coveredStages.has(lead.stage)).length, "#d4dbe2"]
  ];
  let cursor = 0;
  const gradient = conversionStages.map(([, count, color]) => { const start = cursor; cursor += count / total * 100; return `${color} ${start}% ${cursor}%`; }).join(",");
  return `<section class="panel"><div class="panel-head"><h3 class="card-title">${icon("chart")} Konversiya (pipeline bo‘yicha)</h3></div><div class="conversion-content"><div class="donut" style="background:conic-gradient(${gradient || "var(--track, #e7edf2) 0 100%"})"><div class="donut-center"><strong>${percent}%</strong><span>Shartnoma qildi</span></div></div><div class="legend-list">${conversionStages.map(([label, count, color]) => `<div class="legend-row"><i class="legend-color" style="background:${color}"></i><span>${label}</span><strong>${(count / total * 100).toFixed(1)}%</strong></div>`).join("")}</div></div></section>`;
}
function dashboardList(items) {
  return `<div class="panel" style="padding:0;overflow:hidden">${recentTable(items.slice(0, 10))}</div>`;
}
function renderDashboard() {
  const items = dateFilteredLeads();
  const intentItems = intentFilteredLeads(items);
  const today = localISO(new Date());
  const todayLeads = intentFilteredLeads(scopedLeads()).filter(lead => localISO(new Date(lead.createdAt)) === today);
  const interested = intentItems.filter(lead => lead.stage === "qiziqdi").length;
  const contracts = intentItems.filter(lead => lead.stage === "shartnoma").length;
  const contracted = intentItems.filter(lead => lead.stage === "shartnoma-qildi").length;
  const callbacks = intentFilteredLeads(todayCallbacks());
  mainContent.innerHTML = `${pageHead("Forever", "CRM", "", `${dateButton()}${newLeadButton()}`, intentTabs())}
    <div class="dashboard-summary"><div class="stats-grid">
      ${statCard("Jami leadlar", intentItems.length, "+12%", "O‘tgan davrga nisbatan", "users", "stat-blue", "all")}
      ${statCard("Bugungi leadlar", todayLeads.length, "+16%", `Kecha: ${intentFilteredLeads(scopedLeads()).filter(lead => localISO(new Date(lead.createdAt)) === localISO(daysFromNow(-1))).length}`, "calendar", "stat-sky", "today")}
      ${statCard("Qiziqdi", interested, "+24%", `Umumiydan ${(interested / Math.max(1, intentItems.length) * 100).toFixed(1)}%`, "fire", "stat-red", "qiziqdi")}
      ${statCard("Shartnoma qilmoqchi", contracts, "+18%", `Umumiydan ${(contracts / Math.max(1, intentItems.length) * 100).toFixed(1)}%`, "file", "stat-amber", "shartnoma")}
      ${statCard("Shartnoma qildi", contracted, "+20%", `Umumiydan ${(contracted / Math.max(1, intentItems.length) * 100).toFixed(1)}%`, "check-circle", "stat-green", "shartnoma-qildi")}
    </div><section class="lead-source-card"><h3 class="card-title">${icon("chart")} Lead manbasi</h3><div class="source-list">${sourceRows(intentItems)}</div></section></div>
    <section class="pipeline-section"><div class="pipeline-toolbar"><h2 class="pipeline-title">${icon("funnel")} Sotuv pipeline <span>(${intentInfo(state.intentFilter).label})</span></h2>
</div>${state.pipelineMode === "kanban" ? pipelineBoard(intentItems) : dashboardList(intentItems)}</section>
    <div class="dashboard-bottom">${conversionPanel(intentItems)}<section class="panel"><div class="panel-head"><h3 class="card-title">${icon("list")} So‘nggi leadlar</h3><button class="panel-link" data-view="leads">Barchasini ko‘rish ${icon("arrow-right")}</button></div>${recentTable(intentItems)}</section><section class="panel callback-panel"><div class="panel-head"><h3 class="card-title">${icon("calendar")} Bugungi qayta aloqa <span class="count-pill">${callbacks.filter(lead => !lead.callback.done).length}</span></h3><button class="panel-link" data-view="callbacks">Barchasi</button></div><div class="callback-list">${callbacks.length ? callbacks.slice(0, 4).map(lead => callbackRow(lead, true)).join("") : `<div class="empty-state">${icon("phone")}<strong>Bugungi qayta aloqa yo‘q</strong></div>`}</div></section></div>`;
}
function filteredLeads() {
  const query = state.leadSearch.toLowerCase().trim();
  return scopedLeads().filter(lead => (state.intentFilter === "all" || normalizeIntent(lead.intent) === state.intentFilter) && (state.leadStage === "all" || lead.stage === state.leadStage) && (state.leadSource === "all" || lead.source === state.leadSource) && (!query || `${lead.name} ${lead.phone} ${lead.service} ${lead.owner} ${lead.adName || ""} ${lead.campaignName || ""} ${lead.formName || ""}`.toLowerCase().includes(query))).sort((a, b) => new Date(b.createdAt) - new Date(a.createdAt));
}
function leadTableRows(items) {
  return items.map(lead => `<tr><td><div class="table-person">${avatar(lead.name, lead.color, "avatar-sm")}<div><button class="table-name" data-lead-detail="${lead.id}">${escapeHtml(lead.name)}</button><small>${escapeHtml(lead.service)}</small></div></div></td><td>${escapeHtml(lead.phone)}</td><td><div style="display:flex;align-items:center;gap:6px">${sourceIcon(lead.source, true)} ${lead.source}</div></td><td>${statusPill(lead.stage)}</td><td>${escapeHtml(lead.owner)}</td><td>${formatDate(lead.createdAt, true)}</td><td><div class="table-actions"><button class="table-action" data-lead-detail="${lead.id}" title="Batafsil">${icon("more")}</button>${Auth.canEditLead(lead) ? `<button class="table-action" data-edit-lead="${lead.id}" title="Tahrirlash">${icon("edit")}</button>` : ""}</div></td></tr>`).join("");
}
function leadsTable(items, page = 1, paginate = true) {
  const totalPages = Math.max(1, Math.ceil(items.length / state.pageSize));
  const currentPage = Math.min(page, totalPages);
  const visible = paginate ? items.slice((currentPage - 1) * state.pageSize, currentPage * state.pageSize) : items;
  if (!items.length) return `<div class="panel empty-state">${icon("users")}<strong>Lead topilmadi</strong><p>Qidiruv yoki filtr shartlarini o‘zgartirib ko‘ring.</p></div>`;
  return `<section class="panel table-card"><div class="table-wrap"><table class="data-table"><thead><tr><th>Lead</th><th>Telefon</th><th>Manba</th><th>Status</th><th>Mas’ul operator</th><th>Sana</th><th style="text-align:right">Amallar</th></tr></thead><tbody>${leadTableRows(visible)}</tbody></table></div>${paginate ? `<div class="table-footer"><span>${items.length} tadan ${(currentPage - 1) * state.pageSize + 1}–${Math.min(currentPage * state.pageSize, items.length)} tasi ko‘rsatilmoqda</span><div class="pagination"><button class="page-button" data-page="${currentPage - 1}" ${currentPage === 1 ? "disabled" : ""}>${icon("chevron-left")}</button>${Array.from({ length: totalPages }, (_, index) => index + 1).map(number => `<button class="page-button ${number === currentPage ? "active" : ""}" data-page="${number}">${number}</button>`).join("")}<button class="page-button" data-page="${currentPage + 1}" ${currentPage === totalPages ? "disabled" : ""}>${icon("chevron-right")}</button></div></div>` : ""}</section>`;
}
function renderLeads() {
  const items = filteredLeads();
  const scoped = scopedLeads();
  const title = Auth.isAdmin() ? "Barcha" : "Mening";
  const accent = Auth.isAdmin() ? "leadlar" : "leadlarim";
  const subtitle = Auth.isAdmin() ? "Jamoaning barcha murojaatlarini boshqaring va kuzating" : "Faqat sizga biriktirilgan murojaatlar va ularning holati";
  mainContent.innerHTML = `${pageHead(title, accent, subtitle, `<button class="btn btn-secondary" data-export="leads">${icon("download")} Excel / CSV</button>${newLeadButton()}`)}<div class="scope-banner"><span>${icon(Auth.isAdmin() ? "users" : "user")}</span><div><strong>${Auth.isAdmin() ? "Administrator ko‘rinishi" : "Xodim ko‘rinishi"}</strong><small>${Auth.isAdmin() ? `${scoped.length} ta lead barcha xodimlardan` : `${scoped.length} ta lead faqat sizga biriktirilgan`}</small></div></div>${intentTabs()}<div class="toolbar"><div class="toolbar-search">${icon("search")}<input id="lead-search" value="${escapeHtml(state.leadSearch)}" placeholder="Ism, telefon yoki xizmat bo‘yicha qidirish..."></div><select class="select" id="lead-stage-filter"><option value="all">Barcha statuslar</option>${Object.entries(stageLabels).map(([key, label]) => `<option value="${key}" ${state.leadStage === key ? "selected" : ""}>${label}</option>`).join("")}</select><select class="select" id="lead-source-filter"><option value="all">Barcha manbalar</option>${["Instagram", "Telegram", "Sayt", "Facebook"].map(source => `<option ${state.leadSource === source ? "selected" : ""}>${source}</option>`).join("")}</select><select class="select" id="lead-intent-filter"><option value="all">Barcha yo‘nalishlar</option>${intentOptions.map(option => `<option value="${option.key}" ${state.intentFilter === option.key ? "selected" : ""}>${option.label}</option>`).join("")}</select></div><div class="filter-tabs"><button class="filter-tab ${state.leadStage === "all" ? "active" : ""}" data-stage-filter="all">Barchasi (${scoped.length})</button>${stages.map(stage => `<button class="filter-tab ${state.leadStage === stage.key ? "active" : ""}" data-stage-filter="${stage.key}">${stage.label} (${scoped.filter(lead => lead.stage === stage.key).length})</button>`).join("")}</div>${leadsTable(items, state.leadPage)}`;
}
function renderPipeline() {
  const items = dateFilteredLeads();
  const intentItems = intentFilteredLeads(items);
  mainContent.innerHTML = `${pageHead("Sotuv", "pipeline’i", "Leadlarni bosqichlar orasida sudrab o‘tkazing", `${dateButton()}${newLeadButton()}`)}${intentTabs()}<section class="pipeline-section full-pipeline" style="margin-top:0"><div class="pipeline-toolbar"><h2 class="pipeline-title">${icon("funnel")} ${intentInfo(state.intentFilter).label} <span>${intentItems.length} ta lead</span></h2>
</div>${state.pipelineMode === "kanban" ? pipelineBoard(intentItems) : leadsTable(intentItems, 1, false)}</section>`;
}
function currentStudentSection() {
  const sections = state.studentsData?.sections || [];
  return sections.find(section => section.key === state.studentSection) || sections[0] || null;
}
function studentBoard(items) {
  const groups = new Map();
  items.forEach(item => {
    if (!groups.has(item.group)) groups.set(item.group, []);
    groups.get(item.group).push(item);
  });
  if (!groups.size) return `<div class="panel empty-state">${icon("users")}<strong>Bu bo‘limda ma’lumot yo‘q</strong></div>`;
  return `<div class="pipeline-board student-board" style="--stage-count:${groups.size}">${Array.from(groups, ([group, students]) => `<section class="pipeline-column student-column"><div class="column-head"><strong title="${escapeHtml(group)}">${escapeHtml(group)}</strong><span class="column-badge">${students.length}</span></div><div class="lead-stack">${students.map(item => `<button type="button" class="student-card" data-student-card="${item.id}"><div class="student-card-head">${avatar(item.name, "avatar-blue", "avatar-sm")}<div><strong>${escapeHtml(item.name)}</strong><span class="student-status">${escapeHtml(item.status)}</span></div>${icon("chevron-right")}</div><div class="student-card-fields">${item.fields.slice(0, 3).map(field => `<div><small>${escapeHtml(field.label)}</small><span title="${escapeHtml(field.value)}">${escapeHtml(field.value)}</span></div>`).join("")}</div></button>`).join("")}</div></section>`).join("")}</div>`;
}
function renderStudentSources() {
  const sections = state.studentsData?.sections || [];
  const section = currentStudentSection();
  if (section) state.studentSection = section.key;
  const actions = `<button class="btn btn-secondary" data-refresh-students ${state.studentsLoading ? "disabled" : ""}>${icon("bell")} ${state.studentsLoading ? "Yuklanmoqda..." : "Yangilash"}</button>${state.studentsData?.sourceUrl ? `<a class="btn btn-secondary" href="${state.studentsData.sourceUrl}" target="_blank" rel="noopener noreferrer">${icon("globe")} Google Sheets</a>` : ""}`;
  let content = `<div class="panel v2-silent-loading" aria-hidden="true"></div>`;
  if (state.studentsError && !state.studentsData) {
    content = `<div class="panel empty-state">${icon("flag")}<strong>Ma’lumotlarni yuklab bo‘lmadi</strong><p>${escapeHtml(state.studentsError)}</p><button class="btn btn-primary" data-students-retry>Qayta urinib ko‘rish</button></div>`;
  } else if (state.studentsData && section) {
    content = `${section.error ? `<div class="student-error">${icon("flag")}<span>${escapeHtml(section.label)} varag‘ini yuklashda xato: ${escapeHtml(section.error)}</span><button class="panel-link" data-students-retry>Qayta yuklash</button></div>` : studentBoard(section.items)}<div class="student-meta"><span>${escapeHtml(section.sheet)} · ${section.items.length} ta yozuv</span><small>Yangilangan: ${formatDate(state.studentsData.fetchedAt, true)}</small></div>`;
  }
  mainContent.innerHTML = `${pageHead("Faol", "o‘quvchilar", "Google Sheets’dagi barcha bo‘limlar bir joyda", actions)}
    ${sections.length ? `<div class="student-section-tabs">${sections.map(item => `<button class="${item.key === state.studentSection ? "active" : ""}" data-student-section="${item.key}"><span>${escapeHtml(item.label)}</span><b>${item.items.length}</b></button>`).join("")}</div>` : ""}${content}`;
}
function renderStudents() {
  setView("dashboard");
}
async function loadStudents(force = false) {
  if (state.studentsLoading) return;
  state.studentsLoading = true;
  state.studentsError = null;
  if (state.view === "students") renderStudents();
  try {
    state.studentsData = await API.students(force);
  } catch (error) {
    state.studentsError = error?.message || "Google Sheets bilan aloqa xatosi";
    handleAsyncError(error);
  } finally {
    state.studentsLoading = false;
    if (state.view === "students") renderStudents();
  }
}
function openStudentDetail(id) {
  const section = (state.studentsData?.sections || []).find(item => item.items.some(student => student.id === id));
  const student = section?.items.find(item => item.id === id);
  if (!student) return;
  openModal(`${modalHeader(student.name, `${section.label} · ${student.status}`)}<div class="modal-body"><div class="detail-grid student-detail-grid">${student.details.map(field => `<div class="detail-item"><small>${escapeHtml(field.label)}</small><strong>${escapeHtml(field.value)}</strong></div>`).join("")}</div></div><div class="modal-footer"><button class="btn btn-secondary" data-close-modal>Yopish</button></div>`, true);
}
function renderCallbacks() {
  const today = localISO(new Date());
  let items = callbackItems();
  if (state.callbackFilter === "today") items = items.filter(lead => lead.callback.date === today);
  if (state.callbackFilter === "upcoming") items = items.filter(lead => lead.callback.date > today && !lead.callback.done);
  if (state.callbackFilter === "completed") items = items.filter(lead => lead.callback.done);
  if (state.callbackFilter === "overdue") items = items.filter(lead => new Date(`${lead.callback.date}T${lead.callback.time}`) < new Date() && !lead.callback.done);
  const todayItems = todayCallbacks();
  const done = todayItems.filter(lead => lead.callback.done).length;
  const overdue = callbackItems().filter(lead => new Date(`${lead.callback.date}T${lead.callback.time}`) < new Date() && !lead.callback.done).length;
  mainContent.innerHTML = `${pageHead("Keyingi", "aloqalar", "Rejalashtirilgan qo‘ng‘iroqlar va eslatmalarni o‘z vaqtida bajaring", newLeadButton())}<div class="mini-stats"><div class="mini-stat"><span class="mini-stat-icon blue">${icon("phone")}</span><div><strong>${todayItems.length}</strong><small>Bugungi qo‘ng‘iroqlar</small></div></div><div class="mini-stat"><span class="mini-stat-icon red">${icon("clock")}</span><div><strong>${overdue}</strong><small>Kechikkan</small></div></div><div class="mini-stat"><span class="mini-stat-icon green">${icon("check-circle")}</span><div><strong>${done}</strong><small>Bajarildi</small></div></div><div class="mini-stat"><span class="mini-stat-icon amber">${icon("calendar")}</span><div><strong>${callbackItems().filter(lead => lead.callback.date > today).length}</strong><small>Keyingi kunlar</small></div></div></div><div class="filter-tabs">${[["all", "Barchasi"], ["today", "Bugun"], ["upcoming", "Keyingi kunlar"], ["overdue", "Kechikkan"], ["completed", "Bajarilgan"]].map(([key, label]) => `<button class="filter-tab ${state.callbackFilter === key ? "active" : ""}" data-callback-filter="${key}">${label}</button>`).join("")}</div><div class="callback-page-grid"><section class="panel"><div class="panel-head"><h3 class="card-title">${icon("list")} Qo‘ng‘iroqlar ro‘yxati</h3><span style="font-size:21px;color:var(--secondary, #8593a5)">${items.length} ta</span></div>${items.length ? items.map(lead => callbackRow(lead)).join("") : `<div class="empty-state">${icon("phone")}<strong>Qo‘ng‘iroqlar topilmadi</strong><p>Bu bo‘limda hozircha reja mavjud emas.</p></div>`}</section><aside class="panel today-card"><h3 class="card-title">${icon("calendar")} Bugungi reja</h3><div class="today-number">${done}/${todayItems.length}</div><p>Bugungi qayta aloqalarning ${todayItems.length ? Math.round(done / todayItems.length * 100) : 0} foizi yakunlandi.</p><div class="today-progress"><span style="width:${todayItems.length ? done / todayItems.length * 100 : 0}%"></span></div><div class="today-meta"><span>Bajarildi: ${done}</span><span>Qoldi: ${todayItems.length - done}</span></div><p style="margin-top:25px">Har bir suhbatdan keyin lead holatini yangilang va keyingi qayta aloqa vaqtini belgilang.</p></aside></div>`;
}
function renderOperators() {
  mainContent.innerHTML = `${pageHead("Operatorlar", "", "Jamoa samaradorligi va leadlar taqsimoti", `<button class="btn btn-primary" data-open-operator>${icon("plus")} Operator qo‘shish</button>`)}<div class="operator-grid">${operators.map(operator => {
    const assigned = scopedLeads().filter(lead => Number(lead.ownerId) === Number(operator.id));
    const contracted = assigned.filter(lead => lead.stage === "shartnoma-qildi").length;
    const callbacks = assigned.filter(lead => lead.callback && !lead.callback.done).length;
    const performance = assigned.length ? Math.round(contracted / assigned.length * 100) : 0;
    return `<article class="operator-card"><div class="operator-head">${avatar(operator.name, operator.color, "avatar-lg")}<div><h3>${escapeHtml(operator.name)}</h3><p>${escapeHtml(operator.role)}</p></div><button class="table-action" data-edit-operator="${operator.id}" title="Ismni tahrirlash" aria-label="${escapeHtml(operator.name)} ismini tahrirlash">${icon("edit")}</button><span class="online-dot ${operator.online ? "" : "offline"}" title="${operator.online ? "Onlayn" : "Oflayn"}"></span></div><div class="operator-stats"><div><strong>${assigned.length}</strong><small>Leadlar</small></div><div><strong>${callbacks}</strong><small>Qo‘ng‘iroqlar</small></div><div><strong>${contracted}</strong><small>Shartnoma</small></div></div><div class="performance-label"><span>Konversiya</span><strong>${performance}%</strong></div><div class="performance-bar"><span style="width:${Math.min(100, performance * 3)}%"></span></div><div class="operator-footer"><small style="color:var(--secondary, #8290a3);font-size:20px">${escapeHtml(operator.phone)}</small><button class="panel-link" data-leads-by-owner="${escapeHtml(operator.name)}">Leadlarni ko‘rish ${icon("arrow-right")}</button></div></article>`;
  }).join("")}</div>`;
}
function reportBars() {
  const values = [42, 58, 49, 72, 66, Math.max(scopedLeads().length, 1)];
  const contracts = [5, 8, 7, 12, 10, scopedLeads().filter(lead => lead.stage === "shartnoma-qildi").length];
  const labels = [];
  for (let i = 5; i >= 0; i--) { const date = new Date(now.getFullYear(), now.getMonth() - i, 1); labels.push(monthShort[date.getMonth()]); }
  const max = Math.max(...values, 80);
  return `<div class="bar-chart"><div class="bar-y"><span>${max}</span><span>${Math.round(max * .75)}</span><span>${Math.round(max * .5)}</span><span>${Math.round(max * .25)}</span><span>0</span></div><div class="bar-plot">${values.map((value, index) => `<div class="bar-group"><span class="bar secondary" style="height:${value / max * 100}%" title="${value} ta lead"></span><span class="bar" style="height:${contracts[index] / max * 100}%" title="${contracts[index]} ta shartnoma"></span><span class="bar-label">${labels[index]}</span></div>`).join("")}</div></div><div class="chart-legend"><span><i></i> Leadlar</span><span><i></i> Shartnomalar</span></div>`;
}
async function loadReport(period = state.reportPeriod, anchor = state.reportAnchor) {
  if (state.reportLoading) return;
  state.reportLoading = true;
  state.reportError = null;
  try {
    const data = await API.report(period, anchor);
    state.reportData = data;
    state.reportPeriod = period;
    state.reportAnchor = data.anchor;
  } catch (error) {
    state.reportData = null;
    state.reportError = error.message;
  } finally {
    state.reportLoading = false;
    renderReports();
  }
}
function shiftReportPeriod(direction) {
  const anchor = new Date(state.reportAnchor || Date.now());
  if (state.reportPeriod === "daily") anchor.setDate(anchor.getDate() + direction);
  if (state.reportPeriod === "weekly") anchor.setDate(anchor.getDate() + direction * 7);
  if (state.reportPeriod === "monthly") anchor.setMonth(anchor.getMonth() + direction);
  loadReport(state.reportPeriod, localISO(anchor));
}
function renderReports() {
  if (state.reportError) {
    mainContent.innerHTML = `${pageHead("Hisobotlar", "", "Xodimlar samaradorligi tahlili")}<div class="panel empty-state">${icon("flag")}<strong>Hisobot yuklanmadi</strong><p>${escapeHtml(state.reportError)}</p><button class="btn btn-primary" style="margin-top:15px" data-report-retry>Qayta yuklash</button></div>`;
    return;
  }
  const data = state.reportData;
  if (!data) {
    mainContent.innerHTML = `${pageHead("Hisobotlar", "", "Xodimlar samaradorligi tahlili")}<div class="panel empty-state">${icon("chart")}<strong>Hisobot tayyorlanmoqda...</strong></div>`;
    if (!state.reportLoading) loadReport();
    return;
  }
  const summary = data.summary;
  const periodNames = { daily: "Kunlik", weekly: "Haftalik", monthly: "Oylik" };
  mainContent.innerHTML = `${pageHead("Hisobotlar", "", "Har xodimning davriy natijasi", `<button class="btn btn-secondary" data-export="report">${icon("download")} CSV hisobot</button>`)}
    <div class="report-kpis">
      <div class="report-kpi"><span>Jami leadlar</span><strong>${formatNumber(summary.total)}</strong><small>${data.label}</small></div>
      <div class="report-kpi"><span>Bajarilgan qo‘ng‘iroqlar</span><strong>${formatNumber(summary.calls)}</strong><small>Follow-up yakunlangan</small></div>
      <div class="report-kpi"><span>Shartnomalar</span><strong>${formatNumber(summary.contracts)}</strong><small>Shartnoma bo‘lgan sana bo‘yicha</small></div>
      <div class="report-kpi"><span>Umumiy konversiya</span><strong>${summary.conversion}%</strong><small>Lead → shartnoma</small></div></div>
    <div class="stage-summary"><span><i class="dot dot-blue"></i> Qiziqdi: <strong>${summary.interested}</strong></span><span><i class="dot dot-green"></i> Sifatli lead: <strong>${summary.qualified}</strong></span><span><i class="dot dot-red"></i> Sifatsiz lead: <strong>${summary.unqualified}</strong></span></div>
    <section class="panel table-card report-card">
      <div class="report-controls">
        <div><h3 class="card-title">Xodimlar kesimidagi natijalar</h3><p class="panel-subtitle">${Auth.isAdmin() ? "Barcha faol xodimlar" : "Sizning shaxsiy natijangiz"}</p></div>
        <div class="report-periods" role="group" aria-label="Hisobot davri">
          ${Object.entries(periodNames).map(([key, label]) => `<button class="filter-tab ${state.reportPeriod === key ? "active" : ""}" data-report-period="${key}" aria-pressed="${state.reportPeriod === key}">${label}</button>`).join("")}
        </div>
        <div class="report-nav">
          <button class="page-button" data-report-shift="-1" aria-label="Oldingi davr">${icon("chevron-left")}</button>
          <strong>${escapeHtml(data.label)}</strong>
          <button class="page-button" data-report-shift="1" aria-label="Keyingi davr">${icon("chevron-right")}</button>
        </div>
      </div>
      <div class="table-wrap"><table class="data-table report-table">
        <thead><tr><th>Xodim</th><th>Leadlar</th><th>Qo‘ng‘iroqlar</th><th>Qiziqdi</th><th>Sifatli lead</th><th>Sifatsiz lead</th><th>Shartnoma</th><th>Konversiya</th></tr></thead>
        <tbody>
          ${data.employees.map(employee => `<tr><td><strong>${escapeHtml(employee.name)}</strong></td><td>${employee.total}</td><td>${employee.calls}</td><td>${employee.interested}</td><td><span class="metric-good">${employee.qualified}</span></td><td><span class="metric-bad">${employee.unqualified}</span></td><td><strong>${employee.contracts}</strong></td><td><strong>${employee.conversion}%</strong></td></tr>`).join("")}
          <tr class="report-total"><td>Jami</td><td>${summary.total}</td><td>${summary.calls}</td><td>${summary.interested}</td><td>${summary.qualified}</td><td>${summary.unqualified}</td><td>${summary.contracts}</td><td>${summary.conversion}%</td></tr>
        </tbody>
      </table></div>
    </section>`;
}
function settingsContent() {
  if (state.settingsTab === "notifications") return `<section class="panel settings-form"><h2>Bildirishnoma sozlamalari</h2><p>Qaysi hodisalar haqida xabar olishni tanlang.</p>${[["newLead", "Yangi lead kelganda", "Yangi murojaat tizimga qo‘shilganda bildirishnoma oling."], ["callback", "Qayta aloqa eslatmasi", "Rejalashtirilgan qo‘ng‘iroqdan 15 daqiqa oldin eslatma."], ["dailyReport", "Kunlik hisobot", "Har kuni yakunida jamoa natijalari haqida qisqa hisobot."]].map(([key, title, text]) => `<div class="switch-row"><div><strong>${title}</strong><small>${text}</small></div><button class="toggle ${settings.notifications[key] ? "on" : ""}" data-notification-toggle="${key}" aria-label="${title}"></button></div>`).join("")}</section>`;
  if (state.settingsTab === "data") return `<section class="panel settings-form"><h2>Ma’lumotlarni boshqarish</h2><p>CRM ma’lumotlarini eksport qiling yoki demo holatiga qaytaring.</p><div class="switch-row"><div><strong>Barcha leadlarni yuklab olish</strong><small>Leadlar ro‘yxatini CSV formatida saqlang.</small></div><button class="btn btn-secondary btn-sm" data-export="leads">${icon("download")} CSV eksport</button></div></section>`;
  return `<section class="panel settings-form"><h2>Kompaniya ma’lumotlari</h2><p>CRM’da ko‘rinadigan asosiy profil va aloqa ma’lumotlari.</p><form id="company-form"><div class="form-grid"><div class="field full"><label>Kompaniya nomi</label><input name="company" value="${escapeHtml(settings.company)}" required></div><div class="field"><label>Administrator</label><input name="admin" value="${escapeHtml(settings.admin)}" required></div><div class="field"><label>Telefon</label><input name="phone" value="${escapeHtml(settings.phone)}" required></div><div class="field"><label>Email</label><input name="email" type="email" value="${escapeHtml(settings.email)}" required></div><div class="field"><label>Manzil</label><input name="address" value="${escapeHtml(settings.address)}"></div></div><div class="form-actions"><button class="btn btn-primary" type="submit">O‘zgarishlarni saqlash</button></div></form></section>`;
}
function renderSettings() {
  mainContent.innerHTML = `${pageHead("Sozlamalar", "", "Tizim va kompaniya profilini boshqaring")}<div class="settings-grid"><aside class="panel settings-menu"><button class="${state.settingsTab === "company" ? "active" : ""}" data-settings-tab="company">${icon("briefcase")} Kompaniya profili</button><button class="${state.settingsTab === "notifications" ? "active" : ""}" data-settings-tab="notifications">${icon("bell")} Bildirishnomalar</button><button class="${state.settingsTab === "data" ? "active" : ""}" data-settings-tab="data">${icon("settings")} Ma’lumotlar</button></aside>${settingsContent()}</div>`;
}
function renderNotifications() {
  const panel = document.getElementById("notification-panel");
  panel.querySelectorAll(".notification-item").forEach(item => item.remove());
  const notices = scopedLeads().sort((a, b) => new Date(b.createdAt) - new Date(a.createdAt)).slice(0, 3);
  const html = notices.length ? notices.map(lead => {
    const isCallback = lead.callback && !lead.callback.done;
    const title = isCallback ? "Qayta aloqa rejalashtirilgan" : lead.stage === "qiziqdi" ? "Qiziqgan lead" : "Lead holati yangilandi";
    const text = isCallback ? `${lead.name} bilan ${formatShortDate(lead.callback.date)}, ${lead.callback.time} da.` : `${lead.name} — ${stageLabels[lead.stage]}.`;
    return `<div class="notification-item"><span class="notice-icon ${isCallback ? "blue" : lead.stage === "qiziqdi" ? "red" : "green"}">${icon(isCallback ? "phone" : lead.stage === "qiziqdi" ? "fire" : "file")}</span><div><strong>${title}</strong><p>${escapeHtml(text)}</p><small>${relativeTime(lead.createdAt)}</small></div></div>`;
  }).join("") : `<div class="search-empty">Sizda yangi bildirishnoma yo‘q</div>`;
  panel.insertAdjacentHTML("beforeend", html);
  return notices.length;
}
function applySettings() {
  const user = Auth.getUser();
  document.querySelectorAll("[data-ai-open]").forEach(button => { button.hidden = !user; });
  if (!user) return;
  document.querySelector(".profile-copy strong").textContent = user.name;
  document.querySelector(".profile-copy small").textContent = Auth.roleLabel(user.role);
  document.querySelector(".profile-button .avatar").textContent = initials(user.name);
  document.querySelector(".brand-copy strong").textContent = settings.company.toUpperCase().replace(" CONSULTING", "");
  const notificationCount = renderNotifications();
  document.getElementById("notification-dot").classList.toggle("hidden", state.notificationsRead || notificationCount === 0);
}
function render(preserveScroll = false) {
  Auth.refresh(operators, settings.admin);
  if (!Auth.getUser()) { showLogin(); return; }
  authRoot.innerHTML = "";
  document.body.style.overflow = "";
  if (!canAccessView(state.view)) state.view = "dashboard";
  document.querySelectorAll(".nav-item").forEach(button => button.classList.toggle("active", button.dataset.view === state.view));
  document.querySelectorAll("[data-admin-only]").forEach(button => { button.hidden = !Auth.isAdmin(); });
  document.getElementById("sidebar-lead-count").textContent = scopedLeads().length;
  if (state.view === "dashboard") renderDashboard();
  if (state.view === "leads") renderLeads();
  if (state.view === "pipeline") renderPipeline();
  if (state.view === "students") renderStudents(preserveScroll);
  if (state.view === "callbacks") renderCallbacks();
  if (state.view === "operators") renderOperators();
  if (state.view === "reports") renderReports();
  if (state.view === "settings") renderSettings();
  applySettings();
  setTimeout(checkReminders, 600);
  if (!preserveScroll) window.scrollTo({ top: 0, behavior: "instant" });
}
function setView(view, recordHistory = true) {
  if (!canAccessView(view)) { denyAccess("Bu bo‘lim faqat administrator uchun"); return; }
  if (recordHistory && state.view !== view) viewHistory.push(state.view);
  if (viewHistory.length > 20) viewHistory.shift();
  state.view = view;
  closeSearch();
  document.getElementById("notification-panel").classList.remove("open");
  document.getElementById("sidebar").classList.remove("open");
  document.getElementById("sidebar-overlay").classList.remove("open");
  render();
}
function goBackView() {
  const previousView = viewHistory.pop() || "dashboard";
  setView(previousView, false);
}
function showToast(message, type = "success") {
  const toast = document.createElement("div");
  toast.className = `toast ${type}`;
  toast.innerHTML = `${icon(type === "error" ? "flag" : "check-circle")}<span>${escapeHtml(message)}</span>`;
  document.getElementById("toast-container").appendChild(toast);
  setTimeout(() => toast.remove(), 3200);
}
function setLoading(visible) {
  let loader = document.getElementById("loading-screen");
  if (!loader && visible) {
    loader = document.createElement("div");
    loader.id = "loading-screen";
    loader.className = "loading-screen";
    loader.setAttribute("role", "status");
    loader.setAttribute("aria-live", "polite");
    loader.innerHTML = `<div class="loading-card"><img src="/favicon.png" alt="Forever Study"><strong>FOREVER CRM</strong><span class="loading-spinner" aria-hidden="true"></span><p>Yuklanmoqda...</p></div>`;
    document.body.appendChild(loader);
  }
  if (!loader) return;
  loader.classList.toggle("hidden", !visible);
  if (!visible) setTimeout(() => loader.remove(), 250);
}
function openModal(content, large = false) {
  modalRoot.innerHTML = `<div class="modal-backdrop"><section class="modal ${large ? "modal-lg" : ""}" role="dialog" aria-modal="true">${content}</section></div>`;
  document.body.style.overflow = "hidden";
  // Keep long detail views at the top instead of jumping to the note at the end.
  const firstField = modalRoot.querySelector("form input:not([type=hidden]), form textarea");
  const focusTarget = firstField || modalRoot.querySelector(".modal-close");
  setTimeout(() => focusTarget?.focus({ preventScroll: true }), 30);
}
function closeModal() {
  modalRoot.innerHTML = "";
  document.body.style.overflow = "";
  activeReminderId = null;
  pendingAdminUnlockLeadId = null;
  const restorePipeline = Boolean(pendingFollowup);
  pendingFollowup = null;
  if (restorePipeline) render();
  setTimeout(checkReminders, 350);
}
function modalHeader(title, subtitle = "") { return `<div class="modal-header"><div><h2>${title}</h2>${subtitle ? `<p>${subtitle}</p>` : ""}</div><button class="modal-close" data-close-modal aria-label="Yopish">${icon("x")}</button></div>`; }
function showLogin() {
  document.getElementById("ai-chat-panel").hidden = true;
  document.querySelectorAll("[data-ai-open]").forEach(button => { button.hidden = true; });
  modalRoot.innerHTML = "";
  authRoot.innerHTML = `<div class="login-screen"><div class="login-shell"><section class="login-brand"><div class="login-brand-mark">FS</div><span class="login-company">FOREVER STUDY CONSULTING</span><h1>Jamoangiz bilan birga,<br>natija sari.</h1><p>Work and Travel va ta’lim konsaltingi uchun xavfsiz CRM ish maydoni.</p><div class="login-benefits"><span>${icon("check-circle")} Umumiy real ma’lumotlar bazasi</span><span>${icon("check-circle")} Har xodimning himoyalangan ish maydoni</span><span>${icon("check-circle")} Administrator uchun to‘liq nazorat</span></div><small class="login-privacy">Ma’lumotlar faqat server va himoyalangan sessiya orqali yuklanadi</small></section><section class="login-panel"><span class="login-eyebrow">CRM HISOBIGA KIRISH</span><h2>Hisobingizga kiring</h2><p>Email yoki telefon va parol orqali xavfsiz sessiya oching.</p><form id="login-form" class="login-form"><div class="field"><label>Email yoki telefon</label><input name="email" type="text" autocomplete="username" required placeholder="Email yoki +998..."></div><div class="field"><label>Parol</label><input name="password" type="password" autocomplete="current-password" required placeholder="Parolingiz"></div><p id="login-error" class="login-error" role="alert" hidden></p><button class="btn btn-primary login-submit" type="submit">Kirish ${icon("arrow-right")}</button></form></div></div></div>`;
  document.body.style.overflow = "hidden";
}
async function finishLogin(result) {
  await reloadData();
  unlockedSensitiveLeads.clear();
  viewHistory = [];
  state.view = "dashboard"; state.leadSearch = ""; state.leadStage = "all"; state.leadSource = "all"; state.leadPage = 1;
  closeModal(); render(); showToast(`${result.user.name} ish maydoni ochildi`);
}
async function performLogin(email, password) {
  setLoading(true);
  const errorBox = document.getElementById("login-error");
  if (errorBox) errorBox.hidden = true;
  try {
    const result = await API.login(email, password);
    await finishLogin(result);
  } catch (error) {
    if (errorBox) {
      errorBox.textContent = error?.message || "Server bilan aloqa xatosi";
      errorBox.hidden = false;
    } else {
      handleAsyncError(error);
    }
  } finally {
    setLoading(false);
  }
}
function openAccountModal() {
  const user = Auth.getUser();
  openModal(`${modalHeader("Joriy hisob", "Sessiya server tomonidan himoyalangan")}<div class="modal-body"><div class="lead-detail-top">${avatar(user.name, user.role === "admin" ? "avatar-navy" : "avatar-blue", "avatar-lg")}<div><h3>${escapeHtml(user.name)}</h3><p>${escapeHtml(user.email)} · ${Auth.roleLabel(user.role)}</p><p>Qurilma ID: ${escapeHtml(API.deviceId.slice(0, 8))}</p></div></div><form id="password-form"><h3 class="password-title">Parolni almashtirish</h3><div class="form-grid"><div class="field"><label>Joriy parol</label><input name="currentPassword" type="password" autocomplete="current-password" required></div><div class="field"><label>Yangi parol</label><input name="newPassword" type="password" minlength="10" autocomplete="new-password" required><small>Kamida 10 belgi. Barcha sessiyalar yopiladi.</small></div></div><div class="form-actions"><button class="btn btn-secondary" type="submit">Parolni yangilash</button></div></form><div class="modal-footer"><button class="btn btn-secondary" data-close-modal>Yopish</button><button class="btn btn-danger" data-logout>Hisobdan chiqish</button></div></div>`);
}
async function logout() {
  await API.logout();
  unlockedSensitiveLeads.clear(); pendingAdminUnlockLeadId = null;
  Auth.clearSession(); leads = []; operators = [];
  closeModal(); showLogin();
}

function openLeadModal(id = null) {
  if (!id && !Auth.can("leads:create")) { denyAccess(); return; }
  const lead = id ? findVisibleLead(id) : null;
  if (id && (!lead || !Auth.canEditLead(lead))) { denyAccess("Bu leadni tahrirlashga ruxsatingiz yo‘q"); return; }
  const isEdit = Boolean(lead);
  const user = Auth.getUser();
  const value = (key, fallback = "") => escapeHtml(lead?.[key] ?? fallback);
  const callback = lead?.callback;
  const selectedOwnerId = Number(lead?.ownerId || (Auth.isAdmin() ? operators[0]?.id || "" : user.operatorId));
  const ownerField = Auth.isAdmin() ? `<select name="ownerId"><option value="">Taqsimlanmagan</option>${operators.map(operator => `<option value="${operator.id}" ${selectedOwnerId === Number(operator.id) ? "selected" : ""}>${escapeHtml(operator.name)}</option>`).join("")}</select>` : `<input value="${escapeHtml(user.name)}" disabled><input type="hidden" name="ownerId" value="${user.operatorId}">`;
  const subtitle = isEdit ? "Murojaat ma’lumotlarini yangilang" : Auth.isAdmin() ? "Leadni istalgan xodimga biriktiring" : "Yangi lead avtomatik ravishda sizga biriktiriladi";
  openModal(`${modalHeader(isEdit ? "Leadni tahrirlash" : "Yangi lead qo‘shish", subtitle)}<div class="modal-body"><form id="lead-form" data-id="${lead?.id || ""}"><div class="form-grid"><div class="field"><label>Ism va familiya *</label><input name="name" value="${value("name")}" placeholder="Masalan, Jasur Rahimov" required></div><div class="field"><label>Telefon yoki Telegram *</label><input name="phone" type="text" value="${value("phone", "+998 ")}" placeholder="+998 90 123 45 67 yoki @username" required></div><div class="field"><label>Lead manbasi *</label><select name="source">${["Instagram", "Telegram", "Sayt", "Facebook"].map(source => `<option ${lead?.source === source ? "selected" : ""}>${source}</option>`).join("")}</select></div><input type="hidden" name="service" value="${value("service", "Konsultatsiya")}"><div class="field"><label>Lead maqsadi</label><select name="intent"><option value="">Avtomatik aniqlash</option>${intentOptions.map(option => `<option value="${option.key}" ${lead && normalizeIntent(lead.intent) === option.key ? "selected" : ""}>${option.label}</option>`).join("")}</select></div><div class="field"><label>Reklama / video nomi</label><input name="adName" value="${value("adName")}" placeholder="Instagram video yoki reklama nomi"></div>

<div class="field"><label>Pipeline bosqichi</label><select name="stage">${Object.entries(stageLabels).map(([key, label]) => `<option value="${key}" ${lead?.stage === key ? "selected" : ""}>${label}</option>`).join("")}</select></div><div class="field"><label>Mas’ul operator</label>${ownerField}</div><div class="field"><label>Qayta aloqa sanasi</label><input name="callbackDate" type="date" value="${callback?.date || ""}"></div><div class="field"><label>Qayta aloqa vaqti</label><input name="callbackTime" type="time" lang="en-GB" step="60" value="${callback?.time || ""}"></div><div class="field full"><label>Izoh</label><textarea name="note" placeholder="Suhbat natijasi yoki muhim izoh...">${value("note")}</textarea></div></div><div class="modal-footer"><button type="button" class="btn btn-secondary" data-close-modal>Bekor qilish</button><button type="submit" class="btn btn-primary">${isEdit ? "Saqlash" : "Lead qo‘shish"}</button></div></form></div>`, true);
}
function isSensitiveLead(lead) {
  if (!["kerak-emas", "sifatsiz"].includes(lead.stage)) return false;
  return Date.now() - new Date(lead.createdAt).getTime() > 15 * 24 * 60 * 60 * 1000;
}
function openAdminUnlockModal(lead) {
  pendingAdminUnlockLeadId = lead.id;
  const age = Math.floor((Date.now() - new Date(lead.createdAt).getTime()) / (24 * 60 * 60 * 1000));
  openModal(`${modalHeader("Administrator tasdig‘i", `${escapeHtml(lead.name)} · ${age} kun oldin yaratilgan`)}<div class="modal-body"><p class="unlock-note">Bu lead “${stageLabels[lead.stage]}” statusida 15 kundan ortiq. Ma’lumotlarni ko‘rish uchun administrator email va parolini kiriting.</p><form id="admin-unlock-form"><div class="form-grid"><div class="field"><label>Administrator email yoki telefon</label><input name="email" type="text" autocomplete="username" required placeholder="Administrator logini"></div><div class="field"><label>Administrator paroli</label><input name="password" type="password" autocomplete="current-password" required placeholder="Administrator paroli"></div></div><div class="modal-footer"><button type="button" class="btn btn-secondary" data-close-modal>Bekor qilish</button><button type="submit" class="btn btn-primary">Tasdiqlash va ochish</button></div></form></div>`);
}
function openLeadDetail(id) {
  const lead = findVisibleLead(id);
  if (!lead || !Auth.canViewLead(lead)) { denyAccess("Bu leadni ko‘rishga ruxsatingiz yo‘q"); return; }
  if (isSensitiveLead(lead) && !Auth.isAdmin() && !unlockedSensitiveLeads.has(lead.id)) { openAdminUnlockModal(lead); return; }
  const stageOptions = Object.entries(stageLabels).map(([key, label]) => `<option class="status-${key}" value="${key}" ${lead.stage === key ? "selected" : ""}>${label}</option>`).join("");
  const stageControl = `<select class="lead-status lead-detail-status status-${lead.stage}" data-lead-detail-status="${lead.id}" aria-label="${escapeHtml(lead.name)} statusini o‘zgartirish">${stageOptions}</select>`;
  const ownerOptions = `<option value="0" ${!lead.ownerId || Number(lead.ownerId) === 0 ? "selected" : ""}>Taqsimlanmagan</option>` + operators.map(operator => `<option value="${operator.id}" ${Number(lead.ownerId) === Number(operator.id) ? "selected" : ""}>${escapeHtml(operator.name)}</option>`).join("");
  const ownerControl = Auth.isAdmin()
    ? `<select class="lead-detail-owner" data-lead-detail-owner="${lead.id}" aria-label="${escapeHtml(lead.name)} mas’ul operatorini o‘zgartirish">${ownerOptions}</select>`
    : `<strong>${escapeHtml(lead.owner)}</strong>`;
  openModal(`${modalHeader("Lead ma’lumotlari", `#LD-${String(lead.id).padStart(4, "0")}`)}<div class="modal-body"><div class="lead-detail-top">${avatar(lead.name, lead.color, "avatar-lg")}<div><h3>${escapeHtml(lead.name)}</h3><p>${escapeHtml(lead.service)}</p></div>${stageControl}</div><div class="detail-grid"><div class="detail-item"><small>Telefon / Telegram</small><strong>${escapeHtml(lead.phone)}</strong></div><div class="detail-item"><small>Lead manbasi</small><strong>${lead.source}</strong></div><div class="detail-item"><small>Mas’ul operator</small>${ownerControl}</div><div class="detail-item"><small>Qayta aloqa</small><strong>${lead.callback ? `${formatShortDate(lead.callback.date)}, ${lead.callback.time}` : "Rejalashtirilmagan"}</strong></div><div class="detail-item"><small>Yaratilgan sana</small><strong>${lead.createdAt ? formatDate(lead.createdAt, true) : "—"}</strong></div><div class="detail-item"><small>Yangilangan sana</small><strong>${lead.updatedAt ? formatDate(lead.updatedAt, true) : "—"}</strong></div> </div><div class="detail-section"><h4>So‘nggi izoh</h4><div class="lead-note-preview">${escapeHtml(lead.note || "Izoh qo‘shilmagan")}</div></div><div class="detail-section"><h4>Faollik tarixi</h4>${(lead.history || []).map((item, index) => `<div class="timeline-item"><div class="timeline-item-head"><strong>${escapeHtml(item.title)}</strong>${Auth.isAdmin() ? `<button type="button" class="timeline-edit" data-edit-history="${lead.id}:${index}" title="Tahrirlash" aria-label="Tarix elementini tahrirlash">${icon("edit")}</button>` : ""}</div><p>${escapeHtml(item.text)}</p><small>${item.actor ? `${escapeHtml(item.actor)} · ` : ""}${formatDate(item.date, true)}</small></div>`).join("")}</div><div class="detail-section"><h4>Izoh qo‘shish</h4><textarea id="lead-note" placeholder="Suhbat natijasini yozing..." style="width:100%;min-height:75px;padding:10px;border:1px solid var(--control-border, #dce4ed);border-radius:7px;resize:vertical"></textarea><button class="btn btn-secondary btn-sm" style="margin-top:8px" data-add-note="${lead.id}">${icon("note")} Izohni saqlash</button></div><div class="modal-footer"><button class="btn btn-secondary btn-back" data-close-modal>${icon("chevron-left")} Orqaga</button>${Auth.can("leads:delete") ? `<button class="btn btn-danger" data-delete-lead="${lead.id}">${icon("trash")} O‘chirish</button>` : `<span class="permission-note">O‘chirish faqat administrator uchun</span>`}<span style="flex:1"></span><button class="btn btn-secondary" data-followup-lead="${lead.id}">${icon("clock")} Qayta aloqa</button><a class="btn btn-secondary" style="text-decoration:none" href="${leadContactUrl(lead.phone)}">${icon("phone")} ${telegramUsername(lead.phone) ? "Telegram" : "Qo‘ng‘iroq"}</a><button class="btn btn-primary" data-edit-lead="${lead.id}">${icon("edit")} Tahrirlash</button><button class="btn btn-success" data-save-close-lead="${lead.id}">${icon("check-circle")} Yopish</button></div></div>`, true);
}
function openLeadNoteModal(id) {
  const lead = findVisibleLead(id);
  if (!lead || !Auth.canEditLead(lead)) { denyAccess("Bu leadga izoh qo‘shishga ruxsatingiz yo‘q"); return; }
  openModal(`${modalHeader("Izoh qoldirish", `${escapeHtml(lead.name)} · ${escapeHtml(lead.owner)}`)}<div class="modal-body">${lead.note ? `<div class="lead-note-preview">${escapeHtml(lead.note)}</div>` : ""}<form id="lead-note-form" data-id="${lead.id}" style="margin-top:14px"><div class="field"><label for="new-lead-note">Yangi izoh</label><textarea id="new-lead-note" name="note" required placeholder="Suhbat natijasi yoki muhim izohni yozing..."></textarea></div><div class="modal-footer"><button type="button" class="btn btn-secondary" data-close-modal>Bekor qilish</button><button type="submit" class="btn btn-primary">${icon("note")} Izohni saqlash</button></div></form></div>`);
}
function openHistoryEditModal(leadId, index) {
  const lead = findVisibleLead(leadId);
  if (!lead || !Auth.isAdmin()) { denyAccess("Tarixni tahrirlash faqat administrator uchun"); return; }
  const item = lead.history?.[index];
  if (!item) return;
  openModal(`${modalHeader("Tarix elementini tahrirlash", `${escapeHtml(lead.name)} · ${formatDate(item.date, true)}`)}<div class="modal-body"><form id="history-edit-form" data-lead-id="${lead.id}" data-index="${index}"><div class="form-grid"><div class="field full"><label>Sarlavha *</label><input name="title" value="${escapeHtml(item.title)}" required></div><div class="field full"><label>Tavsif *</label><textarea name="text" required placeholder="Tarix tavsifi...">${escapeHtml(item.text)}</textarea></div></div><div class="modal-footer"><button type="button" class="btn btn-secondary" data-close-modal>Bekor qilish</button><button type="submit" class="btn btn-primary">${icon("check-circle")} Saqlash</button></div></form></div>`);
}
async function changeLeadOwner(lead, newOwnerId) {
  if (!lead || !Auth.canEditLead(lead)) { denyAccess(); return false; }
  const oldOwnerId = Number(lead.ownerId);
  if (oldOwnerId === newOwnerId) return true;
  const owner = operators.find(operator => Number(operator.id) === newOwnerId);
  const ownerName = owner?.name || "Taqsimlanmagan";
  lead.ownerId = newOwnerId;
  lead.owner = ownerName;
  lead.history = lead.history || [];
  lead.history.unshift({ title: "Mas’ul xodim o‘zgartirildi", text: `Lead ${ownerName}ga biriktirildi.`, actor: Auth.getUser().name, date: new Date().toISOString() });
  try {
    await saveData(lead, "owner");
    showToast(`${lead.name}: ${ownerName}ga biriktirildi`);
    return true;
  } catch (error) {
    lead.ownerId = oldOwnerId;
    const oldOwner = operators.find(operator => Number(operator.id) === oldOwnerId);
    lead.owner = oldOwner?.name || "Taqsimlanmagan";
    lead.history.shift();
    showToast(error.message || "Operator saqlanmadi", "error");
    return false;
  }
}
async function saveAndCloseLead(leadId) {
  const lead = findVisibleLead(leadId);
  if (!lead || !Auth.canEditLead(lead)) { denyAccess(); return; }
  const noteInput = document.getElementById("lead-note");
  const note = noteInput?.value.trim();
  if (note) {
    lead.note = note;
    await saveData(lead, "note");
    showToast("Izoh saqlandi");
  }
  closeModal();
  render();
}
async function changeLeadStage(lead, newStage) {
  if (!lead || !Auth.canEditLead(lead)) { denyAccess(); return; }
  if (lead.stage === newStage) return;
  if (newStage === "qayta-aloqa") { openFollowupModal(lead.id); return; }
  const oldStage = lead.stage;
  lead.stage = newStage;
  if (newStage === "shartnoma-qildi" && lead.callback) lead.callback.done = true;
  lead.history = lead.history || [];
  lead.history.unshift({ title: "Bosqich yangilandi", text: `“${stageLabels[oldStage]}”dan “${stageLabels[newStage]}”ga o‘tkazildi.`, actor: Auth.getUser().name, date: new Date().toISOString() });
  await saveData(lead, "status"); showToast(`${lead.name}: ${stageLabels[newStage]}`); render();
}
function openFollowupModal(leadId) {
  const lead = findVisibleLead(leadId);
  if (!lead || !Auth.canEditLead(lead)) { denyAccess(); return; }
  pendingFollowup = { leadId: lead.id };
  const defaultDate = lead.callback?.date || localISO(daysFromNow(1));
  const defaultTime = lead.callback?.time || "10:00";
  openModal(`${modalHeader("Qayta aloqa belgilash", `${escapeHtml(lead.name)} uchun sana, vaqt va izoh kiriting`)}<div class="modal-body"><div class="followup-person">${avatar(lead.name, lead.color, "avatar-sm")}<div><strong>${escapeHtml(lead.name)}</strong><small>${escapeHtml(lead.service)} · ${escapeHtml(lead.owner)}</small></div></div><form id="followup-form"><div class="form-grid"><div class="field"><label>Qayta aloqa sanasi *</label><input type="date" name="callbackDate" value="${defaultDate}" required></div><div class="field"><label>Qayta aloqa vaqti *</label><input type="time" lang="en-GB" step="60" name="callbackTime" value="${defaultTime}" required></div><div class="field full"><label>Izoh *</label><textarea name="note" required placeholder="Nima haqida gaplashish kerak?">${escapeHtml(lead.note || "")}</textarea><small>Belgilangan vaqtda ${escapeHtml(lead.owner)}ga modal eslatma chiqadi.</small></div></div><div class="modal-footer"><button type="button" class="btn btn-secondary" data-close-modal>Bekor qilish</button><button type="submit" class="btn btn-primary">${icon("bell")} Eslatmani saqlash</button></div></form></div>`);
}
async function checkReminders() {
  if (document.hidden || !Auth.getUser() || authRoot.innerHTML || isUserEditing()) return;
  try {
    const { items } = await API.reminders();
    if (!items.length) return;
    const lead = items[0];
    await API.acknowledgeReminder(lead.id);
    lead.callback.reminded = true;
    lead.callback.remindedAt = new Date().toISOString();
    activeReminderId = lead.id;
    openModal(`${modalHeader("Qo‘ng‘iroq vaqti keldi", `${escapeHtml(lead.owner)} uchun qayta aloqa eslatmasi`)}<div class="modal-body"><div class="reminder-hero"><span class="reminder-bell">${icon("bell")}</span><div><small>${formatShortDate(lead.callback.date)} · ${lead.callback.time}</small><h3>${escapeHtml(lead.name)}</h3><p>${escapeHtml(lead.service)}</p></div></div><div class="reminder-contact"><span>${icon("phone")} ${escapeHtml(lead.phone)}</span><span>${icon("user")} ${escapeHtml(lead.owner)}</span></div><div class="reminder-note"><strong>Izoh</strong><p>${escapeHtml(lead.note || "Izoh qo‘shilmagan")}</p></div><div class="modal-footer"><button class="btn btn-secondary" data-reminder-snooze="${lead.id}">${icon("clock")} 10 daqiqaga</button><a class="btn btn-secondary" style="text-decoration:none" href="${leadContactUrl(lead.phone)}">${icon("phone")} ${telegramUsername(lead.phone) ? "Telegram" : "Qo‘ng‘iroq"}</a><button class="btn btn-primary" data-reminder-done="${lead.id}">${icon("check-circle")} Bajarildi</button></div></div>`);
  } catch (error) {
    if (error.status === 401) handleAsyncError(error);
    else console.error("Eslatmalarni olishda xato", error);
  }
}
async function snoozeReminder(leadId) {
  const lead = findVisibleLead(leadId);
  if (!lead?.callback || !Auth.canEditLead(lead)) { denyAccess(); return; }
  const date = new Date(Date.now() + 10 * 60000);
  lead.callback.date = localISO(date);
  lead.callback.time = `${String(date.getHours()).padStart(2, "0")}:${String(date.getMinutes()).padStart(2, "0")}`;
  lead.callback.reminded = false;
  lead.history = lead.history || [];
  lead.history.unshift({ title: "Eslatma kechiktirildi", text: `Qayta aloqa ${lead.callback.date} ${lead.callback.time} ga ko‘chirildi.`, actor: Auth.getUser().name, date: new Date().toISOString() });
  await saveData(lead, "snooze"); closeModal(); render(); showToast("Eslatma 10 daqiqaga kechiktirildi");
}
async function completeReminder(leadId) {
  const lead = findVisibleLead(leadId);
  if (!lead?.callback || !Auth.canEditLead(lead)) { denyAccess(); return; }
  lead.callback.done = true;
  lead.callback.completedAt = new Date().toISOString();
  lead.history = lead.history || [];
  lead.history.unshift({ title: "Qayta aloqa bajarildi", text: "Rejalashtirilgan qo‘ng‘iroq bajarildi.", actor: Auth.getUser().name, date: new Date().toISOString() });
  await saveData(lead, "complete"); closeModal(); render(); showToast("Qayta aloqa bajarilgan deb belgilandi");
}
function openDateModal() {
  openModal(`${modalHeader("Hisobot davri", "Ko‘rsatkichlar uchun sanani tanlang")}<div class="modal-body"><form id="date-form"><div class="form-grid"><div class="field"><label>Boshlanish sanasi</label><input type="date" name="start" value="${state.dateRange.start}" required></div><div class="field"><label>Tugash sanasi</label><input type="date" name="end" value="${state.dateRange.end}" required></div></div><div class="modal-footer"><button type="button" class="btn btn-secondary" data-close-modal>Bekor qilish</button><button type="submit" class="btn btn-primary">Qo‘llash</button></div></form></div>`);
}
function openOperatorModal() {
  if (!Auth.can("team:manage")) { denyAccess("Operator qo‘shish faqat administrator uchun"); return; }
  openModal(`${modalHeader("Operator qo‘shish", "Xodim uchun alohida xavfsiz hisob yarating")}<div class="modal-body"><form id="operator-form"><div class="form-grid"><div class="field full"><label>Ism va familiya *</label><input name="name" required placeholder="Ism va familiya"></div><div class="field"><label>Email yoki telefon (username) *</label><input name="email" type="text" required placeholder="operator@foreverstudy.uz yoki +998..."></div><div class="field"><label>Telefon raqam *</label><input name="phone" value="+998 " required></div><div class="field"><label>Lavozim</label><select name="jobTitle"><option>Operator</option><option>Katta operator</option><option>Sotuv menejeri</option></select></div><div class="field"><label>Vaqtinchalik parol *</label><input name="password" type="password" minlength="10" autocomplete="new-password" required placeholder="Kamida 10 belgi"><small>Xodim birinchi kirishda parolni almashtirishi tavsiya etiladi.</small></div></div><div class="modal-footer"><button type="button" class="btn btn-secondary" data-close-modal>Bekor qilish</button><button type="submit" class="btn btn-primary">Hisob yaratish</button></div></form></div>`);
}
function openOperatorEditor(operatorId) {
  if (!Auth.can("team:manage")) { denyAccess("Operatorni tahrirlash faqat administrator uchun"); return; }
  const operator = operators.find(item => Number(item.id) === Number(operatorId));
  if (!operator) return;
  openModal(`${modalHeader("Xodim ismini tahrirlash", escapeHtml(operator.email || operator.phone))}<div class="modal-body"><form id="operator-edit-form" data-id="${operator.id}"><div class="field"><label>Ism va familiya *</label><input name="name" value="${escapeHtml(operator.name)}" maxlength="120" required autofocus></div><div class="modal-footer"><button type="button" class="btn btn-secondary" data-close-modal>Bekor qilish</button><button type="submit" class="btn btn-primary">Saqlash</button></div></form></div>`);
}
function openHelp() {
  openModal(`${modalHeader("Forever CRM qo‘llanmasi", "Leadlar bilan ishlashning uch oddiy bosqichi")}<div class="modal-body"><div class="help-steps"><div class="help-step"><span>1</span><strong>Lead qo‘shing</strong><p>Murojaat ma’lumotlari, manbasi va mas’ul operatorni kiriting.</p></div><div class="help-step"><span>2</span><strong>Pipeline’da yuring</strong><p>Lead kartasini kerakli bosqichga sudrab o‘tkazing.</p></div><div class="help-step"><span>3</span><strong>Aloqani kuzating</strong><p>Qayta qo‘ng‘iroq belgilang va natijalarni hisobotda ko‘ring.</p></div></div><p style="margin:20px 0 0;color:var(--secondary, #728297);font-size:21px;line-height:1.7">Tezkor qidiruv uchun <strong>Ctrl + K</strong> tugmalaridan foydalaning. Barcha o‘zgarishlar shu brauzerda avtomatik saqlanadi.</p><div class="modal-footer"><button class="btn btn-primary" data-close-modal>Tushunarli</button></div></div>`, true);
}
function confirmDeleteLead(id) {
  if (!Auth.can("leads:delete")) { denyAccess("Leadni o‘chirish faqat administrator uchun"); return; }
  const lead = leads.find(item => item.id === Number(id));
  if (!lead) return;
  openModal(`${modalHeader("Leadni o‘chirish")}<div class="modal-body"><p style="margin:0;color:var(--secondary, #65768b);line-height:1.7"><strong>${escapeHtml(lead.name)}</strong> ma’lumotlari butunlay o‘chiriladi. Bu amalni ortga qaytarib bo‘lmaydi.</p><div class="modal-footer"><button class="btn btn-secondary" data-close-modal>Bekor qilish</button><button class="btn btn-danger" data-confirm-delete="${lead.id}">Ha, o‘chirish</button></div></div>`);
}
function downloadFile(filename, content) {
  const blob = new Blob(["\uFEFF", content], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url; link.download = filename; link.click();
  setTimeout(() => URL.revokeObjectURL(url), 500);
}
function downloadBlob(filename, blob) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url; link.download = filename; link.click();
  setTimeout(() => URL.revokeObjectURL(url), 500);
}
async function exportLeads() {
  const params = new URLSearchParams();
  if (state.leadSearch) params.set("q", state.leadSearch);
  if (state.leadStage !== "all") params.set("stage", state.leadStage);
  if (state.leadSource !== "all") params.set("source", state.leadSource);
  const blob = await API.exportCSV(`?${params.toString()}`);
  downloadBlob("forever-crm-leadlar.csv", blob);
  showToast("Leadlar serverdan CSV formatida yuklab olindi");
}
async function exportReport() {
  const blob = await API.exportReportCSV(state.reportPeriod, state.reportAnchor);
  downloadBlob(`forever-crm-${state.reportPeriod}-hisobot.csv`, blob);
  showToast("Davrli hisobot CSV formatida yuklab olindi");
}
function closeSearch() { document.getElementById("search-results").classList.remove("open"); }
function globalSearch(query) {
  const panel = document.getElementById("search-results");
  const term = query.trim().toLowerCase();
  if (!term) { closeSearch(); return; }
  const matches = scopedLeads().filter(lead => `${lead.name} ${lead.phone} ${lead.service} ${lead.adName || ""} ${lead.campaignName || ""}`.toLowerCase().includes(term)).slice(0, 6);
  panel.innerHTML = matches.length ? matches.map(lead => `<button class="search-result" data-search-lead="${lead.id}">${avatar(lead.name, lead.color, "avatar-sm")}<div><strong>${escapeHtml(lead.name)}</strong><small>${escapeHtml(lead.phone)} · ${escapeHtml(lead.service)}</small></div><span style="margin-left:auto">${statusPill(lead.stage)}</span></button>`).join("") : `<div class="search-empty">“${escapeHtml(query)}” bo‘yicha hech narsa topilmadi</div>`;
  panel.classList.add("open");
}

let aiChatStarted = false;
function toggleAiChat(open = true) {
  const panel = document.getElementById("ai-chat-panel");
  panel.hidden = !open;
  if (open) {
    if (!aiChatStarted) {
      appendAiMessage("assistant", "Salom! Men CRM yordamchisiman. Lead qidiruvi, bugungi leadlar, kechikkan qayta aloqalar, hisobot va keyingi qadam tavsiyasini bera olaman.");
      aiChatStarted = true;
    }
    setTimeout(() => document.getElementById("ai-chat-input").focus(), 30);
  }
}
function appendAiMessage(role, text) {
  const message = document.createElement("div");
  message.className = `ai-message ${role}`;
  message.textContent = text;
  const messages = document.getElementById("ai-chat-messages");
  messages.appendChild(message);
  messages.scrollTop = messages.scrollHeight;
  return message;
}
async function sendAiMessage(message) {
  const text = String(message || "").trim();
  if (!text) return;
  const input = document.getElementById("ai-chat-input");
  const submit = document.querySelector("#ai-chat-form button[type=submit]");
  appendAiMessage("user", text);
  input.value = "";
  input.disabled = true;
  submit.disabled = true;
  const loading = appendAiMessage("assistant loading", "Javob tayyorlanmoqda...");
  try {
    const result = await API.chat(text);
    appendAiMessage("assistant", result.reply);
  } catch (error) {
    appendAiMessage("assistant error", error.message || "Yordamchi bilan aloqa xatosi");
  } finally {
    loading.remove();
    input.disabled = false;
    submit.disabled = false;
    input.focus();
  }
}
async function handleClick(event) {
  const target = event.target;
  if (target.closest("[data-bootstrap-retry]")) { setLoading(true); await bootstrapApp(); return; }
  if (target.closest("[data-ai-open]")) { toggleAiChat(true); return; }
  if (target.closest("[data-ai-close]")) { toggleAiChat(false); return; }
  const aiPrompt = target.closest("[data-ai-prompt]");
  if (aiPrompt) { await sendAiMessage(aiPrompt.dataset.aiPrompt); return; }
  if (target.closest("#profile-button")) { openAccountModal(); return; }
  if (target.closest("[data-logout]")) { await logout(); return; }
  const statFilter = target.closest("[data-stat-filter]");
  if (statFilter) { openStatLeads(statFilter.dataset.statFilter); return; }
  if (target.closest("[data-refresh-students]")) { await loadStudents(true); if (!state.studentsError) showToast("Faol o‘quvchilar ma’lumotlari yangilandi"); return; }
  if (target.closest("[data-students-retry]")) { await loadStudents(true); return; }
  const studentSectionButton = target.closest("[data-student-section]");
  if (studentSectionButton) { state.studentSection = studentSectionButton.dataset.studentSection; renderStudentSources(); return; }
  const studentCard = target.closest("[data-student-card]");
  if (studentCard) { openStudentDetail(studentCard.dataset.studentCard); return; }
  if (target.closest("[data-go-back]")) { goBackView(); return; }
  const view = target.closest("[data-view]");
  if (view) { setView(view.dataset.view); return; }
  if (target.closest("#mobile-menu")) { document.getElementById("sidebar").classList.add("open"); document.getElementById("sidebar-overlay").classList.add("open"); return; }
  if (target.closest("#sidebar-overlay")) { document.getElementById("sidebar").classList.remove("open"); document.getElementById("sidebar-overlay").classList.remove("open"); return; }
  if (target.closest("#notification-button")) { document.getElementById("notification-panel").classList.toggle("open"); closeSearch(); return; }
  if (target.closest("#mark-read")) {
    state.notificationsRead = true;
    try { localStorage.setItem("forever-crm-notifications-read", "true"); } catch { /* Session only. */ }
    applySettings();
    document.getElementById("notification-panel").classList.remove("open");
    showToast("Bildirishnomalar o‘qilgan deb belgilandi");
    return;
  }
  if (target.closest("#help-button")) { openHelp(); return; }
  if (target.closest("[data-close-modal]")) { closeModal(); return; }
  if (target.classList.contains("modal-backdrop")) { closeModal(); return; }
  if (target.closest("[data-open-lead]")) { openLeadModal(); return; }
  const edit = target.closest("[data-edit-lead]");
  if (edit) { openLeadModal(edit.dataset.editLead); return; }
  const noteLead = target.closest("[data-note-lead]");
  if (noteLead) { openLeadNoteModal(noteLead.dataset.noteLead); return; }
  const detail = target.closest("[data-lead-detail]");
  if (detail) { openLeadDetail(detail.dataset.leadDetail); return; }
  const card = target.closest("[data-lead-card]");
  if (card && !suppressLeadCardClick && !target.closest("button,select,a,input,textarea")) { openLeadDetail(card.dataset.leadCard); return; }
  const searchLead = target.closest("[data-search-lead]");
  if (searchLead) { document.getElementById("global-search").value = ""; closeSearch(); openLeadDetail(searchLead.dataset.searchLead); return; }
  if (target.closest("[data-open-date]")) { openDateModal(); return; }
  const followupLead = target.closest("[data-followup-lead]");
  if (followupLead) { openFollowupModal(followupLead.dataset.followupLead); return; }
  const reminderSnooze = target.closest("[data-reminder-snooze]");
  if (reminderSnooze) { await snoozeReminder(reminderSnooze.dataset.reminderSnooze); return; }
  const reminderDone = target.closest("[data-reminder-done]");
  if (reminderDone) { await completeReminder(reminderDone.dataset.reminderDone); return; }
  if (target.closest("[data-open-operator]")) { openOperatorModal(); return; }
  const editOperator = target.closest("[data-edit-operator]");
  if (editOperator) { openOperatorEditor(editOperator.dataset.editOperator); return; }
  const intentFilterButton = target.closest("[data-intent-filter]");
  if (intentFilterButton) { setIntentFilter(intentFilterButton.dataset.intentFilter); state.leadPage = 1; render(); return; }
  const reportPeriodButton = target.closest("[data-report-period]");
  if (reportPeriodButton) { state.reportPeriod = reportPeriodButton.dataset.reportPeriod; state.reportAnchor = null; state.reportData = null; loadReport(); return; }
  const reportShift = target.closest("[data-report-shift]");
  if (reportShift) { shiftReportPeriod(Number(reportShift.dataset.reportShift)); return; }
  if (target.closest("[data-report-retry]")) { loadReport(); return; }
  const mode = target.closest("[data-pipeline-mode]");
  if (mode) { state.pipelineMode = mode.dataset.pipelineMode; render(); return; }
  const stageFilter = target.closest("[data-stage-filter]");
  if (stageFilter) { state.leadStage = stageFilter.dataset.stageFilter; state.leadPage = 1; renderLeads(); return; }
  const openStage = target.closest("[data-open-stage]");
  if (openStage) { state.leadStage = openStage.dataset.openStage; state.leadPage = 1; setView("leads"); return; }
  const page = target.closest("[data-page]");
  if (page && !page.disabled) { state.leadPage = Number(page.dataset.page); renderLeads(); return; }
  const callbackToggle = target.closest("[data-callback-toggle]");
  if (callbackToggle) { const lead = leads.find(item => item.id === Number(callbackToggle.dataset.callbackToggle)); if (!lead || !Auth.canEditLead(lead)) { denyAccess(); return; } if (lead.callback) { lead.callback.done = !lead.callback.done; if (!lead.callback.done) lead.callback.reminded = false; await saveData(lead, lead.callback.done ? "complete" : "followup"); showToast(lead.callback.done ? "Qayta aloqa bajarildi" : "Qayta aloqa qayta ochildi"); render(); } return; }
  const callbackFilter = target.closest("[data-callback-filter]");
  if (callbackFilter) { state.callbackFilter = callbackFilter.dataset.callbackFilter; renderCallbacks(); return; }
  const owner = target.closest("[data-leads-by-owner]");
  if (owner) { state.leadSearch = owner.dataset.leadsByOwner; state.leadStage = "all"; state.leadSource = "all"; state.leadPage = 1; setView("leads"); return; }
  const exportType = target.closest("[data-export]");
  if (exportType) { exportType.dataset.export === "report" ? await exportReport() : await exportLeads(); return; }
  const settingsTab = target.closest("[data-settings-tab]");
  if (settingsTab) { state.settingsTab = settingsTab.dataset.settingsTab; renderSettings(); return; }
  const notificationToggle = target.closest("[data-notification-toggle]");
  if (notificationToggle) { const key = notificationToggle.dataset.notificationToggle; settings.notifications[key] = !settings.notifications[key]; await saveSettings(); renderSettings(); showToast("Bildirishnoma sozlamasi saqlandi"); return; }
  const addNote = target.closest("[data-add-note]");
  if (addNote) { const lead = leads.find(item => item.id === Number(addNote.dataset.addNote)); if (!lead || !Auth.canEditLead(lead)) { denyAccess(); return; } const note = document.getElementById("lead-note").value.trim(); if (!note) { showToast("Avval izoh matnini kiriting", "error"); return; } lead.note = note; await saveData(lead, "note"); showToast("Izoh saqlandi"); openLeadDetail(lead.id); return; }
  const editHistory = target.closest("[data-edit-history]");
  if (editHistory) { const [leadId, index] = editHistory.dataset.editHistory.split(":"); openHistoryEditModal(Number(leadId), Number(index)); return; }
  const saveClose = target.closest("[data-save-close-lead]");
  if (saveClose) { await saveAndCloseLead(Number(saveClose.dataset.saveCloseLead)); return; }
  const deleteLead = target.closest("[data-delete-lead]");
  if (deleteLead) { confirmDeleteLead(deleteLead.dataset.deleteLead); return; }
  const confirmDelete = target.closest("[data-confirm-delete]");
  if (confirmDelete) { if (!Auth.can("leads:delete")) { denyAccess(); return; } await API.deleteLead(Number(confirmDelete.dataset.confirmDelete)); await reloadData(); closeModal(); render(); showToast("Lead o‘chirildi"); return; }
  if (!target.closest(".global-search")) closeSearch();
  if (!target.closest(".popover-wrap")) document.getElementById("notification-panel").classList.remove("open");
}

document.addEventListener("click", handleClick);
document.addEventListener("input", event => {
  if (event.target.id === "global-search") globalSearch(event.target.value);
  if (event.target.id === "lead-search") {
    state.leadSearch = event.target.value; state.leadPage = 1; renderLeads();
    const input = document.getElementById("lead-search"); input.focus(); input.setSelectionRange(input.value.length, input.value.length);
  }
});
document.addEventListener("change", async event => {
  if (event.target.matches("[data-lead-detail-status]")) {
    const select = event.target;
    const lead = leads.find(item => item.id === Number(select.dataset.leadDetailStatus));
    if (!lead || !Auth.canEditLead(lead)) { denyAccess(); return; }
    const oldStage = lead.stage;
    const newStage = select.value;
    try {
      await changeLeadStage(lead, newStage);
      if (newStage !== "qayta-aloqa" && lead.stage === newStage) openLeadDetail(lead.id);
    } catch (error) {
      lead.stage = oldStage;
      select.value = oldStage;
      showToast(error.message || "Status saqlanmadi", "error");
    }
    return;
  }
  if (event.target.matches("[data-lead-status]")) {
    const lead = leads.find(item => item.id === Number(event.target.dataset.leadStatus));
    if (!lead || !Auth.canEditLead(lead)) { denyAccess(); render(); return; }
    await changeLeadStage(lead, event.target.value);
    return;
  }
  if (event.target.matches("[data-lead-detail-owner]")) {
    const select = event.target;
    const lead = leads.find(item => item.id === Number(select.dataset.leadDetailOwner));
    if (!lead || !Auth.canEditLead(lead)) { denyAccess(); return; }
    const success = await changeLeadOwner(lead, Number(select.value));
    if (success) render();
    else select.value = lead.ownerId || "0";
    return;
  }
  if (event.target.matches("[data-lead-owner]")) {
    const select = event.target;
    const lead = leads.find(item => item.id === Number(select.dataset.leadOwner));
    if (!lead || !Auth.canEditLead(lead)) { denyAccess(); render(); return; }
    const success = await changeLeadOwner(lead, Number(select.value));
    render();
    if (!success) select.value = lead.ownerId || "0";
    return;
  }
  if (event.target.id === "lead-stage-filter") { state.leadStage = event.target.value; state.leadPage = 1; renderLeads(); }
  if (event.target.id === "lead-source-filter") { state.leadSource = event.target.value; state.leadPage = 1; renderLeads(); }
  if (event.target.id === "lead-intent-filter") { setIntentFilter(event.target.value); state.leadPage = 1; render(); }
});
document.addEventListener("submit", async event => {
  event.preventDefault();
  const form = event.target;
  const data = Object.fromEntries(new FormData(form).entries());
  if (form.id === "ai-chat-form") { await sendAiMessage(document.getElementById("ai-chat-input").value); return; }
  if (form.id === "login-form") { await performLogin(data.email, data.password); return; }
  if (form.id === "password-form") { await API.changePassword({ currentPassword: data.currentPassword, newPassword: data.newPassword }); Auth.clearSession(); closeModal(); showLogin(); showToast("Parol yangilandi. Yangi parol bilan qaytadan kiring"); return; }
  if (form.id === "admin-unlock-form") {
    const leadId = pendingAdminUnlockLeadId;
    await API.verifyAdmin(data.email.trim(), data.password);
    unlockedSensitiveLeads.add(Number(leadId));
    closeModal();
    openLeadDetail(leadId);
    return;
  }
  if (form.id === "followup-form") {
    const lead = findVisibleLead(pendingFollowup?.leadId);
    if (!lead || !Auth.canEditLead(lead)) { denyAccess(); return; }
    if (!data.note.trim()) { showToast("Qayta aloqa uchun izoh kiriting", "error"); return; }
    if (new Date(`${data.callbackDate}T${data.callbackTime}`) < new Date(Date.now() - 60000)) { showToast("Qayta aloqa uchun kelajakdagi vaqtni tanlang", "error"); return; }
    const oldStage = lead.stage;
    lead.stage = "qayta-aloqa";
    lead.callback = { date: data.callbackDate, time: data.callbackTime, done: false, reminded: false };
    lead.note = data.note.trim();
    lead.history = lead.history || [];
    lead.history.unshift({ title: "Qayta aloqa belgilandi", text: `${formatShortDate(data.callbackDate)}, ${data.callbackTime} — ${lead.note}`, actor: Auth.getUser().name, date: new Date().toISOString() });
    if (oldStage !== "qayta-aloqa") lead.history.unshift({ title: "Bosqich yangilandi", text: `“${stageLabels[oldStage]}”dan “Qayta aloqa”ga o‘tkazildi.`, actor: Auth.getUser().name, date: new Date().toISOString() });
    pendingFollowup = null;
    await saveData(lead, "followup"); closeModal(); render(); showToast(`${lead.name} uchun eslatma saqlandi`); return;
  }
  if (form.id === "lead-note-form") {
    const lead = findVisibleLead(form.dataset.id);
    if (!lead || !Auth.canEditLead(lead)) { denyAccess("Bu leadga izoh qo‘shishga ruxsatingiz yo‘q"); return; }
    const note = data.note.trim();
    if (!note) { showToast("Izoh matnini kiriting", "error"); return; }
    lead.note = lead.note ? `${lead.note}\n\n${note}` : note;
    await saveData(lead, "note");
    closeModal(); render(); showToast("Yangi izoh saqlandi"); return;
  }
  if (form.id === "history-edit-form") {
    const lead = findVisibleLead(form.dataset.leadId);
    const index = Number(form.dataset.index);
    if (!lead || !Auth.isAdmin()) { denyAccess("Tarixni tahrirlash faqat administrator uchun"); return; }
    const item = lead.history?.[index];
    if (!item) return;
    item.title = data.title.trim();
    item.text = data.text.trim();
    await saveData(lead, "history");
    showToast("Tarix elementi yangilandi");
    openLeadDetail(lead.id);
    return;
  }
  if (form.id === "lead-form") {
    if (!Auth.can("leads:create")) { denyAccess(); return; }
    if (!/\d/.test(data.phone) && !telegramUsername(data.phone)) { showToast("Telefon yoki Telegram username kiriting", "error"); return; }
    if (data.stage === "qayta-aloqa" && (!data.callbackDate || !data.callbackTime || !data.note.trim())) { showToast("Qayta aloqa uchun sana, vaqt va izoh majburiy", "error"); return; }
    const existing = leads.find(lead => lead.id === Number(form.dataset.id));
    if (existing && !Auth.canEditLead(existing)) { denyAccess("Bu leadni tahrirlashga ruxsatingiz yo‘q"); return; }
    const ownerId = Auth.isAdmin() ? Number(data.ownerId) : Auth.getUser().operatorId;
    const owner = operators.find(operator => Number(operator.id) === ownerId);
    const ownerName = owner?.name || "Taqsimlanmagan";
    if ((!Auth.isAdmin() && !owner) || (Auth.isAdmin() && ownerId && !owner)) { showToast("Mas’ul operatorni tanlang", "error"); return; }
    const scheduleChanged = Boolean(data.callbackDate && data.callbackTime && (existing?.callback?.date !== data.callbackDate || existing?.callback?.time !== data.callbackTime));
    const callback = data.callbackDate && data.callbackTime ? { date: data.callbackDate, time: data.callbackTime, done: scheduleChanged ? false : existing?.callback?.done || false, reminded: scheduleChanged ? false : existing?.callback?.reminded || false } : null;
    if (data.stage === "shartnoma-qildi" && callback) callback.done = true;
    if (existing) {
      const oldStage = existing.stage;
      const oldOwnerId = Number(existing.ownerId);
      Object.assign(existing, { name: data.name.trim(), phone: data.phone.trim(), source: data.source, service: data.service.trim(), stage: data.stage, owner: ownerName, ownerId, note: data.note.trim(), callback, intent: data.intent, adName: data.adName.trim(), campaignName: data.campaignName?.trim() || existing.campaignName || "", adUrl: data.adUrl?.trim() || existing.adUrl || "" });
      existing.history = existing.history || [];
      const title = oldOwnerId !== ownerId ? "Mas’ul xodim o‘zgartirildi" : oldStage !== data.stage ? "Bosqich yangilandi" : "Ma’lumotlar tahrirlandi";
      const text = oldOwnerId !== ownerId ? `Lead ${ownerName}ga biriktirildi.` : oldStage !== data.stage ? `“${stageLabels[oldStage]}”dan “${stageLabels[data.stage]}”ga o‘tkazildi.` : "Lead ma’lumotlari yangilandi.";
      existing.history.unshift({ title, text, actor: Auth.getUser().name, date: new Date().toISOString() });
      if (scheduleChanged) existing.history.unshift({ title: "Qayta aloqa vaqti belgilandi", text: `${formatShortDate(data.callbackDate)}, ${data.callbackTime}.`, actor: Auth.getUser().name, date: new Date().toISOString() });
      await saveData(existing, oldOwnerId !== ownerId ? "owner" : oldStage !== data.stage ? "status" : "edit");
      showToast("Lead ma’lumotlari yangilandi");
    } else {
      await API.createLead({ name: data.name.trim(), phone: data.phone.trim(), source: data.source, service: data.service.trim(), stage: data.stage, ownerId, note: data.note.trim(), callback, intent: data.intent, adName: data.adName.trim(), campaignName: data.campaignName?.trim() || "", adUrl: data.adUrl?.trim() || "" });
      await reloadData();
      showToast(`Yangi lead ${ownerName}ga biriktirildi`);
    }
    closeModal(); render(); return;
  }
  if (form.id === "date-form") {
    if (data.start > data.end) { showToast("Boshlanish sanasi tugash sanasidan keyin bo‘lmasligi kerak", "error"); return; }
    state.dateRange = { start: data.start, end: data.end }; closeModal(); render(); showToast("Hisobot davri yangilandi"); return;
  }
  if (form.id === "operator-form") {
    if (!Auth.can("team:manage")) { denyAccess(); return; }
    await API.createOperator({ name: data.name.trim(), email: data.email.trim(), password: data.password, jobTitle: data.jobTitle, phone: data.phone.trim() });
    await reloadData(); closeModal(); render(); showToast("Yangi operator hisobi yaratildi"); return;
  }
  if (form.id === "operator-edit-form") {
    if (!Auth.can("team:manage")) { denyAccess(); return; }
    await API.updateOperator(Number(form.dataset.id), { name: data.name.trim() });
    await reloadData(); closeModal(); render(); showToast("Xodim ismi saqlandi"); return;
  }
  if (form.id === "company-form") {
    if (!Auth.can("settings:manage")) { denyAccess(); return; }
    settings = { ...settings, company: data.company.trim(), admin: data.admin.trim(), phone: data.phone.trim(), email: data.email.trim(), address: data.address.trim() };
    await saveSettings(); render(); showToast("Kompaniya ma’lumotlari saqlandi");
  }
});
document.addEventListener("dragstart", event => {
  if (event.target.closest("[data-lead-status]")) { event.preventDefault(); return; }
  const card = event.target.closest("[data-lead-drag]");
  if (!card) return;
  suppressLeadCardClick = true;
  const lead = leads.find(item => item.id === Number(card.dataset.leadDrag));
  if (!lead || !Auth.canEditLead(lead)) { event.preventDefault(); denyAccess(); return; }
  draggedLeadId = Number(card.dataset.leadDrag); card.classList.add("dragging"); event.dataTransfer.effectAllowed = "move"; event.dataTransfer.setData("text/plain", String(draggedLeadId));
});
document.addEventListener("dragover", event => {
  const column = event.target.closest("[data-drop-stage]");
  if (!column) return;
  event.preventDefault(); event.dataTransfer.dropEffect = "move";
  document.querySelectorAll(".drag-over").forEach(item => item.classList.remove("drag-over")); column.classList.add("drag-over");
});
document.addEventListener("drop", async event => {
  const column = event.target.closest("[data-drop-stage]");
  if (!column || draggedLeadId === null) return;
  event.preventDefault();
  const lead = leads.find(item => item.id === draggedLeadId);
  const newStage = column.dataset.dropStage;
  if (lead && Auth.canEditLead(lead) && lead.stage !== newStage) {
    draggedLeadId = null;
    document.querySelectorAll(".dragging, .drag-over").forEach(item => item.classList.remove("dragging", "drag-over"));
    await changeLeadStage(lead, newStage);
    return;
  }
  draggedLeadId = null;
});
document.addEventListener("dragend", () => { draggedLeadId = null; document.querySelectorAll(".dragging, .drag-over").forEach(item => item.classList.remove("dragging", "drag-over")); setTimeout(() => { suppressLeadCardClick = false; }, 0); });
document.addEventListener("keydown", event => {
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") { event.preventDefault(); document.getElementById("global-search").focus(); }
  if (["Enter", " "].includes(event.key) && event.target.matches("[data-stat-filter]")) { event.preventDefault(); openStatLeads(event.target.dataset.statFilter); return; }
  if (["Enter", " "].includes(event.key) && event.target.matches("[data-lead-card]")) { event.preventDefault(); openLeadDetail(event.target.dataset.leadCard); return; }
  if (event.key === "Escape") { closeModal(); closeSearch(); document.getElementById("notification-panel").classList.remove("open"); }
});
document.getElementById("global-search").addEventListener("focus", event => { if (event.target.value) globalSearch(event.target.value); });
document.addEventListener("visibilitychange", () => { if (!document.hidden) checkReminders(); });
setInterval(checkReminders, 30000);
function isUserEditing() {
  const active = document.activeElement;
  return Boolean(draggedLeadId || pendingFollowup || pendingAdminUnlockLeadId || (active && ["INPUT", "TEXTAREA", "SELECT"].includes(active.tagName)));
}
setInterval(async () => {
  if (!Auth.getUser() || document.hidden || modalRoot.innerHTML || isUserEditing()) return;
  try { await reloadData(); render(true); } catch (error) { console.error("Ma’lumotlarni yangilashda xato", error); }
}, 20000);
window.addEventListener("unhandledrejection", event => { event.preventDefault(); handleAsyncError(event.reason); });

let sheetsSyncPromise = null;
let lastSheetsErrorCount = -1;
async function syncLeadsFromSheets(force = false) {
  if (sheetsSyncPromise) return sheetsSyncPromise;
  sheetsSyncPromise = (async () => {
    try {
      const result = await API.request(`/api/integrations/sheets/sync${force ? "?force=1" : ""}`, { method: "POST", body: {} });
      if (result.errors && Auth.isAdmin() && result.errors !== lastSheetsErrorCount) {
        const detail = result.errorDetails?.[0]?.message;
        showToast(`Sheets sync: ${result.errors} xato${detail ? `: ${detail}` : ""}`, "error");
      }
      lastSheetsErrorCount = result.errors || 0;
      if (result.imported > 0) {
        await reloadData();
        if (!modalRoot.innerHTML && !isUserEditing()) render(true);
      }
      return result;
    } catch (error) {
      if (Auth.isAdmin() && lastSheetsErrorCount !== -2) {
        lastSheetsErrorCount = -2;
        showToast(error.message || "Sheets sync xatosi", "error");
      }
      return null;
    } finally {
      sheetsSyncPromise = null;
    }
  })();
  return sheetsSyncPromise;
}

async function bootstrapApp() {
  try {
    await API.loadConfig();
    await API.me();
    await reloadData();
    render();
    setTimeout(() => syncLeadsFromSheets(true), 800);
    setInterval(() => syncLeadsFromSheets(false), 5 * 60 * 1000);
  } catch (error) {
    if (error.status === 401) { Auth.clearSession(); leads = []; operators = []; showLogin(); return; }
    mainContent.innerHTML = `<div class="panel empty-state"><strong>Server bilan aloqa yo‘q</strong><p>${escapeHtml(error.message || "Backend ishga tushirilmagan")}</p><button class="btn btn-primary" style="margin-top:15px" data-bootstrap-retry>Qayta urinib ko‘rish</button></div>`;
  } finally {
    setLoading(false);
  }
}
if ("serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("/sw.js").catch(error => console.error("PWA service worker xatosi", error));
  });
}
bootstrapApp();
