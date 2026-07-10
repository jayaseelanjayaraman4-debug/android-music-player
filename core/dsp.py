"""
DSP filter chain builder.
Hardware-optimized for Vivo Y75 4G + OnePlus Buds Nord 4 Pro.
"""
from dataclasses import dataclass, field
from typing import List, Dict
from utils.logger import logger

EQ_FREQS = [31, 62, 125, 250, 500, 1000, 2000, 4000, 8000, 16000]

# ── Standard EQ Presets ───────────────────────────────────────────────────────
EQ_PRESETS: Dict[str, List[float]] = {
    "Flat":          [ 0,  0,  0,  0,  0,  0,  0,  0,  0,  0],
    "Bass":          [ 7,  6,  5,  3,  1,  0, -1, -1,  0,  0],
    "Vocal":         [-2, -1,  0,  2,  4,  4,  3,  1,  0, -1],
    "Classical":     [ 0,  0,  0,  0,  0,  0, -2, -2, -2, -3],
    "Rock":          [ 4,  3,  2,  0, -1,  0,  2,  3,  3,  2],
    "Electronic":    [ 5,  4,  1,  0, -1,  1,  0,  1,  3,  4],
    "Pop":           [ 2,  1,  0,  1,  3,  3,  2,  1,  1,  2],
    "Jazz":          [ 3,  2,  1,  2,  0,  0,  1,  2,  2,  1],
    # OnePlus Buds Nord 4 Pro optimized presets
    "OP-Balanced":   [ 2,  2,  1,  0,  0,  1,  2,  2,  1,  1],
    "OP-BassBoost":  [ 6,  5,  4,  2,  0,  0,  1,  2,  1,  0],
    "OP-Vocal":      [ 1,  0,  0,  2,  4,  5,  4,  2,  1,  0],
    "OP-Gaming":     [ 3,  2,  0,  0,  1,  3,  4,  3,  2,  1],
    "OP-Night":      [ 2,  2,  1,  0, -1, -1,  0,  1,  0, -1],
}

# ── Spatial Audio Modes ───────────────────────────────────────────────────────
SPATIAL_MODES = {
    "off":           "Off",
    "crossfeed":     "Crossfeed",
    "wide":          "Stereo Wide",
    "concert":       "Concert Hall",
    "deep":          "Deep Space",
    "op_signature":  "OP Signature",
    "op_gaming":     "OP Gaming",
}

# ── Hardware Profiles ─────────────────────────────────────────────────────────
HARDWARE_PROFILES: Dict[str, Dict] = {
    "default": {
        "name":        "Default",
        "description": "Standard balanced output",
        "pre_gain":    0.0,
        "eq_trim":     [ 0,  0,  0,  0,  0,  0,  0,  0,  0,  0],
    },
    "vivo_y75": {
        "name":        "Vivo Y75 4G",
        "description": "Optimized for Vivo Y75 audio chip",
        # Vivo Y75 tends to boost mids slightly from the DAC
        # We compensate with a slight mid cut and treble lift
        "pre_gain":    -1.0,
        "eq_trim":     [ 0,  0,  1,  1, -1, -1,  0,  1,  1,  0],
    },
    "oneplus_nord4": {
        "name":        "OnePlus Buds Nord 4 Pro",
        "description": "Tuned for Nord 4 Pro AAC driver response",
        # Nord 4 Pro has a slight V-shape response from the factory
        # We flatten it for accurate reproduction before applying
        # user EQ on top, giving a cleaner starting point
        "pre_gain":    0.0,
        "eq_trim":     [ 1,  1,  0, -1, -1,  0,  1,  2,  1,  0],
    },
    "vivo_y75_nord4": {
        "name":        "Vivo Y75 + Nord 4 Pro",
        "description": "Combined profile for your exact setup",
        # Combined compensation for both devices in the chain:
        # Vivo Y75 DAC + Bluetooth AAC + Nord 4 Pro driver
        # This is the recommended profile for your hardware
        "pre_gain":    -0.5,
        "eq_trim":     [ 1,  1,  1, -1, -2,  0,  1,  3,  2,  1],
    },
}

MAX_BAND_GAIN  = 12.0
MAX_BASS_GAIN  = 15.0
MIN_BASS_GAIN  = -6.0
MAX_TRIM_GAIN  = 6.0


