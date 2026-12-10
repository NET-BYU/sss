"""
SSS Control: the touchscreen GUI for the sign.

One process does both jobs: the main thread runs the demos on the sign (like
the kiosk runner), and a background thread serves the touch page and its small
JSON API. Running the demos in-process is what lets the page mirror the sign,
send button presses and set brightness.

Run from the repo root:  python -m gui.server [-n] [-s] [--port 8000]
"""

import argparse
import json
import os
import queue
import random
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from loguru import logger

import controllers
from runners import utils

HERE = Path(__file__).resolve().parent
STATIC = HERE / "static"
SETTINGS_FILE = HERE / "settings.json"

HIDDEN = {"template", "menu", "sound_visualizer", "camera"}
GAMES = {
    "breakout",
    "dino",
    "doom",
    "flappy_pixel",
    "hangman",
    "minesweeper",
    "snake",
    "tetris",
}
TOOLS = {"all_on", "checkerboard", "identify", "sweep", "under_construction"}
TITLES = {
    "all_on": "All Segments On",
    "live": "Live Feed",
    "netlab_flag": "NET Lab Flag",
    "planes": "Planes Overhead",
    "welcome_netlab": "Welcome NET Lab",
}
GROUP_LETTER = {"live": "L", "games": "G", "animations": "A", "tools": "T"}
UNTIMED_SECONDS = 120  # Shuffle time for demos that don't set demo_time
LIVE_KEYS = {"UP_P", "DOWN_P", "LEFT_P", "RIGHT_P", "PRI_P", "SEC_P", "SEL_P"}
DEFAULT_FAVORITES = [
    {"title": "Bad Apple!!", "url": "https://www.youtube.com/watch?v=UkgK8eUdpAo"},
    {"title": "Rick Roll", "url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ"},
    {"title": "Lofi Girl", "url": "https://www.youtube.com/@LofiGirl/live"},
]
CHROMIUM_PROFILE = "sss-control-profile"  # Marks the kiosk window so Exit can close it


def title(name):
    """Friendly title from a demo folder name: game_of_life -> Game of Life"""
    if name in TITLES:
        return TITLES[name]
    if name.endswith("_ai"):
        return title(name[:-3]) + " · AI"
    words = name.split("_")
    return " ".join(
        w if w in ("of", "the", "and") and i else w.capitalize()
        for i, w in enumerate(words)
    )


def group(name):
    """Which tab a demo goes on"""
    if name == "live":
        return "live"
    if name in GAMES:
        return "games"
    if name in TOOLS:
        return "tools"
    return "animations"


def load_catalog():
    """
    Import every demo folder. A demo that fails to import is listed as needing
    setup instead of taking the whole GUI down.

    Returns:
        dict: name -> {"cls", "title", "group", "code", "demo_time", "needs_setup"}
    """
    catalog = {}
    for name, module in sorted(utils.get_demos()):
        if name in HIDDEN:
            continue
        try:
            cls = utils.load_demo(module)
        except Exception:  # A broken demo should not break the panel
            logger.exception(f"Could not load demo {name}")
            cls = None
        needs_setup = cls is None or (
            name == "doom" and not Path("demos/doom/chocolate-doom").exists()
        )
        catalog[name] = {
            "cls": cls,
            "title": title(name),
            "group": group(name),
            "demo_time": getattr(cls, "demo_time", None),
            "needs_setup": needs_setup,
        }
    # Reference designators per tab: A1, A2... in title order
    for letter_group, letter in GROUP_LETTER.items():
        names = sorted(
            (n for n, d in catalog.items() if d["group"] == letter_group),
            key=lambda n: catalog[n]["title"],
        )
        for i, n in enumerate(names, 1):
            catalog[n]["code"] = f"{letter}{i}"
    return catalog


class Settings:
    """Settings saved as JSON next to this file (gitignored)"""

    def __init__(self, catalog):
        default_shuffle = [
            n for n, d in catalog.items() if d["demo_time"] is not None or n == "live"
        ]
        self.data = {
            "pin": "0000",
            "pin_required": True,
            "brightness": 5,
            "idle_minutes": 5,
            "shuffle": default_shuffle,
            "favorites": DEFAULT_FAVORITES,
        }
        try:
            self.data.update(json.loads(SETTINGS_FILE.read_text()))
        except (OSError, ValueError):
            pass  # First run, or a damaged file: start from defaults
        self.lock = threading.Lock()

    def __getitem__(self, key):
        return self.data[key]

    def update(self, **changes):
        with self.lock:
            self.data.update(changes)
            tmp = SETTINGS_FILE.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.data, indent=2))
            tmp.replace(SETTINGS_FILE)  # Atomic, so a power cut can't leave half a file


