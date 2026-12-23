"""Extra playtime for today only. Stored with today's usage, so midnight clears it."""
import tkinter as tk
from app import PANEL, ROW, LINE, FG, MUTED, ACCENT, HOVER, RED, FB, FH, px, label, button, entry

class ExtraTime:
    def extra(self, key, kind="extra"):
        return self.usage.get(kind, {}).get(key, 0)

    def limit_for(self, g):
        return g["limit"] * 60 + self.extra(g["id"]) + self.extra(g["id"], "carried")

    def overall_limit(self):
        return self.overall["minutes"] * 60 + self.extra("_overall") + self.extra("_overall", "carried")

    def targets(self):
        """Limits that can be extended: (key, name, current limit, time used)."""
        found = [("_overall", "Overall Roblox", self.overall_limit(), self.used("_total"))] if self.overall["on"] else []
        return found + [(g["id"], g["name"], self.limit_for(g), self.used(g["id"]))
                        for g in self.games if g["mode"] == "limit"]

    def grant(self, key, minutes):
        with self.lock:
            self.new_day()
            match = [t for t in self.targets() if t[0] == key]
            if not match:
                return False
            _, _, limit, used = match[0]
            # time already run past the limit isn't taken out of the new minutes
            for kind, seconds in (("extra", minutes * 60), ("carried", max(used - limit, 0))):
                store = self.usage.setdefault(kind, {})
                store[key] = store.get(key, 0) + seconds
            self.usage["warned"].pop(key, None)
            self.save_usage()
        return True

    def extra_cards(self):
        for key, name, limit, used in self.targets():
            granted = self.extra(key)
            if not granted:
                continue
            left = min(max(limit - used, 0), granted)
            c = self.card()
            label(c, f"Extra time today: {name[:30]}", fg=MUTED).pack(anchor="w")
            label(c, f"+{int(granted // 60)} minutes granted", FH).pack(anchor="w")
            label(c, f"Remaining extra time: {int((left + 59) // 60)} minutes", fg=MUTED).pack(anchor="w")

    def grant_extra(self):
        if self.busy:
            return
        if not self.targets():
            self.ask("No limits to extend", message="Turn on the overall limit or give a game a daily limit first.")
            return
        if not self.verify_password("Enter your password to grant extra time."):
            return
        self.busy = True
        try:
            choice = self.extra_dialog()
        finally:
            self.busy = False
        if choice and self.grant(*choice):
            still = []
            if not self.allowed():
                still.append("the play schedule doesn't allow Roblox right now")
            if choice[0] != "_overall" and self.overall_reached():
                still.append("the overall daily limit is reached")
            self.fill()
            if still:
                self.ask("Extra time saved", message="Roblox is still blocked because " + " and ".join(still) + ".")

    def extra_dialog(self):
        win = tk.Toplevel(self.root, bg=PANEL, padx=px(22), pady=px(18))
        win.title("Grant Extra Time")
        win.resizable(False, False)
        win.attributes("-topmost", True)
        label(win, "Grant Extra Time", FH).pack(anchor="w")
        targets = self.targets()
        picked = {"key": targets[0][0], "minutes": 15}
        groups = []

        def chips(title, options, field, stacked):
            label(win, title, fg=MUTED).pack(anchor="w", pady=(px(12), px(4)))
            holder = tk.Frame(win, bg=PANEL)
            holder.pack(anchor="w")
            def draw():
                for child in holder.winfo_children():
                    child.destroy()
                for value, text in options:
                    on = picked[field] == value
                    button(holder, text, lambda v=value: choose(v), ACCENT if on else ROW,
                           HOVER if on else LINE).pack(side="top" if stacked else "left", anchor="w", padx=(0, px(6)), pady=px(2))
            def choose(value):
                picked[field] = value
                draw()
            groups.append(draw)
            draw()

        chips("Extend", [(t[0], t[1][:30]) for t in targets], "key", True)
        chips("Amount", [(15, "+15 min"), (30, "+30 min"), (60, "+60 min"), (0, "Custom")], "minutes", False)
        label(win, "Custom minutes", fg=MUTED).pack(anchor="w", pady=(px(10), px(3)))
        box = entry(win)
        box.pack(fill="x", ipady=px(5))
        def typed(event):  # typing a number selects Custom
            if box.get():
                picked["minutes"] = 0
                groups[1]()
        box.bind("<KeyRelease>", typed)
        note = label(win, "Only for today. Schedules still apply.", fg=MUTED)
        note.pack(anchor="w", pady=(px(8), 0))
        result = []

        def confirm(event=None):
            text = box.get().strip()
            minutes = picked["minutes"] or (int(text) if text.isdecimal() else 0)
            if not 1 <= minutes <= 1440:
                note.config(text="Enter a whole number from 1 to 1440.", fg=RED)
                return
            result.append((picked["key"], minutes))
            win.destroy()

        bar = tk.Frame(win, bg=PANEL)
        bar.pack(fill="x", pady=(px(14), 0))
        button(bar, "Confirm", confirm).pack(side="right")
        button(bar, "Cancel", win.destroy, ROW, LINE).pack(side="right", padx=px(8))
        win.bind("<Return>", confirm)
        win.bind("<Escape>", lambda e: win.destroy())
        win.update_idletasks()
        w, h = max(px(380), win.winfo_reqwidth()), win.winfo_reqheight()
        win.geometry(f"{w}x{h}+{(win.winfo_screenwidth() - w) // 2}+{(win.winfo_screenheight() - h) // 3}")
        win.wait_visibility()
        win.grab_set()
        win.focus_force()
        self.root.wait_window(win)
        return result[0] if result else None
