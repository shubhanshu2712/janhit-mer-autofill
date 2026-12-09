const state = {
  lang: localStorage.getItem("mer_lang") || "both",
  font: localStorage.getItem("mer_font") || "md",
  batchId: "batch_" + Math.random().toString(36).slice(2, 10),
  uploadedFiles: [],
  checklistSummary: null,
  pendingUploadSlot: "other_document",
  verification: null,
  profileId: "",
  claim: null,
  catalog: null,
  sessionId: "",
  eventSource: null,
  camStream: null,
  camCaptureId: "",
  camEnhanceMode: "color_scan",
  qrPollTimer: null,
};

const BILL_CATEGORIES = [
  "Diagnostics Charges",
  "Medicine Charges",
  "Doctor Consultation Charges",
  "Room Charges",
  "Surgery Charges",
  "Dialysis Charges",
  "Oncotherapy Charges",
  "Physiotherapy Charges",
  "Implant Charges",
  "Administrative Charges",
  "Miscellaneous Charges",
];

const DOC_SLOTS = [
  { key: "forwarding_letter_pdf", slot: "forwarding_letter", en: "Forwarding Letter (Page 1)", hi: "अग्रसारण पत्र (पेज 1)" },
  { key: "prescription_pdf", slot: "prescription", en: "Doctor's Prescription / OPD Slip (Page 1)", hi: "डॉक्टर का पर्चा (पेज 1)" },
  { key: "appendix_a_pdf", slot: "appendix_a", en: "Appendix-A (Page 3 - Dependent)", hi: "परिशिष्ट-क (पेज 3 - आश्रित)" },
  { key: "appendix_c_pdf", slot: "appendix_c", en: "Appendix-C (Page 3 - Mandatory)", hi: "परिशिष्ट-ग (पेज 3 - अनिवार्य)" },
  { key: "certificate_a_pdf", slot: "certificate_a", en: "Certificate-A (Page 3 - OPD)", hi: "प्रमाण पत्र-क (पेज 3 - OPD)" },
  { key: "certificate_b_pdf", slot: "certificate_b", en: "Certificate-B (Page 3 - IPD)", hi: "प्रमाण पत्र-ख (पेज 3 - IPD)" },
  { key: "format_4_pdf", slot: "format_4", en: "Format-4 (Page 3 - Essentiality)", hi: "प्रारूप-4 (पेज 3 - अपरिहार्यता)" },
  { key: "format_1_pdf", slot: "format_1", en: "Format-1 (Page 3 - Within UP)", hi: "प्रारूप-1 (पेज 3 - प्रदेश के भीतर)" },
  { key: "format_2_pdf", slot: "format_2", en: "Format-2 (Page 3 - Outside UP)", hi: "प्रारूप-2 (पेज 3 - प्रदेश के बाहर)" },
  { key: "intimation_30_days_pdf", slot: "intimation_30_days", en: "30-Day Intimation Letter (Page 2)", hi: "30 दिन सूचना पत्र (पेज 2)" },
  { key: "discharge_or_death_pdf", slot: "discharge_or_death", en: "IPD Discharge / Death Cert (Page 2)", hi: "डिस्चार्ज स्लिप / मृत्यु प्रमाण पत्र (पेज 2)" },
  { key: "dependency_affidavit_pdf", slot: "dependency_affidavit", en: "Dependency Affidavit (Page 1/3)", hi: "आश्रित शपथ पत्र (पेज 1/3)" },
  { key: "referral_letter_pdf", slot: "referral_letter", en: "Referral Letter (Page 1)", hi: "रेफरल पत्र (पेज 1)" },
  { key: "advance_sanction_pdf", slot: "advance_sanction", en: "Advance Sanction Order (Page 2)", hi: "अग्रिम स्वीकृति आदेश (पेज 2)" },
  { key: "insurance_settlement_pdf", slot: "insurance_settlement", en: "Insurance Settlement Letter (Page 2)", hi: "बीमा क्लेम पत्र (पेज 2)" },
  { key: "condonation_90_days_pdf", slot: "condonation_90_days", en: "90-Day Delay Condonation (Page 2)", hi: "विलम्ब माफ़ी प्रार्थना पत्र (पेज 2)" },
];

const ALL_UPLOAD_SLOTS = [
  { slot: "identity_or_ppo_doc", en: "PPO / ID Card", hi: "पीपीओ / पहचान पत्र" },
  { slot: "prescription", en: "Doctor Prescription / OPD Slip", hi: "डॉक्टर का पर्चा" },
  { slot: "bill_attachment", en: "Medical / Lab Bill", hi: "दवा / जांच बिल" },
  { slot: "forwarding_letter", en: "Forwarding Letter", hi: "अग्रसारण पत्र" },
  { slot: "appendix_a", en: "Appendix-A (Dependent)", hi: "परिशिष्ट-क" },
  { slot: "appendix_c", en: "Appendix-C (Application Form)", hi: "परिशिष्ट-ग" },
  { slot: "certificate_a", en: "Certificate-A (OPD)", hi: "प्रमाण पत्र-क (OPD)" },
  { slot: "certificate_b", en: "Certificate-B (IPD)", hi: "प्रमाण पत्र-ख (IPD)" },
  { slot: "discharge_or_death", en: "IPD Discharge / Death Cert", hi: "डिस्चार्ज / मृत्यु प्रमाण पत्र" },
  { slot: "format_4", en: "Format-4 (Essentiality)", hi: "प्रारूप-4" },
  { slot: "format_1", en: "Format-1 (Within UP)", hi: "प्रारूप-1 (प्रदेश के भीतर)" },
  { slot: "format_2", en: "Format-2 (Outside UP)", hi: "प्रारूप-2 (प्रदेश के बाहर)" },
  { slot: "declaration_letter", en: "Declaration Letter", hi: "घोषणा पत्र" },
  { slot: "intimation_30_days", en: "30-Day Intimation Copy", hi: "30 दिन सूचना प्रति" },
  { slot: "dependency_affidavit", en: "Dependency Affidavit", hi: "आश्रित शपथ पत्र" },
  { slot: "disability_certificate", en: "Disability Certificate", hi: "दिव्यांग प्रमाण पत्र" },
  { slot: "referral_letter", en: "Referral Letter", hi: "रेफरल पत्र" },
  { slot: "advance_sanction", en: "Advance Sanction", hi: "अग्रिम स्वीकृति" },
  { slot: "insurance_settlement", en: "Insurance Settlement", hi: "बीमा पत्र" },
  { slot: "condonation_90_days", en: "90-Day Condonation", hi: "विलम्ब माफ़ी पत्र" },
  { slot: "other_document", en: "Other / Unsorted Document", hi: "अन्य / बिना छँटा कागज़" },
];

const $ = (id) => document.getElementById(id);

function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function t(en, hi) {
  if (state.lang === "en") return en;
  if (state.lang === "hi") return hi;
  return `${en} / ${hi}`;
}

function applyLanguage(lang) {
  state.lang = lang;
  localStorage.setItem("mer_lang", lang);
  document.querySelectorAll("[data-lang]").forEach((b) => {
    b.classList.toggle("active", b.dataset.lang === lang);
  });
  document.querySelectorAll(".bi").forEach((el) => {
    const en = el.getAttribute("data-en") || "";
    const hi = el.getAttribute("data-hi") || "";
    if (!en && !hi) return;
    if (lang === "en") el.textContent = en;
    else if (lang === "hi") el.textContent = hi || en;
    else el.textContent = hi && en ? `${en} / ${hi}` : en || hi;
  });
  if (state.checklistSummary) renderChecklist(state.checklistSummary);
  if (state.uploadedFiles.length) renderUploadedFiles();
  if (state.verification) renderDataVerification(state.verification);
}

