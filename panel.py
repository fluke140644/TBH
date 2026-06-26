#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# =============================================================================
#  panel.py -- Trainer (GUI) -- SINGLE WINDOW, NO CONSOLE
#
#  Flow (abonelik/lisans sistemi KALDIRILDI — acilista direkt calisir):
#    1) Find game PID (Task Bar Hero)
#    2) Encrypted agent (hooks/agent.enc) decrypted IN MEMORY and injected
#       (falls back to plain src/agent.js for development)
#    3) Live control via rpc.exports: godmode/damage/speed/stage/boss/item spawn
#
#  Artik UUID / Firebase / trial / premium-kapi YOK. Tum ozellikler herkese acik.
#
#  Run (dev):  pythonw panel.py   (no console)  |  python panel.py (with log)
#  Build:      build.py (generate agent.enc) + build_panel.bat (PyInstaller, no console)
# =============================================================================
import os
import sys
import json
import threading

import tkinter as tk
from tkinter import ttk

import frida
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

# --- Settings ----------------------------------------------------------------
VERSION    = "2.0.0"
GAME_MATCH = "taskbar"

# Pencere / header basligi
WIN_TITLE  = "Trainer"
HDR_NAME   = "TRAINER"

# AES-256 key (SAME as build.py; XOR-masked)
_MASK   = bytes.fromhex("b0ad60d78313efa4bf1a8f172c526a832196e51fd40e212d66524ffe686426c3")
_MASKED = bytes.fromhex("6a613bcf906f59c1473922706a1f8ae0658912b612b17c67ef15093d1a6532ad")
KEY = bytes(a ^ b for a, b in zip(_MASK, _MASKED))

# ── Color Palette ─────────────────────────────────────────────────────────────
C = {
    "bg":          "#0a0a0f",
    "bg2":         "#0f0f1a",
    "bg3":         "#161625",
    "card":        "#111120",
    "card_border": "#1e1e32",
    "tab_active":  "#13132a",
    "accent":      "#7c5cff",
    "accent2":     "#a87cff",
    "accent_dim":  "#3d2d88",
    "text":        "#e0e0ee",
    "text2":       "#9090aa",
    "text3":       "#52526a",
    "green":       "#39d353",
    "orange":      "#f0a030",
    "red":         "#ff4466",
    "yellow":      "#f0c030",
    "sep":         "#1e1e32",
}

# Grade colours
GRADE_CLR = {
    "COMMON":    "#888899",
    "UNCOMMON":  "#4ec94e",
    "RARE":      "#4a9eff",
    "LEGENDARY": "#ffaa00",
    "IMMORTAL":  "#ff6644",
    "ARCANA":    "#c070ff",
    "BEYOND":    "#ff44aa",
    "CELESTIAL": "#44ddff",
    "DIVINE":    "#ffe044",
    "COSMIC":    "#ff4466",
}

# Item type icons
TYPE_ICON = {
    "GEAR":     "⚔",
}


def resource_path(rel: str) -> str:
    """PyInstaller/plain python -- finds the ACTUAL path containing the file."""
    bases = []
    mp = getattr(sys, "_MEIPASS", None)
    if mp:
        bases.append(mp)
    bases.append(os.path.dirname(os.path.abspath(__file__)))
    bases.append(os.path.dirname(os.path.abspath(sys.argv[0])))
    bases.append(os.getcwd())
    for b in bases:
        cand = os.path.join(b, rel)
        if os.path.exists(cand):
            return cand
    return os.path.join(bases[0], rel)


# --- Agent Source ------------------------------------------------------------
def load_agent_source() -> str:
    """Loads encrypted hooks/agent.enc first, falls back to plain src/agent.js."""
    enc = resource_path(os.path.join("hooks", "agent.enc"))
    if os.path.isfile(enc):
        blob = open(enc, "rb").read()
        return AESGCM(KEY).decrypt(blob[:12], blob[12:], None).decode("utf-8")
    plain = resource_path(os.path.join("src", "agent.js"))
    return open(plain, "r", encoding="utf-8").read()


