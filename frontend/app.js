/**
 * Interactive UI controller for SplitCheckLocal.
 * Coordinates bilingual EN/ZH switching, sample selection, local receipt uploads with
 * ObjectURL cleanup and stale-response guarding, Pass-2 diffs, inline edits, exports,
 * and multi-receipt Who-Pays-Whom trip settlement.
 */

import {
  analyzeSample,
  analyzeUploadedFile,
  fetchHealth,
  fetchSamples,
  reauditReceipt,
  requestSplit,
  requestTripSettlement,
} from "/static/api.js";
import {
  downloadDataUrlPng,
  downloadSplitCardPng,
  downloadSplitCsv,
} from "/static/export.js";
import { formatReconcileNote, getInitialLang, saveLang, t } from "/static/i18n.js";

// Default table diners and localStorage keys for browser session persistence
const DEFAULT_DINERS = ["Alice", "Bob", "Charlie"];
const STORAGE_KEY_DINERS = "splitcheck_diners_v1";
const STORAGE_KEY_TRIP = "splitcheck_trip_v1";
const COPY_FEEDBACK_MS = 1400;
const TOTAL_INPUT_IDS = ["fSubtotal", "fTax", "fService", "fTip", "fDiscount", "fTotal"];

/**
 * Safely parse a JSON value from localStorage with fallback on missing or corrupt data.
 * @param {string} key Storage key.
 * @param {any} fallback Default value when unavailable.
 * @returns {any} Restored value or fallback.
 */
function loadStoredJson(key, fallback) {
  try {
    const raw = localStorage.getItem(key);
    return raw ? JSON.parse(raw) : fallback;
  } catch {
    return fallback;
  }
}

/**
 * Persist diners and multi-receipt trip ledger into browser localStorage.
 */
function persistSessionState() {
  try {
    localStorage.setItem(STORAGE_KEY_DINERS, JSON.stringify(state.diners));
    localStorage.setItem(STORAGE_KEY_TRIP, JSON.stringify(state.tripReceipts));
  } catch {
    // Ignore quota or private-mode storage errors
  }
}

// Centralized client-side state updated only by controller handlers
const state = {
  lang: getInitialLang(),
  healthStatus: "checking",
  requestSeq: 0,
  samples: [],
  activeSampleId: null,
  uploadedFile: null,
  uploadedObjectUrl: null,
  uploadRotationDeg: 0,
  originalPreviewUrl: "",
  showRedactedPreview: false,
  analysis: null,
  receipt: null,
  audit: null,
  diners: loadStoredJson(STORAGE_KEY_DINERS, [...DEFAULT_DINERS]),
  assignments: {},
  lastSplitData: null,
  lastSplitText: "",
  tripReceipts: loadStoredJson(STORAGE_KEY_TRIP, []),
  lastTripText: "",
};

/**
 * Look up a DOM element by its id attribute.
 * @param {string} id Target element identifier.
 * @returns {HTMLElement|null} Matching element or null.
 */
function byId(id) {
  return document.getElementById(id);
}

/**
 * Shortcut for translating a key in the active UI language.
 * @param {string} key Dictionary key from i18n.js.
 * @param {Object<string, string|number>} [vars={}] Optional placeholder values.
 * @returns {string} Localized UI text.
 */
function tr(key, vars = {}) {
  return t(state.lang, key, vars);
}

/**
 * Escape HTML special characters before injecting model or receipt strings into markup.
 * @param {string} raw Untrusted text string.
 * @returns {string} HTML-safe escaped string.
 */
function escapeHtml(raw) {
  return String(raw)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;");
}

/**
 * Release any previously created Blob ObjectURL to prevent browser memory leaks.
 */
function revokeUploadedObjectUrl() {
  if (state.uploadedObjectUrl) {
    URL.revokeObjectURL(state.uploadedObjectUrl);
    state.uploadedObjectUrl = null;
  }
}

/**
 * Show or hide the non-blocking inline error banner above the workspace.
 * @param {string|null} message Error message to show, or null to clear.
 */
function showError(message) {
  const banner = byId("errorBanner");
  if (!message) {
    banner.style.display = "none";
    banner.textContent = "";
    return;
  }
  banner.style.display = "block";
  banner.textContent = message;
}

/**
 * Apply the active language across all static data-i18n nodes and live rendered views.
 */
function applyLanguage() {
  document.documentElement.lang = state.lang === "zh" ? "zh-CN" : "en";

  document.querySelectorAll("[data-i18n]").forEach((el) => {
    const key = el.getAttribute("data-i18n");
    if (key) {
      el.textContent = tr(key);
    }
  });

  byId("langToggleBtn").textContent = tr("langToggleLabel");
  byId("newDinerInput").placeholder = tr("addDinerPlaceholder");
  byId("emptyState").innerHTML = tr("emptyStateHtml");
  byId("loadingText").innerHTML = tr("loadingStateHtml");

  renderHealthBadge();
  renderSampleCards();

  if (state.analysis && state.receipt) {
    renderHeaderMetrics(state.analysis);
    renderPreprocessBar(state.analysis);
    renderPrivacyAlert(state.analysis);
    renderPass2Inspector(state.analysis);
    renderWorkspace();
  }
  if (state.tripReceipts.length > 0) {
    refreshTripSettlement();
  }
}

/**
 * Render the backend and VisionPsy2-850M server readiness pill in the active language.
 */
function renderHealthBadge() {
  const pill = byId("healthPill");
  const statusMap = {
    ready: ["pill ok", "healthReady"],
    offline: ["pill err", "healthOffline"],
    unreachable: ["pill err", "healthUnreachable"],
    checking: ["pill", "healthChecking"],
  };
  const [cls, key] = statusMap[state.healthStatus] || statusMap.checking;
  pill.className = cls;
  pill.innerHTML = `<span class="dot"></span>${escapeHtml(tr(key))}`;
}

/**
 * Probe backend and local VisionPsy2-850M server readiness and update the header badge.
 * @returns {Promise<void>}
 */