function applyFontSize(sz) {
  state.font = sz;
  localStorage.setItem("mer_font", sz);
  document.body.classList.remove("font-sm", "font-md", "font-lg");
  document.body.classList.add(`font-${sz}`);
  document.querySelectorAll("[data-font]").forEach((b) => {
    b.classList.toggle("active", b.dataset.font === sz);
  });
}

function speakGuide(enText, hiText) {
  if (!("speechSynthesis" in window)) return;
  window.speechSynthesis.cancel();
  const text = state.lang === "en" ? enText : hiText;
  const utter = new SpeechSynthesisUtterance(text);
  utter.lang = state.lang === "en" ? "en-IN" : "hi-IN";
  utter.rate = 0.92;
  window.speechSynthesis.speak(utter);
}

function showStep(stepNum) {
  document.querySelectorAll(".step-pill").forEach((b) => {
    b.classList.toggle("active", b.dataset.step === String(stepNum));
  });
  document.querySelectorAll(".step-panel").forEach((p, idx) => {
    p.classList.toggle("active", idx + 1 === Number(stepNum));
  });
}

function showTab(tabName) {
  document.querySelectorAll(".tab-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.tab === tabName);
  });
  document.querySelectorAll(".tab-panel").forEach((p) => {
    p.classList.toggle("active", p.id === `tab-${tabName}`);
  });
}

async function apiJson(url, opts = {}) {
  const res = await fetch(url, opts);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || `Request failed (${res.status})`);
  }
  return data;
}

function getScenario() {
  return {
    treatment_type: $("sc_treatment_type").value,
    reimbursement_for: $("sc_reimbursement_for").value,
    location_of_treatment: $("sc_location_of_treatment").value,
    has_forwarding_letter: $("sc_has_forwarding_letter").value,
  };
}

async function init() {
  applyLanguage(state.lang);
  applyFontSize(state.font);

  document.querySelectorAll("[data-lang]").forEach((b) =>
    b.addEventListener("click", () => applyLanguage(b.dataset.lang))
  );
  document.querySelectorAll("[data-font]").forEach((b) =>
    b.addEventListener("click", () => applyFontSize(b.dataset.font))
  );
  document.querySelectorAll(".step-pill").forEach((b) =>
    b.addEventListener("click", () => showStep(b.dataset.step))
  );
  document.querySelectorAll(".tab-btn").forEach((b) =>
    b.addEventListener("click", () => showTab(b.dataset.tab))
  );

  await Promise.all([loadCatalog(), refreshSettings(), refreshProfiles(), refreshChecklistStatus()]);
  setupDropZone();
  bindEvents();
}

async function loadCatalog() {
  const cat = await apiJson("/api/catalog");
  state.catalog = cat;

  const tplUl = $("templateList");
  tplUl.innerHTML = "";
  Object.values(cat.templates || {}).forEach((tpl) => {
    const li = document.createElement("li");
    li.innerHTML = `<span>${escapeHtml(tpl.label)}</span><a href="${escapeHtml(tpl.url)}" target="_blank" rel="noopener">⬇ Download PDF</a>`;
    tplUl.appendChild(li);
  });

  const paySel = $("f_pay_matrix");
  cat.pay_matrices.forEach((m) => paySel.add(new Option(m, m)));

  const relSel = $("f_relation_with_employee");
  cat.relations.forEach((r) => relSel.add(new Option(r, r)));

  const dl = $("diseaseCatalogList");
  cat.diseases.forEach((d) => {
    const opt = document.createElement("option");
    opt.value = d;
    dl.appendChild(opt);
  });
}

async function refreshSettings() {
  const s = await apiJson("/api/settings");
  $("apiKeyNotice").classList.toggle("hidden", s.has_gemini_api_key);
  $("apiKeyStatusBadge").textContent = s.has_gemini_api_key
    ? `(Saved: ${s.gemini_api_key_masked})`
    : "(Not set / अभी सेट नहीं)";
  $("s_gemini_model").value = s.gemini_model || "gemini-3.5-flash-lite";
  $("s_janhit_mobile").value = s.janhit_mobile || "";
  if (s.janhit_mobile && !$("f_portal_mobile").value) {
    $("f_portal_mobile").value = s.janhit_mobile;
  }
}

async function refreshProfiles() {
  const data = await apiJson("/api/profiles");
  const sel = $("profileSelect");
  sel.innerHTML = `<option value="">-- Load Saved Form / पुराना फॉर्म --</option>`;
  (data.profiles || []).forEach((p) => {
    const label = `${p.employee_name || p.profile_name} (${p.patient_name || "Draft"} - ${p.bill_count} bills)`;
    sel.add(new Option(label, p.profile_id));
  });
}

// ---------- MANDATORY CHECKLIST & GATING ----------
async function refreshChecklistStatus() {
  const summary = await apiJson("/api/checklist/status", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      batch_id: state.batchId,
      scenario: getScenario(),
      files: state.uploadedFiles,
    }),
  });
  state.checklistSummary = summary;
  renderChecklist(summary);
}

function renderChecklist(summary) {
  const done = summary.completed_mandatory_count || 0;
  const total = summary.total_mandatory_count || 0;
  const pct = total > 0 ? Math.round((done / total) * 100) : 0;

  $("mandatoryProgressPill").textContent = t(
    `${done} / ${total} Mandatory Completed`,
    `${total} में से ${done} ज़रूरी कागज़ पूरे`
  );
  $("mandatoryProgressBar").style.width = `${pct}%`;

  const grid = $("mandatoryChecklist");
  grid.innerHTML = "";

  (summary.items || []).forEach((item) => {
    const row = document.createElement("div");
    const rowCls = item.completed ? "completed" : item.required ? "missing-req" : "";
    row.className = `chk-row ${rowCls}`;

    const badgeCls = item.completed ? "done" : item.required ? "pending" : "optional";
    const badgeTxt = item.completed
      ? t("✅ Completed", "✅ पूरा हो गया")
      : item.required
      ? t("⬜ Mandatory — Pending", "⬜ ज़रूरी — बाकी है")
      : t("Optional", "वैकल्पिक");

    const chipsHtml = (item.uploaded_files || [])
      .map(
        (f) =>
          `<span class="chk-file-chip">📄 ${escapeHtml(f.original_filename)} <button type="button" data-del-doc="${escapeHtml(f.doc_id)}" title="Remove">✕</button></span>`
      )
      .join("");

    const tplLink = item.template_url
      ? ` <a href="${escapeHtml(item.template_url)}" target="_blank" rel="noopener" class="small">⬇ ${escapeHtml(t("Blank Form", "खाली फॉर्म"))}</a>`
      : "";

    row.innerHTML = `
      <div class="chk-title-wrap">
        <span class="chk-status-badge ${badgeCls}">${escapeHtml(badgeTxt)}</span>${tplLink}
        <div><strong>${escapeHtml(state.lang === "hi" ? item.hi : state.lang === "en" ? item.en : `${item.en} / ${item.hi}`)}</strong></div>
        <div class="chk-files">${chipsHtml}</div>
      </div>
      <div class="chk-actions">
        <button type="button" class="btn btn-primary btn-row-cam">📷 ${escapeHtml(t("Photo", "फोटो"))}</button>
        <button type="button" class="btn btn-secondary btn-row-file">📁 ${escapeHtml(t("Upload", "अपलोड"))}</button>
      </div>
    `;

    row.querySelector(".btn-row-cam").onclick = () => openCameraModal(item.slot);
    row.querySelector(".btn-row-file").onclick = () => {
      state.pendingUploadSlot = item.slot;
      $("slotFileInput").value = "";
      $("slotFileInput").click();
    };
    row.querySelectorAll("[data-del-doc]").forEach((delBtn) => {
      delBtn.onclick = async () => {
        const res = await apiJson(
          `/api/batch/${encodeURIComponent(state.batchId)}/files/${encodeURIComponent(delBtn.dataset.delDoc)}`,
          { method: "DELETE" }
        );
        state.uploadedFiles = res.files || [];
        renderUploadedFiles();
        await refreshChecklistStatus();
      };
    });

    grid.appendChild(row);
  });

  const gate = $("mandatoryGateBanner");
  if (summary.all_mandatory_completed) {
    gate.className = "alert alert-ok";
    gate.innerHTML = `<strong>✅ ${escapeHtml(t("All mandatory papers uploaded! Now click the green button below to read and verify your details.", "सभी ज़रूरी कागज़ पूरे हो गए! अब नीचे हरा बटन दबाकर जानकारी पढ़ें और जांचें।"))}</strong>`;
    $("btnExtract").disabled = false;
  } else {
    const missingNames = (summary.missing_mandatory || [])
      .map((m) => (state.lang === "hi" ? m.hi : m.en))
      .join(", ");
    gate.className = "alert alert-warn";
    gate.innerHTML = `<strong>⏳ ${escapeHtml(t(`Waiting for ${summary.missing_mandatory.length} mandatory paper(s):`, `कृपया पहले बाकी ${summary.missing_mandatory.length} ज़रूरी कागज़ जोड़ें:`))}</strong> ${escapeHtml(missingNames)}`;
    $("btnExtract").disabled = true;
  }
}

