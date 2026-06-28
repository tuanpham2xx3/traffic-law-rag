"""Table bbox helpers (avoid duplicate text inside tables)."""

from __future__ import annotations

from typing import Any, Sequence


def _bbox_tuple(bbox: Any) -> tuple[float, float, float, float]:
    if bbox is None:
        return (0.0, 0.0, 0.0, 0.0)
    if isinstance(bbox, (list, tuple)) and len(bbox) == 4:
        return (float(bbox[0]), float(bbox[1]), float(bbox[2]), float(bbox[3]))
    x0 = float(getattr(bbox, "x0", getattr(bbox, "left", 0)))
    top = float(getattr(bbox, "top", getattr(bbox, "y0", 0)))
    x1 = float(getattr(bbox, "x1", getattr(bbox, "right", 0)))
    bottom = float(getattr(bbox, "bottom", getattr(bbox, "y1", 0)))
    return (x0, top, x1, bottom)


def get_table_bboxes(page: Any) -> list[tuple[float, float, float, float]]:
    tables = page.find_tables() or []
    out: list[tuple[float, float, float, float]] = []
    for t in tables:
        bb = getattr(t, "bbox", None)
        if bb is None and isinstance(t, dict):
            bb = t.get("bbox")
        out.append(_bbox_tuple(bb))
    return out


def point_inside_bbox(
    x: float,
    y: float,
    bbox: tuple[float, float, float, float],
    tolerance: float = 2.0,
) -> bool:
    x0, top, x1, bottom = bbox
    return (x0 - tolerance) <= x <= (x1 + tolerance) and (top - tolerance) <= y <= (bottom + tolerance)


def word_center_inside_any_table(
    x0: float,
    top: float,
    x1: float,
    bottom: float,
    bboxes: Sequence[tuple[float, float, float, float]],
    tolerance: float = 2.0,
) -> bool:
    cx = (x0 + x1) / 2.0
    cy = (top + bottom) / 2.0
    return any(point_inside_bbox(cx, cy, bb, tolerance) for bb in bboxes)


def rect_overlaps_any_table(
    x0: float,
    top: float,
    x1: float,
    bottom: float,
    bboxes: Sequence[tuple[float, float, float, float]],
    tolerance: float = 2.0,
) -> bool:
    """True if word box has non-trivial overlap with any table bbox."""
    for tx0, ttop, tx1, tbottom in bboxes:
        ix0 = max(x0, tx0) - tolerance
        iy0 = max(top, ttop) - tolerance
        ix1 = min(x1, tx1) + tolerance
        iy1 = min(bottom, tbottom) + tolerance
        if ix1 > ix0 and iy1 > iy0:
            return True
    return False
