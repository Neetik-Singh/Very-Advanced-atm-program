"""
Neetik's ATM Application — v2.0
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Features: Transaction History, Change PIN, Transfer Money,
          Mini Statement/Receipt, Animated Card Flip, Sound Effects,
          Dark/Light Theme Toggle, PIN Numpad
Requirements: Python 3.8+  (tkinter + sqlite3 are built-in)
Run: python neetik_atm.py
"""

import tkinter as tk
from tkinter import ttk
import sqlite3, random, string, os, math, datetime, platform

try:
    import winsound as _ws
except ImportError:
    _ws = None

# ─────────────────────────────────────────────────────────────
#  SOUND  (cross-platform, best-effort)
# ─────────────────────────────────────────────────────────────
def _beep(kind="click"):
    try:
        if platform.system() == "Windows":
            freq = {"click":800,"success":1200,"error":400,"ding":1000}.get(kind,800)
            _ws.Beep(freq, 80)
        else:
            import subprocess
            # macOS / Linux fallback
            if platform.system() == "Darwin":
                subprocess.Popen(["afplay","/System/Library/Sounds/Tink.aiff"],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            else:
                subprocess.Popen(["paplay","/usr/share/sounds/freedesktop/stereo/button-pressed.oga"],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        pass   # silence any errors – sound is optional

# ─────────────────────────────────────────────────────────────
#  THEME PALETTES
# ─────────────────────────────────────────────────────────────
THEMES = {
    "dark": {
        "bg":        "#0D1117",
        "card":      "#161B22",
        "border":    "#21262D",
        "gold":      "#F0B429",
        "gold_dim":  "#B8860B",
        "text":      "#E6EDF3",
        "sub":       "#8B949E",
        "green":     "#3FB950",
        "red":       "#F85149",
        "blue":      "#58A6FF",
        "btn_hover": "#2D333B",
        "receipt":   "#1C2128",
    },
    "light": {
        "bg":        "#F6F8FA",
        "card":      "#FFFFFF",
        "border":    "#D0D7DE",
        "gold":      "#B5820A",
        "gold_dim":  "#7D5A06",
        "text":      "#1F2328",
        "sub":       "#636C76",
        "green":     "#1A7F37",
        "red":       "#CF222E",
        "blue":      "#0969DA",
        "btn_hover": "#EAF0F6",
        "receipt":   "#F0F3F6",
    },
}

C = dict(THEMES["dark"])   # active palette (mutable)

FONT_TITLE  = ("Helvetica Neue", 26, "bold")
FONT_SUB    = ("Helvetica Neue", 13)
FONT_LABEL  = ("Helvetica Neue", 11)
FONT_INPUT  = ("Courier New",    14)
FONT_CARD   = ("Courier New",    18, "bold")
FONT_BTN    = ("Helvetica Neue", 12, "bold")
FONT_SMALL  = ("Helvetica Neue", 10)
FONT_AMOUNT = ("Helvetica Neue", 30, "bold")
FONT_MONO   = ("Courier New",    11)
FONT_NUM    = ("Helvetica Neue", 16, "bold")

# ─────────────────────────────────────────────────────────────
#  DATABASE
# ─────────────────────────────────────────────────────────────
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "neetik_atm.db")

def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""CREATE TABLE IF NOT EXISTS accounts (
                    card_number TEXT PRIMARY KEY,
                    pin         TEXT NOT NULL,
                    balance     REAL NOT NULL DEFAULT 0.0,
                    name        TEXT NOT NULL)""")
    c.execute("""CREATE TABLE IF NOT EXISTS transactions (
                    id          INTEGER PRIMARY KEY AUTOINCREMENT,
                    card_number TEXT NOT NULL,
                    type        TEXT NOT NULL,
                    amount      REAL NOT NULL,
                    balance     REAL NOT NULL,
                    note        TEXT DEFAULT '',
                    ts          TEXT NOT NULL)""")
    conn.commit(); conn.close()

def generate_card_number():
    conn = sqlite3.connect(DB_PATH); c = conn.cursor()
    while True:
        raw  = "4" + "".join(random.choices(string.digits, k=15))
        card = " ".join([raw[i:i+4] for i in range(0,16,4)])
        c.execute("SELECT 1 FROM accounts WHERE card_number=?", (card,))
        if not c.fetchone():
            conn.close(); return card

def create_account(name, pin):
    card = generate_card_number()
    conn = sqlite3.connect(DB_PATH); c = conn.cursor()
    c.execute("INSERT INTO accounts VALUES (?,?,?,?)", (card, pin, 0.0, name))
    conn.commit(); conn.close()
    return card

def authenticate(card, pin):
    conn = sqlite3.connect(DB_PATH); c = conn.cursor()
    c.execute("SELECT name, balance FROM accounts WHERE card_number=? AND pin=?", (card, pin))
    row = c.fetchone(); conn.close(); return row

def get_balance(card):
    conn = sqlite3.connect(DB_PATH); c = conn.cursor()
    c.execute("SELECT balance FROM accounts WHERE card_number=?", (card,))
    row = c.fetchone(); conn.close()
    return row[0] if row else 0.0

def get_name(card):
    conn = sqlite3.connect(DB_PATH); c = conn.cursor()
    c.execute("SELECT name FROM accounts WHERE card_number=?", (card,))
    row = c.fetchone(); conn.close()
    return row[0] if row else ""

def update_balance(card, amount):
    conn = sqlite3.connect(DB_PATH); c = conn.cursor()
    c.execute("UPDATE accounts SET balance=balance+? WHERE card_number=?", (amount, card))
    conn.commit(); conn.close()

def change_pin(card, new_pin):
    conn = sqlite3.connect(DB_PATH); c = conn.cursor()
    c.execute("UPDATE accounts SET pin=? WHERE card_number=?", (new_pin, card))
    conn.commit(); conn.close()

def log_transaction(card, ttype, amount, balance, note=""):
    ts = datetime.datetime.now().strftime("%d %b %Y  %H:%M")
    conn = sqlite3.connect(DB_PATH); c = conn.cursor()
    c.execute("INSERT INTO transactions (card_number,type,amount,balance,note,ts) VALUES (?,?,?,?,?,?)",
              (card, ttype, amount, balance, note, ts))
    conn.commit(); conn.close()

def get_transactions(card, limit=20):
    conn = sqlite3.connect(DB_PATH); c = conn.cursor()
    c.execute("SELECT type,amount,balance,note,ts FROM transactions WHERE card_number=? ORDER BY id DESC LIMIT ?",
              (card, limit))
    rows = c.fetchall(); conn.close(); return rows

def find_account_by_card(card):
    conn = sqlite3.connect(DB_PATH); c = conn.cursor()
    c.execute("SELECT name FROM accounts WHERE card_number=?", (card,))
    row = c.fetchone(); conn.close()
    return row[0] if row else None

# ─────────────────────────────────────────────────────────────
#  SHARED HELPERS
# ─────────────────────────────────────────────────────────────
def card_bg():  return C["card"]
def app_bg():   return C["bg"]

class StyledEntry(tk.Frame):
    def __init__(self, parent, placeholder="", show="", width=24, **kwargs):
        super().__init__(parent, bg=card_bg())
        self.placeholder = placeholder
        self._show = show
        self.canvas = tk.Canvas(self, height=2, bg=card_bg(), highlightthickness=0)
        self.canvas.pack(fill="x", side="bottom")
        self.entry = tk.Entry(self, font=FONT_INPUT, bg=card_bg(),
                              fg=C["sub"], insertbackground=C["gold"],
                              relief="flat", bd=0, width=width, **kwargs)
        self.entry.pack(fill="x", ipady=6)
        self._draw_line(C["border"])
        self._insert_placeholder()
        self.entry.bind("<FocusIn>",  self._on_focus)
        self.entry.bind("<FocusOut>", self._off_focus)

    def _draw_line(self, color):
        self.canvas.delete("all")
        self.canvas.create_line(0,1,500,1, fill=color, width=2)

    def _insert_placeholder(self):
        self.entry.insert(0, self.placeholder)
        self.entry.config(fg=C["sub"], show="")

    def _on_focus(self, _=None):
        self._draw_line(C["gold"])
        if self.entry.get() == self.placeholder:
            self.entry.delete(0,"end")
            self.entry.config(fg=C["text"], show=self._show)

    def _off_focus(self, _=None):
        self._draw_line(C["border"])
        if not self.entry.get():
            self._insert_placeholder()

    def get(self):
        v = self.entry.get()
        return "" if v == self.placeholder else v

    def clear(self):
        self.entry.delete(0,"end")
        self._insert_placeholder()
        self.entry.config(show="")
        self._draw_line(C["border"])

    def set(self, val):
        self.entry.delete(0,"end")
        self.entry.insert(0, val)
        self.entry.config(fg=C["text"], show=self._show)


class GoldButton(tk.Label):
    def __init__(self, parent, text, command, width=22, style="primary", **kw):
        bg = C["gold"] if style=="primary" else card_bg()
        fg = "#0D1117"  if style=="primary" else C["gold"]
        super().__init__(parent, text=text, font=FONT_BTN, bg=bg, fg=fg,
                         cursor="hand2", relief="flat", bd=0,
                         padx=0, pady=12, width=width, **kw)
        self._bg=bg; self._cmd=command; self._style=style
        self.bind("<Button-1>", self._click)
        self.bind("<Enter>",    self._hi)
        self.bind("<Leave>",    self._lo)

    def _click(self, _=None):
        _beep("click")
        self.config(bg=C["gold_dim"] if self._style=="primary" else C["btn_hover"])
        self.after(110, lambda: self.config(bg=self._bg))
        self._cmd()

    def _hi(self, _=None):
        self.config(bg=C["gold_dim"] if self._style=="primary" else C["btn_hover"])

    def _lo(self, _=None):
        self.config(bg=self._bg)


# ─────────────────────────────────────────────────────────────
#  PIN NUMPAD WIDGET
# ─────────────────────────────────────────────────────────────
class PinNumpad(tk.Frame):
    """A real-ATM style numpad that populates a 4-digit PIN display."""
    def __init__(self, parent, on_complete, **kw):
        super().__init__(parent, bg=card_bg(), **kw)
        self._digits = []
        self._on_complete = on_complete
        self._build()

    def _build(self):
        # dot display
        self._dot_canvas = tk.Canvas(self, width=160, height=36,
                                     bg=card_bg(), highlightthickness=0)
        self._dot_canvas.pack(pady=(0,12))
        self._draw_dots()

        # grid of buttons
        keys = [
            ("7","8","9"),
            ("4","5","6"),
            ("1","2","3"),
            ("C","0","⌫"),
        ]
        for row_keys in keys:
            row = tk.Frame(self, bg=card_bg())
            row.pack(pady=3)
            for k in row_keys:
                self._make_key(row, k)

        # bind physical keyboard — works when any widget in the window is focused
        self._bind_keyboard()

    def _make_key(self, parent, label):
        is_action = label in ("C","⌫")
        fg  = C["red"]  if is_action else C["text"]
        bg  = C["border"]
        btn = tk.Label(parent, text=label, font=FONT_NUM,
                       width=4, pady=10, bg=bg, fg=fg,
                       cursor="hand2", relief="flat")
        btn.pack(side="left", padx=4)
        btn.bind("<Button-1>", lambda e, k=label: self._press(k))
        btn.bind("<Enter>",    lambda e, b=btn: b.config(bg=C["btn_hover"]))
        btn.bind("<Leave>",    lambda e, b=btn: b.config(bg=C["border"]))

    def _press(self, key):
        _beep("click")
        if key == "C":
            self._digits.clear()
        elif key == "⌫":
            if self._digits: self._digits.pop()
        else:
            if len(self._digits) < 4:
                self._digits.append(key)
        self._draw_dots()
        if len(self._digits) == 4:
            self.after(180, lambda: self._on_complete("".join(self._digits)))

    def _draw_dots(self):
        c = self._dot_canvas
        c.delete("all")
        filled = len(self._digits)
        for i in range(4):
            x = 20 + i*40
            color = C["gold"] if i < filled else C["border"]
            c.create_oval(x, 8, x+20, 28, fill=color, outline=color)

    def get_pin(self): return "".join(self._digits)
    def reset(self): self._digits.clear(); self._draw_dots()

    def _bind_keyboard(self):
        """Bind physical numpad and number-row keys to this numpad widget."""
        root = self.winfo_toplevel()
        # digits 0-9 (both top-row and numpad)
        for d in "0123456789":
            root.bind(f"<KeyPress-{d}>",        lambda e, k=d: self._on_key(k), add="+")
            root.bind(f"<KP_{d}>",              lambda e, k=d: self._on_key(k), add="+")
        # backspace / delete
        root.bind("<BackSpace>",  lambda e: self._on_key("⌫"), add="+")
        root.bind("<KP_Delete>",  lambda e: self._on_key("⌫"), add="+")
        root.bind("<Delete>",     lambda e: self._on_key("⌫"), add="+")
        # C / Escape = clear
        root.bind("<Escape>",     lambda e: self._on_key("C"), add="+")
        root.bind("<c>",          lambda e: self._on_key("C"), add="+")

    def _on_key(self, key):
        """Handle a physical key press — only active while this widget exists."""
        try:
            self.winfo_exists()
        except Exception:
            return
        if not self.winfo_ismapped():
            return
        self._press(key)


# ─────────────────────────────────────────────────────────────
#  MAIN APPLICATION
# ─────────────────────────────────────────────────────────────
class ATMApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Neetik's ATM")
        self.geometry("540x740")
        self.resizable(False, False)
        self.configure(bg=C["bg"])
        self.protocol("WM_DELETE_WINDOW", self.destroy)
        self._theme = "dark"
        self._current_frame = None
        self._session_card  = None
        self._session_name  = None
        self.update_idletasks()
        x = (self.winfo_screenwidth()  - 540) // 2
        y = (self.winfo_screenheight() - 740) // 2
        self.geometry(f"540x740+{x}+{y}")
        init_db()
        self._show_frame(WelcomeScreen)

    # ── theme toggle ───────────────────────────
    def toggle_theme(self):
        _beep("click")
        self._theme = "light" if self._theme == "dark" else "dark"
        C.update(THEMES[self._theme])
        # re-render current screen
        if self._session_card:
            self._show_frame(DashboardScreen, direction="none")
        else:
            self._show_frame(WelcomeScreen, direction="none")

    # ── frame management ───────────────────────
    def _show_frame(self, FrameClass, *args, direction="left", **kwargs):
        new_frame = FrameClass(self, *args, **kwargs)
        new_frame.place(x=0, y=0, relwidth=1, relheight=1)
        if self._current_frame is None or direction == "none":
            if self._current_frame:
                self._current_frame.destroy()
            self._current_frame = new_frame
            new_frame.tkraise()
            return
        old_frame = self._current_frame
        self._current_frame = new_frame
        W = 540
        start_x = W if direction == "left" else -W
        new_frame.place(x=start_x, y=0, relwidth=1, relheight=1)
        new_frame.tkraise()
        self._animate_slide(old_frame, new_frame, start_x, direction)

    def _animate_slide(self, old, new, start_x, direction, step=0):
        total = 20
        if step > total:
            old.destroy(); return
        t    = step / total
        ease = 1 - (1-t)**3
        W    = 540
        sign = -1 if direction == "left" else 1
        new.place(x=int(start_x + ease*(-start_x)), y=0, relwidth=1, relheight=1)
        old.place(x=int(ease*sign*W),               y=0, relwidth=1, relheight=1)
        self.after(12, lambda: self._animate_slide(old, new, start_x, direction, step+1))

    # ── navigation helpers ─────────────────────
    def goto_welcome(self):
        self._session_card = self._session_name = None
        self._show_frame(WelcomeScreen, direction="right")

    def goto_new_account(self):   self._show_frame(NewAccountScreen)
    def goto_login(self):         self._show_frame(LoginScreen)

    def goto_dashboard(self, card, name):
        self._session_card = card
        self._session_name = name
        self._show_frame(DashboardScreen)

    def goto_add_money(self):     self._show_frame(AddMoneyScreen)
    def goto_withdraw(self):      self._show_frame(WithdrawScreen)
    def goto_balance(self):       self._show_frame(BalanceScreen)
    def goto_history(self):       self._show_frame(HistoryScreen)
    def goto_transfer(self):      self._show_frame(TransferScreen)
    def goto_change_pin(self):    self._show_frame(ChangePinScreen)

    def goto_thankyou(self, message, receipt=None):
        self._show_frame(ThankYouScreen, message=message, receipt=receipt)


# ─────────────────────────────────────────────────────────────
#  BASE SCREEN
# ─────────────────────────────────────────────────────────────
class BaseScreen(tk.Frame):
    def __init__(self, master):
        super().__init__(master, bg=C["bg"])
        self._build_topbar()

    def _build_topbar(self):
        bar = tk.Frame(self, bg=C["bg"])
        bar.pack(fill="x", padx=32, pady=(24,0))

        dot = tk.Canvas(bar, width=10, height=10, bg=C["bg"], highlightthickness=0)
        dot.create_oval(0,0,10,10, fill=C["gold"], outline="")
        dot.pack(side="left", padx=(0,8), pady=3)
        tk.Label(bar, text="NEETIK'S ATM", font=("Helvetica Neue",11,"bold"),
                 fg=C["gold"], bg=C["bg"]).pack(side="left")

        # theme toggle
        theme_lbl = tk.Label(bar, text="☀" if self.master._theme=="dark" else "🌙",
                             font=("Helvetica Neue",14), fg=C["sub"],
                             bg=C["bg"], cursor="hand2")
        theme_lbl.pack(side="right")
        theme_lbl.bind("<Button-1>", lambda _: self.master.toggle_theme())

    def _divider(self, parent):
        tk.Frame(parent, bg=C["border"], height=1).pack(fill="x", pady=10)

    def _back_btn(self, parent, text, cmd):
        b = tk.Label(parent, text=f"← {text}", font=FONT_LABEL,
                     fg=C["sub"], bg=C["bg"], cursor="hand2")
        b.pack(anchor="w", pady=(0,8))
        b.bind("<Button-1>", lambda _: (_beep("click"), cmd()))

    def _shake(self, widget):
        offsets = [10,-10,8,-8,5,-5,2,-2,0]
        orig = widget.winfo_x()
        def step(i=0):
            if i >= len(offsets): return
            try:
                widget.pack_configure(padx=(36+offsets[i], 36-offsets[i]))
            except Exception:
                pass
            self.after(38, lambda: step(i+1))
        step()


# ─────────────────────────────────────────────────────────────
#  WELCOME SCREEN
# ─────────────────────────────────────────────────────────────
class WelcomeScreen(BaseScreen):
    def __init__(self, master):
        super().__init__(master)
        self._build()

    def _build(self):
        card = tk.Frame(self, bg=C["card"])
        card.pack(fill="both", expand=True, padx=32, pady=20)

        cv = tk.Canvas(card, width=520, height=100, bg=C["card"], highlightthickness=0)
        cv.pack(pady=(30,0))
        self._draw_atm_chip(cv, 260, 50)

        tk.Label(card, text="Welcome to\nNeetik's ATM",
                 font=("Helvetica Neue",30,"bold"),
                 fg=C["text"], bg=C["card"], justify="center").pack(pady=(8,2))
        tk.Label(card, text="Secure  •  Fast  •  Reliable",
                 font=("Helvetica Neue",11), fg=C["gold"], bg=C["card"]).pack()

        self._divider(card)

        tk.Label(card, text="How would you like to proceed?",
                 font=FONT_SUB, fg=C["sub"], bg=C["card"]).pack(pady=(6,16))

        GoldButton(card, "  ✦  Create New Account  ",
                   command=self.master.goto_new_account, style="primary").pack(pady=5)
        GoldButton(card, "  ↩  I Have an Account  ",
                   command=self.master.goto_login, style="secondary").pack(pady=5)

        tk.Label(card, text="Your money. Your control.",
                 font=FONT_SMALL, fg=C["sub"], bg=C["card"]).pack(side="bottom", pady=16)

    def _draw_atm_chip(self, cv, cx, cy):
        cv.create_rectangle(cx-68,cy-36,cx+68,cy+36, outline=C["gold"], width=2, fill=C["bg"])
        for y in [-18,0,18]:
            cv.create_line(cx-68,cy+y,cx+68,cy+y, fill=C["gold"], width=1, dash=(3,4))
        for x in [-34,-11,11,34]:
            cv.create_line(cx+x,cy-36,cx+x,cy+36, fill=C["gold"], width=1, dash=(3,4))


# ─────────────────────────────────────────────────────────────
#  NEW ACCOUNT
# ─────────────────────────────────────────────────────────────
class NewAccountScreen(BaseScreen):
    def __init__(self, master):
        super().__init__(master)
        self._step=0; self._name=""; self._pin=""; self._card_number=""
        self._build()

    def _build(self):
        self._outer = tk.Frame(self, bg=C["bg"])
        self._outer.pack(fill="both", expand=True, padx=32, pady=12)
        self._back_btn(self._outer, "Back", self.master.goto_welcome)
        self._panel = tk.Frame(self._outer, bg=C["card"])
        self._panel.pack(fill="both", expand=True)
        self._render()

    def _render(self):
        for w in self._panel.winfo_children(): w.destroy()
        [self._step0, self._step1, self._step2][self._step]()

    def _step0(self):
        p = self._panel
        tk.Label(p, text="Create Account", font=FONT_TITLE,
                 fg=C["text"], bg=C["card"]).pack(pady=(32,2))
        tk.Label(p, text="Step 1 of 2  •  Your Name", font=FONT_SMALL,
                 fg=C["gold"], bg=C["card"]).pack()
        self._divider(p)
        tk.Label(p, text="Enter your full name", font=FONT_SUB,
                 fg=C["sub"], bg=C["card"]).pack(pady=(12,6))
        self._ne = StyledEntry(p, placeholder="Full Name")
        self._ne.pack(padx=36, fill="x", pady=4)
        GoldButton(p, "Continue →", command=self._s0_next).pack(pady=22)

    def _s0_next(self):
        n = self._ne.get().strip()
        if len(n) < 2: self._shake(self._ne); return
        self._name = n; self._step = 1
        self._fade(self._render)

    def _step1(self):
        p = self._panel
        tk.Label(p, text="Set Your PIN", font=FONT_TITLE,
                 fg=C["text"], bg=C["card"]).pack(pady=(28,2))
        tk.Label(p, text="Step 2 of 2  •  Security PIN", font=FONT_SMALL,
                 fg=C["gold"], bg=C["card"]).pack()
        self._divider(p)
        tk.Label(p, text=f"Hi {self._name}! Enter a 4-digit PIN below",
                 font=FONT_SUB, fg=C["sub"], bg=C["card"]).pack(pady=(8,12))

        self._err1 = tk.Label(p, text="", font=FONT_SMALL, fg=C["red"], bg=C["card"])
        self._err1.pack()

        self._numpad = PinNumpad(p, on_complete=self._s1_next)
        self._numpad.pack(pady=4)

    def _s1_next(self, pin):
        self._pin = pin; self._step = 2
        self._card_number = create_account(self._name, self._pin)
        _beep("success")
        self._fade(self._render)

    def _step2(self):
        p = self._panel
        cv = tk.Canvas(p, width=64,height=64, bg=C["card"], highlightthickness=0)
        cv.pack(pady=(28,0))
        cv.create_oval(4,4,60,60, fill=C["green"], outline="")
        cv.create_text(32,32, text="✓", fill="white", font=("Helvetica Neue",26,"bold"))

        tk.Label(p, text="Account Created!", font=FONT_TITLE,
                 fg=C["text"], bg=C["card"]).pack(pady=(6,2))
        tk.Label(p, text="Save your card number safely", font=FONT_SUB,
                 fg=C["sub"], bg=C["card"]).pack()
        self._divider(p)

        tk.Label(p, text="YOUR CARD NUMBER", font=("Helvetica Neue",9,"bold"),
                 fg=C["sub"], bg=C["card"]).pack()

        cc = tk.Canvas(p, width=380, height=80, bg=C["card"], highlightthickness=0)
        cc.pack(pady=6)
        cc.create_rectangle(0,0,380,80, fill=C["receipt"], outline=C["border"])
        cc.create_rectangle(14,14,42,34, fill=C["gold_dim"], outline=C["gold"])
        cc.create_line(28,14,28,34, fill=C["gold"], width=1)
        cc.create_line(14,24,42,24, fill=C["gold"], width=1)
        spaced = "  ".join(self._card_number.split())
        cc.create_text(190, 56, text=spaced, font=("Courier New",16,"bold"),
                       fill=C["gold"], anchor="center")
        cc.create_text(366,12, text="NEETIK", font=("Helvetica Neue",8,"bold"),
                       fill=C["sub"], anchor="ne")

        ro = tk.Entry(p, font=("Courier New",12), fg=C["gold"], bg=C["receipt"],
                      relief="flat", bd=0, width=22, justify="center",
                      readonlybackground=C["receipt"], state="normal")
        ro.insert(0, self._card_number); ro.config(state="readonly")
        ro.pack(ipady=5, pady=2)
        tk.Label(p, text="Click to select & copy", font=FONT_SMALL,
                 fg=C["sub"], bg=C["card"]).pack()

        GoldButton(p, "Proceed to Login →",
                   command=self.master.goto_login).pack(pady=18)

    def _fade(self, cb):
        self.after(40, cb)


# ─────────────────────────────────────────────────────────────
#  LOGIN SCREEN
# ─────────────────────────────────────────────────────────────
class LoginScreen(BaseScreen):
    def __init__(self, master):
        super().__init__(master)
        self._attempts = 0
        self._build()

    def _build(self):
        outer = tk.Frame(self, bg=C["bg"])
        outer.pack(fill="both", expand=True, padx=32, pady=12)
        self._back_btn(outer, "Back", self.master.goto_welcome)

        card = tk.Frame(outer, bg=C["card"])
        card.pack(fill="both", expand=True)

        lk = tk.Canvas(card, width=52, height=56, bg=C["card"], highlightthickness=0)
        lk.pack(pady=(30,0))
        lk.create_arc(10,4,42,32, start=0, extent=180, outline=C["gold"], width=3, fill="")
        lk.create_rectangle(6,26,46,52, fill=C["gold"], outline="")
        lk.create_oval(20,32,32,44, fill=C["card"], outline="")
        lk.create_rectangle(24,40,28,48, fill=C["card"], outline="")

        tk.Label(card, text="Sign In", font=FONT_TITLE,
                 fg=C["text"], bg=C["card"]).pack(pady=(6,2))
        tk.Label(card, text="Enter your card number, then PIN",
                 font=FONT_SUB, fg=C["sub"], bg=C["card"]).pack()
        self._divider(card)

        tk.Label(card, text="CARD NUMBER", font=("Helvetica Neue",9,"bold"),
                 fg=C["sub"], bg=C["card"]).pack(anchor="w", padx=40)
        self._card_entry = StyledEntry(card, placeholder="XXXX XXXX XXXX XXXX")
        self._card_entry.pack(padx=36, fill="x", pady=3)

        tk.Label(card, text="PIN", font=("Helvetica Neue",9,"bold"),
                 fg=C["sub"], bg=C["card"]).pack(anchor="w", padx=40, pady=(10,0))

        self._numpad = PinNumpad(card, on_complete=self._login)
        self._numpad.pack(pady=6)

        self._err = tk.Label(card, text="", font=FONT_SMALL, fg=C["red"], bg=C["card"])
        self._err.pack()

    def _login(self, pin):
        card = self._card_entry.get().strip()
        if not card:
            self._numpad.reset()
            self._err.config(text="Please enter your card number first.")
            return
        result = authenticate(card, pin)
        if result:
            name, _ = result
            _beep("success")
            self._err.config(text="", fg=C["green"])
            self.after(200, lambda: self.master.goto_dashboard(card, name))
        else:
            _beep("error")
            self._attempts += 1
            self._numpad.reset()
            msg = (f"Invalid card or PIN. (Attempt {self._attempts}/3)"
                   if self._attempts < 3 else "Too many failed attempts.")
            self._err.config(text=msg, fg=C["red"])


# ─────────────────────────────────────────────────────────────
#  DASHBOARD  (with animated card flip)
# ─────────────────────────────────────────────────────────────
class DashboardScreen(BaseScreen):
    def __init__(self, master):
        super().__init__(master)
        self._card_no = master._session_card
        self._name    = master._session_name
        self._flipped = False
        self._build()

    def _build(self):
        outer = tk.Frame(self, bg=C["bg"])
        outer.pack(fill="both", expand=True, padx=32, pady=10)

        # greeting row
        gr = tk.Frame(outer, bg=C["bg"])
        gr.pack(fill="x", pady=(0,10))
        tk.Label(gr, text=f"Hello, {self._name} 👋",
                 font=("Helvetica Neue",18,"bold"),
                 fg=C["text"], bg=C["bg"]).pack(anchor="w")
        tk.Label(gr, text="What would you like to do today?",
                 font=FONT_SUB, fg=C["sub"], bg=C["bg"]).pack(anchor="w")

        # ── animated flip card ──────────────────
        self._flip_canvas = tk.Canvas(outer, width=476, height=110,
                                      bg=C["bg"], highlightthickness=0)
        self._flip_canvas.pack(pady=(0,8))
        self._flip_canvas.bind("<Button-1>", lambda _: self._do_flip())
        hint = tk.Label(outer, text="↺  Tap card to flip",
                        font=FONT_SMALL, fg=C["sub"], bg=C["bg"])
        hint.pack()
        self._draw_card_front()

        self._divider(outer)

        # ── action grid ────────────────────────
        actions = [
            ("➕", "Add Money",       self.master.goto_add_money,  C["green"]),
            ("➖", "Withdraw",         self.master.goto_withdraw,   C["red"]),
            ("👁", "Check Balance",    self.master.goto_balance,    C["blue"]),
            ("↗", "Transfer Money",   self.master.goto_transfer,   C["gold"]),
            ("📋", "History",          self.master.goto_history,    C["sub"]),
            ("🔑", "Change PIN",       self.master.goto_change_pin, C["sub"]),
        ]
        grid = tk.Frame(outer, bg=C["bg"])
        grid.pack(fill="both", expand=True, pady=4)

        for i, (icon, label, cmd, accent) in enumerate(actions):
            row, col = divmod(i, 2)
            cell = tk.Frame(grid, bg=C["card"], cursor="hand2")
            cell.grid(row=row, column=col, padx=4, pady=4, sticky="nsew")
            grid.columnconfigure(col, weight=1)

            inner = tk.Frame(cell, bg=C["card"])
            inner.pack(padx=16, pady=14, fill="x")
            tk.Label(inner, text=icon, font=("Helvetica Neue",18),
                     fg=accent, bg=C["card"]).pack(side="left", padx=(0,10))
            tk.Label(inner, text=label, font=("Helvetica Neue",12,"bold"),
                     fg=C["text"], bg=C["card"]).pack(side="left")

            for w in [cell, inner] + inner.winfo_children():
                w.bind("<Button-1>", lambda e, c=cmd: (_beep("click"), c()))
                w.bind("<Enter>",    lambda e, f=cell: f.config(bg=C["btn_hover"]))
                w.bind("<Leave>",    lambda e, f=cell: f.config(bg=C["card"]))

        # logout
        lo = tk.Label(outer, text="⏻  Logout", font=FONT_LABEL,
                      fg=C["sub"], bg=C["bg"], cursor="hand2")
        lo.pack(side="bottom", pady=6)
        lo.bind("<Button-1>", lambda _: (_beep("click"), self.master.goto_welcome()))

    # ── card flip animation ─────────────────────
    def _draw_card_front(self):
        cv = self._flip_canvas
        cv.delete("all")
        W, H = 476, 110
        # gradient-ish card body
        cv.create_rectangle(0,0,W,H, fill=C["receipt"], outline=C["border"])
        # chip
        cv.create_rectangle(16,14,44,36, fill=C["gold_dim"], outline=C["gold"])
        cv.create_line(30,14,30,36, fill=C["gold"], width=1)
        cv.create_line(16,25,44,25, fill=C["gold"], width=1)
        # card number
        spaced = "  ".join(self._card_no.split())
        cv.create_text(W//2, 68, text=spaced,
                       font=("Courier New",15,"bold"),
                       fill=C["gold"], anchor="center")
        # name
        cv.create_text(16, H-14, text=self._name.upper(),
                       font=("Helvetica Neue",9,"bold"),
                       fill=C["sub"], anchor="w")
        cv.create_text(W-14, 14, text="NEETIK", fill=C["sub"],
                       font=("Helvetica Neue",9,"bold"), anchor="ne")
        # contact-less waves
        for r in [10,18,26]:
            cv.create_arc(W-44, H//2-r, W-44+r*2, H//2+r,
                          start=-60, extent=120,
                          outline=C["gold"], width=1, fill="")

    def _draw_card_back(self):
        cv = self._flip_canvas
        cv.delete("all")
        W, H = 476, 110
        cv.create_rectangle(0,0,W,H, fill=C["receipt"], outline=C["border"])
        # magnetic stripe
        cv.create_rectangle(0,18,W,44, fill=C["border"], outline="")
        # signature strip
        cv.create_rectangle(16,54,W-80,76, fill="white", outline=C["border"])
        cv.create_text(18+4, 65, text="AUTHORISED SIGNATURE", fill="#999",
                       font=("Helvetica Neue",7), anchor="w")
        # PIN reminder
        cv.create_rectangle(W-74,54,W-14,76, fill=C["gold"], outline="")
        cv.create_text(W-44, 65, text="PIN", fill="#000",
                       font=("Helvetica Neue",10,"bold"), anchor="center")
        cv.create_text(W//2, H-12, text="Customer care: 1800-NEETIK",
                       fill=C["sub"], font=("Helvetica Neue",8), anchor="center")

    def _do_flip(self):
        _beep("click")
        self._flip_anim(0)

    def _flip_anim(self, step, total=16):
        cv = self._flip_canvas
        W, H = 476, 110
        half = total // 2
        if step <= half:
            scale = 1 - step/half
            pad   = int((W - W*scale) / 2)
            cv.place_configure(x=pad)
            cv.config(width=max(1, int(W*scale)))
        else:
            if step == half+1:
                self._flipped = not self._flipped
                if self._flipped: self._draw_card_back()
                else:              self._draw_card_front()
            scale = (step-half)/half
            cv.config(width=max(1, int(W*scale)))
            cv.place_configure(x=int((W - W*scale)/2))
        if step < total:
            self.after(14, lambda: self._flip_anim(step+1, total))
        else:
            cv.config(width=W); cv.place_configure(x=0)


# ─────────────────────────────────────────────────────────────
#  ADD MONEY
# ─────────────────────────────────────────────────────────────
class AddMoneyScreen(BaseScreen):
    def __init__(self, master):
        super().__init__(master)
        self._card = master._session_card
        self._name = master._session_name
        self._build()

    def _build(self):
        outer = tk.Frame(self, bg=C["bg"])
        outer.pack(fill="both", expand=True, padx=32, pady=12)
        self._back_btn(outer, "Dashboard",
                       lambda: self.master.goto_dashboard(self._card, self._name))

        card = tk.Frame(outer, bg=C["card"])
        card.pack(fill="both", expand=True)

        tk.Label(card, text="Add Money", font=FONT_TITLE,
                 fg=C["text"], bg=C["card"]).pack(pady=(30,2))
        tk.Label(card, text=f"Balance: ₹ {get_balance(self._card):,.2f}",
                 font=FONT_SUB, fg=C["green"], bg=C["card"]).pack()
        self._divider(card)

        tk.Label(card, text="AMOUNT TO DEPOSIT", font=("Helvetica Neue",9,"bold"),
                 fg=C["sub"], bg=C["card"]).pack(anchor="w", padx=40)
        self._amt = StyledEntry(card, placeholder="Enter amount")
        self._amt.pack(padx=36, fill="x", pady=4)

        qf = tk.Frame(card, bg=C["card"]); qf.pack(pady=10)
        for a in [500,1000,2000,5000]:
            b = tk.Label(qf, text=f"₹{a}", font=FONT_SMALL, fg=C["gold"],
                         bg=C["border"], padx=10, pady=6, cursor="hand2")
            b.pack(side="left", padx=3)
            b.bind("<Button-1>", lambda e,v=a: self._amt.set(str(v)))
            b.bind("<Enter>",    lambda e,w=b: w.config(bg=C["btn_hover"]))
            b.bind("<Leave>",    lambda e,w=b: w.config(bg=C["border"]))

        tk.Label(card, text="NOTE (optional)", font=("Helvetica Neue",9,"bold"),
                 fg=C["sub"], bg=C["card"]).pack(anchor="w", padx=40, pady=(8,0))
        self._note = StyledEntry(card, placeholder="e.g. Salary, gift…")
        self._note.pack(padx=36, fill="x", pady=3)

        self._err = tk.Label(card, text="", font=FONT_SMALL, fg=C["red"], bg=C["card"])
        self._err.pack()
        GoldButton(card, "Deposit Now", command=self._deposit).pack(pady=18)

        # keyboard Enter triggers deposit
        self._amt.entry.bind("<Return>", lambda e: self._deposit())
        self._note.entry.bind("<Return>", lambda e: self._deposit())

    def _deposit(self):
        raw = self._amt.get().replace("₹","").replace(",","").strip()
        try:
            amt = float(raw)
            assert amt > 0
        except Exception:
            self._err.config(text="Enter a valid positive amount.")
            _beep("error"); return
        card = self._card
        name = self._name
        note = self._note.get()
        update_balance(card, amt)
        bal = get_balance(card)
        log_transaction(card, "DEPOSIT", amt, bal, note)
        _beep("success")
        self.master.goto_thankyou(
            f"₹ {amt:,.2f} deposited!\n\nNew Balance: ₹ {bal:,.2f}",
            receipt={"type":"DEPOSIT","amount":amt,"balance":bal,
                     "note":note,"card":card,"name":name})


# ─────────────────────────────────────────────────────────────
#  WITHDRAW
# ─────────────────────────────────────────────────────────────
class WithdrawScreen(BaseScreen):
    def __init__(self, master):
        super().__init__(master)
        self._card = master._session_card
        self._name = master._session_name
        self._build()

    def _build(self):
        outer = tk.Frame(self, bg=C["bg"])
        outer.pack(fill="both", expand=True, padx=32, pady=12)
        self._back_btn(outer, "Dashboard",
                       lambda: self.master.goto_dashboard(self._card, self._name))

        card = tk.Frame(outer, bg=C["card"])
        card.pack(fill="both", expand=True)

        tk.Label(card, text="Withdraw Money", font=FONT_TITLE,
                 fg=C["text"], bg=C["card"]).pack(pady=(30,2))
        tk.Label(card, text=f"Balance: ₹ {get_balance(self._card):,.2f}",
                 font=FONT_SUB, fg=C["red"], bg=C["card"]).pack()
        self._divider(card)

        tk.Label(card, text="AMOUNT TO WITHDRAW", font=("Helvetica Neue",9,"bold"),
                 fg=C["sub"], bg=C["card"]).pack(anchor="w", padx=40)
        self._amt = StyledEntry(card, placeholder="Enter amount")
        self._amt.pack(padx=36, fill="x", pady=4)

        qf = tk.Frame(card, bg=C["card"]); qf.pack(pady=10)
        for a in [200,500,1000,2000]:
            b = tk.Label(qf, text=f"₹{a}", font=FONT_SMALL, fg=C["gold"],
                         bg=C["border"], padx=10, pady=6, cursor="hand2")
            b.pack(side="left", padx=3)
            b.bind("<Button-1>", lambda e,v=a: self._amt.set(str(v)))
            b.bind("<Enter>",    lambda e,w=b: w.config(bg=C["btn_hover"]))
            b.bind("<Leave>",    lambda e,w=b: w.config(bg=C["border"]))

        tk.Label(card, text="NOTE (optional)", font=("Helvetica Neue",9,"bold"),
                 fg=C["sub"], bg=C["card"]).pack(anchor="w", padx=40, pady=(8,0))
        self._note = StyledEntry(card, placeholder="e.g. Groceries, rent…")
        self._note.pack(padx=36, fill="x", pady=3)

        self._err = tk.Label(card, text="", font=FONT_SMALL, fg=C["red"], bg=C["card"])
        self._err.pack()
        GoldButton(card, "Withdraw Now", command=self._withdraw).pack(pady=18)

        self._amt.entry.bind("<Return>", lambda e: self._withdraw())
        self._note.entry.bind("<Return>", lambda e: self._withdraw())

    def _withdraw(self):
        raw = self._amt.get().replace("₹","").replace(",","").strip()
        try:
            amt = float(raw); assert amt > 0
        except Exception:
            self._err.config(text="Enter a valid positive amount.")
            _beep("error"); return
        bal = get_balance(self._card)
        if amt > bal:
            self._err.config(text=f"Insufficient funds. Balance: ₹ {bal:,.2f}")
            _beep("error"); return
        update_balance(self._card, -amt)
        new_bal = get_balance(self._card)
        log_transaction(self._card, "WITHDRAWAL", amt, new_bal, self._note.get())
        _beep("success")
        self.master.goto_thankyou(
            f"₹ {amt:,.2f} withdrawn!\n\nNew Balance: ₹ {new_bal:,.2f}",
            receipt={"type":"WITHDRAWAL","amount":amt,"balance":new_bal,
                     "note":self._note.get(),"card":self._card,"name":self._name})


# ─────────────────────────────────────────────────────────────
#  BALANCE SCREEN
# ─────────────────────────────────────────────────────────────
class BalanceScreen(BaseScreen):
    def __init__(self, master):
        super().__init__(master)
        self._card = master._session_card
        self._name = master._session_name
        self._build()

    def _build(self):
        outer = tk.Frame(self, bg=C["bg"])
        outer.pack(fill="both", expand=True, padx=32, pady=12)
        self._back_btn(outer, "Dashboard",
                       lambda: self.master.goto_dashboard(self._card, self._name))

        panel = tk.Frame(outer, bg=C["card"])
        panel.pack(fill="both", expand=True)

        bal = get_balance(self._card)
        tk.Label(panel, text="Account Balance", font=FONT_TITLE,
                 fg=C["text"], bg=C["card"]).pack(pady=(36,2))
        tk.Label(panel, text=f"{self._name}  •  {self._card}",
                 font=FONT_MONO, fg=C["sub"], bg=C["card"]).pack()
        self._divider(panel)

        tk.Label(panel, text="AVAILABLE BALANCE", font=("Helvetica Neue",10,"bold"),
                 fg=C["sub"], bg=C["card"]).pack(pady=(8,0))
        self._bv = tk.StringVar(value="₹ 0.00")
        tk.Label(panel, textvariable=self._bv,
                 font=("Helvetica Neue",42,"bold"),
                 fg=C["green"], bg=C["card"]).pack(pady=6)

        sf = tk.Frame(panel, bg=C["green"] if bal>0 else C["border"], pady=4)
        sf.pack(ipadx=16)
        tk.Label(sf, text="● Account Active", font=FONT_SMALL,
                 fg="white" if bal>0 else C["sub"],
                 bg=C["green"] if bal>0 else C["border"]).pack()

        self._count_up(0, bal, 38)
        GoldButton(panel, "Back to Dashboard",
                   command=lambda: self.master.goto_dashboard(self._card, self._name),
                   style="secondary").pack(pady=28)

    def _count_up(self, cur, target, steps):
        if steps <= 0 or cur >= target:
            self._bv.set(f"₹ {target:,.2f}"); return
        nv = min(cur + target/steps, target)
        self._bv.set(f"₹ {nv:,.2f}")
        self.after(16, lambda: self._count_up(nv, target, steps-1))


# ─────────────────────────────────────────────────────────────
#  TRANSACTION HISTORY
# ─────────────────────────────────────────────────────────────
class HistoryScreen(BaseScreen):
    def __init__(self, master):
        super().__init__(master)
        self._card = master._session_card
        self._name = master._session_name
        self._build()

    def _build(self):
        outer = tk.Frame(self, bg=C["bg"])
        outer.pack(fill="both", expand=True, padx=32, pady=12)
        self._back_btn(outer, "Dashboard",
                       lambda: self.master.goto_dashboard(self._card, self._name))

        tk.Label(outer, text="Transaction History", font=FONT_TITLE,
                 fg=C["text"], bg=C["bg"]).pack(anchor="w")
        tk.Label(outer, text=f"Last 20 transactions  •  {self._card}",
                 font=FONT_SMALL, fg=C["sub"], bg=C["bg"]).pack(anchor="w", pady=(2,8))

        # scrollable list
        wrapper = tk.Frame(outer, bg=C["card"])
        wrapper.pack(fill="both", expand=True)

        canvas  = tk.Canvas(wrapper, bg=C["card"], highlightthickness=0)
        scrollb = tk.Scrollbar(wrapper, orient="vertical", command=canvas.yview)
        scroll_frame = tk.Frame(canvas, bg=C["card"])

        scroll_frame.bind("<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0,0), window=scroll_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollb.set)

        scrollb.pack(side="right", fill="y")
        canvas.pack(side="left",   fill="both", expand=True)

        txns = get_transactions(self._card)
        if not txns:
            tk.Label(scroll_frame, text="\n  No transactions yet.\n",
                     font=FONT_SUB, fg=C["sub"], bg=C["card"]).pack()
        else:
            for ttype, amount, balance, note, ts in txns:
                self._row(scroll_frame, ttype, amount, balance, note, ts)

        # mouse wheel
        canvas.bind_all("<MouseWheel>",
                        lambda e: canvas.yview_scroll(-1*(e.delta//120), "units"))

    def _row(self, parent, ttype, amount, balance, note, ts):
        is_credit = ttype in ("DEPOSIT","TRANSFER_IN")
        color = C["green"] if is_credit else C["red"]
        sign  = "+" if is_credit else "-"
        icon  = {"DEPOSIT":"↓","WITHDRAWAL":"↑","TRANSFER_OUT":"→","TRANSFER_IN":"←"}.get(ttype,"•")

        row = tk.Frame(parent, bg=C["card"])
        row.pack(fill="x", padx=0, pady=0)
        tk.Frame(row, bg=C["border"], height=1).pack(fill="x")

        inner = tk.Frame(row, bg=C["card"])
        inner.pack(fill="x", padx=16, pady=10)

        # icon bubble
        bub = tk.Canvas(inner, width=36, height=36, bg=C["card"], highlightthickness=0)
        bub.create_oval(0,0,36,36, fill=C["border"], outline="")
        bub.create_text(18,18, text=icon, font=("Helvetica Neue",13,"bold"), fill=color)
        bub.pack(side="left", padx=(0,10))

        info = tk.Frame(inner, bg=C["card"])
        info.pack(side="left", fill="x", expand=True)
        tk.Label(info, text=ttype.replace("_"," ").title(),
                 font=("Helvetica Neue",11,"bold"), fg=C["text"], bg=C["card"]).pack(anchor="w")
        tk.Label(info, text=(note if note else ts),
                 font=FONT_SMALL, fg=C["sub"], bg=C["card"]).pack(anchor="w")
        if note:
            tk.Label(info, text=ts, font=("Helvetica Neue",8),
                     fg=C["sub"], bg=C["card"]).pack(anchor="w")

        tk.Label(inner, text=f"{sign}₹{amount:,.2f}",
                 font=("Helvetica Neue",13,"bold"),
                 fg=color, bg=C["card"]).pack(side="right")


# ─────────────────────────────────────────────────────────────
#  TRANSFER MONEY
# ─────────────────────────────────────────────────────────────
class TransferScreen(BaseScreen):
    def __init__(self, master):
        super().__init__(master)
        self._card = master._session_card
        self._name = master._session_name
        self._build()

    def _build(self):
        outer = tk.Frame(self, bg=C["bg"])
        outer.pack(fill="both", expand=True, padx=32, pady=12)
        self._back_btn(outer, "Dashboard",
                       lambda: self.master.goto_dashboard(self._card, self._name))

        panel = tk.Frame(outer, bg=C["card"])
        panel.pack(fill="both", expand=True)

        tk.Label(panel, text="Transfer Money", font=FONT_TITLE,
                 fg=C["text"], bg=C["card"]).pack(pady=(30,2))
        tk.Label(panel, text=f"Balance: ₹ {get_balance(self._card):,.2f}",
                 font=FONT_SUB, fg=C["blue"], bg=C["card"]).pack()
        self._divider(panel)

        tk.Label(panel, text="RECIPIENT'S CARD NUMBER", font=("Helvetica Neue",9,"bold"),
                 fg=C["sub"], bg=C["card"]).pack(anchor="w", padx=40)
        self._dest = StyledEntry(panel, placeholder="XXXX XXXX XXXX XXXX")
        self._dest.pack(padx=36, fill="x", pady=3)

        # verify button
        self._recipient_lbl = tk.Label(panel, text="", font=FONT_SMALL,
                                       fg=C["green"], bg=C["card"])
        self._recipient_lbl.pack()
        verify_b = tk.Label(panel, text="Verify Account →", font=FONT_SMALL,
                            fg=C["blue"], bg=C["card"], cursor="hand2")
        verify_b.pack()
        verify_b.bind("<Button-1>", lambda _: self._verify())

        self._divider(panel)

        tk.Label(panel, text="AMOUNT", font=("Helvetica Neue",9,"bold"),
                 fg=C["sub"], bg=C["card"]).pack(anchor="w", padx=40)
        self._amt = StyledEntry(panel, placeholder="Enter amount")
        self._amt.pack(padx=36, fill="x", pady=3)

        tk.Label(panel, text="NOTE (optional)", font=("Helvetica Neue",9,"bold"),
                 fg=C["sub"], bg=C["card"]).pack(anchor="w", padx=40, pady=(8,0))
        self._note = StyledEntry(panel, placeholder="e.g. Rent, share…")
        self._note.pack(padx=36, fill="x", pady=3)

        self._err = tk.Label(panel, text="", font=FONT_SMALL, fg=C["red"], bg=C["card"])
        self._err.pack()
        GoldButton(panel, "Transfer Now ↗", command=self._transfer).pack(pady=16)

        self._amt.entry.bind("<Return>",  lambda e: self._transfer())
        self._note.entry.bind("<Return>", lambda e: self._transfer())
        self._dest.entry.bind("<Return>", lambda e: self._verify())

        self._verified_name = None

    def _verify(self):
        dest = self._dest.get().strip()
        name = find_account_by_card(dest)
        if name:
            if dest == self._card:
                self._recipient_lbl.config(text="⚠ That's your own card.", fg=C["red"])
            else:
                self._verified_name = name
                self._recipient_lbl.config(text=f"✓  Account found: {name}", fg=C["green"])
                _beep("success")
        else:
            self._verified_name = None
            self._recipient_lbl.config(text="✗  Account not found.", fg=C["red"])
            _beep("error")

    def _transfer(self):
        dest = self._dest.get().strip()
        if not self._verified_name:
            self._err.config(text="Please verify the recipient's account first.")
            _beep("error"); return
        raw = self._amt.get().replace("₹","").replace(",","").strip()
        try:
            amt = float(raw); assert amt > 0
        except Exception:
            self._err.config(text="Enter a valid positive amount.")
            _beep("error"); return
        bal = get_balance(self._card)
        if amt > bal:
            self._err.config(text=f"Insufficient funds. Balance: ₹ {bal:,.2f}")
            _beep("error"); return
        update_balance(self._card, -amt)
        update_balance(dest, amt)
        new_bal = get_balance(self._card)
        note = self._note.get()
        log_transaction(self._card, "TRANSFER_OUT", amt, new_bal,
                        f"To {self._verified_name}" + (f" — {note}" if note else ""))
        log_transaction(dest, "TRANSFER_IN", amt, get_balance(dest),
                        f"From {self._name}" + (f" — {note}" if note else ""))
        _beep("success")
        self.master.goto_thankyou(
            f"₹ {amt:,.2f} sent to {self._verified_name}!\n\nNew Balance: ₹ {new_bal:,.2f}",
            receipt={"type":"TRANSFER","amount":amt,"balance":new_bal,
                     "note":f"To: {self._verified_name} ({dest})",
                     "card":self._card,"name":self._name})


# ─────────────────────────────────────────────────────────────
#  CHANGE PIN
# ─────────────────────────────────────────────────────────────
class ChangePinScreen(BaseScreen):
    def __init__(self, master):
        super().__init__(master)
        self._card = master._session_card
        self._name = master._session_name
        self._step = 0
        self._new_pin = ""
        self._build()

    def _build(self):
        self._outer = tk.Frame(self, bg=C["bg"])
        self._outer.pack(fill="both", expand=True, padx=32, pady=12)
        self._back_btn(self._outer, "Dashboard",
                       lambda: self.master.goto_dashboard(self._card, self._name))
        self._panel = tk.Frame(self._outer, bg=C["card"])
        self._panel.pack(fill="both", expand=True)
        self._render()

    def _render(self):
        for w in self._panel.winfo_children(): w.destroy()
        [self._verify_step, self._new_step, self._confirm_step][self._step]()

    def _verify_step(self):
        p = self._panel
        tk.Label(p, text="Change PIN", font=FONT_TITLE,
                 fg=C["text"], bg=C["card"]).pack(pady=(30,2))
        tk.Label(p, text="Step 1  •  Verify current PIN", font=FONT_SMALL,
                 fg=C["gold"], bg=C["card"]).pack()
        self._divider(p)
        tk.Label(p, text="Enter your CURRENT PIN", font=FONT_SUB,
                 fg=C["sub"], bg=C["card"]).pack(pady=(10,10))
        self._err0 = tk.Label(p, text="", font=FONT_SMALL, fg=C["red"], bg=C["card"])
        self._err0.pack()
        PinNumpad(p, on_complete=self._check_old_pin).pack(pady=4)

    def _check_old_pin(self, pin):
        if authenticate(self._card, pin):
            self._step = 1; self.after(100, self._render)
        else:
            _beep("error")
            self._err0.config(text="Incorrect PIN. Try again.")

    def _new_step(self):
        p = self._panel
        tk.Label(p, text="Change PIN", font=FONT_TITLE,
                 fg=C["text"], bg=C["card"]).pack(pady=(30,2))
        tk.Label(p, text="Step 2  •  Enter new PIN", font=FONT_SMALL,
                 fg=C["gold"], bg=C["card"]).pack()
        self._divider(p)
        tk.Label(p, text="Enter your NEW 4-digit PIN", font=FONT_SUB,
                 fg=C["sub"], bg=C["card"]).pack(pady=(10,10))
        PinNumpad(p, on_complete=self._save_new_pin).pack(pady=4)

    def _save_new_pin(self, pin):
        self._new_pin = pin; self._step = 2
        self.after(100, self._render)

    def _confirm_step(self):
        p = self._panel
        tk.Label(p, text="Change PIN", font=FONT_TITLE,
                 fg=C["text"], bg=C["card"]).pack(pady=(30,2))
        tk.Label(p, text="Step 3  •  Confirm new PIN", font=FONT_SMALL,
                 fg=C["gold"], bg=C["card"]).pack()
        self._divider(p)
        tk.Label(p, text="Re-enter your NEW PIN to confirm", font=FONT_SUB,
                 fg=C["sub"], bg=C["card"]).pack(pady=(10,10))
        self._err2 = tk.Label(p, text="", font=FONT_SMALL, fg=C["red"], bg=C["card"])
        self._err2.pack()
        PinNumpad(p, on_complete=self._finalize).pack(pady=4)

    def _finalize(self, pin):
        if pin == self._new_pin:
            change_pin(self._card, pin)
            _beep("success")
            self.master.goto_thankyou("Your PIN has been changed successfully!")
        else:
            _beep("error")
            self._err2.config(text="PINs don't match. Try again.")


# ─────────────────────────────────────────────────────────────
#  THANK YOU / RECEIPT SCREEN
# ─────────────────────────────────────────────────────────────
class ThankYouScreen(BaseScreen):
    def __init__(self, master, message="Transaction complete.", receipt=None):
        super().__init__(master)
        self._message = message
        self._receipt = receipt
        self._card    = master._session_card
        self._name    = master._session_name
        self._build()
        self._animate_check()

    def _build(self):
        outer = tk.Frame(self, bg=C["bg"])
        outer.pack(fill="both", expand=True, padx=32, pady=12)

        panel = tk.Frame(outer, bg=C["card"])
        panel.pack(fill="both", expand=True)

        self._cc = tk.Canvas(panel, width=90, height=90,
                             bg=C["card"], highlightthickness=0)
        self._cc.pack(pady=(32,4))

        tk.Label(panel, text="Transaction Complete!", font=("Helvetica Neue",22,"bold"),
                 fg=C["text"], bg=C["card"]).pack(pady=(0,2))
        tk.Label(panel, text=self._message, font=FONT_SUB,
                 fg=C["sub"], bg=C["card"],
                 justify="center", wraplength=380).pack(pady=6)

        # ── mini receipt ────────────────────────
        if self._receipt:
            r = self._receipt
            ts = datetime.datetime.now().strftime("%d %b %Y  %H:%M:%S")
            rec_frame = tk.Frame(panel, bg=C["receipt"])
            rec_frame.pack(fill="x", padx=30, pady=8)

            def rrow(label, value, color=None):
                row = tk.Frame(rec_frame, bg=C["receipt"])
                row.pack(fill="x", padx=14, pady=2)
                tk.Label(row, text=label, font=("Courier New",9),
                         fg=C["sub"], bg=C["receipt"]).pack(side="left")
                tk.Label(row, text=value, font=("Courier New",9,"bold"),
                         fg=color or C["text"], bg=C["receipt"]).pack(side="right")

            tk.Label(rec_frame,
                     text="─────── NEETIK'S ATM ───────",
                     font=("Courier New",9), fg=C["sub"],
                     bg=C["receipt"]).pack(pady=(8,2))
            rrow("TYPE",    r["type"])
            rrow("AMOUNT",  f"₹ {r['amount']:,.2f}",
                 C["green"] if r["type"] in ("DEPOSIT","TRANSFER_IN") else C["red"])
            rrow("BALANCE", f"₹ {r['balance']:,.2f}")
            if r.get("note"):
                rrow("NOTE", r["note"])
            rrow("CARD",    r["card"][-9:].replace(" ","")[-4:].rjust(19,"*"))
            rrow("DATE",    ts)
            tk.Label(rec_frame, text="Thank you for using Neetik's ATM",
                     font=("Courier New",8), fg=C["sub"],
                     bg=C["receipt"]).pack(pady=(4,8))

        self._divider(panel)

        btn_f = tk.Frame(panel, bg=C["card"])
        btn_f.pack(pady=10)
        GoldButton(btn_f, "Back to Dashboard",
                   command=lambda: self.master.goto_dashboard(
                       self._card, self._name)).pack(pady=5)
        GoldButton(btn_f, "Logout",
                   command=self.master.goto_welcome, style="secondary").pack(pady=5)

    def _animate_check(self):
        c = self._cc; cx=cy=45; r=36
        def circle(step=0, total=18):
            c.delete("circle")
            t = step/total; ease = 1-(1-t)**3
            cr = int(r*ease)
            c.create_oval(cx-cr,cy-cr,cx+cr,cy+cr,
                          outline=C["green"], width=3, tags="circle")
            if step < total: self.after(14, lambda: circle(step+1,total))
            else: tick()

        def tick(step=0, total=16):
            pts=[(cx-16,cy+2),(cx-5,cy+14),(cx+16,cy-12)]
            half=total//2
            lerp=lambda a,b,t: a+(b-a)*t
            c.delete("tick")
            if step <= half:
                t=step/half
                c.create_line(pts[0][0],pts[0][1],lerp(pts[0][0],pts[1][0],t),
                              lerp(pts[0][1],pts[1][1],t),
                              fill=C["green"],width=3,capstyle="round",tags="tick")
            else:
                t=(step-half)/half
                c.create_line(pts[0][0],pts[0][1],pts[1][0],pts[1][1],
                              fill=C["green"],width=3,capstyle="round",tags="tick")
                c.create_line(pts[1][0],pts[1][1],lerp(pts[1][0],pts[2][0],t),
                              lerp(pts[1][1],pts[2][1],t),
                              fill=C["green"],width=3,capstyle="round",tags="tick")
            if step < total: self.after(18, lambda: tick(step+1,total))
        circle()


# ─────────────────────────────────────────────────────────────
#  DATABASE VIEWER
# ─────────────────────────────────────────────────────────────
# ─────────────────────────────────────────────────────────────
#  ENTRY POINT
# ─────────────────────────────────────────────────────────────
if __name__ == "__main__":
    app = ATMApp()
    app.mainloop()
