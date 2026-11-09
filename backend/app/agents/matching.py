"""Fuzzy-matching helpers shared by the agents."""

from rapidfuzz import fuzz, process


def _norm(text: str) -> str:
    return " ".join(text.lower().split())


def best_match(query: str, choices: list[str], cutoff: float = 85.0) -> str | None:
    """Return the choice most similar to `query`, or None if nothing is close enough."""
    if not query or not choices:
        return None
    normalized = {_norm(c): c for c in choices}
    result = process.extractOne(_norm(query), list(normalized), scorer=fuzz.token_sort_ratio,
                                score_cutoff=cutoff)
    return normalized[result[0]] if result else None


def similarity(a: str, b: str) -> float:
    return fuzz.ratio(_norm(a), _norm(b))


def find_vendor(name: str, vendors: list[dict], cutoff: float = 90.0) -> dict | None:
    match = best_match(name, [v["name"] for v in vendors], cutoff)
    return next((v for v in vendors if v["name"] == match), None) if match else None
