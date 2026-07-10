"""
Now Playing screen.
Main screen of the app showing current track,
controls, visualizer, and quick DSP access.
"""
from kivy.uix.screenmanager import Screen
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.slider import Slider
from kivy.uix.image import Image
from kivy.uix.widget import Widget
from kivy.graphics import (
    Color, Rectangle, RoundedRectangle,
    Ellipse, Line
)
from kivy.clock import Clock
from kivy.metrics import dp
from kivy.properties import (
    StringProperty, NumericProperty,
    BooleanProperty, ListProperty
)
from ui.theme import *


class AlbumArtWidget(Widget):
    """Displays album art with fallback music note."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._image_path = None
        self.bind(pos=self._redraw, size=self._redraw)

    def set_image(self, path):
        self._image_path = path
        self._redraw()

    def _redraw(self, *args):
        self.canvas.clear()
        with self.canvas:
            # Background circle
            Color(*SURFACE2)
            size = min(self.width, self.height)
            x    = self.x + (self.width  - size) / 2
            y    = self.y + (self.height - size) / 2
            Ellipse(pos=(x, y), size=(size, size))

            if self._image_path:
                try:
                    Color(1, 1, 1, 1)
                    Rectangle(
                        source=self._image_path,
                        pos=(x, y),
                        size=(size, size)
                    )
                except Exception:
                    self._draw_music_note(x, y, size)
            else:
                self._draw_music_note(x, y, size)

    def _draw_music_note(self, x, y, size):
        # Simple music note placeholder
        Color(*PRIMARY)
        note_size = size * 0.4
        note_x    = x + (size - note_size) / 2
        note_y    = y + (size - note_size) / 2
        Ellipse(
            pos  = (note_x, note_y),
            size = (note_size, note_size * 0.7)
        )


class VisualizerWidget(Widget):
    """Real-time audio spectrum visualizer bars."""
    levels = ListProperty([0.0] * 20)

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.bind(
            levels=self._redraw,
            pos=self._redraw,
            size=self._redraw
        )

    def _redraw(self, *args):
        self.canvas.clear()
        if not self.levels:
            return

        with self.canvas:
            n_bars   = len(self.levels)
            spacing  = dp(3)
            bar_w    = (self.width - spacing * (n_bars + 1)) / n_bars
            bar_w    = max(bar_w, dp(2))

            for i, level in enumerate(self.levels):
                x         = self.x + spacing + i * (bar_w + spacing)
                bar_h     = max(dp(3), level * self.height)
                y         = self.y + (self.height - bar_h) / 2

                # Color based on level
                if level < 0.4:
                    Color(*VIZ_LOW)
                elif level < 0.7:
                    Color(*VIZ_MID)
                elif level < 0.9:
                    Color(*VIZ_HIGH)
                else:
                    Color(*VIZ_PEAK)

                RoundedRectangle(
                    pos     = (x, y),
                    size    = (bar_w, bar_h),
                    radius  = [dp(2)]
                )


class ControlButton(Button):
    """Styled control button."""
    def __init__(self, icon_text="▶",
                 size_hint=(None, None),
                 button_size=None,
                 is_primary=False,
                 **kwargs):
        super().__init__(**kwargs)
        self.text        = icon_text
        self.size_hint   = size_hint
        self.font_size   = dp(24)
        self.background_color = (0, 0, 0, 0)
        self._is_primary = is_primary
        bsize = button_size or dp(50)
        self.size = (bsize, bsize)
        self.bind(pos=self._redraw, size=self._redraw)

    def _redraw(self, *args):
        self.canvas.before.clear()
        with self.canvas.before:
            if self._is_primary:
                Color(*PRIMARY)
                Ellipse(
                    pos  = self.pos,
                    size = self.size
                )
                self.color = (0, 0, 0, 1)
            else:
                Color(*SURFACE2)
                Ellipse(
                    pos  = self.pos,
                    size = self.size
                )
                self.color = TEXT_PRIMARY


class StarRatingWidget(BoxLayout):
    """5 star rating widget."""
    rating = NumericProperty(0)

    def __init__(self, on_rate=None, **kwargs):
        super().__init__(**kwargs)
        self.orientation = "horizontal"
        self.spacing     = dp(4)
        self._on_rate    = on_rate
        self._stars      = []
        self._build()

    def _build(self):
        self.clear_widgets()
        self._stars = []
        for i in range(5):
            btn = Button(
                text             = "★",
                font_size        = dp(20),
                size_hint        = (None, None),
                size             = (dp(32), dp(32)),
                background_color = (0, 0, 0, 0),
            )
            btn._star_index = i + 1
            btn.bind(on_press=self._on_star_press)
            self._stars.append(btn)
            self.add_widget(btn)
        self._update_colors()

    def _on_star_press(self, btn):
        self.rating = btn._star_index
        if self._on_rate:
            self._on_rate(self.rating)
        self._update_colors()

    def _update_colors(self):
        for i, star in enumerate(self._stars):
            if i < self.rating:
                star.color = STAR_FILLED
            else:
                star.color = STAR_EMPTY


class NowPlayingScreen(Screen):
    """Main now playing screen."""

    def __init__(self, engine, **kwargs):
        super().__init__(**kwargs)
        self.engine   = engine
        self.name     = "now_playing"
        self._tick_event = None
        self._build_ui()

    def _build_ui(self):
        # Root layout
        root = FloatLayout()

        # Background
        with root.canvas.before:
            Color(*BACKGROUND)
            self._bg_rect = Rectangle(
                pos  = root.pos,
                size = root.size
            )
        root.bind(
            pos  = lambda *a: setattr(
                self._bg_rect, "pos", root.pos
            ),
            size = lambda *a: setattr(
                self._bg_rect, "size", root.size
            )
        )

        # Main vertical layout
        main = BoxLayout(
            orientation = "vertical",
            padding     = dp(16),
            spacing     = dp(8),
            pos_hint    = {"x": 0, "y": 0},
            size_hint   = (1, 1)
        )

        # ── Top bar ───────────────────────────────────────────────
        top_bar = BoxLayout(
            orientation = "horizontal",
            size_hint   = (1, None),
            height      = dp(50),
        )

        menu_btn = Button(
            text             = "☰",
            font_size        = dp(24),
            size_hint        = (None, 1),
            width            = dp(50),
            background_color = (0, 0, 0, 0),
            color            = TEXT_PRIMARY,
        )
        menu_btn.bind(on_press=self._open_library)

        self._screen_title = Label(
            text      = "NOW PLAYING",
            font_size = dp(14),
            color     = TEXT_SECONDARY,
            bold      = True,
        )

        options_btn = Button(
            text             = "⋮",
            font_size        = dp(24),
            size_hint        = (None, 1),
            width            = dp(50),
            background_color = (0, 0, 0, 0),
            color            = TEXT_PRIMARY,
        )
        options_btn.bind(on_press=self._open_settings)

        top_bar.add_widget(menu_btn)
        top_bar.add_widget(self._screen_title)
        top_bar.add_widget(options_btn)
        main.add_widget(top_bar)

        # ── Album art ─────────────────────────────────────────────
        self._art_widget = AlbumArtWidget(
            size_hint = (1, None),
            height    = dp(260),
        )
        main.add_widget(self._art_widget)

        # ── Visualizer ────────────────────────────────────────────
        self._visualizer = VisualizerWidget(
            size_hint = (1, None),
            height    = dp(50),
        )
        main.add_widget(self._visualizer)

        # ── Song info ─────────────────────────────────────────────
        info_layout = BoxLayout(
            orientation = "vertical",
            size_hint   = (1, None),
            height      = dp(80),
            spacing     = dp(4),
        )

        self._title_label = Label(
            text      = "No track loaded",
            font_size = dp(20),
            bold      = True,
            color     = TEXT_PRIMARY,
            halign    = "center",
            size_hint = (1, None),
            height    = dp(30),
        )
        self._title_label.bind(
            size = self._title_label.setter("text_size")
        )

        self._artist_label = Label(
            text      = "—",
            font_size = dp(14),
            color     = TEXT_SECONDARY,
            halign    = "center",
            size_hint = (1, None),
            height    = dp(20),
        )

        self._bpm_label = Label(
            text      = "",
            font_size = dp(12),
            color     = PRIMARY,
            halign    = "center",
            size_hint = (1, None),
            height    = dp(18),
        )

        info_layout.add_widget(self._title_label)
        info_layout.add_widget(self._artist_label)
        info_layout.add_widget(self._bpm_label)
        main.add_widget(info_layout)

        # ── Star rating ───────────────────────────────────────────
        rating_bar = BoxLayout(
            orientation = "horizontal",
            size_hint   = (1, None),
            height      = dp(40),
        )
        rating_bar.add_widget(Widget())  # spacer
        self._rating_widget = StarRatingWidget(
            on_rate   = self._on_rate,
            size_hint = (None, 1),
            width     = dp(200),
        )
        rating_bar.add_widget(self._rating_widget)
        rating_bar.add_widget(Widget())  # spacer
        main.add_widget(rating_bar)

        # ── Progress bar ──────────────────────────────────────────
        progress_layout = BoxLayout(
            orientation = "vertical",
            size_hint   = (1, None),
            height      = dp(50),
            spacing     = dp(4),
        )

        self._progress_slider = Slider(
            min       = 0,
            max       = 100,
            value     = 0,
            size_hint = (1, None),
            height    = dp(30),
            cursor_size = (dp(16), dp(16)),
        )
        self._progress_slider.bind(
            on_touch_up = self._on_seek
        )

        time_row = BoxLayout(
            orientation = "horizontal",
            size_hint   = (1, None),
            height      = dp(20),
        )
        self._time_current = Label(
            text      = "0:00",
            font_size = dp(12),
            color     = TEXT_SECONDARY,
            halign    = "left",
            size_hint = (None, 1),
            width     = dp(40),
        )
        self._time_total = Label(
            text      = "0:00",
            font_size = dp(12),
            color     = TEXT_SECONDARY,
            halign    = "right",
            size_hint = (None, 1),
            width     = dp(40),
        )
        time_row.add_widget(self._time_current)
        time_row.add_widget(Widget())
        time_row.add_widget(self._time_total)

        progress_layout.add_widget(self._progress_slider)
        progress_layout.add_widget(time_row)
        main.add_widget(progress_layout)

        # ── Main controls ─────────────────────────────────────────
        controls = BoxLayout(
            orientation = "horizontal",
            size_hint   = (1, None),
            height      = dp(80),
            spacing     = dp(16),
        )

        self._shuffle_btn = ControlButton(
            icon_text = "⇄",
            button_size = dp(44),
        )
        self._prev_btn = ControlButton(
            icon_text = "⏮",
            button_size = dp(54),
        )
        self._play_btn = ControlButton(
            icon_text  = "⏸",
            button_size = dp(64),
            is_primary = True,
        )
        self._next_btn = ControlButton(
            icon_text = "⏭",
            button_size = dp(54),
        )
        self._repeat_btn = ControlButton(
            icon_text = "↺",
            button_size = dp(44),
        )

        self._shuffle_btn.bind(on_press=self._toggle_shuffle)
        self._prev_btn.bind(on_press=self._prev_track)
        self._play_btn.bind(on_press=self._toggle_pause)
        self._next_btn.bind(on_press=self._next_track)
        self._repeat_btn.bind(on_press=self._cycle_repeat)

        controls.add_widget(Widget())
        controls.add_widget(self._shuffle_btn)
        controls.add_widget(self._prev_btn)
        controls.add_widget(self._play_btn)
        controls.add_widget(self._next_btn)
        controls.add_widget(self._repeat_btn)
        controls.add_widget(Widget())
        main.add_widget(controls)

        # ── Volume control ────────────────────────────────────────
        vol_layout = BoxLayout(
            orientation = "horizontal",
            size_hint   = (1, None),
            height      = dp(40),
            spacing     = dp(8),
        )
        vol_low = Label(
            text      = "🔈",
            font_size = dp(18),
            size_hint = (None, 1),
            width     = dp(30),
        )
        self._volume_slider = Slider(
            min       = 0,
            max       = 100,
            value     = 80,
            size_hint = (1, 1),
        )
        self._volume_slider.bind(
            value = self._on_volume_change
        )
        vol_high = Label(
            text      = "🔊",
            font_size = dp(18),
            size_hint = (None, 1),
            width     = dp(30),
        )
        vol_layout.add_widget(vol_low)
        vol_layout.add_widget(self._volume_slider)
        vol_layout.add_widget(vol_high)
        main.add_widget(vol_layout)

        # ── Quick DSP buttons ─────────────────────────────────────
        dsp_row = BoxLayout(
            orientation = "horizontal",
            size_hint   = (1, None),
            height      = dp(44),
            spacing     = dp(8),
        )

        dsp_buttons = [
            ("EQ",      self._open_eq),
            ("3D",      self._toggle_spatial),
            ("BASS",    self._toggle_bass),
            ("NORM",    self._toggle_normalize),
            ("KARAOKE", self._toggle_vocal),
        ]

        self._dsp_btns = {}
        for label, callback in dsp_buttons:
            btn = Button(
                text             = label,
                font_size        = dp(11),
                size_hint        = (1, 1),
                background_color = SURFACE2,
                color            = TEXT_SECONDARY,
            )
            btn.bind(on_press=callback)
            self._dsp_btns[label] = btn
            dsp_row.add_widget(btn)

        main.add_widget(dsp_row)

        root.add_widget(main)
        self.add_widget(root)

    # ── Engine callbacks ──────────────────────────────────────────────────────

    def on_enter(self):
        self._tick_event = Clock.schedule_interval(
            self._tick, 0.5
        )

    def on_leave(self):
        if self._tick_event:
            self._tick_event.cancel()

    def _tick(self, dt):
        try:
            pos = self.engine.get_position()
            dur = self.engine.get_duration()

            # Progress
            if dur > 0:
                self._progress_slider.value = (pos / dur) * 100
            self._time_current.text = self._fmt(pos)
            self._time_total.text   = self._fmt(dur)

            # Play button icon
            self._play_btn.text = (
                "▶" if self.engine.is_paused() else "⏸"
            )

            # BPM
            bpm = self.engine.get_current_bpm()
            if bpm:
                from core.bpm import BpmDetector
                self._bpm_label.text = BpmDetector.bpm_label(bpm)

            # Visualizer
            try:
                from core.visualizer import SpectrumAnalyzer
                if hasattr(self, "_analyzer"):
                    levels = self._analyzer.get_levels(pos)
                    self._visualizer.levels = levels
            except Exception:
                pass

        except Exception:
            pass

    def update_track(self, track):
        """Call this when track changes."""
        if not track:
            return
        self._title_label.text  = track.title
        self._artist_label.text = track.artist
        self._bpm_label.text    = ""

        # Load album art
        try:
            from core.album_art import _extract_image_bytes
            img_bytes = _extract_image_bytes(track.path)
            if img_bytes:
                import tempfile, os
                tmp = tempfile.mktemp(suffix=".jpg")
                with open(tmp, "wb") as f:
                    f.write(img_bytes)
                self._art_widget.set_image(tmp)
            else:
                self._art_widget.set_image(None)
        except Exception:
            self._art_widget.set_image(None)

        # Update rating
        try:
            from core.ratings import get_rating
            self._rating_widget.rating = get_rating(track.path)
        except Exception:
            pass

    # ── Control callbacks ─────────────────────────────────────────────────────

    def _toggle_pause(self, *args):
        self.engine.toggle_pause()

    def _prev_track(self, *args):
        self.engine.previous()

    def _next_track(self, *args):
        self.engine.next()

    def _toggle_shuffle(self, *args):
        self.engine.queue.toggle_shuffle()
        on = self.engine.queue.shuffle_enabled
        self._shuffle_btn.color = PRIMARY if on else TEXT_PRIMARY

    def _cycle_repeat(self, *args):
        self.engine.queue.cycle_repeat()
        mode = self.engine.queue.repeat_mode.value
        self._repeat_btn.color = (
            PRIMARY if mode != "off" else TEXT_PRIMARY
        )

    def _on_seek(self, slider, touch):
        if slider.collide_point(*touch.pos):
            dur = self.engine.get_duration()
            if dur > 0:
                pos = (slider.value / 100) * dur
                self.engine.seek(pos, relative=False)

    def _on_volume_change(self, slider, value):
        self.engine.set_volume(int(value))

    def _on_rate(self, stars):
        track = self.engine._current_track
        if track:
            from core.ratings import rate_track
            rate_track(track.path, stars)

    def _toggle_spatial(self, *args):
        mode  = self.engine.cycle_spatial_mode()
        btn   = self._dsp_btns.get("3D")
        if btn:
            btn.color = (
                PRIMARY if mode != "off" else TEXT_SECONDARY
            )

    def _toggle_bass(self, *args):
        current = self.engine.dsp_state.bass_boost
        new_val = 0.0 if current > 0 else 6.0
        self.engine.set_bass_boost(new_val)
        btn = self._dsp_btns.get("BASS")
        if btn:
            btn.color = (
                PRIMARY if new_val > 0 else TEXT_SECONDARY
            )

    def _toggle_normalize(self, *args):
        self.engine.toggle_normalize()
        on  = self.engine.dsp_state.normalize_enabled
        btn = self._dsp_btns.get("NORM")
        if btn:
            btn.color = PRIMARY if on else TEXT_SECONDARY

    def _toggle_vocal(self, *args):
        mode = self.engine.cycle_vocal_mode()
        btn  = self._dsp_btns.get("KARAOKE")
        if btn:
            btn.color = (
                WARNING if mode != "off" else TEXT_SECONDARY
            )

    def _open_eq(self, *args):
        self.manager.current = "eq"

    def _open_library(self, *args):
        self.manager.current = "library"

    def _open_settings(self, *args):
        self.manager.current = "settings"

    @staticmethod
    def _fmt(seconds):
        seconds = max(0, int(seconds))
        return f"{seconds // 60}:{seconds % 60:02d}"