async function refreshHealth() {
  try {
    const data = await fetchHealth();
    state.healthStatus = data.visionpsy_server && data.visionpsy_server.ok ? "ready" : "offline";
  } catch {
    state.healthStatus = "unreachable";
  }
  renderHealthBadge();
}

/**
 * Render bundled benchmark sample cards in the active language.
 */
function renderSampleCards() {
  const grid = byId("samplesGrid");
  grid.innerHTML = "";

  state.samples.forEach((sample, idx) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "sample-btn" + (state.activeSampleId === sample.id ? " active" : "");
    btn.dataset.id = sample.id;
    const diffLabel = tr(`diff_${sample.difficulty}`);
    const titleKey = `sample_${sample.id}_title`;
    const descKey = `sample_${sample.id}_desc`;
    const titleText =
      state.lang === "zh" && tr(titleKey) !== titleKey ? tr(titleKey) : sample.title;
    const descText =
      state.lang === "zh" && tr(descKey) !== descKey ? tr(descKey) : sample.description;
    btn.innerHTML = `
      <span class="sample-tag tag-${escapeHtml(sample.difficulty)}">
        ${escapeHtml(tr("samplePrefix"))} 0${idx + 1} · ${escapeHtml(diffLabel)}
      </span>
      <span class="sample-name">${escapeHtml(titleText)}</span>
      <span class="sample-desc">${escapeHtml(descText)}</span>
    `;
    btn.onclick = () => runSampleAnalysis(sample);
    grid.appendChild(btn);
  });
}

/**
 * Load bundled benchmark sample metadata from the backend and render selector cards.
 * @returns {Promise<void>}
 */
async function loadSampleCards() {
  try {
    state.samples = await fetchSamples();
    renderSampleCards();
  } catch (err) {
    showError(`${tr("analysisFailed")} ${err.message}`);
  }
}

/**
 * Toggle between empty prompt, loading indicator, and active workspace views.
 * @param {boolean} isLoading True while local VisionPsy2 inference is running.
 */
function setLoading(isLoading) {
  byId("emptyState").style.display = "none";
  byId("loadingState").style.display = isLoading ? "block" : "none";
  byId("workspace").style.display = isLoading ? "none" : "grid";
}

/**
 * Run local VisionPsy2 analysis on a bundled benchmark receipt with stale-response guard.
 * @param {Object} sample Sample metadata entry from /api/samples.
 * @returns {Promise<void>}
 */
async function runSampleAnalysis(sample) {
  const seq = ++state.requestSeq;
  showError(null);
  revokeUploadedObjectUrl();

  state.activeSampleId = sample.id;
  state.uploadedFile = null;
  state.uploadRotationDeg = 0;
  renderSampleCards();

  state.originalPreviewUrl = sample.image_url;
  state.showRedactedPreview = false;
  byId("receiptImg").src = sample.image_url;
  byId("receiptImg").style.transform = "";
  setLoading(true);

  try {
    const data = await analyzeSample(sample.id);
    if (seq !== state.requestSeq) {
      return;
    }
    applyAnalysisResult(data);
  } catch (err) {
    if (seq !== state.requestSeq) {
      return;
    }
    showError(`${tr("analysisFailed")} ${err.message}`);
    setLoading(false);
  }
}

/**
 * Upload and analyze a user-provided receipt image file locally.
 * @param {File} file Local image File selected via file input or drag-and-drop.
 * @param {number} [rotateDeg=0] Extra clockwise rotation degrees for re-scans.
 * @returns {Promise<void>}
 */
async function runUploadedAnalysis(file, rotateDeg = 0) {
  const seq = ++state.requestSeq;
  showError(null);
  revokeUploadedObjectUrl();

  state.activeSampleId = null;
  state.uploadedFile = file;
  state.uploadRotationDeg = rotateDeg % 360;
  renderSampleCards();

  const objectUrl = URL.createObjectURL(file);
  state.uploadedObjectUrl = objectUrl;
  state.originalPreviewUrl = objectUrl;
  state.showRedactedPreview = false;
  byId("receiptImg").src = objectUrl;
  byId("receiptImg").style.transform =
    state.uploadRotationDeg ? `rotate(${state.uploadRotationDeg}deg)` : "";
  setLoading(true);

  try {
    const data = await analyzeUploadedFile(file, state.uploadRotationDeg);
    if (seq !== state.requestSeq) {
      return;
    }
    applyAnalysisResult(data);
  } catch (err) {
    if (seq !== state.requestSeq) {
      return;
    }
    showError(`${tr("analysisFailed")} ${err.message}`);
    setLoading(false);
  }
}

/**
 * Update latency and localized image-quality pills from an analysis payload.
 * @param {Object} data AnalyzeReceiptResponse from the backend.
 */
function renderHeaderMetrics(data) {
  const latencyPill = byId("latencyPill");
  const secs = (data.total_latency_ms / 1000).toFixed(2);
  latencyPill.style.display = "inline-flex";
  latencyPill.textContent = `${tr("localInference")}: ${secs}s`;

  const qualityKey = `quality_${state.receipt.image_quality}`;
  const qualityBadge = byId("qualityBadge");
  qualityBadge.textContent = `${tr("imageLabel")}: ${tr(qualityKey)}`;
  qualityBadge.className =
    state.receipt.image_quality === "blurry_or_damaged" ? "pill err" : "pill ok";
}

/**
 * Populate application state and left-column vision inspector from an analysis payload.
 * @param {Object} data AnalyzeReceiptResponse from the FastAPI backend.
 */
function applyAnalysisResult(data) {
  state.analysis = data;
  state.receipt = structuredClone(data.final_receipt);
  state.audit = data.final_audit;
  state.assignments = {};

  state.receipt.items.forEach((item, idx) => {
    const isLastShared = idx === state.receipt.items.length - 1 && state.receipt.items.length > 2;
    state.assignments[item.id] = isLastShared
      ? new Set(state.diners)
      : new Set([state.diners[idx % state.diners.length]]);
  });

  renderHeaderMetrics(data);
  renderPreprocessBar(data);
  renderPrivacyAlert(data);
  renderPass2Inspector(data);
  renderTraces(data.traces);

  setLoading(false);
  renderWorkspace();
}

