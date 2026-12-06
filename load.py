# SPDX-License-Identifier: GPL-2.0-or-later
"""
Construction Tracker - EDMC plugin.

Adds one small row to the EDMC main window (a button plus a one-line summary).
The button opens a pop-out window with one tab per colonisation construction
site. The window also pops out by itself when you dock at a construction site
(can be switched off in Settings -> Plugins -> Construction Tracker).

All the logic is in elite_tracker.py (same file as the stand-alone program).
"""
import logging
import os
import sys
import tkinter as tk
from tkinter import ttk

import myNotebook as nb
from config import appname, config
from monitor import monitor
from theme import theme

__version__ = "1.0.0"
PLUGIN_NAME = "ConTracker"
logger = logging.getLogger(f"{appname}.{PLUGIN_NAME}")

_dir = os.path.dirname(os.path.abspath(__file__))
if _dir not in sys.path:
    sys.path.insert(0, _dir)
import elite_tracker as et  # noqa: E402

CAP_KEY, AUTO_KEY = "contracker_cap", "contracker_auto"


class Plugin:
    def __init__(self):
        self.engine = None
        self.win = None          # pop-out Toplevel, created on demand
        self.only_needed = True
        self.win_dark = None
        self.sel = None
        self.frame = self.label = None
        self.cur = None          # market_id shown in the one-line summary
        self.v_cap = self.v_auto = None

    # ---- engine ---------------------------------------------------------
    def cfg(self):
        jdir = monitor.currentdir or config.default_journal_dir_path
        return {"journal_dir": str(jdir),
                "cargo_capacity": config.get_int(CAP_KEY, default=et.DEFAULTS["cargo_capacity"]),
                "history_journals": et.DEFAULTS["history_journals"]}

    def start_engine(self):
        """Replay recent journals once; after that EDMC feeds us live events."""
        if self.engine is not None:
            return
        try:
            self.engine = et.Engine(self.cfg())
            self.engine.start()
            self.engine.focus = None
            live = [s for s in self.engine.sites.values() if not s.complete]
            self.cur = live[-1].market_id if live else None
        except Exception:
            logger.exception("ConTracker start failed")
            self.engine = None
            return
        self.refresh()

    def feed(self, ev):
        e = self.engine
        if e is None:
            return
        e._changed = False
        e._apply(ev)
        if ev.get("event") in ("Cargo", "Market", "Docked", "Location"):
            e._load_aux(force=True)
        if e._changed:
            if e.focus is not None:
                self.cur = self.sel = e.focus
                if config.get_int(AUTO_KEY, default=1):
                    self.open_window()
            self.refresh()

    # ---- main window row -----------------------------------------------
    def make_row(self, parent):
        self.frame = tk.Frame(parent)
        tk.Button(self.frame, text="Construction Tracker", command=self.open_window,
                  padx=4, pady=0).grid(row=0, column=0, sticky="w")
        self.label = tk.Label(self.frame, text="")
        self.label.grid(row=0, column=1, sticky="w", padx=6)
        self.frame.after(2500, self.start_engine)   # journal dir is known by then
        return self.frame

    def summary_text(self):
        e = self.engine
        s = e.sites.get(self.cur) if e else None
        if not s:
            return "no site"
        sm = e.summary(s, e.rows(s))
        name = et.short_name(s.name)[:22]
        if s.complete:
            return "%s done" % name
        return "%s %.0f%%, %s t left" % (name, s.progress * 100, et.fmt(sm["remaining"]))

    # ---- pop-out window (plain tk widgets so EDMC's theme applies) -------
    COLS = (("Commodity", "w", 24), ("Required", "e", 9), ("Delivered", "e", 9),
            ("Remaining", "e", 9), ("In hold", "e", 8), ("To buy", "e", 8),
            ("For sale", "e", 9), ("Price", "e", 8))

    def dark(self):
        return config.get_int("theme") != 0

    def open_window(self):
        if self.engine is None:
            self.start_engine()
        if (self.win is not None and self.win.winfo_exists()
                and self.win_dark != self.dark()):
            self.win.destroy()          # theme changed: rebuild with the right frame
        if self.win is None or not self.win.winfo_exists():
            self.win = tk.Toplevel(self.frame)
            self.win.title(et.APP_NAME)
            self.win.geometry("760x480")
            self.win.protocol("WM_DELETE_WINDOW", self.win.withdraw)  # hide, keep state
            self.win_dark = self.dark()
            self.root = tk.Frame(self.win, highlightthickness=1)
            self.root.pack(fill="both", expand=True)
            if self.win_dark:
                # Same as EDMC's dark/transparent themes: no OS frame, our own title bar
                self.win.overrideredirect(True)
                bar = tk.Frame(self.root)
                bar.pack(fill="x")
                title = tk.Label(bar, text=et.APP_NAME, anchor="w")
                title.pack(side="left", padx=6)
                tk.Button(bar, text="x", padx=6, pady=0, borderwidth=0,
                          command=self.win.withdraw).pack(side="right")
                for w in (bar, title):
                    w.bind("<Button-1>", self.drag_start)
                    w.bind("<B1-Motion>", self.drag_move)
            self.tabbar = tk.Frame(self.root)
            self.tabbar.pack(fill="x", padx=6, pady=(6, 0))
            self.head = tk.Label(self.root, anchor="w", font=("TkDefaultFont", 10, "bold"))
            self.head.pack(fill="x", padx=6, pady=(6, 0))
            body = tk.Frame(self.root)
            body.pack(fill="both", expand=True, padx=6, pady=4)
            self.canvas = tk.Canvas(body, highlightthickness=0, borderwidth=0)
            sb = ttk.Scrollbar(body, orient="vertical", command=self.canvas.yview)
            self.canvas.configure(yscrollcommand=sb.set)
            sb.pack(side="right", fill="y")
            self.canvas.pack(side="left", fill="both", expand=True)
            self.table = tk.Frame(self.canvas)
            self.canvas.create_window((0, 0), window=self.table, anchor="nw")
            self.table.bind("<Configure>", lambda ev: self.canvas.configure(
                scrollregion=self.canvas.bbox("all")))
            self.canvas.bind("<MouseWheel>", lambda ev: self.canvas.yview_scroll(
                -1 if ev.delta > 0 else 1, "units"))
            self.foot = tk.Label(self.root, anchor="w", justify="left", wraplength=730)
            self.foot.pack(fill="x", padx=6)
            low = tk.Frame(self.root)
            low.pack(fill="x", pady=(0, 2))
            self.status = tk.Label(low, anchor="w")
            self.status.pack(side="left", fill="x", expand=True, padx=6)
            self.win.resizable(True, True)
            self.win.minsize(420, 220)
            self.root.bind("<Configure>", lambda ev: self.foot.config(
                wraplength=max(200, self.root.winfo_width() - 20)))
            if self.win_dark:               # no OS frame: resize by grip, right edge or bottom edge
                win = sys.platform == "win32"
                grip = tk.Label(low, text="\u25e2", font=("TkDefaultFont", 14),
                                cursor="size_nw_se" if win else "bottom_right_corner")
                grip.pack(side="right")
                right = tk.Frame(self.root, width=5, cursor="size_we" if win else "right_side")
                right.place(relx=1.0, rely=0, relheight=1.0, anchor="ne")
                bottom = tk.Frame(self.root, height=5, cursor="size_ns" if win else "bottom_side")
                bottom.place(relx=0, rely=1.0, relwidth=1.0, anchor="sw")
                for w, mode in ((grip, "xy"), (right, "x"), (bottom, "y")):
                    w.bind("<Button-1>", self.size_start)
                    w.bind("<B1-Motion>", lambda ev, m=mode: self.size_move(ev, m))
            self.sig = self.tabsig = None
            self.sel = self.cur
        self.win.deiconify()
        self.win.lift()
        self.sig = self.tabsig = None
        self.refresh()

    def drag_start(self, ev):
        self._d = (ev.x_root - self.win.winfo_x(), ev.y_root - self.win.winfo_y())

    def drag_move(self, ev):
        self.win.geometry("+%d+%d" % (ev.x_root - self._d[0], ev.y_root - self._d[1]))

    def size_start(self, ev):
        self._s = (ev.x_root, ev.y_root, self.win.winfo_width(), self.win.winfo_height())

    def size_move(self, ev, mode="xy"):
        x, y, w, h = self._s
        nw = max(420, w + ev.x_root - x) if "x" in mode else w
        nh = max(220, h + ev.y_root - y) if "y" in mode else h
        self.win.geometry("%dx%d" % (nw, nh))

    def skin(self, w):
        """Apply EDMC's current theme to w and all frames below it."""
        theme.update(w)
        for c in w.winfo_children():
            if isinstance(c, (tk.Frame, tk.Canvas)):   # the table sits inside the canvas
                self.skin(c)

    def refresh(self):
        e = self.engine
        if self.label is not None:
            self.label.config(text=self.summary_text())
        if e is None or self.win is None or not self.win.winfo_exists():
            return
        sites = [s for s in e.sites.values()
                 if not s.hidden and (s.pinned or not s.complete)]
        ids = [s.market_id for s in sites]
        if self.sel not in ids:
            self.sel = self.cur if self.cur in ids else (ids[0] if ids else None)
        site = e.sites.get(self.sel)
        # tab bar
        tabsig = (tuple((s.market_id, s.title) for s in sites), self.sel)
        if tabsig != self.tabsig:
            self.tabsig = tabsig
            for c in self.tabbar.winfo_children():
                c.destroy()
            for s in sites:
                tk.Button(self.tabbar, text=s.title, padx=6, pady=0,
                          relief="sunken" if s.market_id == self.sel else "raised",
                          command=lambda m=s.market_id: self.select(m)).pack(side="left", padx=(0, 3))
            tk.Button(self.tabbar, text="show all" if self.only_needed else "needed only",
                      padx=6, pady=0, command=self.toggle).pack(side="right")
            self.skin(self.tabbar)
        loc = e.loc
        self.status.config(text="%s%s   |   hold %s t" % (
            loc["system"] or "?",
            ("  -  docked at " + loc["station"]) if loc["docked"] else "",
            et.fmt(sum(e.hold.values()))))
        if site is None:
            sig = "none"
            if sig != self.sig:
                self.sig = sig
                self.head.config(text="No construction sites yet - dock at one and it will appear here.")
                self.foot.config(text="")
                self.clear_table()
            self.skin(self.root)
            return
        rows = e.rows(site)
        sm = e.summary(site, rows)
        state = ("COMPLETE" if site.complete else "FAILED" if site.failed
                 else "%.2f%%" % (site.progress * 100))
        head = "%s  -  %s  -  %s" % (et.short_name(site.name) or site.market_id, site.system, state)
        foot = ("Remaining %s t | hold covers %s t | still to source %s t = %d load(s) of %s t | "
                "buy here %s t" % (et.fmt(sm["remaining"]), et.fmt(sm["remaining"] - sm["tobuy"]),
                                   et.fmt(sm["tobuy"]), sm["loads"],
                                   et.fmt(e.cfg["cargo_capacity"]), et.fmt(sm["buy_here"])))
        shown = [r for r in rows if not (self.only_needed and r["remaining"] == 0)]
        sig = (head, foot, self.only_needed, self.dark(),
               tuple((r["name"], r["required"], r["provided"], r["hold"], r["tobuy"],
                      r["stock"], r["price"], r["tag"]) for r in shown))
        if sig == self.sig:
            return
        self.sig = sig
        self.head.config(text=head)
        self.foot.config(text=foot)
        self.clear_table()
        dk = self.dark()
        colours = {"avail": ("#1e6b1e", "white") if dk else ("#c8f7c5", "black"),
                   "covered": ("#1f4a80", "white") if dk else ("#d6e8ff", "black"),
                   "done": (None, "grey50")}
        for c, (name, anchor, width) in enumerate(self.COLS):
            tk.Label(self.table, text=name, anchor=anchor, width=width,
                     font=("TkDefaultFont", 9, "bold")).grid(row=0, column=c, sticky="ew")
        for i, r in enumerate(shown, 1):
            vals = (r["name"], et.fmt(r["required"]), et.fmt(r["provided"]),
                    et.fmt(r["remaining"]), et.fmt(r["hold"]) if r["hold"] else "",
                    et.fmt(r["tobuy"]), et.fmt(r["stock"]), et.fmt(r["price"]))
            bg, fg = colours.get(r["tag"], (None, None))
            for c, v in enumerate(vals):
                kw = {}
                if bg:
                    kw["background"] = bg
                if fg:
                    kw["foreground"] = fg
                tk.Label(self.table, text=v, anchor=self.COLS[c][1], width=self.COLS[c][2],
                         **kw).grid(row=i, column=c, sticky="ew")
        self.skin(self.root)
        self.win.configure(background=self.root["background"])
        self.canvas.configure(background=self.root["background"])

    def clear_table(self):
        for c in self.table.winfo_children():
            c.destroy()

    def select(self, mid):
        self.sel = mid
        self.sig = None
        self.refresh()

    def toggle(self):
        self.only_needed = not self.only_needed
        self.tabsig = self.sig = None
        self.refresh()


