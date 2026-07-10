"""
Android Music Player - Main entry point.
Built with Kivy for Android.
Reuses audio engine from Termux player.
"""
import os
import sys

# Add project to path
sys.path.insert(0, os.path.dirname(__file__))

from kivy.app import App
from kivy.uix.screenmanager import ScreenManager, FadeTransition
from kivy.core.window import Window
from kivy.clock import Clock
from kivy.utils import platform

# Set window background black
Window.clearcolor = (0.05, 0.05, 0.05, 1)

from core.engine import AudioEngine, PlaybackError
from core.library import scan_library
from core.playlist import Queue
from ui.now_playing import NowPlayingScreen
from ui.library import LibraryScreen


def get_music_dir():
    """Gets the correct music directory for Android."""
    if platform == "android":
        from android.storage import primary_external_storage_path
        base = primary_external_storage_path()
        return os.path.join(base, "Music")
    else:
        # For testing on PC
        return os.path.expanduser("~/Music")


class MusicApp(App):

    def build(self):
        self.title = "Music Player"
        self.icon  = "assets/icon.png"

        # Load library
        music_dir = get_music_dir()
        print(f"Scanning: {music_dir}")
        tracks = scan_library(music_dir)
        print(f"Found: {len(tracks)} tracks")

        # Setup queue and engine
        self.queue = Queue()
        self.queue.set_tracks(tracks)

        try:
            self.engine = AudioEngine(queue=self.queue)
        except PlaybackError as e:
            print(f"Engine failed: {e}")
            return

        # Set track change callback
        self.engine.on_track_change = self._on_track_change

        # Build screen manager
        self.sm = ScreenManager(
            transition=FadeTransition(duration=0.2)
        )

        # Create screens
        self.np_screen  = NowPlayingScreen(engine=self.engine)
        self.lib_screen = LibraryScreen(
            engine         = self.engine,
            library_tracks = tracks,
        )

        self.sm.add_widget(self.np_screen)
        self.sm.add_widget(self.lib_screen)
        self.sm.current = "now_playing"

        # Start first track
        first = self.queue.current_track()
        if first:
            self.engine.load_track(first)
            self.np_screen.update_track(first)

        return self.sm

    def _on_track_change(self, track):
        def _update(dt):
            try:
                self.np_screen.update_track(track)
            except Exception:
                pass
        Clock.schedule_once(_update, 0)

    def on_stop(self):
        try:
            from utils.resume import save_resume
            save_resume(
                self.engine.queue._position,
                self.engine.get_position()
            )
            self.engine.shutdown()
        except Exception:
            pass


if __name__ == "__main__":
    MusicApp().run()