def find_game_pid():
    dev = frida.get_local_device()
    for p in dev.enumerate_processes():
        if GAME_MATCH in p.name.lower().replace(" ", ""):
            return p.pid, p.name
    return None, None


def load_items():
    try:
        with open(resource_path(os.path.join("data", "items.json")), encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []


# =============================================================================
class Panel(tk.Tk):

    # Window dimensions
    WIN_W = 860
    WIN_H = 800

    def __init__(self):
        super().__init__()
        self.title(f"{WIN_TITLE} v{VERSION}")
        self.geometry(f"{self.WIN_W}x{self.WIN_H}")
        self.resizable(False, False)
        self.configure(bg=C["bg"])

        self._apply_styles()

        # App state
        self.session = None
        self.script  = None
        self.api     = None
        self.items   = load_items()
        self._filtered   = []

        self._build_ui()
        threading.Thread(target=self._startup, daemon=True).start()

    # ── ttk Styles ────────────────────────────────────────────────────────────
    def _apply_styles(self):
        style = ttk.Style(self)
        style.theme_use("clam")

        style.configure(".",
            background=C["bg"],
            foreground=C["text"],
            fieldbackground=C["bg3"],
            troughcolor=C["bg3"],
            bordercolor=C["card_border"],
            darkcolor=C["bg2"],
            lightcolor=C["bg2"],
            selectbackground=C["accent"],
            selectforeground="#fff",
            font=("Segoe UI", 9),
        )
        style.configure("TButton",
            background=C["bg3"],
            foreground=C["text2"],
            bordercolor=C["card_border"],
            relief="flat",
            padding=(10, 5),
        )
        style.map("TButton",
            background=[("active", C["accent_dim"]), ("pressed", C["accent"])],
            foreground=[("active", "#fff")],
        )
        style.configure("Accent.TButton",
            background=C["accent"],
            foreground="#fff",
            bordercolor=C["accent"],
            relief="flat",
            padding=(12, 6),
            font=("Segoe UI", 9, "bold"),
        )
        style.map("Accent.TButton",
            background=[("active", C["accent2"]), ("pressed", "#5a3dcc")],
        )
        style.configure("Small.TButton",
            background=C["bg3"],
            foreground=C["text2"],
            bordercolor=C["card_border"],
            relief="flat",
            padding=(6, 3),
            font=("Segoe UI", 8),
        )
        style.map("Small.TButton",
            background=[("active", C["accent_dim"])],
            foreground=[("active", "#fff")],
        )
        style.configure("TCheckbutton",
            background=C["bg"],
            foreground=C["text"],
            font=("Segoe UI", 9),
        )
        style.map("TCheckbutton",
            background=[("active", C["bg"])],
            indicatorcolor=[("selected", C["accent"]), ("active", C["bg3"])],
        )
        style.configure("Card.TCheckbutton",
            background=C["card"],
            foreground=C["text"],
            font=("Segoe UI", 9),
        )
        style.map("Card.TCheckbutton",
            background=[("active", C["card"])],
            indicatorcolor=[("selected", C["accent"]), ("active", C["bg3"])],
        )
        style.configure("TEntry",
            fieldbackground=C["bg3"],
            foreground=C["text"],
            insertcolor=C["accent2"],
            bordercolor=C["card_border"],
            relief="flat",
            padding=(6, 4),
        )
        style.map("TEntry",
            bordercolor=[("focus", C["accent"])],
        )
        style.configure("TScale",
            background=C["bg"],
            troughcolor=C["bg3"],
        )
        style.configure("Treeview",
            background=C["bg3"],
            foreground=C["text"],
            fieldbackground=C["bg3"],
            rowheight=25,
            bordercolor=C["card_border"],
            relief="flat",
            font=("Segoe UI", 9),
        )
        style.configure("Treeview.Heading",
            background=C["bg2"],
            foreground=C["text3"],
            bordercolor=C["card_border"],
            relief="flat",
            font=("Segoe UI", 8, "bold"),
        )
        style.map("Treeview",
            background=[("selected", C["accent"])],
            foreground=[("selected", "#fff")],
        )
        style.configure("TScrollbar",
            background=C["bg3"],
            troughcolor=C["bg2"],
            bordercolor=C["card_border"],
            arrowcolor=C["text3"],
            relief="flat",
            width=10,
        )
        style.map("TScrollbar",
            background=[("active", C["accent_dim"])],
        )
        # Tab styles (custom, drawn manually -- see _build_tabs)
        style.configure("TSeparator", background=C["sep"])

    # ── Background flow ───────────────────────────────────────────────────────
    def _ui(self, fn, *a):
        self.after(0, lambda: fn(*a))

    def _startup(self):
        # Abonelik/lisans kontrolu KALDIRILDI — direkt oyuna baglan.
        self._ui(self.set_status, "Searching for game...", C["orange"])
        self._connect()

    def _connect(self):
        pid, name = find_game_pid()
        if pid is None:
            self._ui(self.set_status, "Game not found — launch it and click 'Retry'", C["red"])
            self._ui(self.log, "No process containing 'taskbar' found. Launch the game and reach the MAIN SCREEN.")
            return
        try:
            self.session = frida.attach(pid)
            self.script  = self.session.create_script(load_agent_source())
            self.script.on("message", self._on_message)
            self.script.load()
            self.api = self.script.exports_sync
            self._ui(self.set_status, f"Attached: {name} (PID {pid})", C["green"])
            self._ui(self.log, "Agent loaded: " + str(self.api.ping()))
            self._ui(self._enable_controls)
            self._ui(self.push_initial)
        except Exception as e:
            self._ui(self.set_status, "Connection error", C["red"])
            self._ui(self.log, "ERROR: " + str(e))

    def retry(self):
        self._full_shutdown()  # Prevent JS-ERROR: already replaced this function
        self.set_status("Retrying...", C["orange"])
        threading.Thread(target=self._startup, daemon=True).start()

    def _full_shutdown(self):
        if self.api:
            for fn, *args in [
                ("set_godmode",    False),
                ("set_damage_mult", 1.0),
                ("set_game_speed",  1.0),
                ("set_stage_clear", False),
                ("set_kill_boss",   False),
            ]:
                try: getattr(self.api, fn)(*args)
                except Exception: pass
            self.api = None
        if self.script:
            try: self.script.unload()
            except Exception: pass
            self.script = None
        if self.session:
            try: self.session.detach()
            except Exception: pass
            self.session = None

    def push_initial(self):
        # Tum ozellikler herkese acik; baslangic degerleri push edilir.
        try:
            self.api.set_damage_mult(float(self.dmg_var.get()))
            self.api.set_godmode(bool(self.god_var.get()))
            self.api.set_game_speed(float(self.spd_var.get()))
        except Exception as e:
            self.log("init push error: " + str(e))

    def _on_message(self, message, data):
        t = message.get("type")
        if t in ("send", "log"):
            self._ui(self.log, str(message.get("payload")))
        elif t == "error":
            self._ui(self.log, "JS-ERROR: " + str(message.get("description")))

    def _call(self, fnname, *a):
        if not self.api:
            self.log("Agent not connected.")
            return
        try:
            getattr(self.api, fnname)(*a)
        except Exception as e:
            self.log(f"rpc error [{fnname}]: {e}")

    def _call_log(self, fnname, *a):
        if not self.api:
            self.log("Agent not connected."); return
        try:
            result = getattr(self.api, fnname)(*a)
            self.log(str(result))
        except Exception as e:
            self.log(f"rpc error [{fnname}]: {e}")

    # ── UI Builder ────────────────────────────────────────────────────────────
    def _build_ui(self):
        self.ctrls = []

        # ── HEADER ────────────────────────────────────────────────────────────
        self._build_header()

        # ── STATUS BAR ────────────────────────────────────────────────────────
        self._build_status_bar()

        # ── TAB BAR ───────────────────────────────────────────────────────────
        self._build_tab_bar()

        # ── TAB CONTENT PAGES ─────────────────────────────────────────────────
        self._page_container = tk.Frame(self, bg=C["bg"])
        self._page_container.pack(fill="both", expand=True)

        self._page_cheats = tk.Frame(self._page_container, bg=C["bg"])
        self._page_items  = tk.Frame(self._page_container, bg=C["bg"])

        self._build_cheats_page(self._page_cheats)
        self._build_items_page(self._page_items)

        self._show_tab("cheats")
        self._set_controls("disabled")
        self.refresh_list()

    # ── Header ────────────────────────────────────────────────────────────────
    def _build_header(self):
        hdr = tk.Frame(self, bg=C["bg2"])
        hdr.pack(fill="x")

        left = tk.Frame(hdr, bg=C["bg2"])
        left.pack(side="left", padx=16, pady=10)

        title_row = tk.Frame(left, bg=C["bg2"])
        title_row.pack(anchor="w")

        tk.Label(title_row, text=HDR_NAME, bg=C["bg2"], fg=C["accent"],
                 font=("Segoe UI", 17, "bold")).pack(side="left")

        sub_row = tk.Frame(left, bg=C["bg2"])
        sub_row.pack(anchor="w", pady=(3, 0))
        tk.Label(sub_row, text=f"v{VERSION}",
                 bg=C["bg2"], fg=C["text3"],
                 font=("Segoe UI", 9)).pack(side="left")

        tk.Frame(self, bg=C["accent_dim"], height=1).pack(fill="x")
        tk.Frame(self, bg=C["sep"], height=1).pack(fill="x")

    # ── Status Bar ────────────────────────────────────────────────────────────
    def _build_status_bar(self):
        bar = tk.Frame(self, bg=C["bg2"])
        bar.pack(fill="x")

        inner = tk.Frame(bar, bg=C["bg2"])
        inner.pack(fill="x", padx=14, pady=6)

        self._dot = tk.Label(inner, text="●", bg=C["bg2"], fg=C["orange"],
                             font=("Segoe UI", 10))
        self._dot.pack(side="left", padx=(0, 6))

        self.status = tk.Label(inner, text="starting...",
                               bg=C["bg2"], fg=C["orange"],
                               font=("Segoe UI", 9))
        self.status.pack(side="left")

        ttk.Button(inner, text="↺  Retry",
                   style="Small.TButton",
                   command=self.retry).pack(side="right")

        tk.Frame(self, bg=C["sep"], height=1).pack(fill="x")

    # ── Tab Bar ───────────────────────────────────────────────────────────────
    def _build_tab_bar(self):
        tab_bar = tk.Frame(self, bg=C["bg2"])
        tab_bar.pack(fill="x")

        self._active_tab = tk.StringVar(value="cheats")

        def make_tab(text, key, icon=""):
            wrapper = tk.Frame(tab_bar, bg=C["bg2"])
            wrapper.pack(side="left")
            btn = tk.Button(
                wrapper,
                text=f"  {icon}  {text}  " if icon else f"  {text}  ",
                bg=C["bg2"], fg=C["text3"],
                activebackground=C["tab_active"],
                activeforeground=C["text"],
                font=("Segoe UI", 9),
                relief="flat", bd=0,
                cursor="hand2",
                command=lambda k=key: self._show_tab(k),
            )
            btn.pack(ipady=8)
            # underline bar below each tab button
            underline = tk.Frame(wrapper, bg=C["bg2"], height=2)
            underline.pack(fill="x")
            return btn, underline

        self._tab_btn_cheats, self._tab_ul_cheats = make_tab("CHEATS", "cheats", "⚡")
        self._tab_btn_items,  self._tab_ul_items  = make_tab("ITEM SPAWNER", "items", "📦")

        tk.Frame(self, bg=C["sep"], height=1).pack(fill="x")

    def _show_tab(self, key):
        self._active_tab.set(key)
        # Highlight active tab button + underline
        for k, btn, ul in [
            ("cheats", self._tab_btn_cheats, self._tab_ul_cheats),
            ("items",  self._tab_btn_items,  self._tab_ul_items),
        ]:
            if btn.cget("state") == "disabled":
                continue
            if k == key:
                btn.configure(bg=C["tab_active"], fg=C["accent2"],
                              font=("Segoe UI", 9, "bold"))
                ul.configure(bg=C["accent"])
            else:
                btn.configure(bg=C["bg2"], fg=C["text3"],
                              font=("Segoe UI", 9))
                ul.configure(bg=C["bg2"])
        # Show/hide pages
        if key == "cheats":
            self._page_items.pack_forget()
            self._page_cheats.pack(fill="both", expand=True)
        else:
            self._page_cheats.pack_forget()
            self._page_items.pack(fill="both", expand=True)

    # ── CHEATS PAGE ───────────────────────────────────────────────────────────
    def _build_cheats_page(self, parent):
        # Left column: battle + stage
        left = tk.Frame(parent, bg=C["bg"])
        left.pack(side="left", fill="both", expand=True, padx=(10, 5), pady=10)

        # Right column: log
        right = tk.Frame(parent, bg=C["bg"])
        right.pack(side="right", fill="both", expand=True, padx=(5, 10), pady=10)

        # ── Battle Card ───────────────────────────────────────────────────────
        _, bc = self._card(left, "⚔  BATTLE")

        # God Mode
        self.god_var = tk.IntVar(value=1)
        god_cb = ttk.Checkbutton(bc, text="God Mode   — hero takes no damage",
                                 variable=self.god_var,
                                 style="Card.TCheckbutton",
                                 command=lambda: self._call("set_godmode", bool(self.god_var.get())))
        god_cb.pack(anchor="w", pady=(0, 10))
        self.ctrls.append(god_cb)

        # Damage Multiplier
        dmg_row = tk.Frame(bc, bg=C["card"]); dmg_row.pack(fill="x", pady=(0, 10))
        tk.Label(dmg_row, text="Damage Multiplier", bg=C["card"], fg=C["text2"],
                 font=("Segoe UI", 9), width=18, anchor="w").pack(side="left")
        self.dmg_var = tk.StringVar(value="1000")
        e1 = ttk.Entry(dmg_row, textvariable=self.dmg_var, width=8)
        e1.pack(side="left", padx=(0, 8))
        b1 = ttk.Button(dmg_row, text="Apply",
                        command=lambda: self._call("set_damage_mult", float(self.dmg_var.get())))
        b1.pack(side="left")
        self.ctrls += [e1, b1]

        # Game Speed
        spd_row = tk.Frame(bc, bg=C["card"]); spd_row.pack(fill="x")
        tk.Label(spd_row, text="Game Speed", bg=C["card"], fg=C["text2"],
                 font=("Segoe UI", 9), width=18, anchor="w").pack(side="left")
        self.spd_var = tk.DoubleVar(value=1.0)
        self.spd_lbl = tk.Label(spd_row, text="1.0×", width=5,
                                bg=C["card"], fg=C["accent"],
                                font=("Segoe UI", 10, "bold"))
        self.spd_lbl.pack(side="right")
        sld = ttk.Scale(spd_row, from_=1.0, to=10.0,
                        variable=self.spd_var, command=self._on_speed)
        sld.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.ctrls.append(sld)

        # ── Stage Card ────────────────────────────────────────────────────────
        _, sc = self._card(left, "🗺  STAGE")

        st_row = tk.Frame(sc, bg=C["card"]); st_row.pack(fill="x")
        self.stage_var = tk.IntVar(value=0)
        cb2 = ttk.Checkbutton(st_row, text="Auto-clear  (mob)",
                              variable=self.stage_var,
                              style="Card.TCheckbutton",
                              command=lambda: self._call("set_stage_clear", bool(self.stage_var.get())))
        cb2.pack(side="left")
        self.ctrls.append(cb2)

        self.boss_var = tk.IntVar(value=0)
        self.boss_cb = ttk.Checkbutton(st_row, text="+ Boss",
                              variable=self.boss_var,
                              style="Card.TCheckbutton",
                              command=lambda: self._call("set_kill_boss", bool(self.boss_var.get())))
        self.boss_cb.pack(side="left", padx=(20, 0))
        self.ctrls.append(self.boss_cb)

        tk.Label(st_row, text="  (hit 1 mob first)", bg=C["card"], fg=C["text3"],
                 font=("Segoe UI", 8)).pack(side="left")

        # ── Log Card (right column) ───────────────────────────────────────────
        _, lc = self._card(right, "📋  LOG", expand=True,
                           extra_btn_text="🗑 Clear",
                           extra_btn_cmd=self._clear_log)

        self.logbox = tk.Text(lc, state="disabled",
                              bg=C["bg"], fg="#50d080",
                              font=("Consolas", 8),
                              relief="flat", borderwidth=0,
                              padx=6, pady=4,
                              wrap="word")
        self.logbox.pack(fill="both", expand=True)

        # Color tags for log levels
        self.logbox.tag_configure("ts",    foreground=C["text3"])
        self.logbox.tag_configure("info",  foreground="#50d080")
        self.logbox.tag_configure("warn",  foreground=C["orange"])
        self.logbox.tag_configure("error", foreground=C["red"])
        self.logbox.tag_configure("sys",   foreground=C["accent2"])

    # ── ITEMS PAGE ────────────────────────────────────────────────────────────
    def _build_items_page(self, parent):
        # Content
        self._items_content = tk.Frame(parent, bg=C["bg"])
        self._items_content.pack(fill="both", expand=True, padx=10, pady=10)

        # ── Left sidebar: filters ─────────────────────────────────────────────
        sidebar = tk.Frame(self._items_content, bg=C["bg"], width=200)
        sidebar.pack(side="left", fill="y", padx=(0, 8))

        # Search
        _, sc = self._card(sidebar, "🔍  SEARCH")
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *_: self.refresh_list())
        ttk.Entry(sc, textvariable=self.search_var, width=18).pack(fill="x")

        # NOT: TYPE filtresi kaldirildi — sadece GEAR gosteriliyor (Material yok).
        # TRADE FILTER kaldirildi — sadece UNTRADEABLE gosteriliyor.
        # Ikisi de refresh_list icinde sabit olarak uygulaniyor.

        # Grade filter
        _, gc = self._card(sidebar, "GRADE")
        self._grade_vars = {}
        for grade, clr in GRADE_CLR.items():
            v = tk.IntVar(value=1)
            self._grade_vars[grade] = v
            row = tk.Frame(gc, bg=C["card"]); row.pack(anchor="w", pady=1)
            tk.Label(row, text="●", bg=C["card"], fg=clr,
                     font=("Segoe UI", 9)).pack(side="left")
            cb = ttk.Checkbutton(row,
                                 text=f" {grade}",
                                 variable=v,
                                 style="Card.TCheckbutton",
                                 command=self.refresh_list)
            cb.pack(side="left")

        # ── Right: item list + spawn ───────────────────────────────────────────
        main_area = tk.Frame(self._items_content, bg=C["bg"])
        main_area.pack(side="left", fill="both", expand=True)

        # Counter row
        top_row = tk.Frame(main_area, bg=C["bg"])
        top_row.pack(fill="x", pady=(0, 6))
        self.spawner_count_var = tk.StringVar(value="")
        tk.Label(top_row, textvariable=self.spawner_count_var,
                 bg=C["bg"], fg=C["text3"],
                 font=("Segoe UI", 8)).pack(side="right")

        # Treeview
        tv_frame = tk.Frame(main_area, bg=C["bg3"],
                            highlightbackground=C["card_border"],
                            highlightthickness=1)
        tv_frame.pack(fill="both", expand=True)

        self.tree = ttk.Treeview(tv_frame,
                                 columns=("id", "name", "grade", "type"),
                                 show="headings",
                                 selectmode="browse")
        self.tree.heading("id",    text="ID",    anchor="w")
        self.tree.heading("name",  text="NAME",  anchor="w")
        self.tree.heading("grade", text="GRADE", anchor="w")
        self.tree.heading("type",  text="TYPE",  anchor="w")
        self.tree.column("id",    width=70,  minwidth=60,  stretch=False)
        self.tree.column("name",  width=310, minwidth=140, stretch=True)
        self.tree.column("grade", width=90,  minwidth=70,  stretch=False)
        self.tree.column("type",  width=80,  minwidth=60,  stretch=False)

        # Scrollbar setup
        tv_sb = ttk.Scrollbar(tv_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=tv_sb.set)

        self.tree.pack(side="left", fill="both", expand=True)
        tv_sb.pack(side="right", fill="y")

        self.tree.bind("<<TreeviewSelect>>", self._on_pick)

        # Satir renklendirme: her item kendi GRADE rengiyle (rarity) gosterilir
        # + cok hafif zebra serit (okunabilirlik). grade=foreground, stripe=background.
        for _g, _clr in GRADE_CLR.items():
            self.tree.tag_configure(_g, foreground=_clr)
        self.tree.tag_configure("evenrow", background=C["bg3"])
        self.tree.tag_configure("oddrow",  background=C["bg2"])

        # Spawn box
        _, sp_frame = self._card(main_area, "SPAWN")
        self.item_var = tk.StringVar()
        ei = ttk.Entry(sp_frame, textvariable=self.item_var, width=12)
        ei.pack(side="left", padx=(0, 8))
        b_nat = ttk.Button(sp_frame, text="  ▶  Spawn  ",
                           style="Accent.TButton",
                           command=self._do_spawn)
        b_nat.pack(side="left")

        self.spawn_result = tk.Label(sp_frame, text="",
                                     bg=C["bg"], fg=C["green"],
                                     font=("Segoe UI", 8))
        self.spawn_result.pack(side="left", padx=(12, 0))
        self.ctrls += [ei, b_nat]

        # Add spawn entry to controls too
        self.ctrls.append(ei)

    def _do_spawn(self):
        try:
            item_id = int(self.item_var.get() or 0)
        except ValueError:
            self.spawn_result.configure(text="Invalid ID", fg=C["red"])
            return
        if item_id <= 0:
            self.spawn_result.configure(text="Select an item first", fg=C["orange"])
            self.after(2000, lambda: self.spawn_result.configure(text=""))
            return
        self._call_log("spawn_native", item_id)
        self.spawn_result.configure(text=f"✓ Spawned ID {item_id}", fg=C["green"])
        self.after(2500, lambda: self.spawn_result.configure(text=""))

    # ── Card helper ───────────────────────────────────────────────────────────
    def _card(self, parent, title, expand=False, extra_btn_text=None, extra_btn_cmd=None):
        outer = tk.Frame(parent, bg=C["bg"])
        outer.pack(fill="x", pady=(0, 8))
        if expand:
            outer.pack(fill="both", expand=True, pady=(0, 0))

        card = tk.Frame(outer, bg=C["card"],
                        highlightbackground=C["card_border"],
                        highlightthickness=1, bd=0)
        card.pack(fill="both", expand=expand)

        # Title bar
        tbar = tk.Frame(card, bg=C["bg2"])
        tbar.pack(fill="x")
        tk.Label(tbar, text=title, bg=C["bg2"], fg=C["text2"],
                 font=("Segoe UI", 8, "bold"), padx=10, pady=5).pack(side="left")
        if extra_btn_text and extra_btn_cmd:
            tk.Button(tbar, text=extra_btn_text,
                      bg=C["bg2"], fg=C["text3"],
                      activebackground=C["bg3"], activeforeground=C["text"],
                      font=("Segoe UI", 7), relief="flat", bd=0,
                      cursor="hand2", padx=6, pady=3,
                      command=extra_btn_cmd).pack(side="right", padx=4)
        tk.Frame(card, bg=C["sep"], height=1).pack(fill="x")

        content = tk.Frame(card, bg=C["card"], padx=10, pady=8)
        content.pack(fill="both", expand=expand)
        return card, content

    # ── Canvas / Scroll helpers (kept for compatibility) ──────────────────────
    def _set_controls(self, state):
        for w in self.ctrls:
            try:
                w.configure(state=state)
            except Exception:
                pass

    def _enable_controls(self):
        self._set_controls("normal")

    def _on_speed(self, _=None):
        v = round(self.spd_var.get(), 1)
        self.spd_lbl.config(text=f"{v}x")
        self._call("set_game_speed", float(v))

    # ── Item list ─────────────────────────────────────────────────────────────
    def refresh_list(self):
        q          = self.search_var.get().strip().lower()
        sel_grades = {g for g, v in self._grade_vars.items() if v.get()}

        out = []
        for it in self.items:
            # Sabit filtreler: sadece GEAR + sadece UNTRADEABLE
            if it.get("type") != "GEAR":
                continue
            if it.get("tradeable", False):
                continue
            if it.get("grade") not in sel_grades:
                continue
            if q and q not in it["name"].lower() and q not in str(it["id"]):
                continue
            out.append(it)
            if len(out) >= 400:
                break
        self._filtered = out

        for row in self.tree.get_children():
            self.tree.delete(row)
        for i, it in enumerate(out):
            grade  = it.get("grade", "COMMON")
            typ    = it.get("type", "")
            gtag   = grade if grade in GRADE_CLR else "COMMON"
            stripe = "evenrow" if i % 2 == 0 else "oddrow"
            self.tree.insert("", "end",
                             values=(it["id"], it["name"], grade, typ),
                             tags=(gtag, stripe))

        total = len(self.items)
        self.spawner_count_var.set(f"Showing {len(out)} of {total} items")

    def _on_pick(self, _=None):
        sel = self.tree.selection()
        if sel:
            vals = self.tree.item(sel[0], "values")
            if vals:
                self.item_var.set(str(vals[0]))

    # ── Status & Log helpers ──────────────────────────────────────────────────
    def set_status(self, text, color):
        self.status.config(text=text, fg=color)
        self._dot.config(fg=color)

    def log(self, msg: str, level: str = "info"):
        """Append a timestamped, color-coded line to the log box.

        level: 'info' (green) | 'warn' (orange) | 'error' (red) | 'sys' (purple)
        """
        import datetime as _dt
        ts   = _dt.datetime.now().strftime("%H:%M:%S")
        text = str(msg)

        # Auto-detect level from message content
        low = text.lower()
        if level == "info":
            if "error" in low or "js-error" in low:
                level = "error"
            elif "warn" in low or "⚠" in text:
                level = "warn"
            elif text.startswith("===") or text.startswith("---"):
                level = "sys"

        self.logbox.config(state="normal")
        self.logbox.insert("end", f"[{ts}] ", "ts")
        self.logbox.insert("end", text + "\n", level)
        self.logbox.see("end")
        self.logbox.config(state="disabled")

    def _clear_log(self):
        self.logbox.config(state="normal")
        self.logbox.delete("1.0", "end")
        self.logbox.config(state="disabled")
        self.log("Log cleared.", "sys")


if __name__ == "__main__":
    Panel().mainloop()
