"""
Library screen.
Browse songs, albums, artists.
Search and play from touch interface.
"""
from kivy.uix.screenmanager import Screen
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget
from kivy.graphics import Color, Rectangle, RoundedRectangle
from kivy.clock import Clock
from kivy.metrics import dp
from ui.theme import *


class SongRow(Button):
    """Single song row in the library list."""

    def __init__(self, track, on_play, on_queue, **kwargs):
        super().__init__(**kwargs)
        self.track           = track
        self._on_play        = on_play
        self._on_queue       = on_queue
        self.size_hint       = (1, None)
        self.height          = dp(65)
        self.background_color = (0, 0, 0, 0)

        self.bind(on_press=lambda *a: on_play(track))
        self.bind(pos=self._redraw, size=self._redraw)

        layout = BoxLayout(
            orientation = "horizontal",
            spacing     = dp(12),
            padding     = [dp(12), dp(8)],
            size_hint   = (1, 1),
            pos         = self.pos,
        )
        self.bind(
            pos  = lambda *a: setattr(layout, "pos",  self.pos),
            size = lambda *a: setattr(layout, "size", self.size),
        )

        # Song icon
        icon = Label(
            text      = "🎵",
            font_size = dp(24),
            size_hint = (None, 1),
            width     = dp(36),
        )

        # Song info
        info = BoxLayout(
            orientation = "vertical",
            size_hint   = (1, 1),
            spacing     = dp(2),
        )
        dur   = int(track.duration)
        title = Label(
            text      = track.title[:35],
            font_size = dp(14),
            bold      = True,
            color     = TEXT_PRIMARY,
            halign    = "left",
            size_hint = (1, None),
            height    = dp(22),
        )
        title.bind(size=title.setter("text_size"))

        artist = Label(
            text      = f"{track.artist}  •  "
                        f"{dur//60}:{dur%60:02d}",
            font_size = dp(12),
            color     = TEXT_SECONDARY,
            halign    = "left",
            size_hint = (1, None),
            height    = dp(18),
        )
        artist.bind(size=artist.setter("text_size"))

        info.add_widget(title)
        info.add_widget(artist)

        # Queue button
        queue_btn = Button(
            text             = "+",
            font_size        = dp(20),
            size_hint        = (None, 1),
            width            = dp(36),
            background_color = (0, 0, 0, 0),
            color            = TEXT_SECONDARY,
        )
        queue_btn.bind(
            on_press = lambda *a: on_queue(track)
        )

        layout.add_widget(icon)
        layout.add_widget(info)
        layout.add_widget(queue_btn)
        self.add_widget(layout)

    def _redraw(self, *args):
        self.canvas.before.clear()
        with self.canvas.before:
            Color(*SURFACE)
            RoundedRectangle(
                pos    = (self.x + dp(8), self.y + dp(2)),
                size   = (self.width - dp(16), self.height - dp(4)),
                radius = [dp(8)]
            )


