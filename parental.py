"""Sidebar interface and per-game daily limits, built on app.py."""
import datetime, json, os, re, subprocess, sys, threading, time, urllib.request
from pathlib import Path
import tkinter as tk
from PIL import Image, ImageDraw
import app, Roblox_Game_Blocker as core
from schedules import Schedules
from extra import ExtraTime
from app import BG, PANEL, ROW, LINE, FG, MUTED, HOVER, ACCENT, GREEN, RED, FB, FH, px, label, button, entry

USAGE = core.APP_DIR / "usage.json"
JOIN = re.compile(r"! Joining game '[^']*' place (\d+)")
LEAVE = ("Time to disconnect replication data", "leaveUGCGameInternal")
NAMES = core.APP_DIR / "names.json"
BIG = ("Segoe UI Semibold", 24)
NOWINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

def mins(seconds): return f"{int(seconds // 60)} min"

def hm(seconds):
    h, m = divmod(int(seconds // 60), 60)
    return f"{h}h {m}m" if h and m else f"{h}h" if h else f"{m}m"

OVERALL = core.APP_DIR / "overall.json"

class Parental(ExtraTime, Schedules, app.Dashboard):
    place = None
    hit = False
    usage = None
    seen = None
    open = False  # a Roblox window exists, even if no game is identified
    overall = {"on": False, "minutes": 0}
    names = {}
    tried = {}

    # ----- experience names (looked up from Roblox, then remembered) -----
    def fetch(self, place):
        def get(url):
            with urllib.request.urlopen(url, timeout=8) as r:
                return json.load(r)
        try:
            universe = get(f"https://apis.roblox.com/universes/v1/places/{place}/universe")["universeId"]
            self.names[place] = get(f"https://games.roblox.com/v1/games?universeIds={universe}")["data"][0]["name"]
            NAMES.write_text(json.dumps(self.names), encoding="utf-8")
        except Exception as e:
            print(e, file=sys.stderr)  # offline or unavailable: retried later

    def title(self, place):
        g = self.game_for(place)
        if g:
            return g["name"]
        if place in self.names:
            return self.names[place]
        if time.monotonic() - self.tried.get(place, -999) > 60:
            self.tried[place] = time.monotonic()
            threading.Thread(target=self.fetch, args=(place,), daemon=True).start()
        return f"Place {place}"

    def played(self):
        totals = {}
        for key, seconds in list(self.usage["sec"].items()):
            if key != "_total":
                name = self.title(key)
                totals[name] = totals.get(name, 0) + seconds
        return sorted(totals.items(), key=lambda x: -x[1])

    # ----- saved games and usage -----
    def load_games(self):
        try:
            data = json.loads(core.CONFIG_FILE.read_text(encoding="utf-8")) if core.CONFIG_FILE.exists() else []
            games = []
            for g in data:
                gid = str(g.get("id", "")).strip()
                if gid.isdigit():
                    games.append({"id": gid, "name": str(g.get("name") or "Unnamed game"),
                                  "ids": [str(i) for i in g.get("ids", [gid])],
                                  "mode": g.get("mode", "block"), "limit": int(g.get("limit", 0))})
            return games
        except Exception:
            return super().load_games()

    def load_usage(self):
        try:
            self.usage = json.loads(USAGE.read_text(encoding="utf-8"))
        except Exception:
            self.usage = {}
        try:
            self.names = json.loads(NAMES.read_text(encoding="utf-8"))
        except Exception:
            self.names = {}
        try:
            self.overall = json.loads(OVERALL.read_text(encoding="utf-8"))
        except Exception:
            self.overall = {"on": False, "minutes": 0}
        self.load_schedule()
        self.new_day()

    def new_day(self):
        today = datetime.date.today().isoformat()
        if self.usage.get("date") != today:
            self.usage = {"date": today, "sec": {}, "warned": {}}

    def save_usage(self):
        tmp = USAGE.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.usage), encoding="utf-8")
        os.replace(tmp, USAGE)

    def used(self, key): return self.usage["sec"].get(key, 0)

    def game_for(self, place):
        return next((g for g in self.games if place in g.get("ids", [g["id"]])), None)

    def reached(self, g):
        return g.get("mode") == "limit" and self.used(g["id"]) >= self.limit_for(g)

    # ----- monitoring -----
    def feed(self, line, live):
        m = JOIN.search(line)
        if m:
            self.place = m.group(1)
        elif any(s in line for s in LEAVE):
            self.place = None
        if live:  # original ID match, kept as a backup for blocked games
            ids = [i for g in self.games if g.get("mode", "block") == "block" for i in g.get("ids", [g["id"]])]
            if any(re.search(rf"(?<![0-9]){i}(?![0-9])", line) for i in ids):
                self.hit = True

    def read_log(self):
        logs = list(core.LOG_DIR.glob("*.log")) if core.LOG_DIR.exists() else []
        logs = [p for p in logs if "Player" in p.name] or logs
        if not logs:
            return
        path = max(logs, key=lambda p: p.stat().st_mtime)
        live = True
        if path != self.path:
            live = self.path is not None  # first file: restore state only
            self.path, self.pos, self.place = path, 0, None
        with path.open("rb") as f:
            f.seek(self.pos)
            chunk = f.read()
        end = chunk.rfind(b"\n") + 1
        self.pos += end
        for line in chunk[:end].decode("utf-8", "ignore").splitlines():
            self.feed(line, live)

    def roblox_running(self):
        r = subprocess.run(["tasklist", "/FI", "IMAGENAME eq RobloxPlayerBeta.exe", "/NH"],
                           capture_output=True, text=True, creationflags=NOWINDOW)
        return "RobloxPlayerBeta" in r.stdout

    def kill(self):
        subprocess.run(["taskkill", "/F", "/IM", "RobloxPlayerBeta.exe"], capture_output=True, creationflags=NOWINDOW)

    def notify(self, text):
        if self.icon:
            self.icon.notify(text, "BloxGuard")
        try:
            import winsound  # audible even if Windows hides the pop-up
            winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
        except ImportError:
            pass

    def warn(self, key, name, limit):
        left = limit - self.used("_total" if key == "_overall" else key)
        done = self.usage["warned"].setdefault(key, [])
        due = [t for t in (600, 300, 60, 0) if left <= t and t not in done and (t == 0 or limit > t)]
        if due:
            done.extend(due)
            t = min(due)
            self.notify(f"{name}: " + (f"{t // 60} minute{'s' if t > 60 else ''} remaining." if t else "time limit reached."))

    def overall_reached(self):
        return self.overall["on"] and self.used("_total") >= self.overall_limit()

    def window_open(self):
        try:
            import ctypes
            u = ctypes.windll.user32
            u.FindWindowW.restype = ctypes.c_void_p
            u.IsWindowVisible.argtypes = [ctypes.c_void_p]
            h = u.FindWindowW(None, "Roblox")
            return bool(h and u.IsWindowVisible(h)) and self.roblox_running()
        except (AttributeError, OSError):
            return False

    def count(self, seconds):
        self.new_day()
        if not (self.place or self.open):
            return
        sec = self.usage["sec"]
        sec["_total"] = sec.get("_total", 0) + seconds  # added once per tick, whatever the game
        if self.overall["on"]:
            self.warn("_overall", "Daily Roblox time", self.overall_limit())
        if not self.place:
            return
        g = self.game_for(self.place)
        if not g:
            sec[self.place] = self.used(self.place) + seconds
            self.title(self.place)  # starts the name lookup
            return
        sec[g["id"]] = self.used(g["id"]) + seconds
        if g["mode"] == "limit":
            self.warn(g["id"], g["name"], self.limit_for(g))

    def enforce(self):
        g = self.game_for(self.place) if self.place else None
        over = (self.place or self.open) and (self.overall_reached() or not self.allowed())
        if self.hit or over or (g and (g["mode"] == "block" or self.reached(g))):
            self.kill()
            self.hit = self.open = False

    def monitor(self):
        stop = self.stop_event
        if self.usage is None:
            self.load_usage()
        self.path, self.pos, self.place, self.hit = None, 0, None, False
        last = saved = checked = looked = time.monotonic()
        while not stop.is_set():
            try:
                now = time.monotonic()
                step, last = min(now - last, 3), now  # sleep or hibernate is not playtime
                if now - looked >= 3:
                    looked = now
                    self.open = self.window_open()
                with self.lock:
                    self.count(step)
                    self.read_log()
                if self.place and now - checked >= 3:
                    checked = now
                    if not self.roblox_running():
                        self.place = None
                with self.lock:
                    self.enforce()
                    if now - saved >= 10:
                        saved = now
                        self.save_usage()
            except Exception as e:
                print(e, file=sys.stderr)
            stop.wait(0.5)
        self.save_usage()

    # ----- window -----
    def make_image(self):
        # draw large, then shrink, so edges stay sharp (not stretched from 64 px)
        im = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle((32, 32, 992, 992), radius=256, fill=ACCENT)
        d.ellipse((240, 240, 784, 784), outline="white", width=96)
        d.line((336, 688, 688, 336), fill="white", width=96)
        return im.resize((256, 256), 1)  # 1 = Lanczos

    def set_icon(self):
        try:
            ico = core.APP_DIR / "icon.ico"
            self.make_image().save(ico, sizes=[(n, n) for n in (16, 20, 24, 32, 40, 48, 64, 96, 128, 256)])
            self.root.iconbitmap(default=str(ico))  # main window and pop-ups
        except Exception as e:
            print(e, file=sys.stderr)

    def build(self):
        self.set_icon()
        r = self.root
        if self.usage is None:
            self.load_usage()
        r.title("BloxGuard")
        r.configure(bg=BG)
        r.attributes("-topmost", False)
        r.geometry(f"{px(860)}x{px(580)}")
        r.minsize(px(720), px(460))
        r.protocol("WM_DELETE_WINDOW", r.withdraw)
        side = tk.Frame(r, bg=PANEL, padx=px(14), pady=px(18), width=px(200))
        side.pack(side="left", fill="y")
        label(side, "BloxGuard", FH).pack(anchor="w", pady=(0, px(20)))
        self.tabs = {}
        for name in ("Overview", "Game Management", "Time Limits", "Schedules", "Activity Reports", "Settings"):
            t = label(side, name, FB, anchor="w", padx=px(12), pady=px(9), cursor="hand2", takefocus=1, width=16)
            t.pack(fill="x", pady=px(2))
            for ev in ("<Button-1>", "<Return>"):
                t.bind(ev, lambda e, n=name: self.show(n))
            self.tabs[name] = t
        self.status = label(side, font=FB)
        self.status.pack(side="bottom", anchor="w")
        self.canvas = tk.Canvas(r, bg=BG, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True, padx=px(22), pady=px(18))
        self.body = tk.Frame(self.canvas, bg=BG)
        item = self.canvas.create_window(0, 0, window=self.body, anchor="nw")
        self.body.bind("<Configure>", lambda e: self.canvas.config(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfig(item, width=e.width))
        r.bind_all("<MouseWheel>", self.wheel)
        self.query = tk.StringVar()
        self.query.trace_add("write", lambda *a: self.fill_games())
        self.show("Overview")
        self.tick()

    def wheel(self, e):
        if self.body.winfo_height() > self.canvas.winfo_height():
            self.canvas.yview_scroll(-1 if e.delta > 0 else 1, "units")

    def signature(self):
        return self.allowed(), self.running, self.place, self.open, len(self.names), {k: int(v // 60) for k, v in self.usage["sec"].items()}, self.usage["date"]

    def tick(self):
        super().tick()  # status light; reschedules itself
        if self.tab in ("Overview", "Time Limits", "Schedules", "Activity Reports") and self.signature() != self.seen:
            self.show(self.tab)

    def show(self, name):
        if name != self.tab:
            self.canvas.yview_moveto(0)
        self.tab, self.seen = name, self.signature()
        for n, t in self.tabs.items():
            t.config(bg=ROW if n == name else PANEL, fg=HOVER if n == name else MUTED)
        for child in self.body.winfo_children():
            child.destroy()
        label(self.body, name, BIG).pack(anchor="w", pady=(0, px(14)))
        {"Overview": self.overview, "Game Management": self.management, "Time Limits": self.limits,
         "Schedules": self.schedules_page, "Activity Reports": self.activity, "Settings": self.settings_page}[name]()

    def card(self, parent=None):
        c = tk.Frame(parent or self.body, bg=ROW, padx=px(16), pady=px(12))
        c.pack(fill="x", pady=(0, px(10)))
        return c

    def stat(self, title, value):
        c = self.card()
        label(c, title, fg=MUTED).pack(anchor="w")
        label(c, value, FH).pack(anchor="w")

    def overview(self):
        button(self.body, "Grant Extra Time", self.grant_extra).pack(anchor="w", pady=(0, px(12)))
        self.schedule_status()
        self.usage_card()
        self.extra_cards()
        self.stat("Now playing", self.title(self.place) if self.place else "Roblox is open" if self.open else "Nothing detected")
        self.stat("Games managed", str(len(self.games)))
        self.stat("Currently blocked", str(sum(x["mode"] == "block" or self.reached(x) for x in self.games)))
        self.play_list()

    def usage_card(self):
        used, total = self.used("_total"), self.overall_limit()
        c = self.card()
        label(c, "Today's Roblox usage", fg=MUTED).pack(anchor="w")
        if not self.overall["on"]:
            label(c, f"{hm(used)} used", FH).pack(anchor="w")
            label(c, "Overall limit is off", fg=MUTED).pack(anchor="w")
            return
        color = RED if used >= total else ACCENT
        label(c, f"{hm(used)} used / {hm(total)} allowed", FH).pack(anchor="w")
        left = f"{hm(total - used + 59)} remaining" if used < total else "Daily limit reached"
        label(c, left, fg=RED if used >= total else MUTED).pack(anchor="w")
        bar = tk.Frame(c, bg=LINE, height=px(8))
        bar.pack(fill="x", pady=(px(8), 0))
        tk.Frame(bar, bg=color).place(relwidth=min(used / max(total, 1), 1), relheight=1)

    def settings_page(self):
        super().settings_page()
        on, minutes = self.overall["on"], self.overall["minutes"]
        c = self.card()
        button(c, "Turn off" if on else "Turn on", self.toggle_overall).pack(side="right")
        button(c, "Set time", self.set_overall, PANEL, LINE).pack(side="right", padx=px(8))
        label(c, "Overall daily limit", FB).pack(anchor="w")
        state = f"{'On' if on else 'Off'}, {hm(minutes * 60)} a day" if minutes else "Off, no time set"
        label(c, state, fg=MUTED).pack(anchor="w")

    def save_overall(self, on, minutes):
        with self.lock:
            self.overall = {"on": on, "minutes": minutes}
            OVERALL.write_text(json.dumps(self.overall), encoding="utf-8")
            self.usage["warned"].pop("_overall", None)
        self.fill()

    def set_overall(self):
        if not self.verify_password("Enter your password to change the overall limit."):
            return
        h, m = divmod(self.overall["minutes"] or 120, 60)
        note = "Total Roblox time allowed each day."
        while True:
            v = self.ask("Overall daily limit", [("Hours", False, str(h)), ("Minutes", False, str(m))], note, "Save and turn on")
            if v is None:
                return
            h, m = (x.strip() or "0" for x in v)
            if h.isdecimal() and m.isdecimal() and 1 <= int(h) * 60 + int(m) <= 1440:
                return self.save_overall(True, int(h) * 60 + int(m))
            note = "Enter a time from 1 minute to 24 hours."

    def toggle_overall(self):
        if not self.overall["minutes"]:
            return self.set_overall()
        if self.verify_password("Enter your password to change the overall limit."):
            self.save_overall(not self.overall["on"], self.overall["minutes"])

    def play_list(self):
        label(self.body, "Played today", FH).pack(anchor="w", pady=px(8))
        for name, seconds in self.played():
            self.stat(name[:48], mins(seconds))

    def limits(self):
        games = [g for g in self.games if g["mode"] == "limit"]
        if not games:
            label(self.body, "No limits yet. Add one in Game Management.", fg=MUTED).pack(anchor="w")
        for g in games:
            used, total = self.used(g["id"]), self.limit_for(g)
            state = "Limit reached" if used >= total else "Playing" if self.game_for(self.place) is g else "Available"
            color = RED if used >= total else GREEN if state == "Playing" else ACCENT
            c = self.card()
            label(c, state, FB, color).pack(side="top", anchor="e")
            label(c, g["name"], FH).pack(anchor="w")
            label(c, f"Used {mins(used)} of {int(total // 60)} min, {mins(max(total - used, 0) + 59)} left", fg=MUTED).pack(anchor="w")
            bar = tk.Frame(c, bg=LINE, height=px(8))
            bar.pack(fill="x", pady=(px(8), 0))
            tk.Frame(bar, bg=color).place(relwidth=min(used / total, 1), relheight=1)

    def activity(self):
        label(self.body, "Today only. History and graphs are planned for later.", fg=MUTED).pack(anchor="w", pady=(0, px(10)))
        self.play_list()

    def management(self):
        top = tk.Frame(self.body, bg=BG)
        top.pack(fill="x", pady=(0, px(12)))
        button(top, "+ Add game", self.edit).pack(side="right")
        label(top, "Search", fg=MUTED).pack(side="left", padx=(0, px(8)))
        box = entry(top)
        box.config(textvariable=self.query)
        box.pack(side="left", fill="x", expand=True, ipady=px(6), padx=(0, px(12)))
        self.rows = tk.Frame(self.body, bg=BG)
        self.rows.pack(fill="x")
        self.fill_games()

    def fill_games(self):
        if self.tab != "Game Management":
            return
        for child in self.rows.winfo_children():
            child.destroy()
        q = self.query.get().lower()
        for g in [g for g in self.games if q in g["name"].lower() or any(q in i for i in g["ids"])]:
            c = self.card(self.rows)
            for text, cmd in (("Remove", self.remove_game), ("Edit", self.edit), 
                              ("Unblock" if g["mode"] == "block" else "Block", self.toggle)):
                button(c, text, lambda g=g, f=cmd: f(g), PANEL, LINE).pack(side="right", padx=(px(6), 0))
            label(c, g["name"][:36], FB).pack(anchor="w")
            state = {"block": "Blocked", "allow": "Allowed", "limit": f"{g['limit']} min a day"}[g["mode"]]
            label(c, state, fg=RED if g["mode"] == "block" else MUTED).pack(anchor="w")

    def fill(self):
        self.show(self.tab)

    # ----- parent actions (all need the password) -----
    def edit(self, game=None):
        if not self.verify_password("Enter your password to change games."):
            return
        values = [game["name"], ", ".join(game["ids"]), str(game["limit"] or "")] if game else ["", "", ""]
        note = "Separate extra Place IDs with commas. Leave minutes empty for no limit; a new game is then blocked."
        while True:
            names = ("Game name", "Place IDs", "Daily limit in minutes")
            v = self.ask("Edit game" if game else "Add game", [(n, False, x) for n, x in zip(names, values)], note, "Save")
            if v is None:
                return
            values = v
            ids = list(dict.fromkeys(i.strip() for i in v[1].split(",") if i.strip()))
            minutes = v[2].strip() or "0"
            if not ids or not all(i.isascii() and i.isdigit() for i in ids):
                note = "Place IDs must be numbers."
            elif not (minutes.isdecimal() and int(minutes) <= 1440):
                note = "Enter minutes from 1 to 1440, or leave it empty."
            elif any(self.game_for(i) not in (None, game) for i in ids):
                note = "One of those Place IDs belongs to another game."
            else:
                break
        limit = int(minutes)
        old = game["mode"] if game else "block"
        mode = "limit" if limit else "allow" if old == "limit" else old
        with self.lock:
            key = game["id"] if game and game["id"] in ids else ids[0]
            new = {"id": key, "name": v[0].strip() or "Unnamed game", "ids": ids, "mode": mode, "limit": limit}
            if game:
                self.games[self.games.index(game)] = new
            else:
                self.games.append(new)
            self.usage["warned"].pop(key, None)
            self.save_games()
        self.fill()

    def toggle(self, game):
        if self.verify_password("Enter your password to change blocking."):
            with self.lock:
                game["mode"] = ("limit" if game["limit"] else "allow") if game["mode"] == "block" else "block"
                self.save_games()
            self.fill()

    def launch_parts(self):
        exe, args = super().launch_parts()
        return exe, args and f'"{Path(__file__).resolve()}"'

def main():
    app.Dashboard = Parental
    app.main()

if __name__ == "__main__":
    main()
