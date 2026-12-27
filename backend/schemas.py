"""Pydantic data schemas for SplitCheckLocal receipt parsing, auditing, and splitting."""

from __future__ import annotations

from typing import Literal, Optional
from pydantic import BaseModel, Field


class ReceiptItem(BaseModel):
    id: str = Field(..., description="Stable client/server line item identifier")
    name: str = Field(..., description="Dish or item description")
    quantity: float = Field(default=1.0, ge=0.0)
    unit_price: Optional[float] = Field(default=None)
    line_total: float = Field(..., description="Extended line price")
    confidence: Literal["high", "medium", "low"] = Field(default="high")
    visual_note: Optional[str] = Field(default=None)


class ParsedReceipt(BaseModel):
    merchant: str = Field(default="Unknown Merchant")
    currency: str = Field(default="USD")
    date: Optional[str] = Field(default=None)
    items: list[ReceiptItem] = Field(default_factory=list)
    subtotal: Optional[float] = Field(default=None)
    tax: float = Field(default=0.0)
    service_charge: float = Field(default=0.0)
    tip: float = Field(default=0.0)
    discount: float = Field(default=0.0, description="Positive number representing discount subtracted")
    total: Optional[float] = Field(default=None)
    image_quality: Literal["clear", "moderate", "blurry_or_damaged"] = Field(default="clear")
    uncertainty_notes: list[str] = Field(default_factory=list)


class AuditIssue(BaseModel):
    code: str
    severity: Literal["error", "warning"]
    field: str
    message: str
    expected_value: Optional[float] = None
    observed_value: Optional[float] = None
    delta: Optional[float] = None


class MathAuditReport(BaseModel):
    passed: bool
    computed_items_sum: float
    computed_grand_total: float
    reported_subtotal: Optional[float] = None
    reported_total: Optional[float] = None
    subtotal_delta: float = 0.0
    total_delta: float = 0.0
    low_confidence_item_ids: list[str] = Field(default_factory=list)
    issues: list[AuditIssue] = Field(default_factory=list)


class CorrectionStep(BaseModel):
    stage: str
    action: str
    detail: str
    changed_fields: list[str] = Field(default_factory=list)


class PassTrace(BaseModel):
    pass_name: str
    prompt_used: str
    raw_model_text: str
    latency_ms: float
    image_variant: str


class AnalyzeReceiptResponse(BaseModel):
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
    total_latency_ms: float


class ItemAssignment(BaseModel):
    item_id: str
    diners: list[str] = Field(..., min_length=1)


class SplitRequest(BaseModel):
    receipt: ParsedReceipt
    diners: list[str] = Field(..., min_length=1)
    assignments: list[ItemAssignment] = Field(default_factory=list)
    extra_split_mode: Literal["proportional", "equal"] = Field(default="proportional")


class DinerShare(BaseModel):
    diner: str
    items_subtotal: float
    tax_share: float
    service_charge_share: float
    tip_share: float
    discount_share: float
    total_owed: float
    assigned_items: list[dict]


class SplitResponse(BaseModel):
    currency: str
    grand_total: float
    reconciled_sum: float
    penny_adjustment_note: Optional[str] = None
    shares: list[DinerShare]
    summary_text: str