class LibraryScreen(Screen):
    """Full library browser screen."""

    def __init__(self, engine, library_tracks, **kwargs):
        super().__init__(**kwargs)
        self.engine          = engine
        self.library_tracks  = library_tracks
        self._filtered       = list(library_tracks)
        self.name            = "library"
        self._build_ui()

    def _build_ui(self):
        root = BoxLayout(
            orientation = "vertical",
            padding     = dp(8),
            spacing     = dp(8),
        )

        # Background
        with root.canvas.before:
            Color(*BACKGROUND)
            self._bg = Rectangle(pos=root.pos, size=root.size)
        root.bind(
            pos  = lambda *a: setattr(self._bg, "pos",  root.pos),
            size = lambda *a: setattr(self._bg, "size", root.size),
        )

        # ── Header ────────────────────────────────────────────────
        header = BoxLayout(
            orientation = "horizontal",
            size_hint   = (1, None),
            height      = dp(50),
            spacing     = dp(8),
        )
        back_btn = Button(
            text             = "←",
            font_size        = dp(24),
            size_hint        = (None, 1),
            width            = dp(44),
            background_color = (0, 0, 0, 0),
            color            = TEXT_PRIMARY,
        )
        back_btn.bind(
            on_press = lambda *a: setattr(
                self.manager, "current", "now_playing"
            )
        )
        title = Label(
            text      = "LIBRARY",
            font_size = dp(16),
            bold      = True,
            color     = TEXT_PRIMARY,
        )
        self._count_label = Label(
            text      = f"{len(self.library_tracks)} songs",
            font_size = dp(12),
            color     = TEXT_SECONDARY,
            size_hint = (None, 1),
            width     = dp(70),
            halign    = "right",
        )
        header.add_widget(back_btn)
        header.add_widget(title)
        header.add_widget(self._count_label)
        root.add_widget(header)

        # ── Search bar ────────────────────────────────────────────
        self._search = TextInput(
            hint_text        = "Search songs, artists, albums...",
            multiline        = False,
            size_hint        = (1, None),
            height           = dp(44),
            font_size        = dp(14),
            background_color = SURFACE2,
            foreground_color = TEXT_PRIMARY,
            hint_text_color  = TEXT_DISABLED,
            cursor_color     = PRIMARY,
            padding          = [dp(12), dp(10)],
        )
        self._search.bind(text=self._on_search)
        root.add_widget(self._search)

        # ── Smart playlist tabs ───────────────────────────────────
        tabs = BoxLayout(
            orientation = "horizontal",
            size_hint   = (1, None),
            height      = dp(36),
            spacing     = dp(6),
        )
        tab_names = [
            "All", "Top Rated",
            "Recent", "Never Played"
        ]
        self._tab_btns = {}
        for tab in tab_names:
            btn = Button(
                text             = tab,
                font_size        = dp(11),
                size_hint        = (1, 1),
                background_color = SURFACE2,
                color            = TEXT_SECONDARY,
            )
            btn.bind(
                on_press = lambda b, t=tab: self._filter_tab(t)
            )
            self._tab_btns[tab] = btn
            tabs.add_widget(btn)
        self._tab_btns["All"].color = PRIMARY
        root.add_widget(tabs)

        # ── Song list ─────────────────────────────────────────────
        self._scroll = ScrollView(size_hint=(1, 1))
        self._list_layout = GridLayout(
            cols      = 1,
            spacing   = dp(4),
            size_hint = (1, None),
            padding   = [0, dp(4)],
        )
        self._list_layout.bind(
            minimum_height = self._list_layout.setter("height")
        )
        self._scroll.add_widget(self._list_layout)
        root.add_widget(self._scroll)

        self.add_widget(root)
        Clock.schedule_once(lambda dt: self._populate(), 0.1)

    def _populate(self):
        self._list_layout.clear_widgets()
        tracks = self._filtered[:200]  # limit for performance
        for track in tracks:
            row = SongRow(
                track    = track,
                on_play  = self._play_track,
                on_queue = self._queue_track,
            )
            self._list_layout.add_widget(row)
        self._count_label.text = f"{len(self._filtered)} songs"

    def _on_search(self, widget, text):
        query = text.strip().lower()
        if query:
            self._filtered = [
                t for t in self.library_tracks
                if query in t.title.lower()
                or query in t.artist.lower()
                or query in t.album.lower()
            ]
        else:
            self._filtered = list(self.library_tracks)
        Clock.schedule_once(lambda dt: self._populate(), 0.1)

    def _filter_tab(self, tab):
        for name, btn in self._tab_btns.items():
            btn.color = (
                PRIMARY if name == tab else TEXT_SECONDARY
            )
        if tab == "All":
            self._filtered = list(self.library_tracks)
        elif tab == "Top Rated":
            from core.ratings import get_by_rating
            rated = set(get_by_rating(4, 5))
            self._filtered = [
                t for t in self.library_tracks
                if t.path in rated
            ]
        elif tab == "Recent":
            from core.stats import get_recent_tracks
            recent = get_recent_tracks(50)
            paths  = {r["path"] for r in recent}
            self._filtered = [
                t for t in self.library_tracks
                if t.path in paths
            ]
        elif tab == "Never Played":
            from core.stats import _load
            played = set(_load().get("tracks", {}).keys())
            self._filtered = [
                t for t in self.library_tracks
                if t.path not in played
            ]
        Clock.schedule_once(lambda dt: self._populate(), 0.1)

    def _play_track(self, track):
        self.engine.queue.set_tracks(self.library_tracks)
        idx = self.library_tracks.index(track)
        self.engine.queue._position = idx
        self.engine.load_track(track)
        np_screen = self.manager.get_screen("now_playing")
        np_screen.update_track(track)
        self.manager.current = "now_playing"

    def _queue_track(self, track):
        self.engine.queue.add_to_queue(track)
