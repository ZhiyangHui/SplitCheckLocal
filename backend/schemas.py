"""Pydantic data models for receipt parsing, deterministic auditing, and bill splitting.

Defines the wire contract shared across the local VisionPsy2 client, deterministic
math verifier, penny-exact splitter, and FastAPI endpoints.
"""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field

# Valid confidence ratings emitted by VisionPsy2-850M or inline human verification
ConfidenceLevel = Literal["high", "medium", "low"]

# Overall visual legibility classification reported for a receipt image
ImageQualityLevel = Literal["clear", "moderate", "blurry_or_damaged"]

# Audit issue severities: "error" blocks clean pass; "warning" flags manual review hints
AuditSeverity = Literal["error", "warning"]

# Distribution strategy for shared tax, service charge, tip, and discount amounts
ExtraSplitMode = Literal["proportional", "equal"]


class ReceiptItem(BaseModel):
    """Single line item extracted from a receipt (monetary values in receipt currency)."""

    id: str = Field(..., description="Stable line item identifier within a receipt")
    name: str = Field(..., description="Dish or merchandise description without qty prefix")
    quantity: float = Field(default=1.0, ge=0.0, description="Item count (>= 0)")
    unit_price: Optional[float] = Field(default=None, description="Per-unit price if printed")
    line_total: float = Field(..., description="Extended line price (qty * unit_price)")
    confidence: ConfidenceLevel = Field(default="high")
    visual_note: Optional[str] = Field(default=None, description="Blur/stain or correction note")


class ParsedReceipt(BaseModel):
    """Structured receipt representation; discount is stored as a non-negative magnitude."""

    merchant: str = Field(default="Unknown Merchant")
    currency: str = Field(default="USD", description="ISO-like 3-letter currency code")
    date: Optional[str] = Field(default=None, description="Printed receipt date if visible")
    items: list[ReceiptItem] = Field(default_factory=list)
    subtotal: Optional[float] = Field(default=None)
    tax: float = Field(default=0.0)
    service_charge: float = Field(default=0.0)
    tip: float = Field(default=0.0)
    discount: float = Field(default=0.0, description="Non-negative discount subtracted from total")
    total: Optional[float] = Field(default=None)
    image_quality: ImageQualityLevel = Field(default="clear")
    uncertainty_notes: list[str] = Field(default_factory=list)


class AuditIssue(BaseModel):
    """Single discrepancy or visual warning produced by the deterministic math auditor."""

    code: str
    severity: AuditSeverity
    field: str
    message: str
    expected_value: Optional[float] = None
    observed_value: Optional[float] = None
    delta: Optional[float] = None


class MathAuditReport(BaseModel):
    """Deterministic arithmetic and visual-confidence audit report for a receipt."""

    passed: bool
    computed_items_sum: float
    computed_grand_total: float
    reported_subtotal: Optional[float] = None
    reported_total: Optional[float] = None
    subtotal_delta: float = 0.0
    total_delta: float = 0.0
    low_confidence_item_ids: list[str] = Field(default_factory=list)
    discrepancy_hints: list[str] = Field(default_factory=list)
    issues: list[AuditIssue] = Field(default_factory=list)


class CorrectionStep(BaseModel):
    """Audit trail record describing an automated self-healing or reconciliation action."""

    stage: str
    action: str
    detail: str
    changed_fields: list[str] = Field(default_factory=list)


class PassTrace(BaseModel):
    """Raw prompt, text response, and wall-clock latency for one VisionPsy2 inference call."""

    pass_name: str
    prompt_used: str
    raw_model_text: str
    latency_ms: float
    image_variant: str


class PreprocessInfo(BaseModel):
    """Diagnostics showing smartphone EXIF orientation, deskew, border trimming, and resizing."""

    original_width: int
    original_height: int
    processed_width: int
    processed_height: int
    exif_transposed: bool = False
    manual_rotation_deg: int = 0
    deskew_angle_deg: float = 0.0
    border_trimmed: bool = False
    resized: bool = False


class AnalyzeReceiptResponse(BaseModel):
    """Full pipeline payload pairing raw Pass-1 outputs against reconciled final results."""

    model_name: str
    raw_receipt: ParsedReceipt
    raw_audit: MathAuditReport
    final_receipt: ParsedReceipt
    final_audit: MathAuditReport
    second_pass_triggered: bool
    auto_corrections: list[CorrectionStep] = Field(default_factory=list)
    needs_human_review: bool
    traces: list[PassTrace] = Field(default_factory=list)
    pass2_crop_data_url: Optional[str] = None
    redacted_preview_data_url: Optional[str] = None
    sensitive_fields: list[str] = Field(default_factory=list)
    preprocess: Optional[PreprocessInfo] = None
    total_latency_ms: float


