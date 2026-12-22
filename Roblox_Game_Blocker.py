import os, sys, time, json, base64, hashlib, secrets, threading, subprocess, re
from pathlib import Path
import tkinter as tk
from tkinter import simpledialog, messagebox, ttk
import pystray
from PIL import Image, ImageDraw

LOG_DIR = Path(os.environ.get("LOCALAPPDATA", "")) / "Roblox" / "logs"
APP_DIR = Path(os.environ.get("APPDATA", str(Path.home()))) / "RobloxGameBlocker"
AUTH_FILE = APP_DIR / "auth.json"
CONFIG_FILE = APP_DIR / "blocked_games.json"
POLL_SECONDS = 0.35
KILL_COOLDOWN = 12

DEFAULT_GAMES = []

class Guard:
    def __init__(self):
        self.running = True
        self.stop_event = threading.Event()
        self.offsets = {}
        self.last_kill = 0
        self.lock = threading.Lock()
        self.icon = None
        self.root = tk.Tk()
        self.root.withdraw()
        self.root.attributes("-topmost", True)
        APP_DIR.mkdir(parents=True, exist_ok=True)
        self.ensure_password()
        self.games = self.load_games()
        threading.Thread(target=self.monitor, daemon=True).start()

    def hash_password(self, password, salt):
        return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 310000)

    def save_password(self, password):
        salt = secrets.token_bytes(16)
        data = {"salt": base64.b64encode(salt).decode(),
                "hash": base64.b64encode(self.hash_password(password, salt)).decode()}
        AUTH_FILE.write_text(json.dumps(data), encoding="utf-8")

    def ensure_password(self):
        if AUTH_FILE.exists():
            return
        while True:
            p1 = simpledialog.askstring("Set blocker password", "Create a password to manage blocked games, stop monitoring, or exit:", show="*", parent=self.root)
            if p1 is None:
                messagebox.showwarning("Password required", "A password is required to run the blocker.", parent=self.root)
                continue
            if len(p1) < 4:
                messagebox.showwarning("Too short", "Use at least 4 characters.", parent=self.root)
                continue
            p2 = simpledialog.askstring("Confirm password", "Enter the password again:", show="*", parent=self.root)
            if p1 != p2:
                messagebox.showerror("Mismatch", "The passwords did not match. Try again.", parent=self.root)
                continue
            self.save_password(p1)
            break

    def verify_password(self):
        try:
            data = json.loads(AUTH_FILE.read_text(encoding="utf-8"))
            salt = base64.b64decode(data["salt"])
            expected = base64.b64decode(data["hash"])
        except Exception:
            messagebox.showerror("Password error", "Password file is missing or damaged.", parent=self.root)
            return False
        entered = simpledialog.askstring("Password required", "Enter blocker password:", show="*", parent=self.root)
        if entered is None:
            return False
        if secrets.compare_digest(self.hash_password(entered, salt), expected):
            return True
        messagebox.showerror("Incorrect password", "That password is incorrect.", parent=self.root)
        return False

    def load_games(self):
        if not CONFIG_FILE.exists():
            CONFIG_FILE.write_text(json.dumps(DEFAULT_GAMES, indent=2), encoding="utf-8")
            return list(DEFAULT_GAMES)
        try:
            data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            clean = []
            seen = set()
            for item in data:
                gid = str(item.get("id", "")).strip()
                name = str(item.get("name", "")).strip() or "Unnamed game"
                if gid.isdigit() and gid not in seen:
                    clean.append({"id": gid, "name": name})
                    seen.add(gid)
            return clean
        except Exception:
            messagebox.showerror("Settings error", "The blocked-games list is damaged. A default list will be restored.", parent=self.root)
            CONFIG_FILE.write_text(json.dumps(DEFAULT_GAMES, indent=2), encoding="utf-8")
            return list(DEFAULT_GAMES)

    def save_games(self):
        CONFIG_FILE.write_text(json.dumps(self.games, indent=2), encoding="utf-8")

    def make_image(self):
        im = Image.new("RGB", (64, 64), (28, 35, 48))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle((10, 8, 54, 56), radius=10, fill=(45, 125, 210))
        d.arc((20, 15, 44, 39), 180, 360, fill="white", width=5)
        d.rounded_rectangle((17, 29, 47, 49), radius=5, fill="white")
        d.ellipse((29, 35, 35, 41), fill=(45, 125, 210))
        return im

    def monitor(self):
        while not self.stop_event.is_set():
            try:
                if self.running and LOG_DIR.exists():
                    with self.lock:
                        blocked_ids = [g["id"].encode("ascii") for g in self.games]
                    files = sorted(LOG_DIR.glob("*.log"), key=lambda p: p.stat().st_mtime, reverse=True)[:30]
                    for path in files:
                        try:
                            st = path.stat()
                            key = str(path)
                            if key not in self.offsets:
                                # Ignore historical content; monitor new log output from this point onward.
                                self.offsets[key] = st.st_size
                                continue
                            offset = self.offsets[key]
                            if st.st_size < offset:
                                offset = 0
                            with path.open("rb") as f:
                                f.seek(offset)
                                chunk = f.read()
                                self.offsets[key] = f.tell()
                            if not chunk or not blocked_ids:
                                continue
                            # Match complete numeric IDs, not a substring of a longer number.
                            text_chunk = chunk.decode("utf-8", errors="ignore")
                            matched = any(re.search(rb"(?<![0-9])" + re.escape(gid) + rb"(?![0-9])", chunk) for gid in blocked_ids)
                            if matched and time.time() - self.last_kill >= KILL_COOLDOWN:
                                self.last_kill = time.time()
                                subprocess.run(["taskkill", "/F", "/IM", "RobloxPlayerBeta.exe"],
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                        except (OSError, PermissionError):
                            pass
                if len(self.offsets) > 120:
                    keep = {str(p) for p in sorted(LOG_DIR.glob("*.log"), key=lambda p: p.stat().st_mtime, reverse=True)[:30]} if LOG_DIR.exists() else set()
                    self.offsets = {k:v for k,v in self.offsets.items() if k in keep}
            except Exception:
                pass
            self.stop_event.wait(POLL_SECONDS)

    def status_text(self):
        with self.lock:
            count = len(self.games)
        return f"Monitoring: {'ON' if self.running else 'OFF'}\\nBlocked games: {count}\\nWatching Roblox log files for their Place IDs."

    def show_status(self, icon=None, item=None):
        self.root.after(0, lambda: messagebox.showinfo("BloxGuard", self.status_text(), parent=self.root))

    def start_monitoring(self, icon=None, item=None):
        def start():
            if self.running:
                return
            self.running = True
            self.stop_event = threading.Event()
            self.offsets = {}
            threading.Thread(target=self.monitor, daemon=True).start()
            if self.icon:
                self.icon.title = "BloxGuard — Monitoring ON"
        self.root.after(0, start)

    def stop_monitoring(self, icon=None, item=None):
        def stop():
            if not self.running:
                return
            if self.verify_password():
                self.running = False
                self.stop_event.set()
                if self.icon:
                    self.icon.title = "BloxGuard — Monitoring OFF"
        self.root.after(0, stop)

    def change_password(self, icon=None, item=None):
        def change():
            if not self.verify_password():
                return
            while True:
                p1 = simpledialog.askstring("Change password", "Enter a new password:", show="*", parent=self.root)
                if p1 is None:
                    return
                if len(p1) < 4:
                    messagebox.showwarning("Too short", "Use at least 4 characters.", parent=self.root)
                    continue
                p2 = simpledialog.askstring("Confirm new password", "Enter the new password again:", show="*", parent=self.root)
                if p1 != p2:
                    messagebox.showerror("Mismatch", "The passwords did not match. Try again.", parent=self.root)
                    continue
                self.save_password(p1)
                messagebox.showinfo("Password changed", "Your blocker password has been updated.", parent=self.root)
                return
        self.root.after(0, change)

    def manage_games(self, icon=None, item=None):
        def open_manager():
            if not self.verify_password():
                return
            win = tk.Toplevel(self.root)
            win.title("Manage blocked games")
            win.geometry("570x390")
            win.resizable(False, False)
            win.attributes("-topmost", True)
            frame = ttk.Frame(win, padding=14)
            frame.pack(fill="both", expand=True)
            ttk.Label(frame, text="Blocked Roblox games", font=("Segoe UI", 13, "bold")).pack(anchor="w")
            ttk.Label(frame, text="Add a game's Place ID. The blocker will close the Roblox client when it detects a listed ID in its logs.").pack(anchor="w", pady=(4, 10))
            cols = ("name", "id")
            tree = ttk.Treeview(frame, columns=cols, show="headings", height=8, selectmode="browse")
            tree.heading("name", text="Game name")
            tree.heading("id", text="Place ID")
            tree.column("name", width=270)
            tree.column("id", width=220)
            tree.pack(fill="x", pady=(0, 10))
            def refresh():
                for row in tree.get_children():
                    tree.delete(row)
                with self.lock:
                    current = list(self.games)
                for g in current:
                    tree.insert("", "end", iid=g["id"], values=(g["name"], g["id"]))
            refresh()
            inputs = ttk.Frame(frame)
            inputs.pack(fill="x")
            ttk.Label(inputs, text="Game name").grid(row=0, column=0, sticky="w")
            ttk.Label(inputs, text="Place ID").grid(row=0, column=1, sticky="w", padx=(10,0))
            name_var = tk.StringVar()
            id_var = tk.StringVar()
            ttk.Entry(inputs, textvariable=name_var, width=31).grid(row=1, column=0, sticky="ew")
            ttk.Entry(inputs, textvariable=id_var, width=25).grid(row=1, column=1, sticky="ew", padx=(10,0))
            inputs.columnconfigure(0, weight=1)
            def add_game():
                name = name_var.get().strip() or "Unnamed game"
                gid = id_var.get().strip()
                if not gid.isdigit():
                    messagebox.showwarning("Invalid Place ID", "Enter the numeric Place ID from the Roblox game URL.", parent=win)
                    return
                with self.lock:
                    if any(g["id"] == gid for g in self.games):
                        messagebox.showinfo("Already added", "That Place ID is already blocked.", parent=win)
                        return
                    self.games.append({"id": gid, "name": name})
                    self.save_games()
                name_var.set("")
                id_var.set("")
                refresh()
            def remove_game():
                selected = tree.selection()
                if not selected:
                    messagebox.showinfo("Select a game", "Select a game in the list first.", parent=win)
                    return
                gid = selected[0]
                with self.lock:
                    self.games = [g for g in self.games if g["id"] != gid]
                    self.save_games()
                refresh()
            buttons = ttk.Frame(frame)
            buttons.pack(fill="x", pady=(12, 0))
            ttk.Button(buttons, text="Add game", command=add_game).pack(side="left")
            ttk.Button(buttons, text="Remove selected", command=remove_game).pack(side="left", padx=8)
            ttk.Button(buttons, text="Close", command=win.destroy).pack(side="right")
            ttk.Label(frame, text="Tip: the Place ID is the number in roblox.com/games/PLACE_ID/…", foreground="#555").pack(anchor="w", pady=(12,0))
        self.root.after(0, open_manager)

    def quit(self, icon=None, item=None):
        def do_quit():
            if not self.verify_password():
                return
            self.stop_event.set()
            if self.icon:
                self.icon.stop()
            self.root.quit()
            self.root.destroy()
        self.root.after(0, do_quit)

    def run(self):
        menu = pystray.Menu(
            pystray.MenuItem("Show status", self.show_status),
            pystray.MenuItem("Manage blocked games (password)", self.manage_games),
            pystray.MenuItem("Start monitoring", self.start_monitoring),
            pystray.MenuItem("Stop monitoring (password)", self.stop_monitoring),
            pystray.MenuItem("Change password", self.change_password),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Exit (password)", self.quit),
        )
        self.icon = pystray.Icon("RobloxGameBlocker", self.make_image(), "BloxGuard — Monitoring ON", menu)
        threading.Thread(target=self.icon.run, daemon=True).start()
        self.root.mainloop()

if __name__ == "__main__":
    Guard().run()
