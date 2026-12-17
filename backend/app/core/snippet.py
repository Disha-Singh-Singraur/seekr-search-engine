import re


def extract_snippet(
    content: str,
    query_terms: list[str],
    max_length: int = 180,
) -> tuple[str, list[tuple[int, int]]]:
    """Extract a query-centered snippet and (start, end) highlight spans."""
    if not content:
        return "", []

    clean_terms = [re.escape(t) for t in dict.fromkeys(query_terms) if t]
    if not clean_terms:
        snippet = content[:max_length].strip()
        if len(content) > max_length:
            snippet += "..."
        return snippet, []

    pattern = re.compile(r"\b(" + "|".join(clean_terms) + r")\b", re.IGNORECASE)
    matches = list(pattern.finditer(content))

    if not matches:
        snippet = content[:max_length].strip()
        if len(content) > max_length:
            snippet += "..."
        return snippet, []

    # Pick window starting slightly before the first match (or densest cluster)
    first_start = matches[0].start()
    window_start = max(0, first_start - max_length // 4)
    if window_start > 0:
        # Snap to word boundary
        space_idx = content.find(" ", window_start)
        if space_idx != -1 and space_idx < first_start:
            window_start = space_idx + 1

    window_end = min(len(content), window_start + max_length)
    if window_end < len(content):
        last_space = content.rfind(" ", window_start, window_end)
        if last_space > window_start + max_length // 2:
            window_end = last_space

    raw_slice = content[window_start:window_end].strip()
    prefix = "..." if window_start > 0 else ""
    suffix = "..." if window_end < len(content) else ""
    snippet = f"{prefix}{raw_slice}{suffix}"

    offset_shift = len(prefix) - window_start
    # Re-adjust if leading whitespace was stripped
    leading_ws = len(content[window_start:window_end]) - len(content[window_start:window_end].lstrip())
    offset_shift -= leading_ws

    highlights: list[tuple[int, int]] = []
    for m in pattern.finditer(raw_slice):
        highlights.append((m.start() + len(prefix), m.end() + len(prefix)))

    return snippet, highlights
