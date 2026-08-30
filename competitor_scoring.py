"""Rank candidate competitors against a Business DNA profile.

This Week 2 module is deliberately deterministic: every point has an
explainable attribute match, so later decision-engine stages can reuse the
output without treating it as a black box.

Expected Business DNA keys (aliases are accepted):
``industry``, ``products_services``, ``location``, ``price_range``, and
``target_audience``.  Each competitor needs a ``name`` and may provide the
same comparison fields.  Text fields may be strings or lists of strings.

Run the included demo:
    python competitor_scoring.py examples/business_profile.json \
        examples/candidate_competitors.json
"""

from __future__ import annotations

import json
import re
import sys
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any


WEIGHTS = {
    "industry": 30,
    "product": 25,
    "location": 15,
    "price": 15,
    "audience": 15,
}

FIELD_ALIASES = {
    "industry": ("industry",),
    "product": ("products_services", "products", "services", "product"),
    "location": ("location",),
    "price": ("price_range", "price"),
    "audience": ("target_audience", "target_customer", "audience"),
}


def _first_value(profile: Mapping[str, Any], aliases: tuple[str, ...]) -> Any:
    """Return the first non-empty value available under an accepted key."""
    for key in aliases:
        value = profile.get(key)
        if value not in (None, "", [], {}):
            return value
    return None


def _as_texts(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    if isinstance(value, Iterable) and not isinstance(value, Mapping):
        return [str(item) for item in value if str(item).strip()]
    return [str(value)]


def _normalise(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", text.casefold()))


def _tokens(text: str) -> set[str]:
    return set(_normalise(text).split())


def _text_match(business_value: Any, competitor_value: Any) -> str:
    """Classify two descriptive fields as exact, partial, none, or missing."""
    business_texts = [_normalise(text) for text in _as_texts(business_value)]
    competitor_texts = [_normalise(text) for text in _as_texts(competitor_value)]
    business_texts = [text for text in business_texts if text]
    competitor_texts = [text for text in competitor_texts if text]

    if not business_texts or not competitor_texts:
        return "missing_data"

    for business_text in business_texts:
        for competitor_text in competitor_texts:
            if business_text == competitor_text:
                return "exact_match"
            if business_text in competitor_text or competitor_text in business_text:
                return "exact_match"

    for business_text in business_texts:
        business_tokens = _tokens(business_text)
        for competitor_text in competitor_texts:
            competitor_tokens = _tokens(competitor_text)
            if business_tokens & competitor_tokens:
                return "partial_match"
    return "no_match"


def _parse_price_range(value: Any) -> tuple[float, float] | None:
    """Parse common range formats, including '₹300-700', lists, and dicts."""
    if isinstance(value, Mapping):
        lower = value.get("min", value.get("minimum"))
        upper = value.get("max", value.get("maximum"))
        if lower is not None and upper is not None:
            try:
                return tuple(sorted((float(lower), float(upper))))  # type: ignore[return-value]
            except (TypeError, ValueError):
                return None
    if isinstance(value, (list, tuple)) and len(value) == 2:
        try:
            return tuple(sorted((float(value[0]), float(value[1]))))  # type: ignore[return-value]
        except (TypeError, ValueError):
            return None

    numbers = re.findall(r"\d+(?:\.\d+)?", str(value))
    if not numbers:
        return None
    try:
        parsed = [float(number) for number in numbers[:2]]
    except ValueError:
        return None
    return (parsed[0], parsed[0]) if len(parsed) == 1 else tuple(sorted(parsed))  # type: ignore[return-value]


def _price_match(business_value: Any, competitor_value: Any) -> str:
    business_range = _parse_price_range(business_value)
    competitor_range = _parse_price_range(competitor_value)
    if business_range is None or competitor_range is None:
        return "missing_data"

    business_low, business_high = business_range
    competitor_low, competitor_high = competitor_range
    overlap = max(0.0, min(business_high, competitor_high) - max(business_low, competitor_low))
    shorter_range = min(business_high - business_low, competitor_high - competitor_low)

    if business_range == competitor_range:
        return "exact_match"
    if shorter_range == 0:
        return "exact_match" if overlap == 0 and business_low == competitor_low else "no_match"
    if overlap / shorter_range >= 0.5:
        return "exact_match"
    if overlap > 0:
        return "partial_match"
    return "no_match"


def _points_for(match: str, weight: int) -> int:
    if match == "exact_match":
        return weight
    if match == "partial_match":
        return round(weight / 2)
    return 0


def _readable_value(value: Any) -> Any:
    """Keep source values JSON-friendly in the explanation output."""
    return value if value is not None else "not provided"


def score_competitor(business: Mapping[str, Any], competitor: Mapping[str, Any]) -> dict[str, Any]:
    """Score one competitor and include an auditable, attribute-level breakdown."""
    name = competitor.get("name")
    if not isinstance(name, str) or not name.strip():
        raise ValueError("Each competitor must include a non-empty 'name'.")

    breakdown: dict[str, dict[str, Any]] = {}
    total = 0
    for criterion, aliases in FIELD_ALIASES.items():
        business_value = _first_value(business, aliases)
        competitor_value = _first_value(competitor, aliases)
        match = (
            _price_match(business_value, competitor_value)
            if criterion == "price"
            else _text_match(business_value, competitor_value)
        )
        points = _points_for(match, WEIGHTS[criterion])
        total += points
        breakdown[criterion] = {
            "points": points,
            "max_points": WEIGHTS[criterion],
            "match": match,
            "business_value": _readable_value(business_value),
            "competitor_value": _readable_value(competitor_value),
        }

    return {
        "competitor": name.strip(),
        "relevance_score": total,
        "score_breakdown": breakdown,
    }


def rank_competitors(
    business: Mapping[str, Any], competitors: Iterable[Mapping[str, Any]]
) -> list[dict[str, Any]]:
    """Return competitors in descending relevance-score order, then by name."""
    ranked = [score_competitor(business, competitor) for competitor in competitors]
    return sorted(ranked, key=lambda result: (-result["relevance_score"], result["competitor"].casefold()))


def _load_json(path: str) -> Any:
    with Path(path).open(encoding="utf-8") as file:
        return json.load(file)


def main(arguments: list[str] | None = None) -> int:
    arguments = sys.argv[1:] if arguments is None else arguments
    if len(arguments) != 2:
        print(
            "Usage: python competitor_scoring.py <business_profile.json> <candidate_competitors.json>",
            file=sys.stderr,
        )
        return 2

    business, competitors = map(_load_json, arguments)
    if not isinstance(business, Mapping):
        raise ValueError("The business profile JSON must contain one object.")
    if not isinstance(competitors, list) or not all(isinstance(item, Mapping) for item in competitors):
        raise ValueError("The competitor JSON must contain a list of objects.")

    output = json.dumps(
        {"ranked_competitors": rank_competitors(business, competitors)},
        indent=2,
        ensure_ascii=False,
    )
    sys.stdout.buffer.write((output + "\n").encode("utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
