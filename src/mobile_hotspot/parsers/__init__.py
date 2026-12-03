"""Source-specific, evidence-preserving HTML parsers."""

from .details import parse_detail
from .taptap_ranking import discover_hot_cards

__all__ = ["discover_hot_cards", "parse_detail"]
