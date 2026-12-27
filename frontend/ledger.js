/**
 * Multi-receipt trip ledger and Who-Pays-Whom settlement UI module.
 * Encapsulates browser localStorage persistence, localized settlement clipboard text,
 * and DOM rendering for Section 5 so app.js stays compact and focused.
 */

import { requestTripSettlement } from "/static/api.js";
import { t } from "/static/i18n.js";

const STORAGE_KEY_DINERS = "splitcheck_diners_v1";
const STORAGE_KEY_TRIP = "splitcheck_trip_v1";

/**
 * Safely parse a JSON payload from localStorage with fallback on error.
 * @param {string} key LocalStorage key.
 * @param {any} fallback Default value when absent or corrupted.
 * @returns {any} Restored value or fallback.
 */
export function loadStoredJson(key, fallback) {
  try {
    const raw = localStorage.getItem(key);
    return raw ? JSON.parse(raw) : fallback;
  } catch {
    return fallback;
  }
}

/**
 * Restore persisted diners list and trip receipt entries from localStorage.
 * @param {Array<string>} defaultDiners Fallback diner list when none stored.
 * @returns {{ diners: Array<string>, tripReceipts: Array<Object> }} Restored session slices.
 */
export function loadSessionState(defaultDiners) {
  return {
    diners: loadStoredJson(STORAGE_KEY_DINERS, [...defaultDiners]),
    tripReceipts: loadStoredJson(STORAGE_KEY_TRIP, []),
  };
}

/**
 * Persist diners list and multi-receipt trip ledger into browser localStorage.
 * @param {Array<string>} diners Active diner names.
 * @param {Array<Object>} tripReceipts Saved TripReceiptEntry snapshots.
 */
export function persistSessionState(diners, tripReceipts) {
  try {
    localStorage.setItem(STORAGE_KEY_DINERS, JSON.stringify(diners));
    localStorage.setItem(STORAGE_KEY_TRIP, JSON.stringify(tripReceipts));
  } catch {
    // Ignore quota or private-mode storage errors
  }
}

/**
 * Escape HTML special characters before injecting receipt text into DOM markup.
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
 * Format a localized plain-text trip settlement summary for clipboard sharing.
 * @param {"en"|"zh"} lang Active UI language code.
 * @param {Object} data TripSettlementResponse from /api/settle.
 * @returns {string} Localized settlement instructions.
 */
export function formatLocalizedTripText(lang, data) {
  if (lang === "en") {
    return data.summary_text;
  }
  const lines = [
    t(lang, "copyTripHeader", { count: data.receipt_count }),
    "==============================================",
  ];
  data.settlements.forEach((group) => {
    lines.push(
      t(lang, "ledgerMeta", {
        currency: group.currency,
        count: group.receipt_count,
        total: group.total_spend.toFixed(2),
      })
    );
    if (group.transfers.length === 0) {
      lines.push(`  ${t(lang, "allSettled")}`);
    } else {
      group.transfers.forEach((tx) => {
        lines.push(
          `  ${tx.from_diner} ${t(lang, "paysVerb")} ${tx.to_diner}: ` +
            `${group.currency} ${tx.amount.toFixed(2)}`
        );
      });
    }
  });
  return lines.join("\n");
}

/**
 * Fetch POST /api/settle and render Section 5 saved pills, net balances, and transfers.
 * @param {Object} options Rendering context and mutation callbacks.
 * @param {"en"|"zh"} options.lang Active UI language.
 * @param {Array<Object>} options.tripReceipts Current list of saved TripReceiptEntry items.
 * @param {Function} options.onRemoveReceipt Callback invoked with receiptId to remove.
 * @param {Function} [options.onLoadReceipt] Optional callback invoked when a saved pill is clicked.
 * @returns {Promise<string>} Formatted plain-text settlement summary for clipboard copy.
 */
export async function renderTripLedgerSection({
  lang,
  tripReceipts,
  onRemoveReceipt,
  onLoadReceipt,
}) {
  const section = document.getElementById("tripSection");
  if (tripReceipts.length === 0) {
    section.style.display = "none";
    return "";
  }

  section.style.display = "block";
  const listEl = document.getElementById("tripReceiptsList");
  listEl.innerHTML = "";

  tripReceipts.forEach((entry) => {
    const totalNum = Number(entry.receipt.total || 0).toFixed(2);
    const pill = document.createElement("span");
    pill.className = "trip-pill trip-pill-clickable";
    pill.title = t(lang, "tripLoadTitle");
    pill.innerHTML =
      `<strong>${escapeHtml(entry.receipt.merchant)}</strong> ` +
      `<span>${escapeHtml(entry.receipt.currency)} ${totalNum}</span> ` +
      `<span style="color:var(--muted);">${escapeHtml(t(lang, "paidByInline"))} ` +
      `${escapeHtml(entry.paid_by)}</span> ` +
      `<button title="Remove receipt">&times;</button>`;
    pill.onclick = () => {
      if (onLoadReceipt) {
        onLoadReceipt(entry);
      }
    };
    pill.querySelector("button").onclick = (event) => {
      event.stopPropagation();
      onRemoveReceipt(entry.receipt_id);
    };
    listEl.appendChild(pill);
  });

  const data = await requestTripSettlement({ receipts: tripReceipts });
  const body = document.getElementById("tripSettlementBody");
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
        ? `<div class="reconcile-note">${escapeHtml(t(lang, "allSettled"))}</div>`
        : group.transfers
            .map(
              (tx) => `
              <div class="transfer-row">
                <span>
                  <strong>${escapeHtml(tx.from_diner)}</strong>
                  ${escapeHtml(t(lang, "paysVerb"))}
                  <strong>${escapeHtml(tx.to_diner)}</strong>
                </span>
                <span class="transfer-amt">
                  ${escapeHtml(group.currency)} ${tx.amount.toFixed(2)}
                </span>
              </div>`
            )
            .join("");

    const heading = t(lang, "ledgerMeta", {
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

  return formatLocalizedTripText(lang, data);
}