function setupDropZone() {
  const dz = $("dropZone");
  const fi = $("fileInput");
  $("btnBrowseFiles").addEventListener("click", () => fi.click());
  fi.addEventListener("change", (e) => handleFilesUpload(e.target.files, "other_document", false));

  $("slotFileInput").addEventListener("change", (e) => {
    handleFilesUpload(e.target.files, state.pendingUploadSlot || "other_document", true);
  });

  dz.addEventListener("dragover", (e) => {
    e.preventDefault();
    dz.classList.add("dragover");
  });
  dz.addEventListener("dragleave", () => dz.classList.remove("dragover"));
  dz.addEventListener("drop", (e) => {
    e.preventDefault();
    dz.classList.remove("dragover");
    if (e.dataTransfer?.files?.length) handleFilesUpload(e.dataTransfer.files, "other_document", false);
  });
}

async function handleFilesUpload(fileList, slot = "other_document", slotLocked = false) {
  if (!fileList || fileList.length === 0) return;
  const fd = new FormData();
  fd.append("batch_id", state.batchId);
  fd.append("slot", slot);
  fd.append("slot_locked", String(slotLocked));
  for (const f of fileList) fd.append("files", f);

  $("extractStatus").textContent = t(`Uploading ${fileList.length} file(s)...`, `${fileList.length} फाइलें अपलोड हो रही हैं...`);
  try {
    const res = await apiJson("/api/upload", { method: "POST", body: fd });
    state.batchId = res.batch_id;
    state.uploadedFiles = res.files || [];
    renderUploadedFiles();
    await refreshChecklistStatus();

    const isBulkUpload = slot === "other_document" && !slotLocked;
    if (isBulkUpload && $("chkAutoSegregate")?.checked) {
      await runBulkSegregation();
    } else {
      $("extractStatus").textContent = t("Uploaded & marked completed!", "अपलोड हो गया और पूरा मार्क हुआ!");
    }
  } catch (err) {
    $("extractStatus").textContent = `Error: ${err.message}`;
  }
}

async function runBulkSegregation() {
  const statusEl = $("bulkSegregateStatus");
  const btn = $("btnSegregateBulk");
  const unsorted = state.uploadedFiles.filter((f) => f.slot === "other_document" && !f.slot_locked);
  if (!unsorted.length) {
    if (statusEl) {
      statusEl.className = "alert alert-info";
      statusEl.classList.remove("hidden");
      statusEl.textContent = t(
        "No unsorted bulk files to classify — every uploaded file is already assigned.",
        "छांटने के लिए कोई नई फाइल नहीं है — सभी फाइलें पहले से श्रेणी में लगी हैं।"
      );
    }
    return;
  }

  if (btn) btn.disabled = true;
  if (statusEl) {
    statusEl.className = "alert alert-info";
    statusEl.classList.remove("hidden");
    statusEl.textContent = t(
      `Inspecting ${unsorted.length} bulk file(s) & marking mandatory documents Completed...`,
      `${unsorted.length} फाइलों की जांच कर ज़रूरी कागज़ों को 'पूरा हो गया' मार्क किया जा रहा है...`
    );
  }
  $("extractStatus").textContent = statusEl ? statusEl.textContent : "";

  try {
    const res = await apiJson("/api/checklist/segregate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        batch_id: state.batchId,
        scenario: getScenario(),
        use_ai: true,
        files: state.uploadedFiles,
      }),
    });
    state.uploadedFiles = res.files || [];
    renderUploadedFiles();
    if (res.checklist) {
      state.checklistSummary = res.checklist;
      renderChecklist(res.checklist);
    } else {
      await refreshChecklistStatus();
    }

    const chk = state.checklistSummary || {};
    const done = chk.completed_mandatory_count || 0;
    const total = chk.total_mandatory_count || 0;
    const warns = res.multi_doc_warnings || [];
    if (statusEl) {
      statusEl.className = chk.all_mandatory_completed ? "alert alert-ok" : "alert alert-warn";
      statusEl.classList.remove("hidden");
      const warnHtml = warns.length
        ? `<ul style="margin:6px 0 0;padding-left:20px;">${warns.map((w) => `<li>${escapeHtml(w)}</li>`).join("")}</ul>`
        : "";
      statusEl.innerHTML =
        `<strong>🔍 ${escapeHtml(
          t(
            `Sorted ${res.segregated_count} bulk file(s) (${res.method === "gemini_ai" ? "AI Vision" : "Filename Match"}). Mandatory checklist: ${done} / ${total} Completed.`,
            `${res.segregated_count} फाइलें अपने-आप छांटी गईं। ज़रूरी सूची: ${total} में से ${done} पूरे हुए।`
          )
        )}</strong>` +
        (chk.all_mandatory_completed
          ? `<div class="small">${escapeHtml(t("All mandatory papers found! You can now click 'Read All Papers & Verify Data'.", "सभी ज़रूरी कागज़ मिल गए! अब नीचे हरा बटन दबाकर आगे बढ़ें।"))}</div>`
          : `<div class="small">${escapeHtml(t("Please upload or tag the remaining pending mandatory paper(s) above before processing.", "आगे बढ़ने से पहले ऊपर बाकी बचे ज़रूरी कागज़ जोड़ें या नीचे सही श्रेणी चुनें।"))}</div>`) +
        warnHtml;
    }
    $("extractStatus").textContent = t(
      `Segregated ${res.segregated_count} doc(s) — ${done}/${total} mandatory completed.`,
      `${res.segregated_count} कागज़ छांटे गए — ${done}/${total} ज़रूरी पूरे।`
    );
  } catch (err) {
    if (statusEl) {
      statusEl.className = "alert alert-bad";
      statusEl.classList.remove("hidden");
      statusEl.textContent = `Segregation error: ${err.message}`;
    }
    $("extractStatus").textContent = `Error: ${err.message}`;
  } finally {
    if (btn) btn.disabled = false;
  }
}

