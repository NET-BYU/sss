"""Self-checks for the SSS Control backend. Run from the repo root: python -m gui.test_server"""

import tempfile
from pathlib import Path

from gui import server

# Friendly titles and tabs
assert server.title("game_of_life") == "Game of Life"
assert server.title("breakout_ai") == "Breakout · AI"
assert server.title("netlab_flag") == "NET Lab Flag"
assert server.group("snake") == "games" and server.group("identify") == "tools"
assert server.group("cube") == "animations" and server.group("live") == "live"

# Input from the page is validated
catalog = {"cube": {}, "live": {}}
assert server.clean_settings({"brightness": 15, "idle_minutes": 3}, catalog) == {
    "brightness": 15,
    "idle_minutes": 3,
}
assert server.clean_settings({"brightness": 16}, catalog) is None
assert server.clean_settings({"new_pin": "12a4"}, catalog) is None
assert server.clean_settings({"new_pin": "4321"}, catalog) == {"pin": "4321"}
assert server.clean_settings({"shuffle": ["cube", "nope"]}, catalog) == {
    "shuffle": ["cube"]
}
assert server.clean_live_opts(
    {"url": "https://x.test/a", "rotate": 90, "mirror": True}
) == {
    "url": "https://x.test/a",
    "rotate": 90,
    "mirror": True,
}
assert server.clean_live_opts({"rotate": 45}) is None
assert server.clean_live_opts({"url": "x" * 501}) is None

# Settings save atomically, survive a reload, and played links go to the top
with tempfile.TemporaryDirectory() as tmp:
    server.SETTINGS_FILE = Path(tmp) / "settings.json"
    demos = {
        "cube": {"demo_time": 30},
        "snake": {"demo_time": None},
        "live": {"demo_time": None},
    }
    settings = server.Settings(demos)
    assert settings["shuffle"] == ["cube", "live"]  # Timed demos plus the camera
    server.remember_link(settings, "https://www.example.com/stream.m3u8")
    server.remember_link(settings, "camera")  # The camera is not a link
    reloaded = server.Settings(demos)
    assert reloaded["favorites"][0]["url"] == "https://www.example.com/stream.m3u8"
    assert reloaded["favorites"][0]["title"] == "example.com/stream.m3u8"
    assert len(reloaded["favorites"]) == 4

print("gui self-checks passed")