/**
 * Display a privacy notice when potential card/phone/member tokens were spotted locally.
 * @param {Object} data AnalyzeReceiptResponse from the backend.
 */
function renderPrivacyAlert(data) {
  const alertEl = byId("privacyAlert");
  const fields = data.sensitive_fields || [];
  if (fields.length === 0) {
    alertEl.style.display = "none";
    return;
  }

  alertEl.style.display = "block";
  alertEl.innerHTML =
    `<strong>${escapeHtml(tr("privacyShieldTitle"))}</strong> ` +
    escapeHtml(tr("privacyShieldBody", { fields: fields.join(", ") }));
}

/**
 * Update the receipt preview image between original and locally redacted footer views.
 */
function syncReceiptPreviewSource() {
  const imgEl = byId("receiptImg");
  const toggleBtn = byId("toggleRedactBtn");
  const redactedUrl = state.analysis?.redacted_preview_data_url;

  if (state.showRedactedPreview && redactedUrl) {
    imgEl.src = redactedUrl;
    imgEl.style.transform = "";
    toggleBtn.textContent = tr("showOriginal");
  } else {
    imgEl.src = state.originalPreviewUrl;
    imgEl.style.transform =
      state.uploadRotationDeg ? `rotate(${state.uploadRotationDeg}deg)` : "";
    toggleBtn.textContent = tr("blurFooter");
  }
}

/**
 * Show image normalization diagnostics and enable Rotate & Re-Scan for uploaded photos.
 * @param {Object} data AnalyzeReceiptResponse from the backend.
 */
function renderPreprocessBar(data) {
  const bar = byId("preprocessBar");
  const textEl = byId("preprocessText");
  const rotateBtn = byId("rotateRescanBtn");
  const prep = data.preprocess;

  if (!prep && !state.uploadedFile) {
    bar.style.display = "none";
    return;
  }

  bar.style.display = "flex";
  const tags = [];
  if (prep) {
    tags.push(
      `${prep.original_width}x${prep.original_height} -> ` +
        `${prep.processed_width}x${prep.processed_height}`
    );
    if (prep.exif_transposed) {
      tags.push(tr("exifUpright"));
    }
    if (prep.manual_rotation_deg) {
      tags.push(tr("rotatedDeg", { deg: prep.manual_rotation_deg }));
    }
    if (prep.border_trimmed) {
      tags.push(tr("deskTrimmed"));
    }
    if (prep.resized) {
      tags.push(tr("resized"));
    }
  }

  textEl.textContent = tags.join(" · ");
  rotateBtn.style.display = state.uploadedFile ? "inline-block" : "none";
  const hasRedacted = Boolean(data.redacted_preview_data_url);
  byId("toggleRedactBtn").style.display = hasRedacted ? "inline-block" : "none";
  byId("downloadRedactedBtn").style.display = hasRedacted ? "inline-block" : "none";
  syncReceiptPreviewSource();
}

/**
 * Translate known backend self-heal and visual-note templates into the active UI language.
 * @param {string} raw Backend-authored English note or correction detail string.
 * @returns {string} Localized text in Chinese mode, or original English text.
 */
function localizeBackendText(raw) {
  if (state.lang !== "zh" || !raw) {
    return raw || "";
  }
  const healedRowMatch = raw.match(
    /Auto-corrected from Pass-1 ([\d.]+) -> Pass-2 zoomed crop ([\d.]+)/
  );
  if (healedRowMatch) {
    return tr("pass2HealedRowZh", { oldVal: healedRowMatch[1], newVal: healedRowMatch[2] });
  }
  const uniqueRegex = new RegExp(
    "Disputed readings between .*?: (.+?)\\. Exactly 1 combination satisfied " +
      ".*?subtotal \\(([\\d.]+)\\).*?grand total \\(([\\d.]+)\\)"
  );
  const uniqueMatch = raw.match(uniqueRegex);
  if (uniqueMatch) {
    return tr("pass2UniqueZh", {
      disputes: uniqueMatch[1],
      sub: uniqueMatch[2],
      tot: uniqueMatch[3],
    });
  }
  const extRowMatch = raw.match(
    /Auto-corrected extended line price: ([\d.]+) -> ([\d.]+)/
  );
  if (extRowMatch) {
    return tr("pass2ExtRowZh", { oldVal: extRowMatch[1], newVal: extRowMatch[2] });
  }
  const taxInclMatch = raw.match(
    /Printed tax \(([\d.]+)\) is already included inside item prices and grand total \(([\d.]+)\)/
  );
  if (taxInclMatch) {
    return tr("pass2TaxInclDetailZh", { tax: taxInclMatch[1], tot: taxInclMatch[2] });
  }
  if (raw.includes("Resolved multi-quantity extended-price ambiguity")) {
    return tr("pass2QtyDetailZh");
  }
  const footerTaxMatch = raw.match(
    /observed footer tax \(([\d.]+)\) completing grand total \(([\d.]+)\)/
  );
  if (footerTaxMatch) {
    return tr("pass2FooterTaxZh", { tax: footerTaxMatch[1], tot: footerTaxMatch[2] });
  }
  if (raw.includes("agreed on every price and satisfied all math invariants")) {
    return tr("pass2ViewsConfirmedZh");
  }
  const lower = raw.trim().toLowerCase();
  if (lower === "blurred" || lower === "obscured" || lower === "ink blot") {
    return tr("visualNoteBlurred");
  }
  if (lower === "stained") {
    return tr("visualNoteStained");
  }
  return raw
    .replaceAll("(from 3x zoomed strip)", tr("pass2FromStripLabel"))
    .replaceAll("(from 3x zoomed footer)", tr("pass2FromFooterLabel"))
    .replaceAll("(extended price, not unit)", tr("pass2ExtPriceLabel"))
    .replaceAll("(already included in Total)", tr("pass2TaxInclLabel"));
}