function renderUploadedFiles() {
  const ul = $("uploadedFileList");
  ul.innerHTML = "";
  state.uploadedFiles.forEach((f) => {
    const li = document.createElement("li");
    li.style.gap = "8px";
    li.style.flexWrap = "wrap";
    const kb = Math.round((f.file_size_bytes || 0) / 1024);
    const label = f.custom_name ? `${f.custom_name} (${f.original_filename})` : f.original_filename;

    const infoSpan = document.createElement("span");
    infoSpan.style.flex = "1 1 260px";
    infoSpan.innerHTML = `📄 ${escapeHtml(label)} <em class="muted">(${kb} KB)</em>`;

    const ctrlWrap = document.createElement("div");
    ctrlWrap.style.display = "flex";
    ctrlWrap.style.gap = "8px";
    ctrlWrap.style.alignItems = "center";

    const slotSel = document.createElement("select");
    slotSel.style.maxWidth = "260px";
    ALL_UPLOAD_SLOTS.forEach((opt) => {
      slotSel.add(new Option(t(opt.en, opt.hi), opt.slot, false, f.slot === opt.slot));
    });
    slotSel.onchange = async () => {
      try {
        const res = await apiJson(
          `/api/batch/${encodeURIComponent(state.batchId)}/files/${encodeURIComponent(f.doc_id)}/slot`,
          {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ slot: slotSel.value, scenario: getScenario() }),
          }
        );
        state.uploadedFiles = res.files || [];
        renderUploadedFiles();
        if (res.checklist) {
          state.checklistSummary = res.checklist;
          renderChecklist(res.checklist);
        } else {
          await refreshChecklistStatus();
        }
      } catch (err) {
        alert("Could not update slot: " + err.message);
      }
    };

    const rm = document.createElement("button");
    rm.type = "button";
    rm.className = "btn btn-secondary";
    rm.textContent = t("Remove", "हटाएं");
    rm.onclick = async () => {
      const res = await apiJson(`/api/batch/${encodeURIComponent(state.batchId)}/files/${encodeURIComponent(f.doc_id)}`, {
        method: "DELETE",
      });
      state.uploadedFiles = res.files || [];
      renderUploadedFiles();
      await refreshChecklistStatus();
    };

    ctrlWrap.appendChild(slotSel);
    ctrlWrap.appendChild(rm);
    li.appendChild(infoSpan);
    li.appendChild(ctrlWrap);
    ul.appendChild(li);
  });
}

// ---------- CAMERA CAPTURE & CLARITY CHECK ----------
async function openCameraModal(presetSlot = "prescription") {
  if (presetSlot) $("camDocSlot").value = presetSlot;
  $("cameraModal").classList.remove("hidden");
  $("camStageCapture").classList.remove("hidden");
  $("camStageReview").classList.add("hidden");
  $("camFallbackMsg").classList.add("hidden");

  if (navigator.mediaDevices && navigator.mediaDevices.getUserMedia) {
    try {
      state.camStream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: { ideal: "environment" }, width: { ideal: 1920 }, height: { ideal: 1080 } },
        audio: false,
      });
      $("camVideo").srcObject = state.camStream;
      $("camVideo").classList.remove("hidden");
      $("btnSnapWebcam").classList.remove("hidden");
      return;
    } catch (_) {}
  }
  $("camVideo").classList.add("hidden");
  $("btnSnapWebcam").classList.add("hidden");
  $("camFallbackMsg").textContent = t(
    "Live camera preview unavailable here. Tap 'Use Device Camera App' below to take a photo directly.",
    "लाइव कैमरा यहां उपलब्ध नहीं है। फोटो लेने के लिए नीचे 'डिवाइस कैमरा खोलें' बटन दबाएं।"
  );
  $("camFallbackMsg").classList.remove("hidden");
}

function closeCameraModal() {
  if (state.camStream) {
    state.camStream.getTracks().forEach((tr) => tr.stop());
    state.camStream = null;
  }
  $("cameraModal").classList.add("hidden");
}

async function analyzeCapturedBlob(blob, filename = "camera_capture.jpg") {
  $("camClarityBanner").className = "alert alert-info";
  $("camClarityBanner").textContent = t("Checking photo clarity...", "फोटो की सफ़ाई जांची जा रही है...");
  $("camStageCapture").classList.add("hidden");
  $("camStageReview").classList.remove("hidden");

  const fd = new FormData();
  fd.append("file", blob, filename);
  fd.append("batch_id", state.batchId);
  fd.append("enhance_mode", state.camEnhanceMode);
  fd.append("use_ai_check", "true");

  try {
    const res = await apiJson("/api/camera/analyze", { method: "POST", body: fd });
    state.batchId = res.batch_id;
    state.camCaptureId = res.capture_id;
    $("camPreviewImg").src = `${res.preview_url}&t=${Date.now()}`;

    const c = res.clarity;
    const banner = $("camClarityBanner");
    if (c.is_clear) {
      banner.className = "alert alert-ok";
      banner.innerHTML =
        `<strong>✅ ${escapeHtml(t("Photo is Clear & Readable!", "फोटो बिल्कुल साफ़ और पढ़ने योग्य है!"))}</strong>` +
        (c.ai_summary_en ? `<div class="small" style="margin-top:6px;">${escapeHtml(c.ai_summary_en)}<br>${escapeHtml(c.ai_summary_hi)}</div>` : "");
    } else {
      banner.className = "alert alert-bad";
      const listHtml = (c.issues || [])
        .map((i) => `<li>${escapeHtml(state.lang === "hi" ? i.hi : state.lang === "en" ? i.en : `${i.en} / ${i.hi}`)}</li>`)
        .join("");
      const aiHtml = c.ai_summary_en
        ? `<li>${escapeHtml(state.lang === "hi" ? c.ai_summary_hi : state.lang === "en" ? c.ai_summary_en : `${c.ai_summary_en} / ${c.ai_summary_hi}`)}</li>`
        : "";
      banner.innerHTML =
        `<strong>⚠️ ${escapeHtml(t("Photo is not clear — Retake Recommended", "फोटो साफ़ नहीं है — कृपया दोबारा लें"))}</strong>` +
        `<ul>${listHtml}${aiHtml}</ul>`;
    }

    const slotSel = $("camDocSlot");
    $("camDocName").value = slotSel.options[slotSel.selectedIndex].text.split("/")[0].trim();
  } catch (err) {
    $("camClarityBanner").className = "alert alert-bad";
    $("camClarityBanner").textContent = `Error: ${err.message}`;
  }
}