class Player:
    """Runs one demo at a time on the sign; the HTTP thread sends it commands"""

    def __init__(self, screen, catalog, settings, simulated):
        self.screen = screen
        self.catalog = catalog
        self.settings = settings
        self.simulated = simulated
        self.queues = utils.Queues()
        self.commands = queue.Queue()
        self.demo = None
        self.name = None
        self.started = 0.0
        self.shuffling = False
        self.ends = None  # When the current shuffle slot ends
        self.upcoming = []  # Shuffle names still to come in this cycle
        self.last_input = time.time()
        self.live_opts = {"url": "camera"}

    # Called from the HTTP thread ------------------------------------------
    def send(self, *command):
        self.commands.put(command)

    def press(self, key):
        """A button press for the demo (touch or gamepad)"""
        self.queues.demo_input_queue.put(key)
        self.last_input = time.time()

    # Main thread ------------------------------------------------------------
    def run(self):
        handle_input = controllers.start_inputs(
            self.queues.system_queue, self.queues.demo_input_queue, self.simulated
        )
        self.set_brightness(self.settings["brightness"])
        self.shuffle()
        while True:
            self.run_commands()
            next(handle_input)
            while not self.queues.system_queue.empty():
                event = self.queues.system_queue.get()
                # The gamepad's select button goes to the system queue; the
                # panel replaces the on-sign menu, so hand it to the demo
                if event in ("SEL_P", "SEL_R"):
                    self.press(event)
            if not self.queues.demo_input_queue.empty():
                self.last_input = time.time()
            while not self.queues.demo_output_queue.empty():
                self.queues.demo_output_queue.get()  # Scores etc.; nothing shows them yet

            if self.demo is None:
                time.sleep(0.05)
                continue
            try:
                next(self.runner)
            except Exception:  # Includes a demo that ends: never leave the sign stuck
                logger.exception(f"Demo {self.name} stopped working; shuffling")
                self.shuffle()
                continue
            now = time.time()
            if self.shuffling and now >= self.ends:
                self.next_in_shuffle()
            elif (
                not self.shuffling
                and self.catalog[self.name]["group"] == "games"
                and now - self.last_input > self.settings["idle_minutes"] * 60
            ):
                logger.info("Game idle; back to shuffle")
                self.shuffle()
            else:
                next(self.tick)

    def run_commands(self):
        while not self.commands.empty():
            command, *args = self.commands.get()
            if command == "play":
                self.shuffling = False
                self.start(*args)
            elif command == "stop":
                self.shuffling = False
                self.stop_demo()
            elif command == "shuffle":
                self.shuffle()
            elif command == "brightness":
                self.set_brightness(*args)
            elif command == "refresh":
                self.screen.refresh()

    def shuffle(self):
        self.shuffling = True
        self.upcoming = []
        self.next_in_shuffle()

    def lane(self):
        """The shuffle names coming up, refilling the cycle like the kiosk does"""
        pool = [
            n
            for n in self.settings["shuffle"]
            if n in self.catalog and not self.catalog[n]["needs_setup"]
        ]
        while pool and len(self.upcoming) < 6:
            cycle = pool[:]
            random.shuffle(cycle)
            self.upcoming += cycle
        return self.upcoming

    def slot_seconds(self, name):
        return self.catalog[name]["demo_time"] or UNTIMED_SECONDS

    def next_in_shuffle(self):
        upcoming = self.lane()
        if not upcoming:
            self.stop_demo()  # Nothing ticked in Settings: leave the sign dark
            return
        name = upcoming.pop(0)
        self.start(name, {"url": "camera"} if name == "live" else None)
        self.ends = time.time() + self.slot_seconds(name)

    def stop_demo(self):
        if self.demo is not None:
            try:
                self.demo.stop()
            except Exception:
                logger.exception(f"Demo {self.name} failed to stop cleanly")
        self.demo = self.name = None
        self.screen.clear()
        while not self.queues.demo_input_queue.empty():
            self.queues.demo_input_queue.get()

    def start(self, name, live_opts=None):
        self.stop_demo()
        entry = self.catalog[name]
        if name == "live":
            self.live_opts = live_opts or self.live_opts
            set_live_env(self.live_opts)
        try:
            self.demo = entry["cls"](
                self.queues.demo_input_queue,
                self.queues.demo_output_queue,
                self.screen.display,
            )
            self.runner = self.demo.run()
            self.tick = self.screen.create_tick(self.demo.frame_rate)
        except Exception:
            logger.exception(f"Could not start {name}")
            self.demo = None
            if not self.shuffling:
                self.shuffle()
            return
        self.name = name
        self.started = time.time()
        self.last_input = time.time()

    def set_brightness(self, level):
        for row in self.screen.display.board_objects:
            for board in row:
                if hasattr(board, "brightness"):  # The simulator's boards have none
                    board.brightness(level)

    def frame(self):
        """The sign's segment bytes, 24 rows x 48 digits, read straight from the display"""
        return bytes(v & 0xFF for row in self.screen.display.display_buf for v in row)

    def state(self):
        playing = None
        if self.name:
            entry = self.catalog[self.name]
            playing = {
                "name": self.name,
                "title": entry["title"],
                "code": entry["code"],
                "group": entry["group"],
                "elapsed": int(time.time() - self.started),
                "remaining": int(self.ends - time.time()) if self.shuffling else None,
            }
            if self.name == "live":
                playing["live"] = live_state(self.demo, self.live_opts)
        return {
            "playing": playing,
            "shuffling": self.shuffling,
            # Read-only copy: only the player thread refills the shuffle cycle
            "lane": [
                {
                    "name": n,
                    "title": self.catalog[n]["title"],
                    "seconds": self.slot_seconds(n),
                }
                for n in list(self.upcoming)[:5]
            ],
        }


