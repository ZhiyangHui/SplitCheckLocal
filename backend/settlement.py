"""Multi-receipt trip ledger and minimum-transfer debt settlement engine.

Aggregates multiple verified receipts paid by different diners, groups them strictly by
currency (never mixing USD and HKD silently), and computes a penny-exact minimum-transfer
"Who Pays Whom" settlement plan.
"""

from __future__ import annotations

from collections import defaultdict

from backend.config import PRICE_EXACT_EPSILON
from backend.math_audit import round_currency
from backend.schemas import (
    CurrencySettlement,
    PersonBalance,
    TransferInstruction,
    TripReceiptEntry,
    TripSettlementRequest,
    TripSettlementResponse,
)
from backend.splitter import compute_split

SUMMARY_LINE_WIDTH = 46


def _compute_min_transfers(balances: list[PersonBalance]) -> list[TransferInstruction]:
    """Match net debtors against net creditors greedily to minimize transfer count.

    Args:
        balances: Per-person net balances (positive means owed money, negative owes money).

    Returns:
        Ordered list of TransferInstruction objects settling every non-zero balance.
    """
    creditors = [
        [entry.diner, round_currency(entry.net_balance)]
        for entry in balances
        if entry.net_balance > PRICE_EXACT_EPSILON
    ]
    debtors = [
        [entry.diner, round_currency(-entry.net_balance)]
        for entry in balances
        if entry.net_balance < -PRICE_EXACT_EPSILON
    ]

    creditors.sort(key=lambda pair: pair[1], reverse=True)
    debtors.sort(key=lambda pair: pair[1], reverse=True)

    transfers: list[TransferInstruction] = []
    c_idx = 0
    d_idx = 0

    while c_idx < len(creditors) and d_idx < len(debtors):
        cred_name, cred_amt = creditors[c_idx]
        debt_name, debt_amt = debtors[d_idx]
        payment = round_currency(min(cred_amt, debt_amt))

        if payment > PRICE_EXACT_EPSILON:
            transfers.append(
                TransferInstruction(from_diner=debt_name, to_diner=cred_name, amount=payment)
            )

        creditors[c_idx][1] = round_currency(cred_amt - payment)
        debtors[d_idx][1] = round_currency(debt_amt - payment)
        if creditors[c_idx][1] <= PRICE_EXACT_EPSILON:
            c_idx += 1
        if debtors[d_idx][1] <= PRICE_EXACT_EPSILON:
            d_idx += 1

    return transfers


def _settle_currency_group(
    currency: str,
    entries: list[TripReceiptEntry],
) -> tuple[CurrencySettlement, list[str]]:
    """Aggregate upfront payments and owed shares for one currency group.

    Args:
        currency: Uppercase ISO currency code shared by all entries.
        entries: Trip receipt entries denominated in this currency.

    Returns:
        Tuple of (CurrencySettlement payload, formatted plain-text summary lines).
    """
    paid_map: dict[str, float] = defaultdict(float)
    owed_map: dict[str, float] = defaultdict(float)
    all_diners: list[str] = []
    total_spend = 0.0

    for entry in entries:
        payer = entry.paid_by.strip()
        split_result = compute_split(entry.to_split_request())
        # Credit payer by reconciled_sum so sum(paid) == sum(owed) holds even for unbalanced drafts
        settled_total = split_result.reconciled_sum
        total_spend = round_currency(total_spend + settled_total)
        paid_map[payer] = round_currency(paid_map[payer] + settled_total)
        if payer not in all_diners:
            all_diners.append(payer)

        for share in split_result.shares:
            owed_map[share.diner] = round_currency(owed_map[share.diner] + share.total_owed)
            if share.diner not in all_diners:
                all_diners.append(share.diner)

    balances = [
        PersonBalance(
            diner=diner,
            total_paid=round_currency(paid_map[diner]),
            total_owed=round_currency(owed_map[diner]),
            net_balance=round_currency(paid_map[diner] - owed_map[diner]),
        )
        for diner in all_diners
    ]
    transfers = _compute_min_transfers(balances)

    settlement = CurrencySettlement(
        currency=currency,
        receipt_count=len(entries),
        total_spend=total_spend,
        balances=balances,
        transfers=transfers,
    )
    lines = [f"[{currency}] {len(entries)} receipt(s) | Total Spend: {currency} {total_spend:.2f}"]
    if not transfers:
        lines.append("  All balances are already settled.")
    else:
        for tx in transfers:
            lines.append(f"  {tx.from_diner} -> {tx.to_diner}: {currency} {tx.amount:.2f}")
    lines.append("-" * SUMMARY_LINE_WIDTH)
    return settlement, lines


def compute_trip_settlement(req: TripSettlementRequest) -> TripSettlementResponse:
    """Compute per-currency balances and minimum-transfer instructions across receipts.

    Args:
        req: TripSettlementRequest holding one or more receipt split entries with payers.

    Returns:
        TripSettlementResponse grouped cleanly by currency with a copy-ready summary.

    Raises:
        ValueError: If no receipts are supplied or any payer is blank.
    """
    if not req.receipts:
        raise ValueError("At least one receipt entry is required to settle a trip.")

    # Partition receipts by uppercase currency code so mixed currencies stay isolated
    grouped: dict[str, list[TripReceiptEntry]] = defaultdict(list)
    for entry in req.receipts:
        if not entry.paid_by.strip():
            raise ValueError(f"Receipt '{entry.receipt.merchant}' is missing a paid_by diner.")
        currency = (entry.receipt.currency or "USD").strip().upper()
        grouped[currency].append(entry)

    currency_results: list[CurrencySettlement] = []
    summary_lines = [
        f"SplitCheckLocal Trip Settlement ({len(req.receipts)} receipt(s))",
        "=" * SUMMARY_LINE_WIDTH,
    ]

    for currency, entries in grouped.items():
        settlement, lines = _settle_currency_group(currency, entries)
        currency_results.append(settlement)
        summary_lines.extend(lines)

    return TripSettlementResponse(
        receipt_count=len(req.receipts),
        settlements=currency_results,
        summary_text="\n".join(summary_lines),
    )
