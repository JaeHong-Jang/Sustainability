"""Link screening rules (Section 3.2).

A link is excluded when it is a flight of steps, when its absolute slope
exceeds the slope limit, or when its recorded walkway width is below 0.9 m.
Each excluded link is assigned to one condition only, checked in that order.
"""
from __future__ import annotations

import re

import networkx as nx

from . import config
from .network import Link

STEPS, SLOPE, WIDTH = "steps", "slope", "width"
REASONS = (STEPS, SLOPE, WIDTH)

# Ways mapped as separate pedestrian features; their ``width`` tag describes the
# walkway itself. On other roads ``width`` usually refers to the whole
# carriageway and is ignored.
_WALKWAY_TYPES = frozenset({"footway", "path", "pedestrian", "corridor", "steps"})
_SIDEWALK_WIDTH_TAGS = (
    "sidewalk:width",
    "sidewalk:left:width",
    "sidewalk:right:width",
    "sidewalk:both:width",
)
_NUMBER = re.compile(r"-?\d+(?:\.\d+)?")
_FEET_INCHES = re.compile(r"^\s*(\d+)\s*'\s*(\d+(?:\.\d+)?)?\s*\"?\s*$")


def tag_values(text: str | None) -> list[str]:
    """Split a tag cell into lower-case values (merged ways are joined by ';')."""
    if not text:
        return []
    return [value.strip().lower() for value in text.split(";") if value.strip()]


# --- Width -------------------------------------------------------------------
def _width_token_m(token: str) -> float | None:
    """Convert one OSM width value to metres; values without a unit are metres."""
    text = token.strip().lower()
    if not text:
        return None
    feet_inches = _FEET_INCHES.match(text)
    if feet_inches:
        return float(feet_inches.group(1)) * 0.3048 + float(feet_inches.group(2) or 0.0) * 0.0254
    numbers = _NUMBER.findall(text)
    if not numbers:
        return None
    value = float(numbers[0])
    if "mm" in text:
        return value / 1000.0
    if "cm" in text:
        return value / 100.0
    if "km" in text:
        return value * 1000.0
    if "ft" in text or "feet" in text or "foot" in text:
        return value * 0.3048
    if "in" in text and "min" not in text:
        return value * 0.0254
    return value


def parse_width_m(text: str | None) -> float | None:
    """Narrowest positive width (m) recorded in a tag cell, or None."""
    if not text:
        return None
    widths = [_width_token_m(token) for token in re.split(r"[;,|]", text)]
    widths = [width for width in widths if width is not None and width > 0]
    return min(widths) if widths else None


def walkway_width_m(tags: dict) -> float | None:
    """Recorded width that clearly describes the sidewalk or walkway, or None."""
    sidewalk = [parse_width_m(tags.get(tag)) for tag in _SIDEWALK_WIDTH_TAGS]
    sidewalk = [width for width in sidewalk if width is not None]
    if sidewalk:
        return min(sidewalk)
    highway = tag_values(tags.get("highway"))
    if highway and all(value in _WALKWAY_TYPES for value in highway):
        return parse_width_m(tags.get("width"))
    return None


# --- Steps -------------------------------------------------------------------
def is_steps(tags: dict) -> bool:
    """True for steps and escalators (``highway`` value or a ``conveying`` tag)."""
    highway = tag_values(tags.get("highway"))
    if "steps" in highway or "escalator" in highway:
        return True
    return any(value not in {"no", "false", "0"} for value in tag_values(tags.get("conveying")))


# --- Screening ---------------------------------------------------------------
def fixed_exclusions(graph: nx.MultiDiGraph) -> dict[Link, str]:
    """Reason for the links excluded regardless of slope (steps, narrow width).

    Width is recorded here only for links that are not steps; whether such a
    link ends up counted under slope or width depends on the slope limit.
    """
    reasons = {}
    for u, v, key, tags in graph.edges(keys=True, data=True):
        if is_steps(tags):
            reasons[(u, v, key)] = STEPS
        else:
            width = walkway_width_m(tags)
            if width is not None and width < config.MIN_WIDTH_M:
                reasons[(u, v, key)] = WIDTH
    return reasons


def excluded_links(
    graph: nx.MultiDiGraph,
    slopes: dict[Link, float],
    slope_limit: float,
    fixed: dict[Link, str] | None = None,
) -> dict[Link, str]:
    """Return ``{link: reason}`` for every link excluded at a slope limit.

    Order of the conditions: steps, slope, width.
    """
    fixed = fixed_exclusions(graph) if fixed is None else fixed
    reasons = {}
    for link in graph.edges(keys=True):
        reason = fixed.get(link)
        if reason != STEPS and abs(slopes[link]) > slope_limit:
            reason = SLOPE
        if reason is not None:
            reasons[link] = reason
    return reasons


def screened_network(graph: nx.MultiDiGraph, excluded) -> nx.MultiDiGraph:
    """Copy of the network without the excluded links.

    Nodes left without any link are removed as well; an O-D pair that loses its
    origin or destination this way is classified as "endpoint removal".
    """
    screened = graph.copy()
    screened.remove_edges_from(excluded)
    screened.remove_nodes_from(list(nx.isolates(screened)))
    return screened
