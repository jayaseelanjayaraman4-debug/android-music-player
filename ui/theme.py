"""
App theme - colors, fonts, sizes.
Dark theme optimized for AMOLED screens.
"""

# ── Colors ────────────────────────────────────────────────────────────────────
BACKGROUND      = (0.05, 0.05, 0.05, 1)      # near black
SURFACE         = (0.10, 0.10, 0.12, 1)      # card background
SURFACE2        = (0.14, 0.14, 0.16, 1)      # elevated card
PRIMARY         = (0.0,  0.75, 0.85, 1)      # cyan accent
PRIMARY_DARK    = (0.0,  0.55, 0.65, 1)      # darker cyan
SECONDARY       = (0.85, 0.45, 0.0,  1)      # orange accent
SUCCESS         = (0.2,  0.80, 0.4,  1)      # green
WARNING         = (0.95, 0.75, 0.0,  1)      # yellow
ERROR           = (0.90, 0.25, 0.25, 1)      # red
TEXT_PRIMARY    = (0.95, 0.95, 0.95, 1)      # white
TEXT_SECONDARY  = (0.60, 0.60, 0.65, 1)      # grey
TEXT_DISABLED   = (0.35, 0.35, 0.38, 1)      # dark grey
DIVIDER         = (0.18, 0.18, 0.20, 1)      # separator

# Star rating colors
STAR_FILLED     = (1.0,  0.80, 0.0,  1)      # gold
STAR_EMPTY      = (0.30, 0.30, 0.32, 1)      # dark grey

# EQ bar colors
EQ_BOOST        = (0.2,  0.80, 0.4,  1)      # green
EQ_CUT          = (0.90, 0.30, 0.30, 1)      # red
EQ_ZERO         = (0.40, 0.40, 0.45, 1)      # grey
EQ_SELECTED     = (0.0,  0.75, 0.85, 1)      # cyan

# Visualizer gradient colors
VIZ_LOW         = (0.0,  0.60, 0.90, 1)      # blue
VIZ_MID         = (0.0,  0.85, 0.50, 1)      # green
VIZ_HIGH        = (0.95, 0.75, 0.0,  1)      # yellow
VIZ_PEAK        = (0.95, 0.25, 0.25, 1)      # red

# ── Sizes ─────────────────────────────────────────────────────────────────────
FONT_SMALL      = 12
FONT_NORMAL     = 14
FONT_MEDIUM     = 16
FONT_LARGE      = 20
FONT_XLARGE     = 26
FONT_TITLE      = 32

PADDING_SMALL   = 8
PADDING_NORMAL  = 16
PADDING_LARGE   = 24

RADIUS          = 12    # rounded corner radius
RADIUS_SMALL    = 6
RADIUS_LARGE    = 20

ICON_SMALL      = 24
ICON_NORMAL     = 32
ICON_LARGE      = 48
ICON_XLARGE     = 64

# Bottom navigation bar height
NAV_HEIGHT      = 60

# Now playing screen album art size
ART_SIZE        = 280

# ── Spacing ───────────────────────────────────────────────────────────────────
def dp(value):
    """
    Density-independent pixels.
    Scales UI elements correctly across
    different screen sizes and densities.
    """
    from kivy.metrics import dp as kivy_dp
    return kivy_dp(value)
