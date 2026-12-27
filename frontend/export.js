/**
 * Offline client-side export utilities for SplitCheckLocal.
 * Renders HiDPI PNG split summary cards and side-by-side redacted-receipt proof cards
 * via native HTML5 Canvas, plus RFC-4180 CSV tables with zero third-party dependencies.
 */

import { formatReconcileNote, t } from "/static/i18n.js";

const CARD_WIDTH_PX = 820;
const PROOF_RECEIPT_COL_PX = 380;
const PROOF_GAP_PX = 24;
const CARD_PADDING_PX = 36;
const CARD_SCALE = 2;
const SANS_FONT = '-apple-system, BlinkMacSystemFont, "PingFang SC", sans-serif';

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
 * Sanitize merchant names into clean filename slugs while preserving CJK/Unicode names.
 * @param {string} raw Merchant name string.
 * @returns {string} Filesystem-safe slug.
 */
function toSlug(raw) {
  return (
    String(raw || "receipt")
      .trim()
      .toLowerCase()
      .replace(/[^\p{L}\p{N}]+/gu, "-")
      .replace(/^-+|-+$/g, "")
      .slice(0, 48) || "receipt"
  );
}

/**
 * Truncate text with an ellipsis so Canvas labels never collide with right-aligned values.
 * @param {CanvasRenderingContext2D} ctx Active 2D canvas context with font already set.
 * @param {string} text Candidate string to draw.
 * @param {number} maxWidth Maximum allowed horizontal width in CSS pixels.
 * @returns {string} Original or cleanly ellipsized text guaranteed to fit within maxWidth.
 */
function fitText(ctx, text, maxWidth) {
  const str = String(text || "");
  if (ctx.measureText(str).width <= maxWidth) {
    return str;
  }
  let cut = str;
  while (cut.length > 2 && ctx.measureText(`${cut}...`).width > maxWidth) {
    cut = cut.slice(0, -1);
  }
  return `${cut}...`;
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
 * Load an HTMLImageElement from a local or data URI asynchronously.
 * @param {string} src Image URL or base64 data URI.
 * @returns {Promise<HTMLImageElement>} Loaded image instance.
 */
function loadImageElement(src) {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.onload = () => resolve(img);
    img.onerror = () => reject(new Error("Could not load receipt image for canvas export."));
    img.src = src;
  });
}

/**
 * Draw the split-summary panel (header, badge, total bar, diner cards, footer note).
 * @param {CanvasRenderingContext2D} ctx Scaled 2D canvas context.
 * @param {number} offsetX Horizontal panel origin in CSS pixels.
 * @param {number} panelW Panel width in CSS pixels.
 * @param {Object} receipt ParsedReceipt object.
 * @param {Object} splitData SplitResponse object.
 * @param {boolean} auditPassed Whether deterministic math audit passed.
 * @param {"en"|"zh"} lang Active UI locale.
 * @param {string|null} footerNote Localized reconciliation or warning note.
 */