class RedactResponse(BaseModel):
    """Response payload for standalone local receipt footer privacy redaction."""

    mode: Literal["blur", "solid"]
    start_ratio: float
    redacted_data_url: str


class ItemAssignment(BaseModel):
    """Mapping from one receipt line item to the diners sharing that item."""

    item_id: str
    diners: list[str] = Field(..., min_length=1)


class SplitRequest(BaseModel):
    """Input payload for calculating per-diner bill totals."""

    receipt: ParsedReceipt
    diners: list[str] = Field(..., min_length=1)
    assignments: list[ItemAssignment] = Field(default_factory=list)
    extra_split_mode: ExtraSplitMode = Field(default="proportional")


class AssignedItemShare(BaseModel):
    """Single item portion allocated to one diner."""

    item_id: str
    name: str
    share_amount: float
    split_ways: int


class DinerShare(BaseModel):
    """Itemized and total amount owed by one diner after extras and cent reconciliation."""

    diner: str
    items_subtotal: float
    tax_share: float
    service_charge_share: float
    tip_share: float
    discount_share: float
    total_owed: float
    assigned_items: list[AssignedItemShare]


class SplitResponse(BaseModel):
    """Penny-exact group split breakdown and copy-ready plain-text summary."""

    currency: str
    grand_total: float
    reconciled_sum: float
    penny_adjustment_note: Optional[str] = None
    penny_adjustment_cents: int = 0
    penny_adjustment_diners: list[str] = Field(default_factory=list)
    unbalanced_delta: float = 0.0
    shares: list[DinerShare]
    summary_text: str


class VisionServerHealth(BaseModel):
    """Connectivity status of the local llama-server VisionPsy2-850M endpoint."""

    ok: bool
    url: str
    status_code: Optional[int] = None
    error: Optional[str] = None


class HealthResponse(BaseModel):
    """Top-level health response for the FastAPI application and local VLM server."""

    app: str
    version: str
    model: str
    visionpsy_server: VisionServerHealth


class SampleReceiptMeta(BaseModel):
    """Metadata and ground-truth reference for one bundled benchmark receipt."""

    id: str
    title: str
    difficulty: str
    filename: str
    description: str
    image_url: str
    expected: dict


class TripReceiptEntry(BaseModel):
    """One verified receipt inside a multi-receipt trip ledger, including who paid."""

    receipt_id: str
    paid_by: str = Field(..., min_length=1, description="Diner who paid the merchant upfront")
    receipt: ParsedReceipt
    diners: list[str] = Field(..., min_length=1)
    assignments: list[ItemAssignment] = Field(default_factory=list)
    extra_split_mode: ExtraSplitMode = Field(default="proportional")

    def to_split_request(self) -> SplitRequest:
        """Convert this trip entry into a standard single-receipt SplitRequest.

        Returns:
            SplitRequest with matching receipt, diners, assignments, and split mode.
        """
        return SplitRequest(
            receipt=self.receipt,
            diners=self.diners,
            assignments=self.assignments,
            extra_split_mode=self.extra_split_mode,
        )


class TripSettlementRequest(BaseModel):
    """Input payload for settling balances across multiple receipts in a single outing."""

    receipts: list[TripReceiptEntry] = Field(..., min_length=1)


class PersonBalance(BaseModel):
    """Aggregated upfront payment, consumed share, and net balance for one diner."""

    diner: str
    total_paid: float
    total_owed: float
    net_balance: float = Field(..., description="Positive means receive money; negative means pay")


class TransferInstruction(BaseModel):
    """Single peer-to-peer payment in a minimized settlement plan."""

    from_diner: str
    to_diner: str
    amount: float


class CurrencySettlement(BaseModel):
    """Settlement summary isolated to one receipt currency (never mixes currencies)."""

    currency: str
    receipt_count: int
    total_spend: float
    balances: list[PersonBalance]
    transfers: list[TransferInstruction]


class TripSettlementResponse(BaseModel):
    """Multi-receipt settlement response across one or more currencies."""

    receipt_count: int
    settlements: list[CurrencySettlement]
    summary_text: str
