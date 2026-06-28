"""YAML front matter for preprocessed Markdown."""

from __future__ import annotations

from typing import Any

import yaml


def dump_front_matter(fields: dict[str, Any]) -> str:
    """Return YAML document without trailing document end marker."""
    data = yaml.safe_dump(
        fields,
        allow_unicode=True,
        default_flow_style=False,
        sort_keys=False,
    ).rstrip()
    return data


def build_markdown_file(fields: dict[str, Any], body: str) -> str:
    fm = dump_front_matter(fields)
    return f"---\n{fm}\n---\n\n{body.strip()}\n"
