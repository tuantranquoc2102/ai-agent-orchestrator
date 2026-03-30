"""Parse multi-file agent output into individual files.

Agents output code with FILE HEADER delimiters like:
    // ===== FILE: src/config/index.js =====
    (content)
    // ===== FILE: src/routes/auth.js =====
    (content)

This module splits that concatenated string into a dict of {path: content}.
"""

from __future__ import annotations

import re

# Matches both // and # comment styles for the FILE header
_FILE_HEADER_RE = re.compile(
    r"^(?://|#)\s*=====\s*FILE:\s*(.+?)\s*=====",
    re.MULTILINE,
)


def parse_files(raw: str, prefix: str = "") -> dict[str, str]:
    """Split concatenated agent output into individual files.

    Args:
        raw: The raw multi-file string from an agent.
        prefix: Optional path prefix to prepend (e.g. ``"backend/"``).
               A trailing ``/`` is added automatically if missing.

    Returns:
        Dict mapping file paths to their content.
        If no FILE headers are found, returns the entire string
        under ``{prefix}output.txt`` as a fallback.
    """
    if not raw or not raw.strip():
        return {}

    if prefix and not prefix.endswith("/"):
        prefix += "/"

    matches = list(_FILE_HEADER_RE.finditer(raw))

    if not matches:
        # No headers found – return as single file fallback
        return {f"{prefix}output.txt": raw.strip()}

    files: dict[str, str] = {}
    for i, match in enumerate(matches):
        file_path = match.group(1).strip()
        content_start = match.end()
        content_end = matches[i + 1].start() if i + 1 < len(matches) else len(raw)
        content = raw[content_start:content_end].strip()

        full_path = f"{prefix}{file_path}"
        files[full_path] = content

    return files
