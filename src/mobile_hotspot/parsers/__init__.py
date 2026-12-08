"""Source-specific, evidence-preserving HTML parsers."""

from .details import parse_detail
from .taptap_global_ranking import discover_global_top_cards
from .taptap_ranking import discover_hot_cards

__all__ = ["discover_global_top_cards", "discover_hot_cards", "parse_detail"]