async function togglePhoneQrDrawer() {
  const drawer = $("phoneQrDrawer");
  const isHidden = drawer.classList.contains("hidden");
  if (!isHidden) {
    drawer.classList.add("hidden");
    if (state.qrPollTimer) clearInterval(state.qrPollTimer);
    return;
  }

  const info = await apiJson(`/api/network-info?batch_id=${encodeURIComponent(state.batchId)}`);
  $("qrSvgWrap").innerHTML = info.qr_svg;
  $("phoneUrlText").textContent = info.phone_url;
  drawer.classList.remove("hidden");

  if (state.qrPollTimer) clearInterval(state.qrPollTimer);
  state.qrPollTimer = setInterval(async () => {
    try {
      const data = await apiJson(`/api/batch/${encodeURIComponent(state.batchId)}/files`);
      const incoming = data.files || [];
      if (incoming.length !== state.uploadedFiles.length) {
        state.uploadedFiles = incoming;
        renderUploadedFiles();
        await refreshChecklistStatus();
      }
    } catch (_) {}
  }, 2500);
}

// ---------- DATA VERIFICATION & MISSING MANUAL INPUTS ----------
function renderDataVerification(v) {
  state.verification = v;
  document.querySelectorAll(".field-missing").forEach((el) => el.classList.remove("field-missing"));

  const card = $("dataVerifyCard");
  card.classList.remove("hidden");

  if (v.is_complete) {
    card.className = "card alert-ok";
    card.innerHTML = `
      <div class="card-header-row" style="margin-bottom:0;">
        <div>
          <strong>✅ ${escapeHtml(t("All Required Data Verified from Documents & Inputs!", "सभी ज़रूरी जानकारी कागज़ों से मिल गई और सत्यापित है!"))}</strong>
          <div class="small">${escapeHtml(t(`${v.verified_count} / ${v.total_required} required fields verified.`, `${v.total_required} में से ${v.verified_count} ज़रूरी जानकारी पूरी हैं।`))}</div>
        </div>
        <button id="btnReverifyClaim" type="button" class="btn btn-secondary">${escapeHtml(t("Re-Check", "दोबारा जांचें"))}</button>
      </div>
    `;
    $("btnReverifyClaim").onclick = verifyClaimLive;
    return;
  }

  card.className = "card alert-warn";
  const missingHtml = (v.missing_fields || [])
    .map((m) => {
      const targetEl = $(m.field_id);
      if (targetEl) targetEl.classList.add("field-missing");
      const currentVal = targetEl ? targetEl.value : "";
      const lbl = state.lang === "hi" ? m.hi : state.lang === "en" ? m.en : `${m.en} / ${m.hi}`;
      return `
        <label>${escapeHtml(lbl)} *
          <input type="${escapeHtml(m.input_type || "text")}" data-sync-field="${escapeHtml(m.field_id)}" value="${escapeHtml(currentVal)}" placeholder="${escapeHtml(m.placeholder || "")}" />
        </label>
      `;
    })
    .join("");

  const billIssuesHtml = (v.bill_issues || []).length
    ? `<ul style="margin:10px 0 0;">${v.bill_issues.map((b) => `<li>${escapeHtml(b)}</li>`).join("")}</ul>`
    : "";

  card.innerHTML = `
    <div class="card-header-row">
      <div>
        <strong>⚠️ ${escapeHtml(t("Some Details Could Not Be Read — Please Enter Manually Below", "कुछ जानकारी कागज़ों में नहीं मिली — कृपया नीचे हाथ से भरें"))}</strong>
        <div class="small">${escapeHtml(t(`${v.verified_count} / ${v.total_required} required details found. Fill the missing items below:`, `${v.total_required} में से ${v.verified_count} जानकारी मिलीं। कृपया बाकी नीचे भरें:`))}</div>
      </div>
      <button id="btnVerifyAndSave" type="button" class="btn btn-primary">${escapeHtml(t("✅ Save & Verify Details", "✅ सहेजें और जांचें"))}</button>
    </div>
    <div class="missing-grid">${missingHtml}</div>
    ${billIssuesHtml}
  `;

  card.querySelectorAll("[data-sync-field]").forEach((inp) => {
    inp.addEventListener("input", () => {
      const target = $(inp.dataset.syncField);
      if (target) target.value = inp.value;
    });
  });
  $("btnVerifyAndSave").onclick = verifyClaimLive;
}

async function verifyClaimLive() {
  const claim = readClaimFromForm();
  const res = await apiJson("/api/verify-claim", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(claim),
  });
  renderDataVerification(res);
  return res;
}

// ---------- CLAIM FORM STATE ----------
function populateFormFromClaim(claim) {
  state.claim = claim;
  const emp = claim.employee;
  const post = claim.employer;
  const pat = claim.patient;
  const trt = claim.treatment;
  const p2 = claim.page2;

  $("f_applicant_category").value = emp.applicant_category || "Pensioner";
  $("f_retired_before_2016").value = emp.retired_before_2016 || "No";
  $("f_ehrms_code").value = emp.ehrms_code || "";
  $("f_department_name").value = emp.department_name || "";
  $("f_directorate_name").value = emp.directorate_name || "";
  $("f_has_forwarding_letter").value = emp.has_forwarding_letter || "Yes";

  $("f_ppo_or_id_no").value = emp.ppo_or_id_no || "";
  $("f_full_name").value = emp.full_name || "";
  $("f_father_or_husband_name").value = emp.father_or_husband_name || "";
  $("f_designation").value = emp.designation || "";
  $("f_basic_salary_or_pension").value = emp.basic_salary_or_pension || "";
  $("f_dob").value = emp.dob || "";
  $("f_gender").value = emp.gender || "Male";
  $("f_marital_status").value = emp.marital_status || "Married";
  $("f_mobile_no").value = emp.mobile_no || "";
  $("f_email").value = emp.email || "";
  $("f_state").value = emp.state || "Uttar Pradesh";
  $("f_district").value = emp.district || "";
  $("f_address").value = emp.address || "";
  $("f_pincode").value = emp.pincode || "";
  $("f_pay_matrix").value = emp.pay_matrix || "";
  $("f_joining_or_retirement_date").value = emp.joining_or_retirement_date || "";

  $("f_office_type").value = post.office_type || "HQ";
  $("f_office_name").value = post.office_name || "";
  $("f_hod_or_superintendent_name").value = post.hod_or_superintendent_name || "";
  $("f_hod_or_superintendent_designation").value = post.hod_or_superintendent_designation || "";
  $("f_posting_address").value = post.address || "";
  $("f_posting_state").value = post.state || "Uttar Pradesh";
  $("f_posting_district").value = post.district || "";
  $("f_posting_pincode").value = post.pincode || "";

  $("f_reimbursement_for").value = pat.reimbursement_for || "Self";
  $("f_relation_with_employee").value = pat.relation_with_employee || "Self";
  $("f_patient_name").value = pat.patient_name || "";
  $("f_patient_age").value = pat.patient_age || "";
  $("f_patient_gender").value = pat.patient_gender || "Male";
  $("f_patient_monthly_income").value = pat.patient_monthly_income || "0";
  $("f_residing_with_employee").value = pat.residing_with_employee || "Yes";
  $("f_is_referred").value = pat.is_referred || "No";

  $("f_location_of_treatment").value = trt.location_of_treatment || "Within UP";
  $("f_hospital_type").value = trt.hospital_type || "Pvt.";
  $("f_treating_state").value = trt.state || "Uttar Pradesh";
  $("f_treating_district").value = trt.district || "";
  $("f_hospital_name").value = trt.hospital_name || "";
  $("f_hospital_address").value = trt.hospital_address || "";
  $("f_hospital_pincode").value = trt.hospital_pincode || "";
  $("f_diseases").value = (trt.diseases || []).join(", ");
  $("f_treatment_description").value = trt.treatment_description || "";
  $("f_doctor_name").value = trt.doctor_name || "";
  $("f_treatment_type").value = trt.treatment_type || "For OPD Treatment";
  $("f_treatment_from_date").value = trt.treatment_from_date || "";
  $("f_treatment_to_date").value = trt.treatment_to_date || "";

  $("f_advance_taken").value = p2.advance_taken || "No";
  $("f_advance_amount").value = p2.advance_amount || "0";
  $("f_advance_sanction_no").value = p2.advance_sanction_no || "";
  $("f_advance_sanction_date").value = p2.advance_sanction_date || "";
  $("f_insurance_claimed").value = p2.insurance_claimed || "No";
  $("f_insurance_company_name").value = p2.insurance_company_name || "";
  $("f_insurance_claimed_amount").value = p2.insurance_claimed_amount || "0";
  $("f_nodal_forwarded_to").value = p2.nodal_forwarded_to || "CMO";
  $("f_intimated_within_30_days").value = p2.intimated_within_30_days || "Yes";
  $("f_submitted_within_90_days").value = p2.submitted_within_90_days || "Yes";

  if (claim.portal_auth?.mobile) $("f_portal_mobile").value = claim.portal_auth.mobile;
  else if (emp.mobile_no && !$("f_portal_mobile").value) $("f_portal_mobile").value = emp.mobile_no;

  renderWarnings(claim.extraction_warnings || []);
  renderBillsTable(p2.bills || []);
  renderDocSlots();
}

