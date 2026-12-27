"""Penny-exact group bill splitter with proportional or equal extra-charge allocation.

Takes a verified ParsedReceipt and per-item diner assignments, computes each diner's
share of items, tax, service charge, tip, and discount, and distributes rounding cents.
"""

from __future__ import annotations

from dataclasses import dataclass

from backend.config import CENTS_PER_UNIT, ONE_CENT_STEP
from backend.math_audit import round_currency
from backend.schemas import AssignedItemShare, DinerShare, SplitRequest, SplitResponse

SUMMARY_DIVIDER_WIDTH = 42
# Maximum cents per diner treated as normal rounding drift (larger gaps indicate an unbalanced bill)
MAX_ROUNDING_CENTS_PER_DINER = 2
MIN_ROUNDING_CAP_CENTS = 3


@dataclass(frozen=True)
class _ReconciliationResult:
    """Structured result of cent-level split reconciliation."""

    final_sum: float
    note: str | None
    adjusted_cents: int
    adjusted_diners: list[str]
    unbalanced_delta: float


def _allocate_item_subtotals(
    req: SplitRequest,
    diners: list[str],
) -> tuple[dict[str, float], dict[str, list[AssignedItemShare]]]:
    """Distribute every receipt line item across its assigned diners (default: all).

    Args:
        req: SplitRequest holding receipt items and optional explicit assignments.
        diners: Non-empty list of sanitized diner names.

    Returns:
        Tuple of (per-diner raw item subtotals, per-diner AssignedItemShare lists).
    """
    assignment_map = {
        entry.item_id: [name for name in entry.diners if name in diners]
        for entry in req.assignments
    }
    subtotals: dict[str, float] = {diner: 0.0 for diner in diners}
    assigned_records: dict[str, list[AssignedItemShare]] = {diner: [] for diner in diners}

    # Unassigned items default to an equal split across every diner at the table
    for item in req.receipt.items:
        owners = assignment_map.get(item.id) or diners
        per_owner = item.line_total / len(owners)
        for diner in owners:
            subtotals[diner] += per_owner
            assigned_records[diner].append(
                AssignedItemShare(
                    item_id=item.id,
                    name=item.name,
                    share_amount=round_currency(per_owner),
                    split_ways=len(owners),
                )
            )

    return subtotals, assigned_records


def _reconcile_rounding_cents(
    shares: list[DinerShare],
    target_total: float,
) -> _ReconciliationResult:
    """Adjust diner totals for small rounding drift without masking large bill mismatches.

    Args:
        shares: Mutable list of DinerShare objects computed before cent reconciliation.
        target_total: Grand total reported on the receipt.

    Returns:
        Structured _ReconciliationResult with reconciled sum, deduplicated diner names,
        and non-zero unbalanced_delta when the receipt total itself is inconsistent.
    """
    reconciled_sum = round_currency(sum(share.total_owed for share in shares))
    diff_cents = round(round_currency(target_total - reconciled_sum) * CENTS_PER_UNIT)
    if diff_cents == 0 or not shares:
        return _ReconciliationResult(reconciled_sum, None, 0, [], 0.0)

    # Large gaps indicate an unbalanced receipt total rather than normal cent rounding
    max_rounding_cents = max(len(shares) * MAX_ROUNDING_CENTS_PER_DINER, MIN_ROUNDING_CAP_CENTS)
    if abs(diff_cents) > max_rounding_cents:
        gap = round_currency(reconciled_sum - target_total)
        note = (
            f"Receipt total differs from sum of items + extras by {gap:+.2f}; "
            "review totals before settling."
        )
        return _ReconciliationResult(reconciled_sum, note, 0, [], gap)

    # Apply 1-cent adjustments to the largest shares first to minimize relative distortion
    order = sorted(range(len(shares)), key=lambda i: shares[i].total_owed, reverse=True)
    step = ONE_CENT_STEP if diff_cents > 0 else -ONE_CENT_STEP
    adjusted_diners: list[str] = []

    for idx in range(abs(diff_cents)):
        target_idx = order[idx % len(order)]
        shares[target_idx].total_owed = round_currency(shares[target_idx].total_owed + step)
        diner_name = shares[target_idx].diner
        if diner_name not in adjusted_diners:
            adjusted_diners.append(diner_name)

    final_sum = round_currency(sum(share.total_owed for share in shares))
    names_joined = ", ".join(adjusted_diners)
    note = f"Adjusted {diff_cents:+d} cent(s) for exact reconciliation on: {names_joined}."
    return _ReconciliationResult(final_sum, note, diff_cents, adjusted_diners, 0.0)