P = Plugin()


# ---- EDMC hooks ------------------------------------------------------------
def plugin_start3(plugin_dir):
    return PLUGIN_NAME


def plugin_stop():
    if P.win is not None:
        try:
            P.win.destroy()
        except Exception:
            pass


def plugin_app(parent):
    return P.make_row(parent)


def journal_entry(cmdr, is_beta, system, station, entry, state):
    try:
        P.feed(entry)
    except Exception:
        logger.exception("ConTracker journal_entry failed")


def plugin_prefs(parent, cmdr, is_beta):
    P.v_cap = tk.StringVar(value=str(config.get_int(CAP_KEY, default=et.DEFAULTS["cargo_capacity"])))
    P.v_auto = tk.IntVar(value=config.get_int(AUTO_KEY, default=1))
    f = nb.Frame(parent)
    f.columnconfigure(1, weight=1)
    nb.Label(f, text="Construction Tracker v" + __version__).grid(row=0, column=0, columnspan=2, sticky="w")
    nb.Checkbutton(f, text="Pop out the window when docking at a construction site",
                   variable=P.v_auto).grid(row=1, column=0, columnspan=2, sticky="w")
    nb.Label(f, text="Cargo per load (t)").grid(row=2, column=0, sticky="w")
    nb.Entry(f, textvariable=P.v_cap, width=8).grid(row=2, column=1, sticky="w")
    return f


def prefs_changed(cmdr, is_beta):
    try:
        cap = max(1, int(P.v_cap.get()))
        config.set(CAP_KEY, cap)
        if P.engine:
            P.engine.cfg["cargo_capacity"] = cap
    except ValueError:
        pass
    config.set(AUTO_KEY, int(P.v_auto.get()))
    P.refresh()
