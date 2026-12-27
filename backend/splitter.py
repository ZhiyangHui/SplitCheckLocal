"""Penny-exact group bill splitter with proportional or equal extra charges."""

from __future__ import annotations

from backend.math_audit import round2
from backend.schemas import DinerShare, SplitRequest, SplitResponse


def compute_split(req: SplitRequest) -> SplitResponse:
    diners = [d.strip() for d in req.diners if d.strip()]
    if not diners:
        raise ValueError("At least one diner is required.")

    assignment_map = {a.item_id: [d for d in a.diners if d in diners] for a in req.assignments}

    subtotals: dict[str, float] = {d: 0.0 for d in diners}
    assigned_records: dict[str, list[dict]] = {d: [] for d in diners}

    for item in req.receipt.items:
        owners = assignment_map.get(item.id) or diners  # Default: shared equally among all diners
        per_owner = item.line_total / len(owners)
        for d in owners:
            subtotals[d] += per_owner
            assigned_records[d].append(
                {
                    "item_id": item.id,
                    "name": item.name,
                    "share_amount": round2(per_owner),
                    "split_ways": len(owners),
                }
            )

    total_items = sum(subtotals.values())
    n_diners = len(diners)

    tax_total = float(req.receipt.tax or 0.0)
    svc_total = float(req.receipt.service_charge or 0.0)
    tip_total = float(req.receipt.tip or 0.0)
    disc_total = abs(float(req.receipt.discount or 0.0))

    raw_shares: list[DinerShare] = []
    for d in diners:
        if req.extra_split_mode == "proportional" and total_items > 0:
            weight = subtotals[d] / total_items
        else:
            weight = 1.0 / n_diners

        tax_s = round2(tax_total * weight)
        svc_s = round2(svc_total * weight)
        tip_s = round2(tip_total * weight)
        disc_s = round2(disc_total * weight)
        sub_s = round2(subtotals[d])
        owed = round2(sub_s + tax_s + svc_s + tip_s - disc_s)

        raw_shares.append(
            DinerShare(
                diner=d,
                items_subtotal=sub_s,
                tax_share=tax_s,
                service_charge_share=svc_s,
                tip_share=tip_s,
                discount_share=disc_s,
                total_owed=owed,
                assigned_items=assigned_records[d],
            )
        )

    target_total = (
        round2(req.receipt.total)
        if req.receipt.total is not None
        else round2(total_items + tax_total + svc_total + tip_total - disc_total)
    )
    reconciled_sum = round2(sum(s.total_owed for s in raw_shares))
    diff_cents = round(round2(target_total - reconciled_sum) * 100)

    penny_note = None
    if diff_cents != 0 and raw_shares:
        # Allocate +/- 1 cent adjustments to largest-share diners first
        order = sorted(range(len(raw_shares)), key=lambda i: raw_shares[i].total_owed, reverse=True)
        step = 0.01 if diff_cents > 0 else -0.01
        adjusted_names: list[str] = []
        for idx in range(abs(diff_cents)):
            target_i = order[idx % len(order)]
            raw_shares[target_i].total_owed = round2(raw_shares[target_i].total_owed + step)
            adjusted_names.append(raw_shares[target_i].diner)
        reconciled_sum = round2(sum(s.total_owed for s in raw_shares))
        penny_note = f"Adjusted {diff_cents:+d} cent(s) for exact reconciliation on: {', '.join(adjusted_names)}."

    currency = req.receipt.currency or "USD"
    lines = [
        f"SplitCheckLocal Summary — {req.receipt.merchant}",
        f"Grand Total: {currency} {target_total:.2f}",
        "-" * 42,
    ]
    for s in raw_shares:
        lines.append(f"{s.diner}: {currency} {s.total_owed:.2f} (items {s.items_subtotal:.2f})")
    if penny_note:
        lines.append(f"Note: {penny_note}")

    return SplitResponse(
        currency=currency,
        grand_total=target_total,
        reconciled_sum=reconciled_sum,
        penny_adjustment_note=penny_note,
        shares=raw_shares,
        summary_text="\n".join(lines),
    )