def set_live_env(opts):
    """The live demo reads its options from the environment when it starts"""
    for key in (
        "SSS_LIVE_URL",
        "SSS_LIVE_ROTATE",
        "SSS_LIVE_MIRROR",
        "SSS_LIVE_PEOPLE",
    ):
        os.environ.pop(key, None)
    os.environ["SSS_LIVE_URL"] = opts.get("url") or "camera"
    if opts.get("rotate"):
        os.environ["SSS_LIVE_ROTATE"] = str(opts["rotate"])
    for key in ("mirror", "people"):
        if key in opts:
            os.environ[f"SSS_LIVE_{key.upper()}"] = "1" if opts[key] else "0"


def live_state(demo, opts):
    from demos.live.render import MODES  # Only needed while Live plays

    renderer = demo.renderer
    return {
        "url": opts.get("url") or "camera",
        "rotate": opts.get("rotate", 0),
        "mirror": renderer.mirror,
        "people": renderer.people_only,
        "people_available": renderer.people is not None,
        "mode": MODES[renderer.mode],
        "modes": MODES,
        "zoom": renderer.zoom,
        "frozen": demo.paused,
        "status": demo.source.status if demo.source else "CONNECTING",
    }


def system_action(action):
    """Exit to desktop, reboot or shut down (sudo rules are set up by install.sh)"""
    commands = {
        "exit": ["pkill", "-f", CHROMIUM_PROFILE],
        "reboot": ["sudo", "-n", "systemctl", "reboot"],
        "shutdown": ["sudo", "-n", "systemctl", "poweroff"],
    }
    code = subprocess.run(commands[action], capture_output=True).returncode
    return code == 0 or (
        action == "exit" and code == 1
    )  # pkill: 1 = window already closed