function drawSplitPanel(ctx, offsetX, panelW, receipt, splitData, auditPassed, lang, footerNote) {
  const shares = splitData.shares || [];
  const leftX = offsetX + CARD_PADDING_PX;
  const innerW = panelW - CARD_PADDING_PX * 2;

  const badgeText = auditPassed ? t(lang, "cardVerified") : t(lang, "cardReview");
  ctx.font = `700 12px ${SANS_FONT}`;
  const pillW = Math.max(124, Math.ceil(ctx.measureText(badgeText).width) + 34);
  const pillX = offsetX + panelW - CARD_PADDING_PX - pillW;

  ctx.fillStyle = "#e8eef6";
  ctx.font = `700 22px ${SANS_FONT}`;
  const maxTitleW = Math.max(160, pillX - leftX - 16);
  ctx.fillText(fitText(ctx, receipt.merchant || "SplitCheckLocal", maxTitleW), leftX, 62);

  ctx.fillStyle = "#8fa1b8";
  ctx.font = `500 13px ${SANS_FONT}`;
  ctx.fillText(fitText(ctx, t(lang, "cardSubtitle"), maxTitleW), leftX, 86);

  ctx.font = `700 12px ${SANS_FONT}`;
  ctx.fillStyle = auditPassed ? "rgba(34, 197, 94, 0.18)" : "rgba(239, 68, 68, 0.18)";
  ctx.beginPath();
  ctx.roundRect(pillX, 40, pillW, 30, 15);
  ctx.fill();
  ctx.fillStyle = auditPassed ? "#86efac" : "#fca5a5";
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillText(badgeText, pillX + pillW / 2, 55);
  ctx.textAlign = "left";
  ctx.textBaseline = "alphabetic";

  // Grand total highlight bar
  ctx.fillStyle = "#18202c";
  ctx.beginPath();
  ctx.roundRect(leftX, 106, innerW, 48, 10);
  ctx.fill();

  ctx.fillStyle = "#8fa1b8";
  ctx.font = `600 13px ${SANS_FONT}`;
  ctx.fillText(t(lang, "cardTotalBar"), leftX + 16, 135);

  ctx.fillStyle = "#86efac";
  ctx.font = "700 20px ui-monospace, Menlo, monospace";
  const totalLabel = `${splitData.currency} ${Number(splitData.grand_total).toFixed(2)}`;
  const totalWidth = ctx.measureText(totalLabel).width;
  ctx.fillText(totalLabel, leftX + innerW - 16 - totalWidth, 137);

  // Per-diner breakdown cards
  let cursorY = 176;
  shares.forEach((share) => {
    ctx.fillStyle = "#18202c";
    ctx.strokeStyle = "#253041";
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.roundRect(leftX, cursorY, innerW, 62, 10);
    ctx.fill();
    ctx.stroke();

    const amountText = `${splitData.currency} ${share.total_owed.toFixed(2)}`;
    ctx.font = "700 18px ui-monospace, Menlo, monospace";
    const amountW = ctx.measureText(amountText).width;
    const maxRowTextW = Math.max(160, innerW - amountW - 48);

    ctx.fillStyle = "#e8eef6";
    ctx.font = `700 16px ${SANS_FONT}`;
    ctx.fillText(fitText(ctx, share.diner, maxRowTextW), leftX + 16, cursorY + 26);

    const detail =
      `${t(lang, "shareMetaItems")} ${share.items_subtotal.toFixed(2)} · ` +
      `${t(lang, "shareMetaTax")} ${share.tax_share.toFixed(2)} · ` +
      `${t(lang, "shareMetaSvc")} ${share.service_charge_share.toFixed(2)} · ` +
      `${t(lang, "shareMetaTip")} ${share.tip_share.toFixed(2)}` +
      (share.discount_share > 0
        ? ` · ${t(lang, "shareMetaDisc")} -${share.discount_share.toFixed(2)}`
        : "");
    ctx.fillStyle = "#8fa1b8";
    ctx.font = `400 12px ${SANS_FONT}`;
    ctx.fillText(fitText(ctx, detail, maxRowTextW), leftX + 16, cursorY + 48);

    ctx.fillStyle = "#86efac";
    ctx.font = "700 18px ui-monospace, Menlo, monospace";
    ctx.fillText(amountText, leftX + innerW - 16 - amountW, cursorY + 38);

    cursorY += 74;
  });

  if (footerNote) {
    ctx.fillStyle = Number(splitData.unbalanced_delta || 0) !== 0 ? "#fbbf24" : "#8fa1b8";
    ctx.font = `400 11.5px ${SANS_FONT}`;
    ctx.fillText(fitText(ctx, footerNote, innerW), leftX, cursorY + 14);
  }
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
  const footerNote = formatReconcileNote(lang, splitData);
  const baseHeight = 200 + shares.length * 76 + (footerNote ? 34 : 0);

  const canvas = document.createElement("canvas");
  canvas.width = CARD_WIDTH_PX * CARD_SCALE;
  canvas.height = baseHeight * CARD_SCALE;

  const ctx = canvas.getContext("2d");
  ctx.scale(CARD_SCALE, CARD_SCALE);

  ctx.fillStyle = "#0b0f14";
  ctx.fillRect(0, 0, CARD_WIDTH_PX, baseHeight);

  ctx.fillStyle = "#121821";
  ctx.strokeStyle = "#253041";
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.roundRect(16, 16, CARD_WIDTH_PX - 32, baseHeight - 32, 16);
  ctx.fill();
  ctx.stroke();

  drawSplitPanel(ctx, 0, CARD_WIDTH_PX, receipt, splitData, auditPassed, lang, footerNote);

  canvas.toBlob((blob) => {
    if (blob) {
      triggerDownload(blob, `splitcheck-${toSlug(receipt.merchant)}.png`);
    }
  }, "image/png");
}

