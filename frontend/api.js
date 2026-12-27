/**
 * Centralized HTTP API client for SplitCheckLocal.
 * Routes every frontend request through relative /api/... endpoints, supports
 * AbortSignal cancellation for rapid receipt switching, and extracts clean FastAPI
 * error messages instead of exposing raw JSON bodies.
 */

/**
 * Parse a JSON response or throw an Error containing the backend status and message.
 * @param {Response} response Fetch API response object.
 * @param {string} label Human-readable endpoint label for error context.
 * @returns {Promise<any>} Decoded JSON response payload.
 */
async function parseJsonOrThrow(response, label) {
  if (!response.ok) {
    const raw = await response.text();
    let message = raw;
    try {
      const parsed = JSON.parse(raw);
      if (parsed && typeof parsed.detail === "string") {
        message = parsed.detail;
      }
    } catch {
      // Fall back to plain response text when body is not JSON
    }
    throw new Error(`${label} (HTTP ${response.status}): ${message}`);
  }
  return response.json();
}

/**
 * Fetch application and local VisionPsy2-850M server health status.
 * @returns {Promise<Object>} Payload matching FastAPI HealthResponse.
 */
export async function fetchHealth() {
  const response = await fetch("/api/health");
  return parseJsonOrThrow(response, "Health API");
}

/**
 * Fetch the bundled Track 01 benchmark sample receipts metadata.
 * @returns {Promise<Array<Object>>} Array of SampleReceiptMeta objects.
 */
export async function fetchSamples() {
  const response = await fetch("/api/samples");
  return parseJsonOrThrow(response, "Samples API");
}

/**
 * Analyze one bundled sample receipt using the local VisionPsy2-850M pipeline.
 * @param {string} sampleId Sample identifier from /api/samples.
 * @param {AbortSignal} [signal] Optional AbortSignal to cancel superseded requests.
 * @returns {Promise<Object>} Payload matching FastAPI AnalyzeReceiptResponse.
 */
export async function analyzeSample(sampleId, signal) {
  const response = await fetch(`/api/analyze-sample/${encodeURIComponent(sampleId)}`, {
    method: "POST",
    signal,
  });
  return parseJsonOrThrow(response, "Analyze Sample API");
}

/**
 * Upload and analyze a local receipt image file with optional clockwise rotation.
 * @param {File} file User-selected image File object.
 * @param {number} [rotate=0] Extra clockwise rotation in degrees (0, 90, 180, 270).
 * @param {AbortSignal} [signal] Optional AbortSignal to cancel superseded uploads.
 * @returns {Promise<Object>} Payload matching FastAPI AnalyzeReceiptResponse.
 */
export async function analyzeUploadedFile(file, rotate = 0, signal) {
  const form = new FormData();
  form.append("file", file);

  const response = await fetch(`/api/analyze?rotate=${encodeURIComponent(rotate)}`, {
    method: "POST",
    body: form,
    signal,
  });
  return parseJsonOrThrow(response, "Analyze Upload API");
}

/**
 * Re-run deterministic math verification after inline user edits.
 * @param {Object} receipt Edited ParsedReceipt object.
 * @returns {Promise<Object>} Updated MathAuditReport object.
 */
export async function reauditReceipt(receipt) {
  const response = await fetch("/api/audit", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(receipt),
  });
  return parseJsonOrThrow(response, "Audit API");
}

/**
 * Compute penny-exact per-diner totals for the current receipt and item assignments.
 * @param {Object} payload SplitRequest object with receipt, diners, assignments, and mode.
 * @returns {Promise<Object>} Payload matching FastAPI SplitResponse.
 */
export async function requestSplit(payload) {
  const response = await fetch("/api/split", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return parseJsonOrThrow(response, "Split API");
}

/**
 * Aggregate multiple saved receipts and compute minimal Who-Pays-Whom transfer instructions.
 * @param {Object} payload TripSettlementRequest holding receipt entries and payers.
 * @returns {Promise<Object>} Payload matching FastAPI TripSettlementResponse.
 */
export async function requestTripSettlement(payload) {
  const response = await fetch("/api/settle", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return parseJsonOrThrow(response, "Settle API");
}