def make_handler(player, catalog, settings):
    """HTTP handler for the page and its API (localhost only)"""

    def demo_list():
        return [
            {
                "name": n,
                "title": d["title"],
                "group": d["group"],
                "code": d["code"],
                "needs_setup": d["needs_setup"],
                "in_shuffle": n in settings["shuffle"],
            }
            for n, d in catalog.items()
        ]

    def public_settings():
        return {
            k: settings[k]
            for k in (
                "pin_required",
                "brightness",
                "idle_minutes",
                "shuffle",
                "favorites",
            )
        }

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass  # The page polls several times a second; keep the journal quiet

        def reply(self, body, status=200, content_type="application/json"):
            if not isinstance(body, bytes):
                body = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path == "/api/state":
                return self.reply(
                    {
                        **player.state(),
                        "demos": demo_list(),
                        "settings": public_settings(),
                    }
                )
            if self.path == "/api/frame":
                return self.reply(
                    player.frame(), content_type="application/octet-stream"
                )
            path = (
                STATIC / (self.path.split("?")[0].lstrip("/") or "index.html")
            ).resolve()
            if STATIC not in path.parents or not path.is_file():
                return self.reply({"error": "not found"}, 404)
            types = {
                ".html": "text/html",
                ".css": "text/css",
                ".js": "text/javascript",
                ".woff2": "font/woff2",
                ".svg": "image/svg+xml",
            }
            self.reply(
                path.read_bytes(),
                content_type=types.get(path.suffix, "application/octet-stream"),
            )

        def do_POST(self):
            try:
                length = min(int(self.headers.get("Content-Length", 0)), 10_000)
                body = json.loads(self.rfile.read(length) or b"{}")
                if not isinstance(body, dict):
                    raise ValueError
            except ValueError:
                return self.reply({"error": "bad request"}, 400)
            route = self.path
            if route in ("/api/settings", "/api/system", "/api/unlock"):
                if settings["pin_required"] and body.get("pin") != settings["pin"]:
                    return self.reply({"error": "wrong pin"}, 403)
            if route == "/api/play":
                name = body.get("name")
                if name not in catalog or catalog[name]["needs_setup"]:
                    return self.reply({"error": "unknown demo"}, 400)
                opts = None
                if name == "live":
                    opts = clean_live_opts(body)
                    if opts is None:
                        return self.reply({"error": "bad live options"}, 400)
                    remember_link(settings, opts["url"])
                player.send("play", name, opts)
            elif route == "/api/stop":
                player.send("stop")
            elif route == "/api/shuffle":
                player.send("shuffle")
            elif route == "/api/key":
                if body.get("key") not in LIVE_KEYS:
                    return self.reply({"error": "unknown key"}, 400)
                player.press(body["key"])
            elif route == "/api/settings":
                changes = clean_settings(body.get("changes", {}), catalog)
                if changes is None:
                    return self.reply({"error": "bad settings"}, 400)
                settings.update(**changes)
                if "brightness" in changes:
                    player.send("brightness", changes["brightness"])
            elif route == "/api/system":
                action = body.get("action")
                if action == "refresh":
                    player.send("refresh")
                elif action not in ("exit", "reboot", "shutdown") or not system_action(
                    action
                ):
                    return self.reply({"error": "could not do that"}, 500)
            elif route != "/api/unlock":
                return self.reply({"error": "not found"}, 404)
            self.reply({"ok": True})

    return Handler


def clean_live_opts(body):
    """Validate Live options from the page; None if anything is off"""
    url = str(body.get("url") or "camera").strip()
    rotate = body.get("rotate", 0)
    if len(url) > 500 or rotate not in (0, 90, 180, 270):
        return None
    opts = {"url": url, "rotate": rotate}
    for key in ("mirror", "people"):
        if isinstance(body.get(key), bool):
            opts[key] = body[key]
    return opts


def remember_link(settings, url):
    """Put a played link at the top of the favorites (max 8)"""
    if url == "camera":
        return
    favorites = [f for f in settings["favorites"] if f["url"] != url]
    known = next((f for f in settings["favorites"] if f["url"] == url), None)
    entry = known or {
        "title": url.split("://")[-1].removeprefix("www.")[:40],
        "url": url,
    }
    settings.update(favorites=([entry] + favorites)[:8])


def clean_settings(changes, catalog):
    """Validate a settings change from the page; None if anything is off"""
    clean = {}
    try:
        if "brightness" in changes:
            clean["brightness"] = int(changes["brightness"])
            assert 0 <= clean["brightness"] <= 15
        if "idle_minutes" in changes:
            clean["idle_minutes"] = int(changes["idle_minutes"])
            assert 1 <= clean["idle_minutes"] <= 120
        if "pin_required" in changes:
            clean["pin_required"] = bool(changes["pin_required"])
        if "new_pin" in changes:
            pin = str(changes["new_pin"])
            assert pin.isdigit() and 4 <= len(pin) <= 8
            clean["pin"] = pin
        if "shuffle" in changes:
            clean["shuffle"] = [n for n in changes["shuffle"] if n in catalog]
    except (AssertionError, TypeError, ValueError):
        return None
    return clean


def main():
    parser = argparse.ArgumentParser(description="SSS Control touchscreen GUI")
    parser.add_argument(
        "-n",
        "--new_hardware",
        action="store_true",
        help="Pico panels (physical_screen_v2)",
    )
    parser.add_argument(
        "-s",
        "--simulate",
        action="store_true",
        help="Pygame simulator instead of the sign",
    )
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    logger.remove()
    logger.add(sys.stderr, level="INFO")

    if args.simulate:
        from display.virtual_screen import VirtualScreen as Screen
    elif args.new_hardware:
        from display.physical_screen_v2 import PhysicalScreen as Screen
    else:
        from display.physical_screen import PhysicalScreen as Screen

    catalog = load_catalog()
    settings = Settings(catalog)
    player = Player(Screen(), catalog, settings, args.simulate)
    server = ThreadingHTTPServer(
        (args.host, args.port), make_handler(player, catalog, settings)
    )
    threading.Thread(target=server.serve_forever, daemon=True).start()
    logger.info(
        f"SSS Control on http://{args.host}:{args.port} with {len(catalog)} demos"
    )
    player.run()


if __name__ == "__main__":
    main()