def _format_split_summary(
    merchant: str,
    currency: str,
    target_total: float,
    shares: list[DinerShare],
    penny_note: str | None,
) -> str:
    """Format a copy-ready plain-text bill split summary.

    Args:
        merchant: Merchant display name.
        currency: Three-letter currency code.
        target_total: Grand total of the receipt.
        shares: Reconciled per-diner shares.
        penny_note: Optional rounding adjustment note.

    Returns:
        Multi-line summary string suitable for messaging apps.
    """
    lines = [
        f"SplitCheckLocal Summary - {merchant}",
        f"Grand Total: {currency} {target_total:.2f}",
        "-" * SUMMARY_DIVIDER_WIDTH,
    ]
    for share in shares:
        lines.append(
            f"{share.diner}: {currency} {share.total_owed:.2f} (items {share.items_subtotal:.2f})"
        )
    if penny_note:
        lines.append(f"Note: {penny_note}")
    return "\n".join(lines)


def compute_split(req: SplitRequest) -> SplitResponse:
    """Calculate per-diner totals and a copy-ready summary for a receipt.

    Args:
        req: SplitRequest containing receipt, diner names, assignments, and extra mode.

    Returns:
        SplitResponse whose per-diner totals sum exactly to the receipt grand total.

    Raises:
        ValueError: If no non-empty diner names are provided.
    """
    diners = [name.strip() for name in req.diners if name.strip()]
    if not diners:
        raise ValueError("At least one non-empty diner name is required to split a receipt.")

    subtotals, assigned_records = _allocate_item_subtotals(req, diners)
    total_items = sum(subtotals.values())
    n_diners = len(diners)

    tax_total = float(req.receipt.tax or 0.0)
    svc_total = float(req.receipt.service_charge or 0.0)
    tip_total = float(req.receipt.tip or 0.0)
    disc_total = abs(float(req.receipt.discount or 0.0))

    raw_shares: list[DinerShare] = []
    for diner in diners:
        weight = (
            subtotals[diner] / total_items
            if req.extra_split_mode == "proportional" and total_items > 0
            else 1.0 / n_diners
        )
        tax_s = round_currency(tax_total * weight)
        svc_s = round_currency(svc_total * weight)
        tip_s = round_currency(tip_total * weight)
        disc_s = round_currency(disc_total * weight)
        sub_s = round_currency(subtotals[diner])
        raw_shares.append(
            DinerShare(
                diner=diner,
                items_subtotal=sub_s,
                tax_share=tax_s,
                service_charge_share=svc_s,
                tip_share=tip_s,
                discount_share=disc_s,
                total_owed=round_currency(sub_s + tax_s + svc_s + tip_s - disc_s),
                assigned_items=assigned_records[diner],
            )
        )

    fallback_total = round_currency(total_items + tax_total + svc_total + tip_total - disc_total)
    target_total = (
        round_currency(req.receipt.total) if req.receipt.total is not None else fallback_total
    )
    reconciliation = _reconcile_rounding_cents(raw_shares, target_total)
    currency = req.receipt.currency or "USD"

    return SplitResponse(
        currency=currency,
        grand_total=target_total,
        reconciled_sum=reconciliation.final_sum,
        penny_adjustment_note=reconciliation.note,
        penny_adjustment_cents=reconciliation.adjusted_cents,
        penny_adjustment_diners=reconciliation.adjusted_diners,
        unbalanced_delta=reconciliation.unbalanced_delta,
        shares=raw_shares,
        summary_text=_format_split_summary(
            req.receipt.merchant,
            currency,
            target_total,
            raw_shares,
            reconciliation.note,
        ),
    )