/**
 * Render the Pass-2 zoomed price-column crop preview and field diffs when triggered.
 * @param {Object} data AnalyzeReceiptResponse from the backend.
 */
function renderPass2Inspector(data) {
  const pass2Box = byId("pass2Box");
  if (!data.second_pass_triggered || !data.pass2_crop_data_url) {
    pass2Box.style.display = "none";
    return;
  }

  pass2Box.style.display = "block";
  byId("pass2CropImg").src = data.pass2_crop_data_url;

  const compareRow = byId("passCompareRow");
  compareRow.style.display = "grid";
  const rawSub = data.raw_audit.computed_items_sum.toFixed(2);
  const finSub = data.final_audit.computed_items_sum.toFixed(2);
  const sign = data.raw_audit.subtotal_delta >= 0 ? "+" : "";
  const rawDelta = `${sign}${data.raw_audit.subtotal_delta.toFixed(2)}`;
  const rawBadge = data.raw_audit.passed
    ? tr("auditPassShort")
    : `${tr("auditFailShort")} (${rawDelta})`;
  const finBadge = data.final_audit.passed ? tr("auditPassShort") : tr("needsReviewShort");

  compareRow.innerHTML = `
    <div class="compare-chip compare-raw">
      <strong>${escapeHtml(tr("pass1RawLabel"))}</strong> ${rawSub} · ${escapeHtml(rawBadge)}
    </div>
    <div class="compare-chip compare-fixed">
      <strong>${escapeHtml(tr("pass2FinalLabel"))}</strong> ${finSub} · ${escapeHtml(finBadge)}
    </div>
  `;

  const summaryParts = (data.auto_corrections || []).map((step) =>
    localizeBackendText(step.detail)
  );
  byId("pass2Summary").textContent = summaryParts.join(" ");

  const diffList = byId("pass2Diffs");
  diffList.innerHTML = "";
  (data.auto_corrections || []).forEach((step) => {
    (step.changed_fields || []).forEach((change) => {
      const li = document.createElement("li");
      li.textContent = localizeBackendText(change);
      diffList.appendChild(li);
    });
  });
}

/**
 * Populate the collapsible raw VisionPsy2 model output inspector.
 * @param {Array<Object>} traces Ordered PassTrace records.
 */
function renderTraces(traces) {
  const container = byId("tracesContainer");
  container.innerHTML = "";

  traces.forEach((trace) => {
    const block = document.createElement("div");
    block.className = "trace-block";
    block.innerHTML = `
      <div class="trace-title">
        ${escapeHtml(trace.pass_name)}
        (${trace.latency_ms.toFixed(0)} ms · ${escapeHtml(trace.image_variant)})
      </div>
      <pre>${escapeHtml(trace.raw_model_text)}</pre>
    `;
    container.appendChild(block);
  });
}

/**
 * Render the green, blue (auto-healed), or red (review required) math audit banner.
 */
function renderAuditBanner() {
  const audit = state.audit;
  const receipt = state.receipt;
  const analysis = state.analysis;
  const banner = byId("auditBanner");

  const reportedTotalText = receipt.total != null ? Number(receipt.total).toFixed(2) : "N/A";
  const formula =
    `${tr("shareMetaItems")} (${audit.computed_items_sum.toFixed(2)})` +
    ` + ${tr("shareMetaTax")} (${Number(receipt.tax).toFixed(2)})` +
    ` + ${tr("shareMetaSvc")} (${Number(receipt.service_charge).toFixed(2)})` +
    ` + ${tr("shareMetaTip")} (${Number(receipt.tip).toFixed(2)})` +
    ` - ${tr("shareMetaDisc")} (${Number(receipt.discount).toFixed(2)})` +
    ` = ${audit.computed_grand_total.toFixed(2)} vs ${reportedTotalText}`;

  const healedSteps = (analysis?.auto_corrections || []).filter(
    (step) => (step.changed_fields || []).length > 0
  );
  const wasHealed = Boolean(analysis && audit.passed && healedSteps.length > 0);

  if (wasHealed) {
    const titleKey = analysis.second_pass_triggered ? "bannerHealedTitle" : "bannerHealedDetTitle";
    const detailLines = healedSteps.map((step) => {
      const diffs = step.changed_fields.map((c) => localizeBackendText(c)).join("; ");
      return `${localizeBackendText(step.detail)} (${diffs})`;
    });
    const delta = analysis.raw_audit.subtotal_delta;
    const sign = delta >= 0 ? "+" : "";
    const subText =
      analysis.second_pass_triggered && Math.abs(delta) > 0.01 && healedSteps.length === 1
        ? tr("bannerHealedSub", { delta: `${sign}${delta.toFixed(2)}` })
        : detailLines.join(" ");
    banner.className = "banner healed";
    banner.innerHTML = `
      <div class="banner-head">
        <span>${escapeHtml(tr(titleKey))}</span>
        <span>${escapeHtml(receipt.merchant)} (${escapeHtml(receipt.currency)})</span>
      </div>
      <div class="banner-sub">${escapeHtml(subText)}</div>
      <div class="formula-bar">${escapeHtml(formula)}</div>
    `;
    return;
  }

  if (audit.passed && audit.low_confidence_item_ids.length === 0) {
    banner.className = "banner pass";
    banner.innerHTML = `
      <div class="banner-head">
        <span>${escapeHtml(tr("bannerPassTitle"))}</span>
        <span>${escapeHtml(receipt.merchant)} (${escapeHtml(receipt.currency)})</span>
      </div>
      <div class="formula-bar">${escapeHtml(formula)}</div>
    `;
    return;
  }

  const issueHtml = audit.issues.map((issue) => `- ${escapeHtml(issue.message)}`).join("<br>");
  const hints = audit.discrepancy_hints || [];
  const hintsHtml = hints.length
    ? `<div class="hints-box"><strong>${escapeHtml(tr("likelyFixHint"))}</strong><br>${hints
        .map((h) => `- ${escapeHtml(h)}`)
        .join("<br>")}</div>`
    : "";

  banner.className = "banner warn";
  banner.innerHTML = `
    <div class="banner-head">
      <span>${escapeHtml(tr("bannerWarnTitle"))}</span>
      <span>${escapeHtml(receipt.merchant)} (${escapeHtml(receipt.currency)})</span>
    </div>
    <div class="banner-sub">${issueHtml}</div>
    ${hintsHtml}
    <div class="formula-bar">${escapeHtml(formula)}</div>
  `;
}