function readClaimFromForm() {
  const c = structuredClone(state.claim || {});
  c.employee = {
    applicant_category: $("f_applicant_category").value,
    retired_before_2016: $("f_retired_before_2016").value,
    ehrms_code: $("f_ehrms_code").value.trim(),
    department_name: $("f_department_name").value.trim(),
    directorate_name: $("f_directorate_name").value.trim(),
    has_forwarding_letter: $("f_has_forwarding_letter").value,
    ppo_or_id_no: $("f_ppo_or_id_no").value.trim(),
    full_name: $("f_full_name").value.trim(),
    father_or_husband_name: $("f_father_or_husband_name").value.trim(),
    designation: $("f_designation").value.trim(),
    basic_salary_or_pension: $("f_basic_salary_or_pension").value.trim(),
    dob: $("f_dob").value.trim(),
    gender: $("f_gender").value,
    marital_status: $("f_marital_status").value,
    mobile_no: $("f_mobile_no").value.trim(),
    email: $("f_email").value.trim(),
    state: $("f_state").value.trim(),
    district: $("f_district").value.trim(),
    address: $("f_address").value.trim(),
    pincode: $("f_pincode").value.trim(),
    pay_matrix: $("f_pay_matrix").value,
    joining_or_retirement_date: $("f_joining_or_retirement_date").value.trim(),
  };
  c.employer = {
    office_type: $("f_office_type").value,
    office_name: $("f_office_name").value.trim(),
    hod_or_superintendent_name: $("f_hod_or_superintendent_name").value.trim(),
    hod_or_superintendent_designation: $("f_hod_or_superintendent_designation").value.trim(),
    address: $("f_posting_address").value.trim(),
    state: $("f_posting_state").value.trim(),
    district: $("f_posting_district").value.trim(),
    pincode: $("f_posting_pincode").value.trim(),
  };
  c.patient = {
    ...(c.patient || {}),
    reimbursement_for: $("f_reimbursement_for").value,
    relation_with_employee: $("f_relation_with_employee").value,
    patient_name: $("f_patient_name").value.trim(),
    patient_age: $("f_patient_age").value.trim(),
    patient_gender: $("f_patient_gender").value,
    patient_monthly_income: $("f_patient_monthly_income").value.trim() || "0",
    residing_with_employee: $("f_residing_with_employee").value,
    is_referred: $("f_is_referred").value,
  };
  c.treatment = {
    ...(c.treatment || {}),
    location_of_treatment: $("f_location_of_treatment").value,
    hospital_type: $("f_hospital_type").value,
    state: $("f_treating_state").value.trim(),
    district: $("f_treating_district").value.trim(),
    hospital_name: $("f_hospital_name").value.trim(),
    hospital_address: $("f_hospital_address").value.trim(),
    hospital_pincode: $("f_hospital_pincode").value.trim(),
    diseases: $("f_diseases").value.split(",").map((s) => s.trim()).filter(Boolean),
    treatment_description: $("f_treatment_description").value.trim(),
    doctor_name: $("f_doctor_name").value.trim(),
    treatment_from_date: $("f_treatment_from_date").value.trim(),
    treatment_to_date: $("f_treatment_to_date").value.trim(),
    treatment_type: $("f_treatment_type").value,
  };
  c.page2 = {
    ...(c.page2 || {}),
    advance_taken: $("f_advance_taken").value,
    advance_amount: $("f_advance_amount").value || "0",
    advance_sanction_no: $("f_advance_sanction_no").value.trim(),
    advance_sanction_date: $("f_advance_sanction_date").value.trim(),
    insurance_claimed: $("f_insurance_claimed").value,
    insurance_company_name: $("f_insurance_company_name").value.trim(),
    insurance_claimed_amount: $("f_insurance_claimed_amount").value || "0",
    nodal_forwarded_to: $("f_nodal_forwarded_to").value,
    intimated_within_30_days: $("f_intimated_within_30_days").value,
    submitted_within_90_days: $("f_submitted_within_90_days").value,
    bills: c.page2?.bills || [],
  };
  c.documents = c.documents || {};
  c.uploaded_files = c.uploaded_files || [];
  c.extraction_warnings = c.extraction_warnings || [];
  c.portal_auth = {
    mobile: $("f_portal_mobile").value.trim(),
    password: $("f_portal_password").value,
    ehrms_code: c.employee.ehrms_code,
  };
  state.claim = c;
  return c;
}

function renderWarnings(warnings) {
  const banner = $("warningsBanner");
  if (!warnings.length) {
    banner.classList.add("hidden");
    banner.innerHTML = "";
    return;
  }
  banner.classList.remove("hidden");
  banner.innerHTML =
    `<strong>📝 ${escapeHtml(t("Notes from Document Check:", "कागज़ जांच की टिप्पणियाँ:"))}</strong><ul>` +
    warnings.map((w) => `<li>${escapeHtml(w)}</li>`).join("") +
    `</ul>`;
}

