"""Fake workers for piece 1. Plain Python, no AI.

Each worker takes what it needs and returns its form. Nothing else.
In piece 3 these get replaced by Claude calls that return the SAME forms,
so the manager will not change at all.
"""

import re

from forms import Claim, Facts, Investigation, Review

# --- A tiny fake "records system" the investigator looks things up in ---

POLICIES = {
    "POL-100": {"active": True, "limit_eur": 5000.0},
    "POL-200": {"active": False, "limit_eur": 3000.0},
}
PRIOR_CLAIMS = {"POL-100": 0, "POL-200": 2}
TYPICAL_REPAIR_COST_EUR = {"bumper": 900.0, "windshield": 600.0, "door": 1500.0}


def _find(field: str, text: str) -> str | None:
    """Find 'Field: value' in a document."""
    match = re.search(rf"{field}:\s*(.+)", text)
    return match.group(1).strip() if match else None


def clerk(claim: Claim, feedback: str | None) -> Facts:
    # The fake clerk is a bit careless: on the first try it only reads the
    # first document. If the reviewer sent it back, it reads all of them.
    docs = claim.documents if feedback else claim.documents[:1]
    text = "\n".join(docs)

    amount = _find("Amount", text)
    return Facts(
        customer_name=_find("Name", text) or "unknown",
        incident_date=_find("Date", text) or "unknown",
        damage_description=_find("Damage", text) or "unknown",
        claimed_amount_eur=float(amount) if amount else None,
    )


def investigator(claim: Claim, facts: Facts) -> Investigation:
    policy = POLICIES.get(claim.policy_number, {"active": False, "limit_eur": 0.0})

    typical = None
    for part, cost in TYPICAL_REPAIR_COST_EUR.items():
        if part in facts.damage_description.lower():
            typical = cost

    return Investigation(
        policy_active=policy["active"],
        coverage_limit_eur=policy["limit_eur"],
        prior_claims_last_3y=PRIOR_CLAIMS.get(claim.policy_number, 0),
        typical_repair_cost_eur=typical,
    )


def reviewer(facts: Facts, inv: Investigation) -> Review:
    if facts.claimed_amount_eur is None:
        return Review(
            verdict="send_back",
            send_back_to="clerk",
            reason="Claimed amount is missing. Check every document, including the invoice.",
        )
    if not inv.policy_active:
        return Review(verdict="recommend_reject", reason="Policy is not active.")

    amount = facts.claimed_amount_eur
    if inv.typical_repair_cost_eur and amount > 2 * inv.typical_repair_cost_eur:
        return Review(
            verdict="recommend_reject",
            reason=f"{amount:.0f} EUR is more than twice the typical "
            f"{inv.typical_repair_cost_eur:.0f} EUR for this repair.",
        )

    payout = min(amount, inv.coverage_limit_eur)
    return Review(
        verdict="recommend_payout",
        reason="Policy active, amount plausible.",
        payout_eur=payout,
    )


class FakeWorkers:
    """The team the manager works with. The manager only knows these three
    method names, so any other team with the same methods can be swapped in:
    ReplayWorkers in piece 2, Claude workers in piece 3."""

    def clerk(self, claim: Claim, feedback: str | None) -> Facts:
        return clerk(claim, feedback)

    def investigator(self, claim: Claim, facts: Facts) -> Investigation:
        return investigator(claim, facts)

    def reviewer(self, facts: Facts, inv: Investigation) -> Review:
        return reviewer(facts, inv)