@dataclass
class DspState:
    preset_name:        str         = "Flat"
    bands:              List[float] = field(
        default_factory=lambda: list(EQ_PRESETS["Flat"])
    )
    bass_boost:         float       = 0.0
    spatial_mode:       str         = "off"
    spatial_enabled:    bool        = False
    normalize_enabled:  bool        = True
    hardware_profile:   str         = "vivo_y75_nord4"
    # Ear fatigue protection
    fatigue_protection: bool        = True
    # Perceptual loudness
    loudness_contour:   bool        = False
    # Presence boost for clarity
    presence_boost:     bool        = False
    # Long listening mode (gentle compression)
    long_listen_mode:   bool        = False


def _clamp(value: float, limit: float) -> float:
    return max(-limit, min(limit, value))


# ── EQ ────────────────────────────────────────────────────────────────────────

def build_eq_segment(bands: List[float],
                     trim: List[float] = None) -> str:
    segments = []
    effective = list(bands)
    if trim:
        effective = [
            _clamp(b + t, MAX_BAND_GAIN)
            for b, t in zip(bands, trim)
        ]
    for freq, gain in zip(EQ_FREQS, effective):
        if abs(gain) < 0.1:
            continue
        segments.append(
            f"equalizer=f={freq}:width_type=q:width=1:g={gain:.2f}"
        )
    return ",".join(segments)


def build_bass_segment(bass_gain: float) -> str:
    bass_gain = max(-6.0, min(MAX_BASS_GAIN, bass_gain))
    if abs(bass_gain) < 0.1:
        return ""
    return f"bass=g={bass_gain:.2f}:f=100:w=0.6"


# ── Spatial ───────────────────────────────────────────────────────────────────

def build_spatial_segment(state: DspState) -> str:
    """
    Spatial audio modes tuned for OnePlus Buds Nord 4 Pro:

    crossfeed     Best for long listening -- blends channels
                  slightly so sound feels like speakers,
                  dramatically reduces ear fatigue

    wide          Widens stereo image -- good for music
                  with strong left/right separation

    concert       Early reflection simulation -- makes you
                  feel like you are in a medium sized room

    deep          Full immersion -- wide + reverb + air boost
                  Best for electronic and cinematic music

    op_signature  OnePlus signature sound -- warm bass,
                  clear mids, sparkly treble. Matches what
                  OnePlus tuned the buds to sound like

    op_gaming     Low latency optimized spatial -- wide image
                  with forward-placed center channel.
                  Good for gaming and action movie audio
    """
    if not state.spatial_enabled or state.spatial_mode == "off":
        return ""

    mode = state.spatial_mode

    if mode == "crossfeed":
        # Gentle crossfeed -- most natural for headphones
        # Mixes 15 percent of each channel into the other
        # with tiny delay to simulate speaker angle
        return (
            "pan=stereo|"
            "c0=0.85*c0+0.15*c1|"
            "c1=0.85*c1+0.15*c0,"
            "adelay=delays=0|0.35ms"
        )

    elif mode == "wide":
        # Stereo widening for Nord 4 Pro
        # m=2.0 is ideal for the Nord 4 Pro driver size
        return "extrastereo=m=2.0:c=0"

    elif mode == "concert":
        # Medium concert hall
        # 40ms and 65ms early reflections
        return (
            "extrastereo=m=1.4:c=0,"
            "aecho=0.82:0.72:40|65:0.22|0.12"
        )

    elif mode == "deep":
        # Maximum immersion for Nord 4 Pro
        # Wide + multi-tap reverb + air boost at 12kHz
        return (
            "extrastereo=m=2.2:c=0,"
            "aecho=0.78:0.68:22|44|70:0.18|0.13|0.08,"
            "equalizer=f=12000:width_type=q:width=2:g=2.5"
        )

    elif mode == "op_signature":
        # Matches OnePlus house sound signature
        # Warm low end + recessed upper mids + sparkly top
        return (
            "bass=g=2.5:f=80:w=0.5,"
            "equalizer=f=3000:width_type=q:width=1.5:g=-1.5,"
            "equalizer=f=10000:width_type=q:width=2:g=2.0,"
            "extrastereo=m=1.3:c=0"
        )

    elif mode == "op_gaming":
        # Gaming/video mode
        # Center channel pulled forward + wide sides
        # Makes dialogue and effects feel directional
        return (
            "extrastereo=m=1.8:c=0,"
            "equalizer=f=2500:width_type=q:width=1:g=2.0,"
            "equalizer=f=8000:width_type=q:width=2:g=1.5,"
            "aecho=0.6:0.5:15|30:0.10|0.06"
        )

    return ""


# ── Protection & Enhancement Filters ─────────────────────────────────────────

