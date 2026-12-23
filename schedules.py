"""Play schedules: when Roblox may run. Mixed into the Parental class."""
import datetime as dt, json, re
import tkinter as tk
import Roblox_Game_Blocker as core
from app import BG, PANEL, ROW, LINE, FG, MUTED, ACCENT, HOVER, GREEN, RED, FB, FH, px, label, button, entry

FILE = core.APP_DIR / "schedule.json"
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

SHORT = [d[:3] for d in DAYS]
PRESETS = {"Weekdays": range(5), "Weekends": range(5, 7), "Every day": range(7)}

def default():
    return {"on": False, "schedules": []}

def days_text(days):
    for name, group in PRESETS.items():
        if sorted(days) == list(group):
            return name
    return ", ".join(SHORT[d] for d in sorted(days))

def convert(old):
    """Turn the per-weekday format into named schedules, allowing the same hours."""
    groups = {}
    for i, day in enumerate(old["days"]):
        for start, end in (day["slots"] if day["on"] else [[0, 0]]):  # 0-0 = all day
            groups.setdefault((start, end), []).append(i)
    return {"on": old["on"], "schedules": [
        {"name": days_text(d), "days": d, "start": a, "end": b, "on": True} for (a, b), d in groups.items()]}

def covers(item, date):
    if item.get("date"):  # one-off schedule for a specific date
        return item["date"] == date.isoformat()
    return date.weekday() in item["days"]

def fmt(m):
    return f"{m // 60 % 12 or 12}:{m % 60:02d} {'AM' if m % 1440 < 720 else 'PM'}"

def parse_time(text):
    m = re.fullmatch(r"\s*(\d{1,2})(?::(\d\d))?\s*(?:([ap])\.?(?:m\.?)?)?\s*", text.lower())
    if not m or not (m[2] or m[3]):
        return None
    h, mi, half = int(m[1]), int(m[2] or 0), m[3]
    if mi > 59 or (half and not 1 <= h <= 12) or (not half and h > 23):
        return None
    if half:
        h = h % 12 + (12 if half == "p" else 0)
    return h * 60 + mi