/**
 * Render removable diner chips and keep the Paid By dropdown synchronized.
 */
function renderDiners() {
  const list = byId("dinersList");
  list.innerHTML = "";

  const paidBySelect = byId("paidBySelect");
  const prevPayer = paidBySelect.value;
  paidBySelect.innerHTML = "";

  state.diners.forEach((name) => {
    const chip = document.createElement("span");
    chip.className = "diner-chip";
    chip.innerHTML = `${escapeHtml(name)} <button title="Remove">&times;</button>`;
    chip.querySelector("button").onclick = () => {
      if (state.diners.length <= 1) {
        return;
      }
      state.diners = state.diners.filter((entry) => entry !== name);
      Object.values(state.assignments).forEach((assignedSet) => assignedSet.delete(name));
      persistSessionState();
      renderWorkspace();
    };
    list.appendChild(chip);

    const opt = document.createElement("option");
    opt.value = name;
    opt.textContent = name;
    paidBySelect.appendChild(opt);
  });

  paidBySelect.value = state.diners.includes(prevPayer) ? prevPayer : state.diners[0];
}

/**
 * Build one editable table row for a receipt line item.
 * @param {Object} item ReceiptItem object.
 * @param {Set<string>} lowConfSet Set of item IDs flagged as low confidence.
 * @returns {HTMLTableRowElement} Rendered table row element.
 */
function buildItemRow(item, lowConfSet) {
  const trRow = document.createElement("tr");
  const isHealed = Boolean(item.visual_note && item.visual_note.includes("Auto-corrected"));
  if (lowConfSet.has(item.id)) {
    trRow.className = "flagged";
  } else if (isHealed) {
    trRow.className = "healed-row";
  }

  const badge = isHealed
    ? `<span class="mini-badge mb-healed">${escapeHtml(tr("badgeFixed"))}</span>`
    : item.confidence === "low"
    ? `<span class="mini-badge mb-low">${escapeHtml(tr("badgeLow"))}</span>`
    : item.confidence === "medium"
    ? `<span class="mini-badge mb-med">${escapeHtml(tr("badgeMed"))}</span>`
    : "";

  const tdName = document.createElement("td");
  const nameRow = document.createElement("div");
  nameRow.style.display = "flex";
  nameRow.style.alignItems = "center";
  nameRow.style.gap = "4px";

  const nameInput = document.createElement("input");
  nameInput.type = "text";
  nameInput.className = "item-name-input";
  nameInput.value = item.name;
  nameInput.onchange = () => {
    item.name = nameInput.value.trim() || tr("manualItemName");
    refreshSplitCards();
  };
  nameRow.appendChild(nameInput);
  if (badge) {
    const badgeWrap = document.createElement("span");
    badgeWrap.innerHTML = badge;
    nameRow.appendChild(badgeWrap);
  }
  tdName.appendChild(nameRow);
  if (item.visual_note) {
    const noteDiv = document.createElement("div");
    noteDiv.className = "item-note";
    noteDiv.textContent = localizeBackendText(item.visual_note);
    tdName.appendChild(noteDiv);
  }

  const tdQty = document.createElement("td");
  const qtyInput = document.createElement("input");
  qtyInput.type = "number";
  qtyInput.step = "1";
  qtyInput.style.width = "56px";
  qtyInput.value = item.quantity;
  qtyInput.onchange = () => {
    item.quantity = parseFloat(qtyInput.value) || 1;
    item.unit_price = Number((item.line_total / item.quantity).toFixed(2));
    handleReauditAndSplit();
  };
  tdQty.appendChild(qtyInput);

  const tdPrice = document.createElement("td");
  const priceInput = document.createElement("input");
  priceInput.type = "number";
  priceInput.step = "0.01";
  priceInput.value = Number(item.line_total).toFixed(2);
  priceInput.onchange = () => {
    item.line_total = parseFloat(priceInput.value) || 0;
    item.unit_price =
      item.quantity > 0 ? Number((item.line_total / item.quantity).toFixed(2)) : item.line_total;
    item.confidence = "high";
    item.visual_note = tr("humanVerifiedNote");
    handleReauditAndSplit();
  };
  tdPrice.appendChild(priceInput);

  const tdAssign = document.createElement("td");
  tdAssign.appendChild(buildAssignmentPills(item));

  const tdDelete = document.createElement("td");
  const delBtn = document.createElement("button");
  delBtn.type = "button";
  delBtn.className = "item-delete-btn";
  delBtn.title = tr("removeStrayTitle");
  delBtn.innerHTML = "&times;";
  delBtn.onclick = () => {
    state.receipt.items = state.receipt.items.filter((entry) => entry.id !== item.id);
    delete state.assignments[item.id];
    handleReauditAndSplit();
  };
  tdDelete.appendChild(delBtn);

  trRow.append(tdName, tdQty, tdPrice, tdAssign, tdDelete);
  return trRow;
}

/**
 * Render editable receipt line items and synchronize footer totals inputs.
 */
