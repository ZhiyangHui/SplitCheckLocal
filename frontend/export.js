/**
 * Offline client-side export utilities for SplitCheckLocal.
 * Renders HiDPI PNG split summary cards via native HTML5 Canvas and generates
 * RFC-4180 CSV tables without any network calls or third-party libraries.
 */

import { t } from "/static/i18n.js";

const CARD_WIDTH_PX = 820;
const CARD_PADDING_PX = 36;
const CARD_SCALE = 2;

/**
 * Trigger a browser download for a Blob object with a sanitized filename.
 * @param {Blob} blob File payload to save locally.
 * @param {string} filename Target download filename.
 */
function triggerDownload(blob, filename) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

/**
 * Sanitize merchant names into clean lowercase filename slugs.
 * @param {string} raw Merchant name string.
 * @returns {string} Filesystem-safe slug.
 */
function toSlug(raw) {
  return String(raw || "receipt")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "") || "receipt";
}

/**
 * Escape a single CSV cell value per RFC-4180 quoting rules.
 * @param {string|number} value Cell value.
 * @returns {string} Properly escaped CSV field.
 */
function csvCell(value) {
  const str = String(value ?? "");
  if (str.includes(",") || str.includes("\"") || str.includes("\n")) {
    return `"${str.replaceAll("\"", "\"\"")}"`;
  }
  return str;
}

/**
 * Render and download a crisp HiDPI PNG split summary card for group chat sharing.
 * @param {Object} receipt ParsedReceipt currently displayed.
 * @param {Object} splitData SplitResponse returned by /api/split.
 * @param {boolean} auditPassed Whether deterministic math audit passed.
 * @param {"en"|"zh"} [lang="en"] Active UI language for card labels.
 */
export function downloadSplitCardPng(receipt, splitData, auditPassed, lang = "en") {
  const shares = splitData.shares || [];
  const baseHeight = 200 + shares.length * 76 + (splitData.penny_adjustment_note ? 32 : 0);

  const canvas = document.createElement("canvas");
  canvas.width = CARD_WIDTH_PX * CARD_SCALE;
  canvas.height = baseHeight * CARD_SCALE;

  const ctx = canvas.getContext("2d");
  ctx.scale(CARD_SCALE, CARD_SCALE);

  // Dark slate background card
  ctx.fillStyle = "#0b0f14";
  ctx.fillRect(0, 0, CARD_WIDTH_PX, baseHeight);

  ctx.fillStyle = "#121821";
  ctx.strokeStyle = "#253041";
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.roundRect(16, 16, CARD_WIDTH_PX - 32, baseHeight - 32, 16);
  ctx.fill();
  ctx.stroke();

  // Header brand and verification pill
  const sansFont = '-apple-system, BlinkMacSystemFont, "PingFang SC", sans-serif';
  ctx.fillStyle = "#e8eef6";
  ctx.font = `700 22px ${sansFont}`;
  ctx.fillText(receipt.merchant || "SplitCheckLocal", CARD_PADDING_PX, 62);

  ctx.fillStyle = "#8fa1b8";
  ctx.font = `500 13px ${sansFont}`;
  ctx.fillText(t(lang, "cardSubtitle"), CARD_PADDING_PX, 86);

  const badgeText = auditPassed ? t(lang, "cardVerified") : t(lang, "cardReview");
  ctx.fillStyle = auditPassed ? "rgba(34, 197, 94, 0.18)" : "rgba(239, 68, 68, 0.18)";
  ctx.beginPath();
  ctx.roundRect(CARD_WIDTH_PX - 196, 40, 158, 30, 15);
  ctx.fill();
  ctx.fillStyle = auditPassed ? "#86efac" : "#fca5a5";
  ctx.font = `700 12px ${sansFont}`;
  ctx.fillText(badgeText, CARD_WIDTH_PX - 170, 59);

  // Grand total bar
  ctx.fillStyle = "#18202c";
  ctx.beginPath();
  ctx.roundRect(CARD_PADDING_PX, 106, CARD_WIDTH_PX - CARD_PADDING_PX * 2, 48, 10);
  ctx.fill();

  ctx.fillStyle = "#8fa1b8";
  ctx.font = `600 13px ${sansFont}`;
  ctx.fillText(t(lang, "cardTotalBar"), CARD_PADDING_PX + 16, 135);

  ctx.fillStyle = "#86efac";
  ctx.font = "700 20px ui-monospace, Menlo, monospace";
  const totalLabel = `${splitData.currency} ${Number(splitData.grand_total).toFixed(2)}`;
  const totalWidth = ctx.measureText(totalLabel).width;
  ctx.fillText(totalLabel, CARD_WIDTH_PX - CARD_PADDING_PX - 16 - totalWidth, 137);

  // Per-diner breakdown rows
  let cursorY = 176;
  shares.forEach((share) => {
    ctx.fillStyle = "#18202c";
    ctx.strokeStyle = "#253041";
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.roundRect(CARD_PADDING_PX, cursorY, CARD_WIDTH_PX - CARD_PADDING_PX * 2, 62, 10);
    ctx.fill();
    ctx.stroke();

    ctx.fillStyle = "#e8eef6";
    ctx.font = `700 16px ${sansFont}`;
    ctx.fillText(share.diner, CARD_PADDING_PX + 16, cursorY + 26);

    const detail =
      `${t(lang, "shareMetaItems")} ${share.items_subtotal.toFixed(2)} · ` +
      `${t(lang, "shareMetaTax")} ${share.tax_share.toFixed(2)} · ` +
      `${t(lang, "shareMetaSvc")} ${share.service_charge_share.toFixed(2)} · ` +
      `${t(lang, "shareMetaTip")} ${share.tip_share.toFixed(2)}` +
      (share.discount_share > 0
        ? ` · ${t(lang, "shareMetaDisc")} -${share.discount_share.toFixed(2)}`
        : "");
    ctx.fillStyle = "#8fa1b8";
    ctx.font = `400 12px ${sansFont}`;
    ctx.fillText(detail, CARD_PADDING_PX + 16, cursorY + 48);

    const amountText = `${splitData.currency} ${share.total_owed.toFixed(2)}`;
    ctx.fillStyle = "#86efac";
    ctx.font = "700 18px ui-monospace, Menlo, monospace";
    const amountW = ctx.measureText(amountText).width;
    ctx.fillText(amountText, CARD_WIDTH_PX - CARD_PADDING_PX - 16 - amountW, cursorY + 38);

    cursorY += 74;
  });

  if (splitData.penny_adjustment_note) {
    ctx.fillStyle = "#8fa1b8";
    ctx.font = "400 11.5px -apple-system, BlinkMacSystemFont, sans-serif";
    ctx.fillText(splitData.penny_adjustment_note, CARD_PADDING_PX, cursorY + 12);
  }

  canvas.toBlob((blob) => {
    if (!blob) {
      return;
    }
    triggerDownload(blob, `splitcheck-${toSlug(receipt.merchant)}.png`);
  }, "image/png");
}