function renderBillsTable(bills) {
  const tbody = $("billsTableBody");
  tbody.innerHTML = "";

  bills.forEach((b, idx) => {
    const tr = document.createElement("tr");
    const catOpts = BILL_CATEGORIES.map(
      (c) => `<option value="${c}" ${b.category === c ? "selected" : ""}>${c}</option>`
    ).join("");
    const fileLabel = b.attachment_path ? b.attachment_path.split(/[/\\]/).pop() : t("None", "कोई नहीं");

    tr.innerHTML = `
      <td><select data-bill-field="category">${catOpts}</select></td>
      <td><input type="text" data-bill-field="sub_category" value="${escapeHtml(b.sub_category || "")}" /></td>
      <td><input type="number" min="1" style="width:72px" data-bill-field="items_count" value="${Number(b.items_count || 1)}" /></td>
      <td><input type="number" step="0.01" style="width:105px" data-bill-field="amount" value="${Number(b.amount || 0)}" /></td>
      <td><input type="text" data-bill-field="bill_no" value="${escapeHtml(b.bill_no || "")}" /></td>
      <td><input type="text" placeholder="dd/mm/yyyy" data-bill-field="bill_date" value="${escapeHtml(b.bill_date || "")}" /></td>
      <td><span class="small muted">${escapeHtml(fileLabel)}</span><input type="file" class="bill-file-input" accept=".pdf,.png,.jpg,.jpeg,.webp" /></td>
      <td><button type="button" class="btn btn-danger btn-rm-bill">✕</button></td>
    `;

    tr.querySelectorAll("[data-bill-field]").forEach((el) => {
      el.addEventListener("change", () => {
        const f = el.dataset.billField;
        bills[idx][f] = f === "amount" ? parseFloat(el.value || "0") : f === "items_count" ? parseInt(el.value || "1", 10) : el.value;
        updateBillTotal(bills);
      });
    });

    tr.querySelector(".bill-file-input").addEventListener("change", async (e) => {
      const f = e.target.files?.[0];
      if (!f) return;
      const fd = new FormData();
      fd.append("file", f);
      fd.append("slot", "bill_attachment");
      fd.append("batch_id", state.batchId || "manual");
      const up = await apiJson("/api/upload-slot", { method: "POST", body: fd });
      bills[idx].attachment_path = up.prepared_pdf_path;
      renderBillsTable(bills);
    });

    tr.querySelector(".btn-rm-bill").addEventListener("click", () => {
      bills.splice(idx, 1);
      renderBillsTable(bills);
    });

    tbody.appendChild(tr);
  });

  updateBillTotal(bills);
}

function updateBillTotal(bills) {
  const total = bills.reduce((sum, b) => sum + Number(b.amount || 0), 0);
  $("billTotalBadge").textContent = `\u20B9${total.toFixed(2)}`;
}

function renderDocSlots() {
  const grid = $("docSlotsGrid");
  grid.innerHTML = "";
  const docs = state.claim?.documents || {};

  DOC_SLOTS.forEach((slotDef) => {
    const val = docs[slotDef.key] || "";
    const card = document.createElement("div");
    card.className = "slot-card";
    const fname = val ? val.split(/[/\\]/).pop() : t("Not attached", "संलग्न नहीं है");
    card.innerHTML = `
      <strong>${escapeHtml(t(slotDef.en, slotDef.hi))}</strong>
      <div class="slot-file-pill">${val ? "✅ " : ""}${escapeHtml(fname)}</div>
      <input type="file" accept=".pdf,.png,.jpg,.jpeg,.webp" />
    `;
    card.querySelector("input[type='file']").addEventListener("change", async (e) => {
      const f = e.target.files?.[0];
      if (!f) return;
      const fd = new FormData();
      fd.append("file", f);
      fd.append("slot", slotDef.slot);
      fd.append("batch_id", state.batchId || "manual");
      const up = await apiJson("/api/upload-slot", { method: "POST", body: fd });
      if (!state.claim) state.claim = { documents: {}, page2: { bills: [] } };
      state.claim.documents[slotDef.key] = up.prepared_pdf_path;
      renderDocSlots();
    });
    grid.appendChild(card);
  });

  const otherList = docs.other_documents || [];
  const otherCard = document.createElement("div");
  otherCard.className = "slot-card";
  otherCard.innerHTML = `
    <strong>${escapeHtml(t("Other Documents (Declaration / Affidavit)", "अन्य कागज़ (घोषणा पत्र / शपथ पत्र)"))}</strong>
    <div class="slot-file-pill">${
      otherList.length
        ? otherList.map((o) => escapeHtml(`✅ ${o.name}: ${(o.pdf_path || "").split(/[/\\]/).pop()}`)).join("<br>")
        : escapeHtml(t("None attached", "कोई संलग्न नहीं"))
    }</div>
    <input type="text" class="other-doc-name" placeholder="Document name / कागज़ का नाम" />
    <input type="file" class="other-doc-file" accept=".pdf,.png,.jpg,.jpeg,.webp" />
  `;
  otherCard.querySelector(".other-doc-file").addEventListener("change", async (e) => {
    const f = e.target.files?.[0];
    if (!f) return;
    const docName = otherCard.querySelector(".other-doc-name").value.trim() || "Declaration letter";
    const fd = new FormData();
    fd.append("file", f);
    fd.append("slot", "other_document");
    fd.append("batch_id", state.batchId || "manual");
    const up = await apiJson("/api/upload-slot", { method: "POST", body: fd });
    if (!state.claim) state.claim = { documents: {}, page2: { bills: [] } };
    state.claim.documents.other_documents = state.claim.documents.other_documents || [];
    state.claim.documents.other_documents.push({ name: docName, pdf_path: up.prepared_pdf_path });
    renderDocSlots();
  });
  grid.appendChild(otherCard);
}

