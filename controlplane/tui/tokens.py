"""Design tokens for the Textual interface.

Colours, spacing and text formats are declared once here and exposed to CSS as
theme variables (for example `$primary`, `$space-sm`, `$text-title-style`).
Screen CSS must reference these names, never raw values.
"""

from __future__ import annotations

from textual.theme import Theme

COLORS: dict[str, str] = {
    "background": "#111114",
    "surface": "#18181e",
    "panel": "#202028",
    "border": "#34323e",
    "foreground": "#ececf3",
    "muted": "#9b98ab",
    "primary": "#8b5cf6",
    "primary-soft": "#2e2350",
    "on-primary": "#ffffff",
    "accent": "#c4b5fd",
    "success": "#4ade80",
    "warning": "#fbbf24",
    "error": "#f87171",
}

# Spacing is in terminal cells (columns for horizontal, lines for vertical).
SPACING: dict[str, str] = {
    "space-xs": "1",
    "space-sm": "2",
    "space-md": "4",
}

# Each text role maps to one Textual text-style value.
TEXT_FORMATS: dict[str, str] = {
    "text-title-style": "bold",
    "text-heading-style": "bold",
    "text-body-style": "none",
    "text-meta-style": "italic",
    # Textual defaults to reverse video, which reads as a text selection.
    "button-focus-text-style": "bold",
}

THEME = Theme(
    name="control-plane",
    primary=COLORS["primary"],
    secondary=COLORS["accent"],
    accent=COLORS["accent"],
    success=COLORS["success"],
    warning=COLORS["warning"],
    error=COLORS["error"],
    foreground=COLORS["foreground"],
    background=COLORS["background"],
    surface=COLORS["surface"],
    panel=COLORS["panel"],
    dark=True,
    variables={**COLORS, **SPACING, **TEXT_FORMATS},
)

# Shared classes used by every screen. Screen CSS adds layout only.
BASE_CSS = """
.text-title { color: $foreground; text-style: $text-title-style; }
.text-heading { color: $foreground; text-style: $text-heading-style; }
.text-body { color: $foreground; text-style: $text-body-style; }
.text-meta { color: $muted; text-style: $text-meta-style; }
.text-warning { color: $warning; text-style: $text-body-style; }

.change-row { height: auto; margin-bottom: $space-xs; }
"""