/**
 * Render and download a side-by-side proof PNG pairing the redacted receipt with the split card.
 * @param {Object} receipt ParsedReceipt currently displayed.
 * @param {Object} splitData SplitResponse returned by /api/split.
 * @param {boolean} auditPassed Whether deterministic math audit passed.
 * @param {string} receiptImgUrl Local redacted PNG data URI or receipt preview URL.
 * @param {"en"|"zh"} [lang="en"] Active UI language for labels.
 * @returns {Promise<void>}
 */
export async function downloadCombinedProofPng(
  receipt,
  splitData,
  auditPassed,
  receiptImgUrl,
  lang = "en"
) {
  if (!receiptImgUrl) {
    downloadSplitCardPng(receipt, splitData, auditPassed, lang);
    return;
  }

  const shares = splitData.shares || [];
  const footerNote = formatReconcileNote(lang, splitData);
  const panelHeight = 200 + shares.length * 76 + (footerNote ? 34 : 0);
  const totalHeight = Math.max(panelHeight, 520);
  const totalWidth = PROOF_RECEIPT_COL_PX + PROOF_GAP_PX + CARD_WIDTH_PX;

  const receiptImg = await loadImageElement(receiptImgUrl);
  const canvas = document.createElement("canvas");
  canvas.width = totalWidth * CARD_SCALE;
  canvas.height = totalHeight * CARD_SCALE;

  const ctx = canvas.getContext("2d");
  ctx.scale(CARD_SCALE, CARD_SCALE);

  ctx.fillStyle = "#0b0f14";
  ctx.fillRect(0, 0, totalWidth, totalHeight);

  // Outer frame spanning both redacted receipt preview and split summary panel
  ctx.fillStyle = "#121821";
  ctx.strokeStyle = "#253041";
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.roundRect(16, 16, totalWidth - 32, totalHeight - 32, 16);
  ctx.fill();
  ctx.stroke();

  // Left column: contained redacted receipt image inside a dark matte inset box
  const boxX = 32;
  const boxY = 36;
  const boxW = PROOF_RECEIPT_COL_PX - 32;
  const boxH = totalHeight - 98;
  ctx.fillStyle = "#080b0f";
  ctx.strokeStyle = "#253041";
  ctx.lineWidth = 1;
  ctx.beginPath();
  ctx.roundRect(boxX, boxY, boxW, boxH, 12);
  ctx.fill();
  ctx.stroke();

  const scale = Math.min((boxW - 16) / receiptImg.width, (boxH - 16) / receiptImg.height);
  const drawW = receiptImg.width * scale;
  const drawH = receiptImg.height * scale;
  const drawX = boxX + (boxW - drawW) / 2;
  const drawY = boxY + (boxH - drawH) / 2;
  ctx.drawImage(receiptImg, drawX, drawY, drawW, drawH);

  ctx.fillStyle = "#8fa1b8";
  ctx.font = `500 11.5px ${SANS_FONT}`;
  ctx.textAlign = "center";
  ctx.fillText(t(lang, "proofReceiptCaption"), boxX + boxW / 2, totalHeight - 36);
  ctx.textAlign = "left";

  // Right column: reuse identical split breakdown panel
  drawSplitPanel(
    ctx,
    PROOF_RECEIPT_COL_PX + PROOF_GAP_PX - 16,
    CARD_WIDTH_PX,
    receipt,
    splitData,
    auditPassed,
    lang,
    footerNote
  );

  canvas.toBlob((blob) => {
    if (blob) {
      triggerDownload(blob, `splitcheck-proof-${toSlug(receipt.merchant)}.png`);
    }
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

  // Prepend UTF-8 BOM so Microsoft Excel opens CJK dish and diner names cleanly
  const blob = new Blob(["\uFEFF" + rows.join("\n") + "\n"], {
    type: "text/csv;charset=utf-8;",
  });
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
