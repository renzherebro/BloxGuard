"""Dark dashboard for BloxGuard. Detection and hashing stay in Roblox_Game_Blocker.py."""
import base64, ctypes, json, secrets, subprocess, sys, threading
import tkinter as tk
from tkinter import font as tkfont
from pathlib import Path
import pystray
from PIL import Image, ImageDraw
import Roblox_Game_Blocker as core

BG, PANEL, ROW, LINE = "#111114", "#1a1a1f", "#222229", "#32323d"
FG, MUTED, ACCENT, HOVER = "#f2f1f6", "#9c9aa8", "#8b5cf6", "#a78bfa"
GREEN, RED = "#4ade80", "#f87171"
F, FB, FH = ("Segoe UI", 10), ("Segoe UI Semibold", 10), ("Segoe UI Semibold", 15)
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
APP = "RobloxGameBlocker"
S = 1.0  # display scale

def px(n): return int(n * S)

def label(parent, text="", font=F, fg=FG, **kw):
    return tk.Label(parent, text=text, font=font, fg=fg, bg=parent["bg"], **kw)

def button(parent, text, command, fill=ACCENT, hover=HOVER, fg="white"):
    w, h, r = tkfont.Font(font=FB).measure(text) + px(30), px(34), px(9)
    c = tk.Canvas(parent, width=w, height=h, bg=parent["bg"], highlightthickness=1,
                  highlightbackground=parent["bg"], highlightcolor=HOVER, cursor="hand2", takefocus=1)
    pts = [r,0, w-r,0, w,0, w,r, w,h-r, w,h, w-r,h, r,h, 0,h, 0,h-r, 0,r, 0,0]
    shape = c.create_polygon(pts, smooth=True, fill=fill)
    c.create_text(w/2, h/2, text=text, fill=fg, font=FB)
    c.bind("<Enter>", lambda e: c.itemconfig(shape, fill=hover))
    c.bind("<Leave>", lambda e: c.itemconfig(shape, fill=fill))
    for ev in ("<ButtonRelease-1>", "<Return>", "<space>"):
        c.bind(ev, lambda e: command())
    return c

def entry(parent, secret=False):
    return tk.Entry(parent, font=("Segoe UI", 11), bg=ROW, fg=FG, insertbackground=FG, relief="flat",
                    highlightthickness=1, highlightbackground=LINE, highlightcolor=ACCENT,
                    show="•" if secret else "")