function bindEvents() {
  $("btnListenStep1").onclick = () =>
    speakGuide(
      "Step 1: Choose your claim type, then upload or capture photos of every mandatory paper listed. Each paper turns green Completed once uploaded. When all mandatory papers are complete, click Read All Papers.",
      "चरण 1: अपने आवेदन का प्रकार चुनें और सूची में दिए गए सभी ज़रूरी कागज़ जोड़ें। हर कागज़ अपलोड होते ही हरा हो जाएगा। सभी ज़रूरी कागज़ पूरे होने पर नीचे हरा बटन दबाएं।"
    );

  $("btnListenStep3").onclick = () =>
    speakGuide(
      "Step 3: Click the green Open Govt Website button. A Chrome window will open. Type the letters shown in the image and click Login. The computer will fill all pages and wait for you to press Submit.",
      "चरण 3: नीचे हरा बटन दबाएं। सरकारी वेबसाइट खुलेगी। वहां दिखने वाला कैप्चा कोड भरकर लॉगिन करें। कंप्यूटर पूरा फॉर्म भरकर रुक जाएगा ताकि आप जांचकर सबमिट कर सकें।"
    );

  ["sc_treatment_type", "sc_reimbursement_for", "sc_location_of_treatment", "sc_has_forwarding_letter"].forEach(
    (id) => $(id).addEventListener("change", refreshChecklistStatus)
  );
  if ($("btnSegregateBulk")) $("btnSegregateBulk").addEventListener("click", runBulkSegregation);

  $("btnCloseCameraModal").onclick = closeCameraModal;
  $("btnShowPhoneQR").onclick = togglePhoneQrDrawer;

  $("btnUseNativeCamera").onclick = () => $("nativeCamInput").click();
  $("nativeCamInput").onchange = (e) => {
    const f = e.target.files?.[0];
    if (f) analyzeCapturedBlob(f, f.name || "phone_photo.jpg");
  };

  $("btnSnapWebcam").onclick = () => {
    const vid = $("camVideo");
    if (!vid.videoWidth) return;
    const canvas = document.createElement("canvas");
    canvas.width = vid.videoWidth;
    canvas.height = vid.videoHeight;
    canvas.getContext("2d").drawImage(vid, 0, 0);
    canvas.toBlob((blob) => {
      if (blob) analyzeCapturedBlob(blob, "webcam_doc.jpg");
    }, "image/jpeg", 0.94);
  };

  document.querySelectorAll("#cameraModal .mode-btn").forEach((btn) => {
    btn.onclick = async () => {
      document.querySelectorAll("#cameraModal .mode-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      state.camEnhanceMode = btn.dataset.mode;
      if (!state.camCaptureId) return;
      const res = await apiJson("/api/camera/reprocess", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          batch_id: state.batchId,
          capture_id: state.camCaptureId,
          enhance_mode: state.camEnhanceMode,
        }),
      });
      $("camPreviewImg").src = `${res.preview_url}&t=${Date.now()}`;
    };
  });

  $("btnRetakeCam").onclick = () => {
    $("camStageReview").classList.add("hidden");
    $("camStageCapture").classList.remove("hidden");
  };

  $("btnAcceptCamPdf").onclick = async () => {
    if (!state.camCaptureId) return;
    $("btnAcceptCamPdf").disabled = true;
    try {
      const res = await apiJson("/api/camera/accept", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          batch_id: state.batchId,
          capture_id: state.camCaptureId,
          document_name: $("camDocName").value.trim() || "Scanned Document",
          enhance_mode: state.camEnhanceMode,
          slot: $("camDocSlot").value,
        }),
      });
      state.uploadedFiles = res.files || [];
      renderUploadedFiles();
      await refreshChecklistStatus();
      closeCameraModal();
      $("extractStatus").textContent = t(
        "Photo checked, converted to clean PDF & marked completed!",
        "फोटो की जांच हो गई, साफ PDF बन गई और 'पूरा हो गया' मार्क हो गया!"
      );
    } catch (err) {
      alert("Error: " + err.message);
    } finally {
      $("btnAcceptCamPdf").disabled = false;
    }
  };

  $("btnExtract").addEventListener("click", async () => {
    if (!state.checklistSummary?.all_mandatory_completed) {
      alert(t("Please upload all mandatory papers first.", "कृपया पहले सभी ज़रूरी कागज़ अपलोड करें।"));
      return;
    }
    $("btnExtract").disabled = true;
    $("extractStatus").textContent = t(
      "Reading your documents & verifying details...",
      "कागज़ पढ़े जा रहे हैं और जानकारी जांची जा रही है..."
    );
    try {
      const res = await apiJson("/api/extract", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          batch_id: state.batchId,
          files: state.uploadedFiles,
          scenario: getScenario(),
          enforce_mandatory: true,
        }),
      });
      state.profileId = res.profile_id;
      populateFormFromClaim(res.claim);
      if (res.verification) renderDataVerification(res.verification);
      await refreshProfiles();
      $("profileSelect").value = res.profile_id;
      $("extractStatus").textContent = t("Done!", "पूरा हुआ!");
      showStep(2);
    } catch (err) {
      $("extractStatus").textContent = `Error: ${err.message}`;
    } finally {
      $("btnExtract").disabled = !state.checklistSummary?.all_mandatory_completed;
    }
  });

  $("btnBlankForm").addEventListener("click", async () => {
    const res = await apiJson("/api/profiles/blank", { method: "POST" });
    state.profileId = res.profile_id;
    populateFormFromClaim(res.claim);
    await verifyClaimLive();
    await refreshProfiles();
    $("profileSelect").value = res.profile_id;
    showStep(2);
  });

  $("profileSelect").addEventListener("change", async (e) => {
    const pid = e.target.value;
    if (!pid) return;
    const res = await apiJson(`/api/profiles/${encodeURIComponent(pid)}`);
    state.profileId = res.profile_id;
    populateFormFromClaim(res.claim);
    await verifyClaimLive();
    showStep(2);
  });

  $("btnAddBillRow").addEventListener("click", () => {
    if (!state.claim) state.claim = { documents: {}, page2: { bills: [] } };
    state.claim.page2.bills.push({
      category: "Medicine Charges",
      sub_category: "Medicines",
      items_count: 1,
      amount: 0,
      bill_no: "",
      bill_date: "",
      attachment_path: "",
    });
    renderBillsTable(state.claim.page2.bills);
  });

  $("btnSaveProfile").addEventListener("click", async () => {
    if (!state.profileId) return;
    const claim = readClaimFromForm();
    await apiJson(`/api/profiles/${encodeURIComponent(state.profileId)}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(claim),
    });
    await verifyClaimLive();
    await refreshProfiles();
  });

  $("btnGoToAutofill").addEventListener("click", async () => {
    const v = await verifyClaimLive();
    if (!v.is_complete) {
      $("dataVerifyCard").scrollIntoView({ behavior: "smooth" });
      alert(
        t(
          "Please fill the missing highlighted details manually before auto-filling the website.",
          "कृपया वेबसाइट भरने से पहले ऊपर छूटी हुई जानकारी हाथ से भरें।"
        )
      );
      return;
    }
    showStep(3);
  });

  $("btnStartAutofill").addEventListener("click", async () => {
    const claim = readClaimFromForm();
    $("autofillLogs").textContent = "";
    $("btnStartAutofill").disabled = true;
    $("btnStopAutofill").disabled = false;

    const res = await apiJson("/api/autofill/start", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ claim }),
    });
    state.sessionId = res.session_id;
    listenToAutofillEvents(res.session_id);
  });

  $("btnStopAutofill").addEventListener("click", async () => {
    if (!state.sessionId) return;
    await apiJson(`/api/autofill/${state.sessionId}/stop`, { method: "POST" });
  });

  const openSettings = () => $("settingsModal").classList.remove("hidden");
  $("btnOpenSettings").addEventListener("click", openSettings);
  $("btnOpenSettingsFromNotice").addEventListener("click", openSettings);
  $("btnCloseSettings").addEventListener("click", () => $("settingsModal").classList.add("hidden"));

  $("btnSaveSettings").addEventListener("click", async () => {
    const payload = {
      gemini_model: $("s_gemini_model").value,
      janhit_mobile: $("s_janhit_mobile").value.trim(),
    };
    if ($("s_gemini_api_key").value.trim()) payload.gemini_api_key = $("s_gemini_api_key").value.trim();
    if ($("s_janhit_password").value) payload.janhit_password = $("s_janhit_password").value;

    await apiJson("/api/settings", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    $("s_gemini_api_key").value = "";
    $("s_janhit_password").value = "";
    await refreshSettings();
    $("settingsFeedback").textContent = t("Saved!", "सहेज लिया गया!");
  });

  $("btnInspectPortal").addEventListener("click", async () => {
    $("settingsFeedback").textContent = "Launching Chrome to inspect live MER portal schema (solve CAPTCHA in Chrome)...";
    try {
      const res = await apiJson("/api/inspect-portal", { method: "POST" });
      $("settingsFeedback").textContent = `Snapshot saved: ${res.snapshot_path}`;
    } catch (err) {
      $("settingsFeedback").textContent = `Inspection error: ${err.message}`;
    }
  });
}

function listenToAutofillEvents(sessionId) {
  if (state.eventSource) state.eventSource.close();
  const es = new EventSource(`/api/autofill/${sessionId}/events`);
  state.eventSource = es;

  es.onmessage = (e) => {
    const ev = JSON.parse(e.data);
    if (ev.event_type === "ping") return;
    $("sessionBadge").textContent = ev.status;
    if (ev.message) {
      $("autofillLogs").textContent += `[${ev.status}] ${ev.message}\n`;
      $("autofillLogs").scrollTop = $("autofillLogs").scrollHeight;
    }
    const banner = $("autofillBanner");
    if (ev.status === "waiting_captcha" || ev.status === "ready_for_review") {
      banner.textContent = ev.message;
      banner.classList.remove("hidden");
    }
    if (ev.event_type === "done" || ev.event_type === "error") {
      $("btnStartAutofill").disabled = false;
      $("btnStopAutofill").disabled = true;
      es.close();
    }
  };
}

document.addEventListener("DOMContentLoaded", init);
