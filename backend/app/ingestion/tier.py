"""
app/ingestion/tier.py
=====================
Logic for classifying repositories into tiers based on total lines of code (LOC).
"""

from app.interfaces import Repository_Tier

def classify_tier(total_loc: int) -> Repository_Tier:
    """
    Classify a repository into a tier based on its total lines of code.
    Requirements: 28.1, 28.4, 28.5, 28.7
    """
    if total_loc < 10_000:
        return Repository_Tier.SMALL
    elif total_loc < 50_000:
        return Repository_Tier.MEDIUM
    elif total_loc <= 200_000:
        return Repository_Tier.LARGE
    else:
        return Repository_Tier.OVERSIZED