/**
 * Build and download a CSV breakdown of every diner's share and totals.
 * @param {Object} receipt ParsedReceipt currently displayed.
 * @param {Object} splitData SplitResponse returned by /api/split.
 */
export function downloadSplitCsv(receipt, splitData) {
  const headers = [
    "Merchant",
    "Currency",
    "Diner",
    "ItemsSubtotal",
    "TaxShare",
    "ServiceChargeShare",
    "TipShare",
    "DiscountShare",
    "TotalOwed",
    "AssignedItems",
  ];
  const rows = [headers.map(csvCell).join(",")];

  (splitData.shares || []).forEach((share) => {
    const itemSummary = share.assigned_items
      .map((entry) => `${entry.name} (${entry.share_amount.toFixed(2)})`)
      .join("; ");
    rows.push(
      [
        receipt.merchant,
        splitData.currency,
        share.diner,
        share.items_subtotal.toFixed(2),
        share.tax_share.toFixed(2),
        share.service_charge_share.toFixed(2),
        share.tip_share.toFixed(2),
        share.discount_share.toFixed(2),
        share.total_owed.toFixed(2),
        itemSummary,
      ]
        .map(csvCell)
        .join(",")
    );
  });

  const blob = new Blob([rows.join("\n") + "\n"], { type: "text/csv;charset=utf-8;" });
  triggerDownload(blob, `splitcheck-${toSlug(receipt.merchant)}.csv`);
}

/**
 * Download an inline PNG data URL (such as a locally redacted receipt) directly to disk.
 * @param {string} dataUrl Base64 PNG data URL.
 * @param {string} merchant Merchant name for filename slugging.
 */
export function downloadDataUrlPng(dataUrl, merchant) {
  const link = document.createElement("a");
  link.href = dataUrl;
  link.download = `splitcheck-redacted-${toSlug(merchant)}.png`;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
}
