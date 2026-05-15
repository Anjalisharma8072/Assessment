"""Normalize arbitrary JSON influencer objects into InfluencerRecord."""

from __future__ import annotations

from hashfame_pipeline.models import InfluencerRecord


def _dig(obj: Any, path: str) -> Any:
    """Support dot paths only, e.g. data.items.0.name → treat numeric parts as list indices."""
    cur: Any = obj
    for part in path.split("."):
        if cur is None:
            return None
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        elif isinstance(cur, list) and part.isdigit():
            idx = int(part)
            cur = cur[idx] if 0 <= idx < len(cur) else None
        else:
            return None
    return cur


def format_followers(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value.strip()
    try:
        n = float(value)
    except (TypeError, ValueError):
        return str(value)
    abs_n = abs(n)
    if abs_n >= 1_000_000_000:
        val = n / 1_000_000_000
        s = f"{val:.1f}".rstrip("0").rstrip(".")
        return f"{s}B"
    if abs_n >= 1_000_000:
        val = n / 1_000_000
        s = f"{val:.1f}".rstrip("0").rstrip(".")
        return f"{s}M"
    if abs_n >= 1_000:
        val = n / 1_000
        s = f"{val:.1f}".rstrip("0").rstrip(".")
        return f"{s}K"
    return str(int(n)) if n == int(n) else str(n)


def format_engagement(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str) and "%" in value:
        return value.strip()
    try:
        f = float(value)
    except (TypeError, ValueError):
        return str(value)
    if f <= 1.0:
        f *= 100.0
    return f"{f:.1f}%"


def normalize_handle(raw: Any) -> str:
    if raw is None:
        return ""
    s = str(raw).strip()
    if not s:
        return ""
    if s.startswith("@"):
        return s
    return f"@{s.lstrip('@')}"


def extract_display_name(raw: Any, handle: str) -> str:
    if raw is not None and str(raw).strip():
        return str(raw).strip()
    base = handle.lstrip("@")
    return base.replace("_", " ").title() if base else ""


def json_item_to_record(
    item: Dict[str, Any],
    *,
    category_label: str,
    paths: Dict[str, str],
) -> InfluencerRecord:
    """Map one API item dict using configurable relative paths."""

    def rel(key: str, default: str) -> Any:
        p = paths.get(key, default)
        if not p:
            return None
        if "." in p:
            return _dig(item, p)
        return item.get(p)

    handle_raw = rel("handle", "username")
    followers_raw = rel("followers", "followers")
    engagement_raw = rel("engagement", "engagementRate")
    image_raw = rel("image", "avatar")
    name_raw = rel("name", "displayName")

    handle = normalize_handle(handle_raw)
    name = extract_display_name(name_raw, handle)
    return InfluencerRecord(
        name=name,
        handle=handle or normalize_handle(name_raw) or "@unknown",
        followers=format_followers(followers_raw),
        engagement_rate=format_engagement(engagement_raw),
        category=category_label,
        image_url=str(image_raw or "").strip(),
    )


def parse_items_page(
    payload: Dict[str, Any],
    *,
    category_label: str,
    paths: Dict[str, str],
    page_size: int = 20,
) -> tuple[list[InfluencerRecord], bool]:
    """
    Returns (records, has_next_page).
    items_root path is resolved from full payload; item fields are relative to each element.
    """
    items_root = paths.get("items_root", "data.items")
    items_any = _dig(payload, items_root)
    items: list = list(items_any) if isinstance(items_any, list) else []

    records: list[InfluencerRecord] = []
    for el in items:
        if isinstance(el, dict):
            records.append(json_item_to_record(el, category_label=category_label, paths=paths))

    next_path = paths.get("next_flag", "data.hasNext")
    flag = _dig(payload, next_path) if next_path else None
    if isinstance(flag, bool):
        has_next = flag
    elif flag is not None:
        has_next = bool(flag)
    else:
        has_next = len(items) >= page_size
    return records, has_next