class Schedules:
    plan = None

    def load_schedule(self):
        try:
            plan = json.loads(FILE.read_text(encoding="utf-8"))
            self.plan = convert(plan) if "days" in plan else plan
            assert isinstance(self.plan["schedules"], list)
        except FileNotFoundError:
            self.plan = default()
        except Exception:  # damaged file: keep restricting rather than unlock
            self.plan = {"on": True, "schedules": [
                {"name": "Recovered", "days": list(range(7)), "start": 960, "end": 1200, "on": True}]}

    def allowed(self, when=None):
        if not self.plan or not self.plan["on"]:
            return True
        when = when or dt.datetime.now()
        today, m = when.date(), when.hour * 60 + when.minute
        for item in self.plan["schedules"]:
            if not item["on"]:
                continue
            start = item["start"]
            end = item["end"] if item["end"] > start else item["end"] + 1440
            if covers(item, today) and start <= m < end:
                return True
            if covers(item, today - dt.timedelta(1)) and m + 1440 < end:  # ran past midnight
                return True
        return False

    def next_change(self, now=None):
        """When allowed/blocked next flips, or None if it never does."""
        now = now or dt.datetime.now()
        current = self.allowed(now)
        dates = {now.date() + dt.timedelta(n) for n in range(-1, 9)}
        dates |= {dt.date.fromisoformat(x["date"]) for x in self.plan["schedules"] if x.get("date")}
        points = []
        for date in dates:
            midnight = dt.datetime.combine(date, dt.time())
            points.append(midnight + dt.timedelta(1))
            for item in self.plan["schedules"]:
                start, end = item["start"], item["end"]
                for minute in (start, end if end > start else end + 1440):
                    points.append(midnight + dt.timedelta(minutes=minute))
        return next((p for p in sorted(points) if p > now and self.allowed(p) != current), None)

    def schedule_status(self):
        c = self.card()
        if not self.plan["on"]:
            label(c, "Play schedule is off", FB, MUTED).pack(anchor="w")
            return
        ok, change = self.allowed(), self.next_change()
        label(c, "● Roblox is currently allowed" if ok else "● Roblox is outside allowed hours",
              FH, GREEN if ok else RED).pack(anchor="w")
        if change:
            when = f"{DAYS[change.weekday()]} at {fmt(change.hour * 60 + change.minute)}"
            label(c, f"Allowed until {when}" if ok else f"⏰ Next allowed period: {when}", fg=MUTED).pack(anchor="w")
        elif not ok:
            label(c, "No allowed times are set", fg=MUTED).pack(anchor="w")
        if not self.running:
            label(c, "Monitoring is stopped, so this is not being enforced", fg=RED).pack(anchor="w")

    def schedules_page(self):
        self.schedule_status()
        on = self.plan["on"]
        top = tk.Frame(self.body, bg=BG)
        top.pack(fill="x", pady=(0, px(12)))
        button(top, "+ Add Schedule", self.edit_schedule).pack(side="right")
        button(top, "Turn scheduling off" if on else "Turn scheduling on", self.toggle_plan, ROW, LINE).pack(side="left")
        if not self.plan["schedules"]:
            label(self.body, "No schedules yet. Add one to choose when Roblox is allowed.", fg=MUTED).pack(anchor="w")
        elif on and not any(x["on"] for x in self.plan["schedules"]):
            label(self.body, "Every schedule is off, so Roblox is blocked at all times.", fg=RED).pack(anchor="w", pady=px(8))
        for item in self.plan["schedules"]:
            c = self.card()
            button(c, "Delete", lambda x=item: self.delete_schedule(x), PANEL, LINE, RED).pack(side="right")
            button(c, "Edit", lambda x=item: self.edit_schedule(x), PANEL, LINE).pack(side="right", padx=px(8))
            button(c, "On" if item["on"] else "Off", lambda x=item: self.toggle_schedule(x),
                   ACCENT if item["on"] else LINE, HOVER).pack(side="right")
            label(c, item["name"][:30], FH, FG if item["on"] else MUTED).pack(anchor="w")
            overnight = " (next day)" if item["end"] < item["start"] else ""
            label(c, f"{fmt(item['start'])} – {fmt(item['end'])}{overnight}").pack(anchor="w")
            label(c, item.get("date") or days_text(item["days"]), fg=MUTED).pack(anchor="w")

    # ----- parent actions (all need the password) -----
    def unlocked(self):
        return self.verify_password("Enter your password to change schedules.")

    def save_plan(self):
        FILE.write_text(json.dumps(self.plan), encoding="utf-8")
        self.fill()

    def toggle_plan(self):
        if not self.plan["on"] and not self.plan["schedules"]:
            self.ask("Add a schedule first", message="With no schedules, Roblox would be blocked all the time.")
        elif self.unlocked():
            self.plan["on"] = not self.plan["on"]
            self.save_plan()

    def toggle_schedule(self, item):
        if self.unlocked():
            item["on"] = not item["on"]
            self.save_plan()

    def delete_schedule(self, item):
        if self.verify_password(f"Enter your password to delete {item['name'][:30]}."):
            with self.lock:
                self.plan["schedules"].remove(item)
                if not self.plan["schedules"]:
                    self.plan["on"] = False  # don't leave Roblox blocked by an empty list
            self.save_plan()

    def make_schedule(self, name, days, start, end):
        """Return (schedule, None) or (None, what to fix)."""
        a, b = parse_time(start), parse_time(end)
        if not days:
            return None, "Choose at least one day."
        if a is None or b is None or (a == b and a):
            return None, "Use times like 4:00 PM or 16:00. Start and end must differ."
        return {"name": name.strip() or days_text(days), "days": sorted(days), "start": a, "end": b, "on": True}, None

    def edit_schedule(self, item=None):
        if not self.unlocked() or self.busy:
            return
        self.busy = True
        try:
            new = self.schedule_dialog(item)
        finally:
            self.busy = False
        if not new:
            return
        with self.lock:
            if item:
                new["on"] = item["on"]
                if item.get("date"):
                    new["date"] = item["date"]
                self.plan["schedules"][self.plan["schedules"].index(item)] = new
            else:
                self.plan["schedules"].append(new)
        self.save_plan()

    def schedule_dialog(self, item):
        title = "Edit schedule" if item else "Add schedule"
        win = tk.Toplevel(self.root, bg=PANEL, padx=px(22), pady=px(18))
        win.title(title)
        win.resizable(False, False)
        win.attributes("-topmost", True)
        label(win, title, FH).pack(anchor="w")

        def field(parent, text, value):
            label(parent, text, fg=MUTED).pack(anchor="w", pady=(px(12), px(3)))
            box = entry(parent)
            box.insert(0, value)
            box.pack(fill="x", ipady=px(5))
            return box

        name = field(win, "Schedule name", item["name"] if item else "")
        label(win, "Days (repeats weekly)", fg=MUTED).pack(anchor="w", pady=(px(12), px(3)))
        days = set(item["days"] if item else [])
        chips, quick = tk.Frame(win, bg=PANEL), tk.Frame(win, bg=PANEL)
        chips.pack(anchor="w")
        quick.pack(anchor="w", pady=(px(6), 0))

        def draw():
            for child in chips.winfo_children():
                child.destroy()
            for i, text in enumerate(SHORT):
                button(chips, text, lambda i=i: (days.symmetric_difference_update({i}), draw()),
                       ACCENT if i in days else ROW, HOVER if i in days else LINE).pack(side="left", padx=(0, px(4)))

        for text, group in PRESETS.items():
            button(quick, text, lambda g=group: (days.clear(), days.update(g), draw()), PANEL, LINE, HOVER).pack(side="left")
        draw()
        times = tk.Frame(win, bg=PANEL)
        times.pack(fill="x")
        boxes = []
        for text, key, fallback in (("Start time", "start", 960), ("End time", "end", 1200)):
            column = tk.Frame(times, bg=PANEL)
            column.pack(side="left", fill="x", expand=True, padx=(0, px(8)))
            boxes.append(field(column, text, fmt(item[key] if item else fallback)))
        error = label(win, "An end time earlier than the start runs past midnight.", fg=MUTED)
        error.pack(anchor="w", pady=(px(8), 0))
        result = []

        def save(event=None):
            new, problem = self.make_schedule(name.get(), days, boxes[0].get(), boxes[1].get())
            if problem:
                error.config(text=problem, fg=RED)
            else:
                result.append(new)
                win.destroy()

        bar = tk.Frame(win, bg=PANEL)
        bar.pack(fill="x", pady=(px(14), 0))
        button(bar, "Save schedule", save).pack(side="right")
        button(bar, "Cancel", win.destroy, ROW, LINE).pack(side="right", padx=px(8))
        win.bind("<Return>", save)
        win.bind("<Escape>", lambda e: win.destroy())
        win.update_idletasks()
        w, h = win.winfo_reqwidth(), win.winfo_reqheight()
        win.geometry(f"+{(win.winfo_screenwidth() - w) // 2}+{(win.winfo_screenheight() - h) // 3}")
        win.wait_visibility()
        win.grab_set()
        name.focus_force()
        self.root.wait_window(win)
        return result[0] if result else None