function renderItemsTable() {
  const tbody = byId("itemsTbody");
  tbody.innerHTML = "";
  const lowConfSet = new Set(state.audit?.low_confidence_item_ids || []);

  state.receipt.items.forEach((item) => {
    tbody.appendChild(buildItemRow(item, lowConfSet));
  });

  byId("fSubtotal").value =
    state.receipt.subtotal != null ? Number(state.receipt.subtotal).toFixed(2) : "";
  byId("fTax").value = Number(state.receipt.tax || 0).toFixed(2);
  byId("fService").value = Number(state.receipt.service_charge || 0).toFixed(2);
  byId("fTip").value = Number(state.receipt.tip || 0).toFixed(2);
  byId("fDiscount").value = Number(state.receipt.discount || 0).toFixed(2);
  byId("fTotal").value = state.receipt.total != null ? Number(state.receipt.total).toFixed(2) : "";
}

/**
 * Build interactive "All" and per-diner toggle pills for one receipt line item.
 * @param {Object} item ReceiptItem object.
 * @returns {HTMLDivElement} Container element holding clickable diner pills.
 */
function buildAssignmentPills(item) {
  const container = document.createElement("div");
  container.className = "diner-pills";

  if (!state.assignments[item.id] || state.assignments[item.id].size === 0) {
    state.assignments[item.id] = new Set(state.diners);
  }
  const assigned = state.assignments[item.id];

  const allPill = document.createElement("span");
  allPill.className = "d-pill" + (assigned.size === state.diners.length ? " on" : "");
  allPill.textContent = tr("allDiners");
  allPill.onclick = () => {
    state.assignments[item.id] = new Set(state.diners);
    renderItemsTable();
    refreshSplitCards();
  };
  container.appendChild(allPill);

  state.diners.forEach((diner) => {
    const pill = document.createElement("span");
    pill.className = "d-pill" + (assigned.has(diner) ? " on" : "");
    pill.textContent = diner;
    pill.onclick = () => {
      if (assigned.has(diner)) {
        if (assigned.size > 1) {
          assigned.delete(diner);
        }
      } else {
        assigned.add(diner);
      }
      renderItemsTable();
      refreshSplitCards();
    };
    container.appendChild(pill);
  });

  return container;
}

/**
 * Copy edited subtotal, tax, service charge, tip, discount, and total inputs into state.
 */
function syncTotalsFromInputs() {
  const readNum = (id) => {
    const raw = byId(id).value;
    return raw === "" ? null : parseFloat(raw);
  };

  state.receipt.subtotal = readNum("fSubtotal");
  state.receipt.tax = readNum("fTax") || 0;
  state.receipt.service_charge = readNum("fService") || 0;
  state.receipt.tip = readNum("fTip") || 0;
  state.receipt.discount = Math.abs(readNum("fDiscount") || 0);
  state.receipt.total = readNum("fTotal");
}

/**
 * Re-run backend deterministic audit after inline edits and refresh split calculations.
 * @returns {Promise<void>}
 */
async function handleReauditAndSplit() {
  if (!state.receipt) {
    return;
  }
  syncTotalsFromInputs();
  state.audit = await reauditReceipt(state.receipt);
  renderAuditBanner();
  renderItemsTable();
  await refreshSplitCards();
}

/**
 * Serialize current item-to-diner assignment sets into the backend API array format.
 * @returns {Array<Object>} Array of ItemAssignment objects.
 */
function buildAssignmentsPayload() {
  return state.receipt.items.map((item) => ({
    item_id: item.id,
    diners: Array.from(state.assignments[item.id] || state.diners),
  }));
}

/**
 * Build a localized plain-text split summary for clipboard sharing.
 * @param {Object} data SplitResponse from /api/split.
 * @returns {string} Localized plain-text bill split summary.
 */
function formatLocalizedSplitText(data) {
  if (state.lang === "en") {
    return data.summary_text;
  }
  const lines = [
    tr("copySplitHeader", { merchant: state.receipt.merchant }),
    `${tr("grandTotalLabel")} ${data.currency} ${data.grand_total.toFixed(2)}`,
    "------------------------------------------",
  ];
  data.shares.forEach((share) => {
    lines.push(
      `${share.diner}: ${data.currency} ${share.total_owed.toFixed(2)} ` +
        `(${tr("shareMetaItems")} ${share.items_subtotal.toFixed(2)})`
    );
  });
  return lines.join("\n");
}

/**
 * Request penny-exact per-diner totals from the backend and render share cards.
 * @returns {Promise<void>}
 */
async function refreshSplitCards() {
  if (!state.receipt) {
    return;
  }
  syncTotalsFromInputs();

  const data = await requestSplit({
    receipt: state.receipt,
    diners: state.diners,
    assignments: buildAssignmentsPayload(),
    extra_split_mode: byId("extraMode").value,
  });
  state.lastSplitData = data;
  state.lastSplitText = formatLocalizedSplitText(data);

  const reconcileText = formatReconcileNote(state.lang, data);
  const isUnbalanced = Math.abs(Number(data.unbalanced_delta || 0)) > 0.001;
  const noteColor = isUnbalanced ? "color:var(--amber);font-weight:600;" : "";
  const pennySuffix = reconcileText
    ? ` · <span style="${noteColor}">${escapeHtml(reconcileText)}</span>`
    : ` · ${escapeHtml(tr("exactPennyMatch"))}`;
  byId("reconcileNote").innerHTML =
    `${escapeHtml(tr("reconciledSum"))} ` +
    `<strong>${escapeHtml(data.currency)} ${data.reconciled_sum.toFixed(2)}</strong> / ` +
    `${escapeHtml(tr("grandTotalLabel"))} ` +
    `<strong>${escapeHtml(data.currency)} ${data.grand_total.toFixed(2)}</strong>` +
    pennySuffix;

  const grid = byId("sharesGrid");
  grid.innerHTML = "";
  data.shares.forEach((share) => {
    const card = document.createElement("div");
    card.className = "share-card";
    const itemsMarkup = share.assigned_items
      .map((entry) => {
        const splitTag = entry.split_ways > 1 ? ` (1/${entry.split_ways})` : "";
        return (
          `<li>${escapeHtml(entry.name)}: ${escapeHtml(data.currency)} ` +
          `${entry.share_amount.toFixed(2)}${splitTag}</li>`
        );
      })
      .join("");

    const discountText =
      share.discount_share > 0
        ? ` · ${escapeHtml(tr("shareMetaDisc"))} -${share.discount_share.toFixed(2)}`
        : "";
    card.innerHTML = `
      <div class="share-head">
        <span class="share-name">${escapeHtml(share.diner)}</span>
        <span class="share-total">
          ${escapeHtml(data.currency)} ${share.total_owed.toFixed(2)}
        </span>
      </div>
      <div class="share-meta">
        ${escapeHtml(tr("shareMetaItems"))} ${share.items_subtotal.toFixed(2)} ·
        ${escapeHtml(tr("shareMetaTax"))} ${share.tax_share.toFixed(2)} ·
        ${escapeHtml(tr("shareMetaSvc"))} ${share.service_charge_share.toFixed(2)} ·
        ${escapeHtml(tr("shareMetaTip"))} ${share.tip_share.toFixed(2)}${discountText}
      </div>
      <ul class="share-items">${itemsMarkup}</ul>
    `;
    grid.appendChild(card);
  });
}