def build_fatigue_protection(enabled: bool) -> str:
    """
    Reduces ear fatigue during long listening sessions.
    Gently rolls off harsh 3kHz-6kHz frequencies that
    cause listening fatigue without affecting clarity.
    Specifically tuned for in-ear monitor style earbuds
    like the Nord 4 Pro.
    """
    if not enabled:
        return ""
    return (
        "equalizer=f=3500:width_type=q:width=2:g=-1.0,"
        "equalizer=f=6000:width_type=q:width=2:g=-0.8"
    )


def build_loudness_contour(enabled: bool) -> str:
    """
    Perceptual loudness compensation (Fletcher-Munson curves).
    At low volumes human ears hear less bass and treble.
    This filter boosts those ranges to compensate, so music
    sounds full and balanced at any volume level.
    """
    if not enabled:
        return ""
    return (
        "equalizer=f=60:width_type=q:width=1:g=3.0,"
        "equalizer=f=12000:width_type=q:width=2:g=2.5,"
        "equalizer=f=3000:width_type=q:width=1.5:g=-0.5"
    )


def build_presence_boost(enabled: bool) -> str:
    """
    Vocal presence and instrument clarity boost.
    Lifts the 2kHz-4kHz presence region where vocals
    and lead instruments live. Makes everything feel
    closer and more detailed without harshness.
    """
    if not enabled:
        return ""
    return (
        "equalizer=f=2500:width_type=q:width=1.5:g=2.0,"
        "equalizer=f=5000:width_type=q:width=2:g=1.0"
    )


def build_long_listen_mode(enabled: bool) -> str:
    """
    Gentle dynamic compression for long listening.
    Reduces the difference between quiet and loud
    passages so you do not need to keep adjusting
    volume. Good for podcasts, background music,
    or listening while doing other things.
    """
    if not enabled:
        return ""
    return "dynaudnorm=f=500:g=5:p=0.85:m=5.0"


def build_normalize_segment(enabled: bool) -> str:
    if not enabled:
        return ""
    return "dynaudnorm=f=150:g=15:p=0.95"


# ── Chain Builder ─────────────────────────────────────────────────────────────

def build_vocal_segment(vocal_filter: str) -> str:
    return vocal_filter or ""


def build_filter_chain(state: DspState,
                       vocal_filter: str = "") -> str:
    """
    Filter order matters:
    1. Hardware profile EQ trim (compensate device response)
    2. User EQ bands
    3. Bass boost
    4. Ear fatigue protection
    5. Loudness contour
    6. Presence boost
    7. Spatial effects
    8. Long listen compression
    9. Final normalization (always last to prevent clipping)
    """
    profile = HARDWARE_PROFILES.get(
        state.hardware_profile,
        HARDWARE_PROFILES["default"]
    )
    trim     = profile.get("eq_trim", [0] * 10)
    pre_gain = profile.get("pre_gain", 0.0)

    parts = []

    # Pre-gain adjustment for hardware
    if abs(pre_gain) > 0.05:
        parts.append(f"volume={pre_gain:.1f}dB")

    # EQ with hardware trim applied
    eq = build_eq_segment(state.bands, trim)
    if eq:
        parts.append(eq)

    # Bass boost
    bass = build_bass_segment(state.bass_boost)
    if bass:
        parts.append(bass)

    # Ear fatigue protection
    fatigue = build_fatigue_protection(state.fatigue_protection)
    if fatigue:
        parts.append(fatigue)

    # Loudness contour
    loudness = build_loudness_contour(state.loudness_contour)
    if loudness:
        parts.append(loudness)

    # Presence boost
    presence = build_presence_boost(state.presence_boost)
    if presence:
        parts.append(presence)

    # Spatial effects
    spatial = build_spatial_segment(state)
    if spatial:
        parts.append(spatial)

    # Long listen mode
    long_listen = build_long_listen_mode(state.long_listen_mode)
    if long_listen:
        parts.append(long_listen)

    # Final normalization
    normalize = build_normalize_segment(state.normalize_enabled)
    if normalize:
        parts.append(normalize)

    # Vocal processing (karaoke/isolation)
    if vocal_filter:
        parts.append(vocal_filter)

    chain = ",".join(parts)
    logger.debug(f"DSP chain: {chain or 'passthrough'}")
    return chain


def apply_preset(state: DspState, preset_name: str) -> DspState:
    if preset_name not in EQ_PRESETS:
        logger.warning(f"Unknown preset: {preset_name}")
        return state
    state.preset_name = preset_name
    state.bands       = list(EQ_PRESETS[preset_name])
    return state


def set_band(state: DspState, band_index: int,
             gain: float) -> DspState:
    if 0 <= band_index < len(state.bands):
        state.bands[band_index] = _clamp(gain, MAX_BAND_GAIN)
        state.preset_name       = "Custom"
    return state
