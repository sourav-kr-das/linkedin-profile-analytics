"""One module per page; each exposes ``render(ctx)``."""
from __future__ import annotations

from ..components import picker, safe_section


def run_sections(ctx, sections: dict, key: str) -> None:
    """Section dropdown + run the chosen section inside the error-isolation wrapper."""
    label = picker("Section", list(sections), key=key)
    with safe_section(label):
        sections[label](ctx)