/**
 * Snapshot the current receipt and payer into the multi-receipt trip ledger and settle.
 * @returns {Promise<void>}
 */
async function addCurrentReceiptToTrip() {
  if (!state.receipt) {
    return;
  }
  syncTotalsFromInputs();

  const paidBy = byId("paidBySelect").value || state.diners[0];
  const entryId = `trip_${Date.now()}_${state.tripReceipts.length + 1}`;
  state.tripReceipts.push({
    receipt_id: entryId,
    paid_by: paidBy,
    receipt: structuredClone(state.receipt),
    diners: [...state.diners],
    assignments: buildAssignmentsPayload(),
    extra_split_mode: byId("extraMode").value,
  });
  persistSessionState();

  await refreshTripSettlement();
}

/**
 * Format a localized plain-text trip settlement summary for clipboard sharing.
 * @param {Object} data TripSettlementResponse from /api/settle.
 * @returns {string} Localized settlement instructions.
 */
function formatLocalizedTripText(data) {
  if (state.lang === "en") {
    return data.summary_text;
  }
  const lines = [
    tr("copyTripHeader", { count: data.receipt_count }),
    "==============================================",
  ];
  data.settlements.forEach((group) => {
    lines.push(
      tr("ledgerMeta", {
        currency: group.currency,
        count: group.receipt_count,
        total: group.total_spend.toFixed(2),
      })
    );
    if (group.transfers.length === 0) {
      lines.push(`  ${tr("allSettled")}`);
    } else {
      group.transfers.forEach((tx) => {
        lines.push(
          `  ${tx.from_diner} ${tr("paysVerb")} ${tx.to_diner}: ` +
            `${group.currency} ${tx.amount.toFixed(2)}`
        );
      });
    }
  });
  return lines.join("\n");
}

/**
 * Call POST /api/settle and render per-currency net balances and transfer cards.
 * @returns {Promise<void>}
 */
async function refreshTripSettlement() {
  const section = byId("tripSection");
  if (state.tripReceipts.length === 0) {
    section.style.display = "none";
    state.lastTripText = "";
    return;
  }

  section.style.display = "block";
  const listEl = byId("tripReceiptsList");
  listEl.innerHTML = "";

  state.tripReceipts.forEach((entry) => {
    const totalNum = Number(entry.receipt.total || 0).toFixed(2);
    const pill = document.createElement("span");
    pill.className = "trip-pill";
    pill.innerHTML =
      `<strong>${escapeHtml(entry.receipt.merchant)}</strong> ` +
      `<span>${escapeHtml(entry.receipt.currency)} ${totalNum}</span> ` +
      `<span style="color:var(--muted);">${escapeHtml(tr("paidByInline"))} ` +
      `${escapeHtml(entry.paid_by)}</span> ` +
      `<button title="Remove receipt">&times;</button>`;
    pill.querySelector("button").onclick = () => {
      state.tripReceipts = state.tripReceipts.filter((r) => r.receipt_id !== entry.receipt_id);
      persistSessionState();
      refreshTripSettlement();
    };
    listEl.appendChild(pill);
  });

  const data = await requestTripSettlement({ receipts: state.tripReceipts });
  state.lastTripText = formatLocalizedTripText(data);

  const body = byId("tripSettlementBody");
  body.innerHTML = "";

  data.settlements.forEach((group) => {
    const box = document.createElement("div");
    box.className = "currency-box";

    const balancesHtml = group.balances
      .map((bal) => {
        const cls =
          bal.net_balance > 0.005 ? "bal-pos" : bal.net_balance < -0.005 ? "bal-neg" : "";
        const sign = bal.net_balance >= 0 ? "+" : "";
        return (
          `<span class="bal-chip ${cls}">` +
          `${escapeHtml(bal.diner)}: ${sign}${bal.net_balance.toFixed(2)}</span>`
        );
      })
      .join("");

    const transfersHtml =
      group.transfers.length === 0
        ? `<div class="reconcile-note">${escapeHtml(tr("allSettled"))}</div>`
        : group.transfers
            .map(
              (tx) => `
              <div class="transfer-row">
                <span>
                  <strong>${escapeHtml(tx.from_diner)}</strong>
                  ${escapeHtml(tr("paysVerb"))}
                  <strong>${escapeHtml(tx.to_diner)}</strong>
                </span>
                <span class="transfer-amt">
                  ${escapeHtml(group.currency)} ${tx.amount.toFixed(2)}
                </span>
              </div>`
            )
            .join("");

    const heading = tr("ledgerMeta", {
      currency: group.currency,
      count: group.receipt_count,
      total: group.total_spend.toFixed(2),
    });
    box.innerHTML = `
      <h4>${escapeHtml(heading)}</h4>
      <div class="balances-row">${balancesHtml}</div>
      <div class="transfer-list">${transfersHtml}</div>
    `;
    body.appendChild(box);
  });
}

/**
 * Re-render all right-column workspace sections after state changes.
 */
