(() => {
  const v2 = { view: "main", slot: 1, main: null, board: null, table: null, profile: null, profileTab: "general", loading: false, universities: [], branches: [] };
  const api = window.ForeverAPI;
  const esc = value => escapeHtml(value ?? "");
  const universityStages = ["registration_required", "registered", "documents_sent", "documents_delivered", "interview_scheduled", "waiting_result", "accepted", "rejected"];
  const stageLabels = {
    registration_required: "Registratsiya qilinishi kerak", registered: "Registratsiya qilindi",
    documents_sent: "Hujjatlar jo‘natildi", documents_delivered: "Hujjatlar yetib bordi",
    interview_scheduled: "Suhbat belgilandi", waiting_result: "Natija kutilmoqda",
    accepted: "Qabul qilindi", rejected: "Rad etildi"
  };
  const invoiceStages = ["university_selected", "invoice_pending", "invoice_received", "payment_required", "payment_done", "visa_documents_collecting", "visa_documents_ready", "visa_submitted", "visa_approved", "travel_preparing", "arrived"];
  const invoiceLabels = {
    university_selected: "Universitet tanlandi", invoice_pending: "Invoice kutilmoqda", invoice_received: "Invoice keldi",
    payment_required: "To‘lov qilinishi kerak", payment_done: "To‘lov qilindi", visa_documents_collecting: "Viza hujjatlari tayyorlanmoqda",
    visa_documents_ready: "Viza hujjatlari tayyor", visa_submitted: "Vizaga topshirildi", visa_approved: "Viza chiqdi",
    travel_preparing: "Safarga tayyorlanmoqda", arrived: "Koreyaga yetib bordi"
  };
  const metrics = [
    ["total", "Jami faol o‘quvchilar"], ["newStudents", "Yangi o‘quvchilar"], ["documentsReady", "Hujjatlari tayyor"],
    ["registrationRequired", "Registratsiya qilinishi kerak"], ["todayInterviews", "Bugungi suhbatlar"],
    ["admissionWaiting", "Natija kutilmoqda"], ["accepted", "Qabul qilinganlar"], ["tuitionUnpaid", "Invoice va to‘lov"],
    ["visaInProgress", "Viza jarayonida"], ["overdueTasks", "Kechikkan vazifalar"]
  ];
  const field = (label, value) => `<div class="v2-field"><small>${esc(label)}</small><span>${esc(value || "—")}</span></div>`;
  const dateText = value => value ? String(value).slice(0, 10).split("-").reverse().join(".") : "Muddat belgilanmagan";
  const intakeText = student => [student.intakeSeason, student.intakeYear].filter(Boolean).join(" ") || "—";
  const appsFor = (main, studentId) => main.applications.filter(application => application.studentId === studentId);
  const errorView = error => `<div class="panel empty-state"><strong>Ma’lumotlarni yuklab bo‘lmadi</strong><p>${esc(error?.message || error)}</p><button class="btn btn-primary" data-v2="refresh">Qayta urinish</button></div>`;

  function loadingView() {
    document.getElementById("main-content").innerHTML = `<div class="panel v2-silent-loading" aria-hidden="true"></div>`;
  }

  function statCards(summary) {
    const students = v2.main?.students || [];
    const applications = v2.main?.applications || [];
    const values = {
      ...summary,
      newStudents: students.filter(student => student.documentsStatus !== "ready").length,
      documentsReady: students.filter(student => student.documentsStatus === "ready").length,
      registrationRequired: applications.filter(application => application.pipelineStage === "registration_required").length
    };
    return `<div class="v2-stats">${metrics.map(([key, label]) => `<button class="v2-stat" data-v2="metric" data-metric="${key}"><span>${esc(label)}</span><strong>${values[key] ?? 0}</strong></button>`).join("")}</div>`;
  }

  function applicationIsSent(application) {
    return Boolean(application && (
      application.registrationStatus === "registration_completed" ||
      ["sent", "posted", "delivered"].includes(application.documentSendStatus) ||
      ["registered", "documents_sent", "documents_delivered", "interview_scheduled", "waiting_result", "accepted"].includes(application.pipelineStage)
    ));
  }

  function studentWorkflowStatus(student, applications) {
    if (student.documentsStatus !== "ready") return "";
    const registeredSlots = applications.filter(application => application.registrationStatus === "registration_completed").map(application => application.universitySlot);
    if (registeredSlots.length) return `u${Math.max(...registeredSlots)}_registered`;
    return applications.length ? "registration_required" : "ready";
  }

  function studentCard(student, applications) {
    const options = [["ready", "Hujjati tayyor"], ["registration_required", "Registratsiya qilinishi kerak"], ["u1_registered", "1-chi universitetga qilindi"], ["u2_registered", "2-chi universitetga qilindi"], ["u3_registered", "3-chi universitetga qilindi"]];
    const currentStatus = studentWorkflowStatus(student, applications);
    const slots = [1, 2, 3].map(slot => {
      const sent = applicationIsSent(applications.find(application => application.universitySlot === slot));
      return `<span class="v2-slot-status ${sent ? "sent" : "pending"}"><strong>U${slot}</strong><small>${sent ? "Yuborilgan" : "Yuborilmagan"}</small></span>`;
    }).join("");
    return `<article class="v2-student-card" draggable="true" data-student-drag="${student.id}" data-v2="open-student" data-student-id="${student.id}">
      <div class="v2-card-top"><div><strong>${esc(student.fullName)}</strong><small>${esc(student.phone || "Telefon kiritilmagan")}</small></div><span class="v2-edit">${icon("edit")}</span></div>
      <div class="v2-card-bottom"><select class="v2-doc-select" data-v2-doc-status data-student-id="${student.id}" aria-label="O‘quvchi holati"><option value="" disabled ${currentStatus ? "" : "selected"}>Holatni tanlang</option>${options.map(([value, label]) => `<option value="${value}" ${currentStatus === value ? "selected" : ""}>${label}</option>`).join("")}</select><div class="v2-slots">${slots}</div></div>
    </article>`;
  }

  function notificationCard(notification) {
    return `<article class="v2-notification ${notification.priority}" data-v2="open-notification" data-student-id="${notification.studentId}" data-application-id="${notification.applicationId || ""}">
      <div class="v2-notification-head"><span class="v2-priority-dot"></span><strong>${esc(notification.title)}</strong></div>
      <div class="v2-notification-meta"><span>${esc(notification.universityName || "Umumiy vazifa")}</span><span>${esc(dateText(notification.dueAt))}</span><span>${esc(notification.ownerName || "Mas’ul yo‘q")}</span></div>
      <button class="v2-complete" data-v2="complete-notification" data-notification-id="${notification.id}" title="Bajarilgan deb belgilash">${icon("check")}</button>
    </article>`;
  }

  function invoiceStage(student, applications, finances, visa, departure) {
    if (departure?.arrivedAt || departure?.ticketStatus === "departed") return "arrived";
    if (visa?.status === "approved") return departure?.ticketStatus === "purchased" || departure?.accommodationStatus === "ready" ? "travel_preparing" : "visa_approved";
    if (visa?.status === "rejected") return "visa_submitted";
    if (["submitted", "waiting", "reapplication"].includes(visa?.status)) return "visa_submitted";
    if (visa?.status === "documents_ready") return "visa_documents_ready";
    if (["collecting_documents"].includes(visa?.status)) return "visa_documents_collecting";
    const selected = applications.find(application => application.id === student.selectedApplicationId);
    if (!selected) return "university_selected";
    const tuition = finances.find(finance => finance.applicationId === selected.id && finance.financeType === "tuition");
    if (!tuition) return "invoice_pending";
    if (tuition.status === "university_confirmed" || tuition.status === "paid") return "payment_done";
    if (["payment_pending", "partial"].includes(tuition.status)) return "payment_required";
    if (tuition.status === "invoice_received") return "invoice_received";
    return "invoice_pending";
  }

  function invoiceBoard() {
    const students = v2.main.students.filter(student => student.selectedApplicationId);
    return `<section class="v2-section"><div class="v2-section-head"><h2>Invoice va Viza</h2><span>${students.length} ta o‘quvchi</span></div><div class="v2-kanban v2-invoice-board">${invoiceStages.map(stage => {
      const items = students.filter(student => invoiceStage(student, appsFor(v2.main, student.id), v2.main.finances.filter(finance => finance.studentId === student.id), v2.main.visas.find(visa => visa.studentId === student.id), v2.main.departures.find(departure => departure.studentId === student.id)) === stage);
      return `<section class="v2-kanban-column"><h3>${invoiceLabels[stage]}<span>${items.length}</span></h3><div class="v2-column-scroll">${items.map(student => studentCard(student, appsFor(v2.main, student.id))).join("") || `<div class="v2-empty">Bo‘sh</div>`}</div></section>`;
    }).join("")}</div></section>`;
  }

  function mainView() {
    const main = v2.main;
    const newStudents = main.students.filter(student => student.documentsStatus !== "ready");
    const readyStudents = main.students.filter(student => student.documentsStatus === "ready");
    const actions = `<button class="btn btn-secondary" data-v2="table">Jadval</button>${window.ForeverAuth.isAdmin() ? `<button class="btn btn-secondary" data-v2="import-ready">${icon("download")} Import</button>` : ""}<button class="btn btn-secondary" data-v2="settings">${icon("settings")} Eslatmalar</button><button class="btn btn-secondary" data-v2="sources">${icon("globe")} Sheets manbalari</button><button class="btn btn-primary" data-v2="refresh">${icon("bell")} Yangilash</button>`;
    document.getElementById("main-content").innerHTML = `${pageHead("Faol", "o‘quvchilar", "Student Management Pipeline", actions)}${statCards(main.summary)}
      <div class="v2-main-grid">
        <section class="v2-main-column new" data-student-drop="collecting"><div class="v2-column-title"><h2>Yangi o‘quvchilar</h2><span>${newStudents.length}</span></div><div class="v2-column-scroll">${newStudents.map(student => studentCard(student, appsFor(main, student.id))).join("") || `<div class="v2-empty">Yangi o‘quvchi yo‘q</div>`}</div></section>
        <section class="v2-main-column ready" data-student-drop="ready"><div class="v2-column-title"><h2>Hujjatlari tayyor</h2><span>${readyStudents.length}</span></div><div class="v2-column-scroll">${readyStudents.map(student => studentCard(student, appsFor(main, student.id))).join("") || `<div class="v2-empty">Hujjatlari tayyor o‘quvchi yo‘q</div>`}</div></section>
        <section class="v2-main-column notifications"><div class="v2-column-title"><h2>Bildirishnomalar</h2><span>${main.notifications.length}</span></div><div class="v2-column-scroll">${main.notifications.map(notificationCard).join("") || `<div class="v2-empty">Faol vazifa yo‘q</div>`}</div></section>
        <section class="v2-main-column universities"><div class="v2-column-title"><h2>Universitetlar</h2></div><div class="v2-university-nav">${main.slots.map(slot => `<button data-v2="slot" data-slot="${slot.slot}"><span>${icon("book")}</span><strong>University ${slot.slot}</strong><small>${slot.applications} ariza · ${slot.openNotifications} vazifa</small>${icon("arrow-right")}</button>`).join("")}</div></section>
      </div>
      ${invoiceBoard()}`;
  }

  async function loadMain(silent = false) {
    if (v2.loading && !silent) return;
    v2.loading = true;
    try {
      v2.main = await api.request("/api/student-records/main-board");
      v2.view = "main";
      mainView();
    } catch (error) {
      if (!v2.main && !silent) document.getElementById("main-content").innerHTML = errorView(error);
    } finally {
      v2.loading = false;
    }
  }


  function queryString(values) {
    const params = new URLSearchParams();
    Object.entries(values || {}).forEach(([key, value]) => { if (value !== "" && value != null && value !== "all") params.set(key, value); });
    return params.toString();
  }

  function filterForm(university = false) {
    const filters = v2.filters || {};
    return `<form class="v2-filters" data-form="filters"><input name="q" value="${esc(filters.q)}" placeholder="Ism, telefon yoki universitet"><select name="degree"><option value="">Degree</option>${["Language Course", "Bachelor", "Master", "PhD", "Vocational"].map(value => `<option ${filters.degree === value ? "selected" : ""}>${value}</option>`).join("")}</select><select name="intakeSeason"><option value="">Intake</option>${["Spring", "Fall"].map(value => `<option ${filters.intakeSeason === value ? "selected" : ""}>${value}</option>`).join("")}</select><select name="ownerId"><option value="">Mas’ul xodim</option>${operators.map(operator => `<option value="${operator.id}" ${String(filters.ownerId) === String(operator.id) ? "selected" : ""}>${esc(operator.name)}</option>`).join("")}</select><select name="branchId"><option value="">Filial</option>${v2.branches.map(branch => `<option value="${branch.id}" ${String(filters.branchId) === String(branch.id) ? "selected" : ""}>${esc(branch.name)}</option>`).join("")}</select>${university ? `<select name="stage"><option value="">Kanban status</option>${universityStages.map(stage => `<option value="${stage}" ${filters.stage === stage ? "selected" : ""}>${stageLabels[stage]}</option>`).join("")}</select><input type="date" name="interviewDate" value="${esc(filters.interviewDate)}" title="Suhbat sanasi"><input type="date" name="registrationDeadline" value="${esc(filters.registrationDeadline)}" title="Registratsiya muddati">` : `<select name="overallStage"><option value="">Umumiy status</option>${["contracted", "documents_collecting", "translation_apostille", "university_applications", "accepted", "tuition_fee", "visa_process", "visa_approved", "departed", "unknown"].map(value => `<option ${filters.overallStage === value ? "selected" : ""}>${value}</option>`).join("")}</select><input type="date" name="deadline" value="${esc(filters.deadline)}" title="Deadline">`}<button class="btn btn-secondary" type="submit">${icon("search")} Filtrlash</button><button class="btn btn-secondary" type="button" data-v2="clear-filters">Tozalash</button></form>`;
  }

  function applicationCard(application) {
    return `<article class="v2-application-card" draggable="true" data-application-id="${application.id}" data-student-id="${application.studentId}">
      <div class="v2-card-top"><div><strong>${esc(application.fullName)}</strong><small>${esc(application.studentDegree || "—")} · ${esc(application.intakeSeason || "")} ${esc(application.intakeYear || "")}</small></div><button data-v2="open-application" data-student-id="${application.studentId}" data-application-id="${application.id}" aria-label="Tahrirlash">${icon("edit")}</button></div>
      <div class="v2-application-university">${esc(application.universityName || "Universitet tanlanmagan")}</div>
      <div class="v2-card-grid">${field("Deadline", dateText(application.applicationDeadline))}${field("Mas’ul", application.ownerName)}</div>
      <select class="v2-stage-select" data-v2-stage data-application-id="${application.id}" data-student-id="${application.studentId}" aria-label="Statusni o‘zgartirish">${universityStages.map(stage => `<option value="${stage}" ${application.pipelineStage === stage ? "selected" : ""}>${stageLabels[stage]}</option>`).join("")}</select>
    </article>`;
  }

  function universityView() {
    const board = v2.board;
    const actions = `<button class="btn btn-secondary" data-v2="main">${icon("chevron-left")} Dashboard</button><button class="btn btn-primary" data-v2="refresh">${icon("bell")} Yangilash</button>`;
    const visibleStages = universityStages.filter(stage => board.items.some(item => item.pipelineStage === stage));
    const content = visibleStages.length ? `<div class="v2-kanban v2-university-board">${visibleStages.map(stage => {
      const items = board.items.filter(item => item.pipelineStage === stage);
      return `<section class="v2-kanban-column stage-${stage}" data-drop-stage="${stage}"><h3>${stageLabels[stage]}<span>${items.length}</span></h3><div class="v2-column-scroll">${items.map(applicationCard).join("")}</div></section>`;
    }).join("")}</div>` : `<div class="panel empty-state">Ariza yo‘q</div>`;
    document.getElementById("main-content").innerHTML = `${pageHead(`University ${v2.slot}`, "", `${board.total} ta faol ariza`, actions)}<div class="v2-slot-switch">${[1, 2, 3].map(slot => `<button class="${slot === v2.slot ? "active" : ""}" data-v2="slot" data-slot="${slot}">University ${slot}</button>`).join("")}</div>${filterForm(true)}${content}`;
  }

  async function loadUniversity() {
    if (v2.loading) return;
    v2.loading = true;
    if (!v2.board) loadingView();
    try {
      v2.board = await api.request(`/api/student-records/university-board?${queryString({ ...(v2.filters || {}), slot: v2.slot })}`);
      v2.view = "university";
      universityView();
    } catch (error) {
      if (v2.board) showToast(error.message || "Yangilashda xato", "error");
      else document.getElementById("main-content").innerHTML = errorView(error);
    } finally {
      v2.loading = false;
    }
  }

  function tableView() {
    const items = v2.table?.items || [];
    const actions = `<button class="btn btn-secondary" data-v2="main">${icon("chevron-left")} Dashboard</button><button class="btn btn-primary" data-v2="refresh">${icon("bell")} Yangilash</button>`;
    document.getElementById("main-content").innerHTML = `${pageHead("O‘quvchilar", "jadvali", `${items.length} ta natija`, actions)}${filterForm(false)}<div class="panel v2-table-wrap"><table class="v2-table"><thead><tr><th>Student ID</th><th>Ism-sharif</th><th>Telefon</th><th>Degree</th><th>Intake</th><th>Mas’ul</th><th>Hujjat</th><th>Umumiy status</th><th>U1/U2/U3</th></tr></thead><tbody>${items.map(student => `<tr data-v2="open-student" data-student-id="${student.id}"><td>${esc(student.studentUid)}</td><td><strong>${esc(student.fullName)}</strong></td><td>${esc(student.phone)}</td><td>${esc(student.degree)}</td><td>${esc(intakeText(student))}</td><td>${esc(student.ownerName)}</td><td>${esc(student.documentsStatus)}</td><td>${esc(student.overallStage)}</td><td>${appsFor(v2.main || { applications: [] }, student.id).map(application => `U${application.universitySlot}`).join(" ") || "—"}</td></tr>`).join("") || `<tr><td colspan="9" class="v2-empty">Natija yo‘q</td></tr>`}</tbody></table></div>`;
  }

  async function loadTable() {
    if (v2.loading) return;
    v2.loading = true;
    if (!v2.table) loadingView();
    try {
      const result = await api.request(`/api/student-records?${queryString(v2.filters || {})}`);
      if (!v2.main) v2.main = await api.request("/api/student-records/main-board");
      v2.table = result;
      v2.view = "table";
      tableView();
    } catch (error) {
      if (v2.table) showToast(error.message || "Yangilashda xato", "error");
      else document.getElementById("main-content").innerHTML = errorView(error);
    } finally {
      v2.loading = false;
    }
  }

  function input(name, label, value = "", type = "text", options = null) {
    if (options) return `<label>${esc(label)}<select name="${name}">${options.map(option => `<option value="${esc(option)}" ${String(value) === String(option) ? "selected" : ""}>${esc(option || "Tanlanmagan")}</option>`).join("")}</select></label>`;
    return `<label>${esc(label)}<input name="${name}" type="${type}" value="${esc(value)}"${name === "universityName" ? ` list="v2-universities"` : ""}></label>`;
  }

  function profileTabs() {
    return [["general", "Umumiy"], ["documents", "Hujjatlar"], ["u1", "University 1"], ["u2", "University 2"], ["u3", "University 3"], ["finance", "Invoice"], ["visa", "Viza"], ["tasks", "Vazifalar"], ["history", "Tarix"]];
  }

  function generalTab(profile) {
    const student = profile.student;
    return `<form id="v2-student-form" class="v2-form" data-form="student"><input type="hidden" name="version" value="${student.version}"><div class="v2-form-grid">${input("fullName", "Ism-sharif", student.fullName)}${input("phone", "Telefon", student.phone)}${input("contractNumber", "Shartnoma raqami", student.contractNumber)}${input("contractDate", "Shartnoma sanasi", student.contractDate, "date")}${input("degree", "Degree", student.degree, "text", ["", "Language Course", "Bachelor", "Master", "PhD", "Vocational"])}</div><div class="v2-save-actions"><button class="btn btn-primary" type="button" data-v2="save-student">Saqlash</button><span class="v2-save-status" data-v2-save-status></span></div></form><form class="v2-form v2-task-create" data-form="task"><h3>Vazifa va eslatma</h3><div class="v2-form-grid"><label>Vazifa<input name="title" required maxlength="500" placeholder="Vazifani yozing..."></label><label>Eslatish sanasi va vaqti<input type="datetime-local" name="dueAt" required></label></div><button class="btn btn-primary" type="submit">Vazifani qo‘shish</button></form>`;
  }

  function documentsTab(profile) {
    const statuses = ["unknown", "missing", "incomplete", "in_progress", "ready", "not_required"];
    return `<div class="v2-document-list">${profile.documents.map(document => `<div class="v2-document-row"><div><strong>${esc(document.documentType)}</strong><small>${esc(document.missingReason || "Hujjat holati")}</small></div><select data-v2-document="${document.id}">${statuses.map(status => `<option ${document.status === status ? "selected" : ""}>${status}</option>`).join("")}</select></div>`).join("") || `<div class="v2-empty">Hujjatlar kiritilmagan</div>`}</div><form class="v2-inline-form" data-form="document"><input name="documentType" required placeholder="Hujjat nomi"><select name="status">${statuses.map(status => `<option>${status}</option>`).join("")}</select><input type="date" name="deadline"><button class="btn btn-primary" type="submit">Hujjat qo‘shish</button></form><form class="v2-inline-form" data-form="translation"><select name="translationStatus"><option value="unknown">Tarjima: unknown</option><option value="not_submitted">Tarjima: topshirilmagan</option><option value="submitted">Tarjima: topshirildi</option><option value="in_progress">Tarjima: jarayonda</option><option value="ready">Tarjima: tayyor</option><option value="not_required">Tarjima: talab qilinmaydi</option></select><select name="apostilleStatus"><option value="unknown">Apostil: unknown</option><option value="not_submitted">Apostil: topshirilmagan</option><option value="submitted">Apostil: topshirildi</option><option value="in_progress">Apostil: jarayonda</option><option value="ready">Apostil: tayyor</option><option value="not_required">Apostil: talab qilinmaydi</option></select><button class="btn btn-secondary" type="submit">Tarjima/Apostil saqlash</button></form>`;
  }

  function applicationTab(profile, slot) {
    const application = profile.applications.find(item => item.universitySlot === slot);
    if (!application) return `<div class="v2-empty">University ${slot} arizasi yaratilmagan. Hujjatlar tayyor bo‘lganda avtomatik yaratiladi.</div>`;
    const progress = Math.round(universityStages.indexOf(application.pipelineStage) / (universityStages.length - 1) * 100);
    return `<datalist id="v2-universities">${v2.universities.map(university => `<option value="${esc(university.name)}"></option>`).join("")}</datalist><div class="v2-progress"><span style="width:${progress}%"></span><small>${stageLabels[application.pipelineStage]} · ${progress}%</small></div><form class="v2-form" data-form="application" data-application-id="${application.id}"><input type="hidden" name="version" value="${application.version}"><div class="v2-form-grid">${input("universityName", "Universitet", application.universityName, "text")}${input("degree", "Degree", application.degree)}${input("major", "Major / Yo‘nalish", application.major)}${input("faculty", "Fakultet", application.faculty)}${input("track", "Track", application.track, "text", ["", "English Track", "Korean Track"])}${input("pipelineStage", "Kanban status", application.pipelineStage, "text", universityStages.map(stage => stage))}${input("registrationStartAt", "Registratsiya boshlanishi", application.registrationStartAt, "date")}${input("applicationDeadline", "Registratsiya tugashi", application.applicationDeadline, "date")}${input("registrationSubmittedAt", "Registratsiya qilingan sana", application.registrationSubmittedAt, "date")}${input("registrationStatus", "Registration status", application.registrationStatus, "text", ["unknown", "registration_required", "in_progress", "registration_completed", "problem"])}${input("applicationNumber", "Application number", application.applicationNumber)}${input("applicationFee", "Application fee", application.applicationFee, "number")}${input("documentSendStatus", "Document send", application.documentSendStatus, "text", ["unknown", "not_sent", "ready_to_send", "sent", "delivered", "not_required"])}${input("sentAt", "Jo‘natilgan sana", application.sentAt, "date")}${input("trackingNumber", "Tracking number", application.trackingNumber)}${input("deliveredAt", "Yetib borgan sana", application.deliveredAt, "date")}${input("interviewStatus", "Interview status", application.interviewStatus, "text", ["unknown", "not_scheduled", "scheduled", "completed", "pass", "fail", "not_required"])}${input("interviewAt", "Suhbat sanasi/vaqt", application.interviewAt, "datetime-local")}${input("interviewTimezone", "Vaqt zonasi", application.interviewTimezone, "text", ["Asia/Tashkent", "Asia/Seoul"])}${input("interviewLink", "Interview link", application.interviewLink)}${input("admissionStatus", "Admission result", application.admissionStatus, "text", ["unknown", "waiting", "accepted", "rejected", "cancelled"])}${input("admissionResultAt", "Natija sanasi", application.admissionResultAt, "date")}${input("scholarshipAmount", "Scholarship", application.scholarshipAmount, "number")}${input("scholarshipCurrency", "Valyuta", application.scholarshipCurrency)}${input("contractAmount", "Kontrakt summasi", application.contractAmount, "number")}${input("paymentDueAt", "To‘lov muddati", application.paymentDueAt, "date")}${input("ownerId", "Mas’ul xodim", application.ownerId, "text", ["", ...operators.map(operator => operator.id)])}${input("active", "Ariza faol (1/0)", application.active, "number")}${input("note", "Izoh", application.note)}</div><button class="btn btn-primary" type="submit">Arizani saqlash</button></form><div class="v2-upload"><label>PDF/DOC/DOCX/JPG/PNG/WEBP yuklash<input type="file" data-v2-file data-application-id="${application.id}" accept=".pdf,.doc,.docx,.jpg,.jpeg,.png,.webp"></label></div><div class="v2-file-list">${profile.files.filter(file => file.applicationId === application.id).map(file => `<a href="/api/student-files/${file.id}">${icon("download")} ${esc(file.originalName)}</a>`).join("")}</div><form class="v2-inline-form" data-form="university"><input name="name" placeholder="Yangi universitet nomi"><button class="btn btn-secondary" type="submit">Universitet qo‘shish</button></form>`;
  }

  function financeTab(profile) {
    return `<div class="v2-finance-list">${profile.finances.map(finance => `<div class="v2-finance-row"><strong>${esc(finance.financeType)} · ${esc(finance.status)}</strong><span>${esc(finance.amount)} ${esc(finance.currency)} · Qolgan: ${esc(finance.remainingAmount)}</span><small>Deadline: ${esc(dateText(finance.dueDate))}</small></div>`).join("") || `<div class="v2-empty">Moliyaviy yozuv yo‘q</div>`}</div><form class="v2-form" data-form="finance"><div class="v2-form-grid">${input("financeType", "To‘lov turi", "tuition", "text", ["tuition", "university_contract", "forever_service"])}${input("applicationId", "Application ID", profile.student.selectedApplicationId, "number")}${input("status", "Status", "invoice_pending", "text", ["unknown", "invoice_pending", "invoice_received", "payment_pending", "partial", "paid", "university_confirmed"])}${input("amount", "Summa", "", "number")}${input("currency", "Valyuta", "KRW")}${input("scholarshipAmount", "Scholarship", "", "number")}${input("amountPaid", "To‘langan", "", "number")}${input("dueDate", "To‘lov muddati", "", "date")}${input("paidAt", "To‘lov sanasi", "", "date")}</div><button class="btn btn-primary" type="submit">Moliyaviy yozuv qo‘shish</button></form>`;
  }

  function visaTab(profile) {
    const visa = profile.visa || {};
    const departure = profile.departure || {};
    return `<form class="v2-form" data-form="visa"><div class="v2-form-grid">${input("status", "Viza status", visa.status || "unknown", "text", ["unknown", "collecting_documents", "documents_ready", "ready_to_submit", "submitted", "waiting", "approved", "rejected", "reapplication"])}${input("visaType", "Viza turi", visa.visaType)}${input("submittedAt", "Topshirilgan sana", visa.submittedAt, "date")}${input("expectedResultAt", "Taxminiy natija", visa.expectedResultAt, "date")}${input("resultAt", "Natija sanasi", visa.resultAt, "date")}${input("rejectionReason", "Rad etish sababi", visa.rejectionReason)}${input("ownerId", "Mas’ul xodim", visa.ownerId, "text", ["", ...operators.map(operator => operator.id)])}${input("note", "Izoh", visa.note)}</div><button class="btn btn-primary" type="submit">Viza saqlash</button></form><form class="v2-form" data-form="departure"><h3>Koreyaga jo‘nash</h3><div class="v2-form-grid">${input("ticketStatus", "Aviachipta", departure.ticketStatus || "unknown", "text", ["unknown", "not_purchased", "purchased", "departed"])}${input("accommodationStatus", "Turar joy", departure.accommodationStatus || "unknown", "text", ["unknown", "pending", "ready"])}${input("departureAt", "Jo‘nash sanasi", departure.departureAt, "date")}${input("arrivedAt", "Yetib borgan sana", departure.arrivedAt, "date")}</div><button class="btn btn-secondary" type="submit">Safar ma’lumotini saqlash</button></form>`;
  }

  function tasksTab(profile) {
    return `<div class="v2-task-list">${profile.tasks.map(task => `<div class="v2-task-row"><div><strong>${esc(task.title)}</strong><small>${esc(dateText(task.dueAt))} · ${esc(task.status)}</small></div>${task.status === "pending" ? `<button class="btn btn-secondary" data-v2="complete-task" data-task-id="${task.id}">Bajarildi</button>` : ""}</div>`).join("") || `<div class="v2-empty">Vazifa yo‘q</div>`}</div><form class="v2-inline-form" data-form="task"><input name="title" required placeholder="Keyingi vazifa"><input type="datetime-local" name="dueAt" required><button class="btn btn-primary" type="submit">Vazifa qo‘shish</button></form>`;
  }

  function historyTab(profile) {
    return `<div class="v2-history">${profile.history.map(item => `<div><strong>${esc(item.action)}</strong><p>${esc(item.fieldName)}: ${esc(item.oldValue)} → ${esc(item.newValue)}</p><small>${esc(item.actorName || item.source)} · ${esc(item.createdAt)}</small></div>`).join("") || `<div class="v2-empty">Tarix yo‘q</div>`}</div>`;
  }

  function drawer() {
    const profile = v2.profile;
    const tab = v2.profileTab;
    const content = tab === "general" ? generalTab(profile) : tab === "documents" ? documentsTab(profile) : ["u1", "u2", "u3"].includes(tab) ? applicationTab(profile, Number(tab[1])) : tab === "finance" ? financeTab(profile) : tab === "visa" ? visaTab(profile) : tab === "tasks" ? tasksTab(profile) : historyTab(profile);
    document.querySelector(".v2-overlay")?.remove();
    document.body.insertAdjacentHTML("beforeend", `<div class="v2-overlay"><aside class="v2-drawer"><header><div><strong>${esc(profile.student.fullName)}</strong><small>${esc(profile.student.studentUid)} · ${esc(profile.student.overallStage)}</small></div><button data-v2="close-drawer" aria-label="Yopish">${icon("x")}</button></header><nav>${profileTabs().map(([key, label]) => `<button class="${tab === key ? "active" : ""}" data-v2="profile-tab" data-tab="${key}">${label}</button>`).join("")}</nav><div class="v2-drawer-content">${content}</div></aside></div>`);
  }

  async function openStudent(studentId, tab = "general", applicationId = null) {
    try {
      v2.profile = await api.request(`/api/student-records/${studentId}`);
      if (applicationId) {
        const application = v2.profile.applications.find(item => item.id === applicationId);
        if (application) tab = `u${application.universitySlot}`;
      }
      v2.profileTab = tab;
      drawer();
    } catch (error) {
      showToast(error.message, "error");
    }
  }

  function formValues(form) {
    const values = Object.fromEntries(new FormData(form).entries());
    ["version", "intakeYear", "ownerId", "branchId", "selectedApplicationId", "applicationId", "active", "applicationFee", "contractAmount", "scholarshipAmount"].forEach(key => {
      if (key in values) values[key] = values[key] === "" ? null : Number(values[key]);
    });
    ["amount", "amountPaid"].forEach(key => { if (key in values) values[key] = values[key] === "" ? null : Number(values[key]); });
    return values;
  }

  async function saveStudentForm() {
    const form = document.getElementById("v2-student-form");
    if (!form || !v2.profile) return;
    const status = form.querySelector("[data-v2-save-status]");
    const button = form.querySelector('[data-v2="save-student"]');
    button.disabled = true;
    status.classList.remove("error");
    status.textContent = "Saqlanmoqda...";
    try {
      const values = formValues(form);
      const latest = await api.request(`/api/student-records/${v2.profile.student.id}`);
      values.version = latest.student.version;
      const saved = await api.request(`/api/student-records/${v2.profile.student.id}`, { method: "PATCH", body: values });
      v2.profile.student = saved.student;
      form.elements.version.value = saved.student.version;
      status.textContent = "Saqlandi";
      showToast("Ma’lumotlar saqlandi");
    } catch (error) {
      status.classList.add("error");
      status.textContent = error.message || "Saqlashda xato";
      showToast(error.message || "Saqlashda xato", "error");
    } finally {
      button.disabled = false;
    }
  }

  async function refreshProfile() {
    if (v2.profile) await openStudent(v2.profile.student.id, v2.profileTab);
  }

  async function openSettings() {
    try {
      const settings = await api.request("/api/student-records/notification-settings");
      openModal(`${modalHeader("Eslatma sozlamalari", "7, 3, 1 kun va belgilangan kun")}<form class="modal-body v2-form" data-form="settings"><label>Eslatma kunlari<small>0–30 orasidagi sonlar, vergul bilan</small><input name="days" value="${settings.days.join(",")}" required></label><button class="btn btn-primary" type="submit">Saqlash</button></form>`);
    } catch (error) { showToast(error.message, "error"); }
  }

  document.addEventListener("click", async event => {
    const trigger = event.target.closest("[data-v2]");
    if (!trigger || event.target.closest("select")) return;
    const action = trigger.dataset.v2;
    if (action === "main") { v2.view = "main"; await loadMain(); return; }
    if (action === "sources") { v2.view = "sources"; if (!state.studentsData && !state.studentsLoading) await loadStudents(); renderStudentSources(); return; }
    if (action === "table") { v2.view = "table"; await loadTable(); return; }
    if (action === "slot") { v2.slot = Number(trigger.dataset.slot); v2.filters = {}; await loadUniversity(); return; }
    if (action === "refresh") {
      if (v2.view === "university") await loadUniversity();
      else if (v2.view === "table") await loadTable();
      else if (v2.view === "sources") await loadStudents(true);
      else await loadMain();
      return;
    }
    if (action === "settings") { await openSettings(); return; }
    if (action === "save-student") { await saveStudentForm(); return; }
    if (action === "import-ready") {
      if (!window.confirm("Faqat joriy Google Sheets’dagi konfliktsiz yozuvlar import qilinsinmi? Qolgan yozuvlar review holatida qoladi.")) return;
      try {
        const result = await api.request("/api/student-records/import-ready", { method: "POST", body: {} });
        showToast(`Import: ${result.import.studentsCreated} ta student, ${result.import.reviewRows} ta review`);
        await loadMain();
      } catch (error) { showToast(error.message, "error"); }
      return;
    }
    if (action === "clear-filters") { v2.filters = {}; v2.view === "university" ? await loadUniversity() : await loadTable(); return; }
    if (action === "metric") {
      const metric = trigger.dataset.metric;
      v2.filters = metric === "newStudents" ? { documentsStatus: "not_ready" } : metric === "documentsReady" ? { documentsStatus: "ready" } : metric === "registrationRequired" ? { pipelineStage: "registration_required" } : { metric };
      await loadTable();
      return;
    }
    if (action === "open-student") { await openStudent(Number(trigger.dataset.studentId)); return; }
    if (action === "open-application" || action === "open-notification") { event.stopPropagation(); await openStudent(Number(trigger.dataset.studentId), "general", Number(trigger.dataset.applicationId) || null); return; }
    if (action === "complete-notification") {
      event.stopPropagation();
      try { await api.request(`/api/student-records/notifications/${trigger.dataset.notificationId}/complete`, { method: "POST", body: {} }); showToast("Bildirishnoma bajarildi"); await loadMain(); } catch (error) { showToast(error.message, "error"); }
      return;
    }
    if (action === "complete-task") {
      try { await api.request(`/api/student-records/${v2.profile.student.id}/tasks/${trigger.dataset.taskId}`, { method: "PATCH", body: { status: "done" } }); showToast("Vazifa bajarildi"); await refreshProfile(); } catch (error) { showToast(error.message, "error"); }
      return;
    }
    if (action === "profile-tab") { v2.profileTab = trigger.dataset.tab; drawer(); return; }
    if (action === "close-drawer") { trigger.closest(".v2-overlay")?.remove(); return; }
  });

  document.addEventListener("change", async event => {
    if (event.target.matches("[data-v2-doc-status]")) {
      try {
        await api.request(`/api/student-records/${event.target.dataset.studentId}/workflow`, { method: "PATCH", body: { status: event.target.value } });
        showToast("O‘quvchi holati yangilandi");
        await loadMain(true);
      } catch (error) { showToast(error.message, "error"); }
      return;
    }
    if (event.target.matches("[data-v2-stage]")) {
      const select = event.target;
      try {
        await api.request(`/api/student-records/${select.dataset.studentId}/applications/${select.dataset.applicationId}`, { method: "PATCH", body: { pipelineStage: select.value } });
        showToast("Universitet statusi yangilandi");
        await loadUniversity();
      } catch (error) { showToast(error.message, "error"); }
      return;
    }
    if (event.target.matches("[data-v2-document]")) {
      try {
        await api.request(`/api/student-records/${v2.profile.student.id}/sections/documents/${event.target.dataset.v2Document}`, { method: "PATCH", body: { status: event.target.value } });
        showToast("Hujjat holati saqlandi");
        await refreshProfile();
      } catch (error) { showToast(error.message, "error"); }
      return;
    }
    if (event.target.matches("[data-v2-file]")) {
      const file = event.target.files[0];
      if (!file) return;
      try {
        const applicationId = event.target.dataset.applicationId;
        await api.request(`/api/student-records/${v2.profile.student.id}/files?filename=${encodeURIComponent(file.name)}&category=application&applicationId=${applicationId}`, { method: "POST", body: file, headers: { "Content-Type": file.type } });
        showToast("Fayl yuklandi");
        await refreshProfile();
      } catch (error) { showToast(error.message, "error"); }
    }
  });

  document.addEventListener("submit", async event => {
    const form = event.target.closest("form[data-form]");
    if (!form) return;
    event.preventDefault();
    const kind = form.dataset.form;
    const values = formValues(form);
    try {
      if (kind === "filters") {
        v2.filters = values;
        v2.view === "university" ? await loadUniversity() : await loadTable();
        return;
      }
      if (kind === "student") {
        await saveStudentForm();
        return;
      } else if (kind === "application") {
        await api.request(`/api/student-records/${v2.profile.student.id}/applications/${form.dataset.applicationId}`, { method: "PATCH", body: values });
      } else if (kind === "document") {
        await api.request(`/api/student-records/${v2.profile.student.id}/sections/documents`, { method: "POST", body: values });
      } else if (kind === "translation") {
        await api.request(`/api/student-records/${v2.profile.student.id}/sections/translation`, { method: "POST", body: values });
      } else if (kind === "finance") {
        await api.request(`/api/student-records/${v2.profile.student.id}/sections/finances`, { method: "POST", body: values });
      } else if (kind === "visa") {
        await api.request(`/api/student-records/${v2.profile.student.id}/sections/visa`, { method: "POST", body: values });
      } else if (kind === "departure") {
        await api.request(`/api/student-records/${v2.profile.student.id}/sections/departure`, { method: "POST", body: values });
      } else if (kind === "task") {
        await api.request(`/api/student-records/${v2.profile.student.id}/tasks`, { method: "POST", body: values });
      } else if (kind === "university") {
        await api.request("/api/student-records/universities", { method: "POST", body: values });
        v2.universities = (await api.request("/api/student-records/universities")).items;
      } else if (kind === "branch") {
        await api.request("/api/student-records/branches", { method: "POST", body: values });
        v2.branches = (await api.request("/api/student-records/branches")).items;
      } else if (kind === "settings") {
        const days = String(values.days).split(",").map(value => Number(value.trim())).filter(value => Number.isInteger(value));
        await api.request("/api/student-records/notification-settings", { method: "PUT", body: { days } });
        closeModal();
        showToast("Eslatmalar saqlandi");
        return;
      }
      showToast(kind === "task" ? "Vazifa eslatma bilan qo‘shildi" : "Ma’lumotlar saqlandi");
      if (kind === "task") await loadMain(true);
      await refreshProfile();
    } catch (error) {
      showToast(error.message || "Saqlashda xato", "error");
    }
  });

  let draggedApplication = null;
  let draggedStudentId = null;
  document.addEventListener("dragstart", event => {
    if (event.target.closest("select,button")) { event.preventDefault(); return; }
    const studentCardElement = event.target.closest("[data-student-drag]");
    if (studentCardElement) {
      draggedStudentId = Number(studentCardElement.dataset.studentDrag);
      event.dataTransfer.effectAllowed = "move";
      return;
    }
    const card = event.target.closest(".v2-application-card");
    if (!card) return;
    draggedApplication = { id: Number(card.dataset.applicationId), studentId: Number(card.dataset.studentId) };
    event.dataTransfer.effectAllowed = "move";
  });
  document.addEventListener("dragover", event => {
    if (event.target.closest(".v2-kanban-column[data-drop-stage], [data-student-drop]")) event.preventDefault();
  });
  document.addEventListener("drop", async event => {
    const studentColumn = event.target.closest("[data-student-drop]");
    if (studentColumn && draggedStudentId) {
      event.preventDefault();
      try {
        await api.request(`/api/student-records/${draggedStudentId}`, { method: "PATCH", body: { documentsStatus: studentColumn.dataset.studentDrop } });
        showToast("O‘quvchi holati yangilandi");
        await loadMain(true);
      } catch (error) { showToast(error.message, "error"); }
      draggedStudentId = null;
      return;
    }
    const column = event.target.closest(".v2-kanban-column[data-drop-stage]");
    if (!column || !draggedApplication) return;
    event.preventDefault();
    try {
      await api.request(`/api/student-records/${draggedApplication.studentId}/applications/${draggedApplication.id}`, { method: "PATCH", body: { pipelineStage: column.dataset.dropStage } });
      showToast("Universitet statusi yangilandi");
      await loadUniversity();
    } catch (error) { showToast(error.message, "error"); }
    draggedApplication = null;
  });
  document.addEventListener("dragend", () => { draggedApplication = null; draggedStudentId = null; });

  async function ensureCatalogs() {
    if (!api.user || v2.universities.length || v2.branches.length) return;
    try {
      const [universities, branches] = await Promise.all([api.request("/api/student-records/universities"), api.request("/api/student-records/branches")]);
      v2.universities = universities.items;
      v2.branches = branches.items;
    } catch { /* Formlar bo‘sh katalog bilan ham ishlaydi. */ }
  }

  window.StudentV2 = {
    state: v2,
    render: (background = false) => {
      ensureCatalogs();
      if (background) {
        if (v2.view === "sources") return;
        if (v2.view === "university" && v2.board) return;
        if (v2.view === "table" && v2.table) return;
        if (v2.view === "main" && v2.main) return;
      }
      if (v2.view === "sources") return renderStudentSources();
      if (v2.view === "university") return loadUniversity();
      if (v2.view === "table") return loadTable();
      if (v2.main) { mainView(); return; }
      return loadMain();
    }
  };
  setInterval(() => {
    if (!api.user) return;
    if (v2.view === "main") loadMain(true);
    else if (v2.view === "sources") loadStudents(false);
  }, 5 * 60 * 1000);
})();
