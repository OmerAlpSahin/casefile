"""Four made-up claims, each one showing a different path through the office."""

from forms import Claim

CLAIMS = [
    # 1. Happy path: everything is in the first document.
    Claim(
        claim_id="CLM-001",
        policy_number="POL-100",
        documents=[
            "Name: Anna Weber\nDate: 2026-11-02\nDamage: rear bumper dent\nAmount: 850",
        ],
    ),
    # 2. The amount is only on the garage invoice -> the reviewer sends it back once.
    Claim(
        claim_id="CLM-002",
        policy_number="POL-100",
        documents=[
            "Name: Jonas Keller\nDate: 2026-11-05\nDamage: cracked windshield",
            "Garage invoice\nAmount: 640",
        ],
    ),
    # 3. The policy has expired -> recommend reject.
    Claim(
        claim_id="CLM-003",
        policy_number="POL-200",
        documents=[
            "Name: Lea Braun\nDate: 2026-11-07\nDamage: scratched door\nAmount: 1200",
        ],
    ),
    # 4. No invoice at all -> the clerk can never find the amount.
    #    Clerk and reviewer would loop forever. The step limit stops it.
    Claim(
        claim_id="CLM-004",
        policy_number="POL-100",
        documents=[
            "Name: Tim Hofmann\nDate: 2026-11-09\nDamage: front bumper",
        ],
    ),
]