function renderWorkspace() {
  renderAuditBanner();
  renderDiners();
  renderItemsTable();
  refreshSplitCards();
}

/**
 * Apply a quick tip percentage against receipt subtotal and update grand total live.
 * @param {number} pct Whole-number tip percentage (e.g., 15 for 15%).
 */
function applyQuickTipPct(pct) {
  if (!state.receipt) {
    return;
  }
  syncTotalsFromInputs();
  const base =
    state.receipt.subtotal != null
      ? state.receipt.subtotal
      : state.receipt.items.reduce((acc, it) => acc + Number(it.line_total || 0), 0);
  const newTip = Number((base * (pct / 100)).toFixed(2));
  state.receipt.tip = newTip;
  state.receipt.total = Number(
    (
      base +
      Number(state.receipt.tax || 0) +
      Number(state.receipt.service_charge || 0) +
      newTip -
      Math.abs(Number(state.receipt.discount || 0))
    ).toFixed(2)
  );
  byId("fTip").value = newTip.toFixed(2);
  byId("fTotal").value = state.receipt.total.toFixed(2);
  handleReauditAndSplit();
}

/**
 * Bind diner management, inline item creation, rotation, redaction, and tip controls.
 */
function bindReceiptControls() {
  byId("langToggleBtn").onclick = () => {
    state.lang = state.lang === "en" ? "zh" : "en";
    saveLang(state.lang);
    applyLanguage();
  };

  byId("addDinerBtn").onclick = () => {
    const name = byId("newDinerInput").value.trim();
    if (!name || state.diners.includes(name)) {
      return;
    }
    state.diners.push(name);
    byId("newDinerInput").value = "";
    persistSessionState();
    renderWorkspace();
  };

  byId("newDinerInput").addEventListener("keydown", (event) => {
    if (event.key === "Enter") {
      byId("addDinerBtn").click();
    }
  });

  byId("addItemBtn").onclick = () => {
    if (!state.receipt) {
      return;
    }
    const newId = `item_manual_${Date.now()}`;
    state.receipt.items.push({
      id: newId,
      name: tr("manualItemName"),
      quantity: 1,
      unit_price: 0.0,
      line_total: 0.0,
      confidence: "high",
      visual_note: tr("manualItemNote"),
    });
    state.assignments[newId] = new Set(state.diners);
    handleReauditAndSplit();
  };

  byId("rotateRescanBtn").onclick = () => {
    if (state.uploadedFile) {
      runUploadedAnalysis(state.uploadedFile, (state.uploadRotationDeg + 90) % 360);
    }
  };

  byId("toggleRedactBtn").onclick = () => {
    if (!state.analysis?.redacted_preview_data_url) {
      return;
    }
    state.showRedactedPreview = !state.showRedactedPreview;
    syncReceiptPreviewSource();
  };

  byId("downloadRedactedBtn").onclick = () => {
    const url = state.analysis?.redacted_preview_data_url;
    if (url && state.receipt) {
      downloadDataUrlPng(url, state.receipt.merchant);
    }
  };

  document.querySelectorAll(".tip-pct-btn").forEach((btn) => {
    btn.onclick = () => applyQuickTipPct(Number(btn.dataset.pct));
  });

  byId("reauditBtn").onclick = handleReauditAndSplit;
  TOTAL_INPUT_IDS.forEach((id) => {
    byId(id).addEventListener("change", handleReauditAndSplit);
  });
}

/**
 * Bind copy, PNG/CSV export, trip ledger buttons, and drag-and-drop photo upload.
 */
function bindExportAndUploadEvents() {
  byId("extraMode").addEventListener("change", refreshSplitCards);
  byId("saveTripBtn").onclick = addCurrentReceiptToTrip;

  byId("copyBtn").onclick = async () => {
    if (!state.lastSplitText) {
      return;
    }
    await navigator.clipboard.writeText(state.lastSplitText);
    byId("copyBtn").textContent = tr("copied");
    setTimeout(() => {
      byId("copyBtn").textContent = tr("copySummary");
    }, COPY_FEEDBACK_MS);
  };

  byId("pngBtn").onclick = () => {
    if (state.receipt && state.lastSplitData) {
      downloadSplitCardPng(
        state.receipt,
        state.lastSplitData,
        Boolean(state.audit?.passed),
        state.lang
      );
    }
  };

  byId("csvBtn").onclick = () => {
    if (state.receipt && state.lastSplitData) {
      downloadSplitCsv(state.receipt, state.lastSplitData);
    }
  };

  byId("copyTripBtn").onclick = async () => {
    if (!state.lastTripText) {
      return;
    }
    await navigator.clipboard.writeText(state.lastTripText);
    byId("copyTripBtn").textContent = tr("copied");
    setTimeout(() => {
      byId("copyTripBtn").textContent = tr("copySettlement");
    }, COPY_FEEDBACK_MS);
  };

  byId("clearTripBtn").onclick = () => {
    state.tripReceipts = [];
    persistSessionState();
    refreshTripSettlement();
  };

  const uploadBox = byId("uploadBox");
  const fileInput = byId("fileInput");

  fileInput.addEventListener("change", (event) => {
    if (event.target.files[0]) {
      runUploadedAnalysis(event.target.files[0]);
    }
  });

  uploadBox.addEventListener("dragover", (event) => {
    event.preventDefault();
    uploadBox.classList.add("dragover");
  });

  uploadBox.addEventListener("dragleave", () => {
    uploadBox.classList.remove("dragover");
  });

  uploadBox.addEventListener("drop", (event) => {
    event.preventDefault();
    uploadBox.classList.remove("dragover");
    if (event.dataTransfer.files[0]) {
      runUploadedAnalysis(event.dataTransfer.files[0]);
    }
  });
}

bindReceiptControls();
bindExportAndUploadEvents();
applyLanguage();
refreshHealth();
loadSampleCards();
if (state.tripReceipts.length > 0) {
  refreshTripSettlement();
}