class Dashboard(core.Guard):
    busy = False
    tab = "Games"

    def ask(self, title, fields=(), message="", ok="OK"):
        """Modal dialog. Returns a list of values, or None if cancelled."""
        if self.busy:
            return None
        self.busy = True
        win = tk.Toplevel(self.root, bg=PANEL, padx=px(22), pady=px(18))
        win.title(title)
        win.resizable(False, False)
        win.attributes("-topmost", True)
        label(win, title, FH).pack(anchor="w")
        if message:
            label(win, message, fg=MUTED, wraplength=px(320), justify="left").pack(anchor="w", pady=(px(4), 0))
        boxes, result = [], []
        for text, secret, *init in fields:
            label(win, text, fg=MUTED).pack(anchor="w", pady=(px(10), px(3)))
            boxes.append(entry(win, secret))
            if init: boxes[-1].insert(0, init[0])
            boxes[-1].pack(fill="x", ipady=px(5))
        def done(e=None):
            result.append([b.get() for b in boxes])
            win.destroy()
        bar = tk.Frame(win, bg=PANEL)
        bar.pack(fill="x", pady=(px(18), 0))
        button(bar, ok, done).pack(side="right")
        button(bar, "Cancel", win.destroy, ROW, LINE).pack(side="right", padx=px(8))
        win.bind("<Return>", done)
        win.bind("<Escape>", lambda e: win.destroy())
        win.update_idletasks()
        w, h = max(px(370), win.winfo_reqwidth()), win.winfo_reqheight()
        win.geometry(f"{w}x{h}+{(win.winfo_screenwidth()-w)//2}+{(win.winfo_screenheight()-h)//3}")
        win.wait_visibility()
        win.grab_set()
        (boxes[0] if boxes else win).focus_force()
        self.root.wait_window(win)
        self.busy = False
        return result[0] if result else None

    # ----- password (same file, hashing and rules as before) -----
    def new_password(self, title):
        note = "Use at least 4 characters."
        while True:
            v = self.ask(title, [("New password", True), ("Confirm password", True)], note, "Save password")
            if v is None:
                return False
            if len(v[0]) < 4:
                note = "Too short. Use at least 4 characters."
            elif v[0] != v[1]:
                note = "The passwords did not match. Try again."
            else:
                self.save_password(v[0])
                return True

    def ensure_password(self):
        if not core.AUTH_FILE.exists() and not self.new_password("Create your password"):
            sys.exit()  # nothing is protected yet, so cancelling just closes the app

    def verify_password(self, reason="Enter your blocker password."):
        try:
            data = json.loads(core.AUTH_FILE.read_text(encoding="utf-8"))
            salt, expected = base64.b64decode(data["salt"]), base64.b64decode(data["hash"])
        except Exception:
            self.ask("Password error", message="The password file is missing or damaged.")
            return False
        v = self.ask("Password required", [("Password", True)], reason, "Unlock")
        if v is None:
            return False
        if secrets.compare_digest(self.hash_password(v[0], salt), expected):
            return True
        self.ask("Incorrect password", message="That password is incorrect.")
        return False

    # ----- window -----
    def build(self):
        r = self.root
        r.title("BloxGuard")
        r.configure(bg=BG)
        r.attributes("-topmost", False)
        r.geometry(f"{px(720)}x{px(520)}")
        r.minsize(px(600), px(420))
        r.protocol("WM_DELETE_WINDOW", r.withdraw)  # closing keeps monitoring
        nav = tk.Frame(r, bg=PANEL, padx=px(20), pady=px(12))
        nav.pack(fill="x")
        label(nav, "BloxGuard", FH).pack(side="left", padx=(0, px(24)))
        self.tabs = {}
        for name in ("Games", "Settings"):
            t = label(nav, name, FB, cursor="hand2", takefocus=1, pady=px(4))
            t.pack(side="left", padx=px(10))
            for ev in ("<Button-1>", "<Return>"):
                t.bind(ev, lambda e, n=name: self.show(n))
            self.tabs[name] = t
        self.status = label(nav, font=FB)
        self.status.pack(side="right")
        tk.Frame(r, bg=LINE, height=1).pack(fill="x")
        self.body = tk.Frame(r, bg=BG, padx=px(20), pady=px(16))
        self.body.pack(fill="both", expand=True)
        self.query = tk.StringVar()
        self.query.trace_add("write", lambda *a: self.fill())
        self.show("Games")
        self.tick()

    def tick(self):
        self.status.config(text="● Monitoring" if self.running else "● Monitoring stopped",
                           fg=GREEN if self.running else RED)
        self.root.after(1000, self.tick)

    def show(self, name):
        self.tab = name
        for n, t in self.tabs.items():
            t.config(fg=HOVER if n == name else MUTED)
        for child in self.body.winfo_children():
            child.destroy()
        self.games_page() if name == "Games" else self.settings_page()

    def games_page(self):
        top = tk.Frame(self.body, bg=BG)
        top.pack(fill="x")
        button(top, "+ Add game", self.add_game).pack(side="right")
        label(top, "Search", fg=MUTED).pack(side="left", padx=(0, px(8)))
        search = entry(top)
        search.config(textvariable=self.query)
        search.pack(side="left", fill="x", expand=True, ipady=px(6), padx=(0, px(12)))
        self.count = label(self.body, fg=MUTED)
        self.count.pack(anchor="w", pady=px(10))
        holder = tk.Frame(self.body, bg=BG)
        holder.pack(fill="both", expand=True)
        canvas = self.canvas = tk.Canvas(holder, bg=BG, highlightthickness=0)
        bar = tk.Scrollbar(holder, command=canvas.yview)
        canvas.config(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        self.rows = tk.Frame(canvas, bg=BG)
        item = canvas.create_window(0, 0, window=self.rows, anchor="nw")
        self.rows.bind("<Configure>", lambda e: canvas.config(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda e: canvas.itemconfig(item, width=e.width))
        self.root.bind_all("<MouseWheel>", self.wheel)
        self.fill()

    def wheel(self, e):
        if self.tab == "Games" and self.rows.winfo_height() > self.canvas.winfo_height():
            self.canvas.yview_scroll(-1 if e.delta > 0 else 1, "units")

    def fill(self):
        if self.tab != "Games":
            return
        for child in self.rows.winfo_children():
            child.destroy()
        q = self.query.get().strip().lower()
        with self.lock:
            games = list(self.games)
        shown = [g for g in games if q in g["name"].lower() or q in g["id"]]
        self.count.config(text=f"Blocked games: {len(games)}")
        if not shown:
            text = "No games match your search." if games else "No blocked games yet. Choose Add game to block one."
            label(self.rows, text, fg=MUTED, pady=px(50)).pack()
        for g in shown:
            row = tk.Frame(self.rows, bg=ROW, padx=px(14), pady=px(10))
            row.pack(fill="x", pady=(0, px(8)))
            button(row, "Remove", lambda g=g: self.remove_game(g), PANEL, LINE, RED).pack(side="right")
            label(row, "Blocked", FB, HOVER).pack(side="right", padx=px(16))
            label(row, g["name"][:48], ("Segoe UI Semibold", 11)).pack(anchor="w")
            label(row, f"Place ID {g['id']}", fg=MUTED).pack(anchor="w")
        self.canvas.yview_moveto(0)

    def add_game(self):
        if not self.verify_password("Enter your password to add a game."):
            return
        note, fields = "The Place ID is the number in roblox.com/games/…", [("Game name", False), ("Place ID", False)]
        while True:
            v = self.ask("Add game", fields, note, "Add")
            if v is None:
                return
            name, gid = v[0].strip() or "Unnamed game", v[1].strip()
            if not (gid.isascii() and gid.isdigit()):
                note = "Enter a numeric Place ID."
            elif any(g["id"] == gid for g in self.games):
                note = "That Place ID is already blocked."
            else:
                with self.lock:
                    self.games.append({"id": gid, "name": name})
                    self.save_games()
                return self.fill()

    def remove_game(self, game):
        if self.verify_password(f"Enter your password to remove {game['name'][:40]}."):
            with self.lock:
                self.games = [g for g in self.games if g["id"] != game["id"]]
                self.save_games()
            self.fill()

    # ----- settings -----
    def settings_page(self):
        def line(title, note, text, command):
            row = tk.Frame(self.body, bg=ROW, padx=px(14), pady=px(10))
            row.pack(fill="x", pady=(0, px(8)))
            button(row, text, command).pack(side="right")
            label(row, title, FB).pack(anchor="w")
            label(row, note, fg=MUTED).pack(anchor="w")
        on, auto = self.running, self.startup_enabled()
        line("Monitoring", "Running" if on else "Stopped", "Stop" if on else "Start",
             self.stop_monitoring if on else self.start_monitoring)
        line("Start with Windows", "On" if auto else "Off", "Turn off" if auto else "Turn on", self.toggle_startup)
        line("Desktop shortcut", "Add an icon to your desktop", "Create", self.shortcut)
        line("Password", "Protects changes, stopping and exiting", "Change", self.change_password)
        line("Exit", "Stops all blocking", "Exit app", self.quit)

    def refresh_settings(self):
        if self.tab == "Settings":
            self.show("Settings")

    def start_monitoring(self, icon=None, item=None):
        super().start_monitoring()
        self.root.after(50, self.refresh_settings)

    def stop_monitoring(self, icon=None, item=None):
        super().stop_monitoring()
        self.root.after(50, self.refresh_settings)

    def change_password(self, icon=None, item=None):
        def change():
            if self.verify_password("Enter your current password.") and self.new_password("Change password"):
                self.ask("Password changed", message="Your new password is saved.")
        self.root.after(0, change)

    def launch_parts(self):
        if getattr(sys, "frozen", False):
            return sys.executable, ""
        return str(Path(sys.executable).with_name("pythonw.exe")), f'"{Path(__file__).resolve()}"'

    def startup_enabled(self):
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
                winreg.QueryValueEx(k, APP)
            return True
        except (ImportError, OSError):
            return False

    def toggle_startup(self):
        if not self.verify_password("Enter your password to change startup."):
            return
        import winreg
        exe, args = self.launch_parts()
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
            if self.startup_enabled():
                winreg.DeleteValue(k, APP)
            else:
                winreg.SetValueEx(k, APP, 0, winreg.REG_SZ, f'"{exe}" {args} --tray')
        self.refresh_settings()

    def shortcut(self):
        exe, args = (s.replace("'", "''") for s in self.launch_parts())
        script = ("$d=[Environment]::GetFolderPath('Desktop');"
                  "$s=(New-Object -ComObject WScript.Shell).CreateShortcut(\"$d\\BloxGuard.lnk\");"
                  f"$s.TargetPath='{exe}';$s.Arguments='{args}';$s.Save()")
        encoded = base64.b64encode(script.encode("utf-16-le")).decode()
        r = subprocess.run(["powershell", "-NoProfile", "-EncodedCommand", encoded],
                           capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        self.ask("Desktop shortcut", message="Shortcut created." if r.returncode == 0 else "Windows could not create the shortcut.")

    # ----- tray -----
    def make_image(self):
        im = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle((2, 2, 62, 62), radius=16, fill=ACCENT)
        d.ellipse((15, 15, 49, 49), outline="white", width=6)
        d.line((21, 43, 43, 21), fill="white", width=6)
        return im

    def open_window(self, icon=None, item=None):
        self.root.after(0, lambda: (self.root.deiconify(), self.root.lift(), self.root.focus_force()))

    def quit(self, icon=None, item=None):
        def do_quit():
            if self.verify_password("Enter your password to exit."):
                self.stop_event.set()
                if self.icon:
                    self.icon.stop()
                self.root.destroy()
        self.root.after(0, do_quit)

    def run(self):
        self.build()
        menu = pystray.Menu(
            pystray.MenuItem("Open dashboard", self.open_window, default=True),
            pystray.MenuItem("Start monitoring", self.start_monitoring),
            pystray.MenuItem("Stop monitoring (password)", self.stop_monitoring),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Exit (password)", self.quit))
        self.icon = pystray.Icon(APP, self.make_image(), "BloxGuard", menu)
        threading.Thread(target=self.icon.run, daemon=True).start()
        if "--tray" not in sys.argv:
            self.open_window()
        self.root.mainloop()

def main():
    global S
    if sys.platform == "win32":
        ctypes.windll.kernel32.CreateMutexW(None, False, APP)
        if ctypes.windll.kernel32.GetLastError() == 183:  # already running
            return
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
        probe = tk.Tk()
        S = probe.winfo_fpixels("1i") / 96
        probe.destroy()
    Dashboard().run()

if __name__ == "__main__":
    main()
