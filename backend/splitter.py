"""Penny-exact group bill splitter with proportional or equal extra-charge allocation.

Takes a verified ParsedReceipt and per-item diner assignments, computes each diner's
share of items, tax, service charge, tip, and discount, and distributes rounding cents.
"""

from __future__ import annotations

from backend.config import CENTS_PER_UNIT, ONE_CENT_STEP
from backend.math_audit import round_currency
from backend.schemas import AssignedItemShare, DinerShare, SplitRequest, SplitResponse

SUMMARY_DIVIDER_WIDTH = 42


def _reconcile_rounding_cents(
    shares: list[DinerShare],
    target_total: float,
) -> tuple[float, str | None]:
    """Adjust individual diner totals by +/- 0.01 so shares sum exactly to target_total.

    Args:
        shares: Mutable list of DinerShare objects computed before cent reconciliation.
        target_total: Grand total the reconciled shares must match exactly.

    Returns:
        Tuple of (final reconciled sum, optional explanation note if cents were adjusted).
    """
    reconciled_sum = round_currency(sum(share.total_owed for share in shares))
    diff_cents = round(round_currency(target_total - reconciled_sum) * CENTS_PER_UNIT)
    if diff_cents == 0 or not shares:
        return reconciled_sum, None

    # Apply 1-cent adjustments to the largest shares first to keep relative impact minimal
    order = sorted(range(len(shares)), key=lambda i: shares[i].total_owed, reverse=True)
    step = ONE_CENT_STEP if diff_cents > 0 else -ONE_CENT_STEP
    adjusted_names: list[str] = []

    for idx in range(abs(diff_cents)):
        target_idx = order[idx % len(order)]
        shares[target_idx].total_owed = round_currency(shares[target_idx].total_owed + step)
        adjusted_names.append(shares[target_idx].diner)

    final_sum = round_currency(sum(share.total_owed for share in shares))
    names_joined = ", ".join(adjusted_names)
    note = f"Adjusted {diff_cents:+d} cent(s) for exact reconciliation on: {names_joined}."
    return final_sum, note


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

    total_items = sum(subtotals.values())
    n_diners = len(diners)
    tax_total = float(req.receipt.tax or 0.0)
    svc_total = float(req.receipt.service_charge or 0.0)
    tip_total = float(req.receipt.tip or 0.0)
    disc_total = abs(float(req.receipt.discount or 0.0))

    raw_shares: list[DinerShare] = []
    for diner in diners:
        if req.extra_split_mode == "proportional" and total_items > 0:
            weight = subtotals[diner] / total_items
        else:
            weight = 1.0 / n_diners

        tax_s = round_currency(tax_total * weight)
        svc_s = round_currency(svc_total * weight)
        tip_s = round_currency(tip_total * weight)
        disc_s = round_currency(disc_total * weight)
        sub_s = round_currency(subtotals[diner])
        owed = round_currency(sub_s + tax_s + svc_s + tip_s - disc_s)

        raw_shares.append(
            DinerShare(
                diner=diner,
                items_subtotal=sub_s,
                tax_share=tax_s,
                service_charge_share=svc_s,
                tip_share=tip_s,
                discount_share=disc_s,
                total_owed=owed,
                assigned_items=assigned_records[diner],
            )
        )

    fallback_total = round_currency(total_items + tax_total + svc_total + tip_total - disc_total)
    target_total = (
        round_currency(req.receipt.total) if req.receipt.total is not None else fallback_total
    )
    reconciled_sum, penny_note = _reconcile_rounding_cents(raw_shares, target_total)

    currency = req.receipt.currency or "USD"
    summary_lines = [
        f"SplitCheckLocal Summary - {req.receipt.merchant}",
        f"Grand Total: {currency} {target_total:.2f}",
        "-" * SUMMARY_DIVIDER_WIDTH,
    ]
    for share in raw_shares:
        summary_lines.append(
            f"{share.diner}: {currency} {share.total_owed:.2f} (items {share.items_subtotal:.2f})"
        )
    if penny_note:
        summary_lines.append(f"Note: {penny_note}")

    return SplitResponse(
        currency=currency,
        grand_total=target_total,
        reconciled_sum=reconciled_sum,
        penny_adjustment_note=penny_note,
        shares=raw_shares,
        summary_text="\n".join(summary_lines),
    )
