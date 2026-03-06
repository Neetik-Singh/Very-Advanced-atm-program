"""
Neetik's ATM — Admin Panel v2.0
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
RESTRICTED ACCESS — AUTHORISED PERSONNEL ONLY
Run: python neetik_admin.py
"""

import tkinter as tk
from tkinter import messagebox, filedialog
import sqlite3, os, datetime, hashlib, csv, shutil

DB_PATH  = os.path.join(os.path.dirname(os.path.abspath(__file__)), "neetik_atm.db")
LOG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "admin_log.txt")
ADMIN_HASH = hashlib.sha256("nsjnk15@@".encode()).hexdigest()

# ─────────────────────────────────────────────────────────────
#  PALETTE & FONTS
# ─────────────────────────────────────────────────────────────
C = {
    "bg":        "#080C12",
    "panel":     "#0D1219",
    "card":      "#121820",
    "card2":     "#161E28",
    "border":    "#1C2738",
    "gold":      "#F0B429",
    "gold_dim":  "#A07020",
    "text":      "#CDD9E5",
    "sub":       "#6B7A8D",
    "green":     "#2EA043",
    "green_bg":  "#0D2818",
    "red":       "#F85149",
    "red_bg":    "#2A0D0D",
    "blue":      "#58A6FF",
    "blue_bg":   "#0D1F3C",
    "orange":    "#E3953A",
    "orange_bg": "#2A1A08",
    "purple":    "#BC8CFF",
    "purple_bg": "#1A1030",
    "row_alt":   "#0F151E",
    "hover":     "#1A2535",
    "header":    "#0A1020",
}

FT   = ("Helvetica Neue", 20, "bold")
FT2  = ("Helvetica Neue", 15, "bold")
FSM  = ("Helvetica Neue", 10)
FSX  = ("Helvetica Neue", 9)
FB   = ("Helvetica Neue", 11, "bold")
FM   = ("Courier New",    11)
FM2  = ("Courier New",    12, "bold")
FIN  = ("Courier New",    14)
FPIN = ("Courier New",    18, "bold")

# ─────────────────────────────────────────────────────────────
#  AUDIT LOG
# ─────────────────────────────────────────────────────────────
def audit(action, detail=""):
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] ADMIN | {action}" + (f" | {detail}" if detail else "") + "\n"
    try:
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(line)
    except Exception:
        pass

# ─────────────────────────────────────────────────────────────
#  DATABASE
# ─────────────────────────────────────────────────────────────
def ensure_schema():
    if not os.path.exists(DB_PATH):
        return
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""CREATE TABLE IF NOT EXISTS warnings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    card_number TEXT NOT NULL,
                    message TEXT NOT NULL,
                    ts TEXT NOT NULL,
                    seen INTEGER DEFAULT 0)""")
    try:
        c.execute("ALTER TABLE accounts ADD COLUMN frozen INTEGER DEFAULT 0")
    except Exception:
        pass
    c.execute("""CREATE TABLE IF NOT EXISTS admin_notes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    card_number TEXT NOT NULL,
                    note TEXT NOT NULL,
                    ts TEXT NOT NULL)""")
    conn.commit()
    conn.close()

def db_query(sql, params=()):
    if not os.path.exists(DB_PATH):
        return [], []
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute(sql, params)
    rows = c.fetchall()
    cols = [d[0] for d in c.description] if c.description else []
    conn.close()
    return cols, rows

def db_exec(sql, params=()):
    if not os.path.exists(DB_PATH):
        return
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute(sql, params)
    conn.commit()
    conn.close()

def get_stats():
    if not os.path.exists(DB_PATH):
        return {k: 0 for k in ["accounts","transactions","total_balance",
                                "deposits","withdrawals","frozen","warnings"]}
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT COUNT(*), COALESCE(SUM(balance),0) FROM accounts")
    n_acc, total_bal = c.fetchone()
    c.execute("SELECT COUNT(*) FROM transactions")
    n_txn = c.fetchone()[0]
    c.execute("SELECT COALESCE(SUM(amount),0) FROM transactions WHERE type='DEPOSIT'")
    deps = c.fetchone()[0]
    c.execute("SELECT COALESCE(SUM(amount),0) FROM transactions WHERE type='WITHDRAWAL'")
    wths = c.fetchone()[0]
    try:
        c.execute("SELECT COUNT(*) FROM accounts WHERE frozen=1")
        frozen = c.fetchone()[0]
        c.execute("SELECT COUNT(*) FROM warnings WHERE seen=0")
        warns = c.fetchone()[0]
    except Exception:
        frozen = warns = 0
    conn.close()
    return {"accounts": n_acc, "transactions": n_txn, "total_balance": total_bal,
            "deposits": deps, "withdrawals": wths, "frozen": frozen, "warnings": warns}

def get_all_accounts():
    _, rows = db_query(
        "SELECT a.name, a.card_number, a.pin, a.balance, "
        "COALESCE(a.frozen,0), COUNT(w.id) "
        "FROM accounts a LEFT JOIN warnings w ON w.card_number=a.card_number "
        "GROUP BY a.card_number ORDER BY a.name")
    return rows

def get_account(card):
    _, rows = db_query(
        "SELECT name, card_number, pin, balance, COALESCE(frozen,0) "
        "FROM accounts WHERE card_number=?", (card,))
    return rows[0] if rows else None

def get_warnings(card=None):
    if card:
        _, rows = db_query(
            "SELECT id, card_number, message, ts, seen FROM warnings "
            "WHERE card_number=? ORDER BY id DESC", (card,))
    else:
        _, rows = db_query(
            "SELECT id, card_number, message, ts, seen FROM warnings "
            "ORDER BY id DESC LIMIT 200")
    return rows

def get_notes(card):
    _, rows = db_query(
        "SELECT id, note, ts FROM admin_notes WHERE card_number=? ORDER BY id DESC",
        (card,))
    return rows

def send_warning(card, msg):
    ts = datetime.datetime.now().strftime("%d %b %Y %H:%M")
    db_exec("INSERT INTO warnings (card_number,message,ts,seen) VALUES (?,?,?,0)",
            (card, msg, ts))
    audit("WARNING SENT", f"card={card} msg={msg}")

def delete_account(card):
    for tbl in ("transactions", "warnings", "admin_notes", "accounts"):
        db_exec(f"DELETE FROM {tbl} WHERE card_number=?", (card,))
    audit("ACCOUNT DELETED", f"card={card}")

def freeze_account(card, state):
    db_exec("UPDATE accounts SET frozen=? WHERE card_number=?", (int(state), card))
    audit("ACCOUNT FROZEN" if state else "ACCOUNT UNFROZEN", f"card={card}")

def reset_pin(card, new_pin):
    db_exec("UPDATE accounts SET pin=? WHERE card_number=?", (new_pin, card))
    audit("PIN RESET", f"card={card}")

def adjust_balance(card, new_bal):
    db_exec("UPDATE accounts SET balance=? WHERE card_number=?", (new_bal, card))
    audit("BALANCE ADJUSTED", f"card={card} new={new_bal}")

def add_note(card, note):
    ts = datetime.datetime.now().strftime("%d %b %Y %H:%M")
    db_exec("INSERT INTO admin_notes (card_number,note,ts) VALUES (?,?,?)",
            (card, note, ts))

# ─────────────────────────────────────────────────────────────
#  UI HELPERS
# ─────────────────────────────────────────────────────────────
def section_label(parent, text):
    tk.Label(parent, text=text, font=("Helvetica Neue",8,"bold"),
             fg=C["sub"], bg=C["bg"]).pack(anchor="w", padx=24, pady=(10,4))

def action_btn(parent, text, cmd, color=None):
    color = color or C["gold"]
    fg = C["bg"] if color not in (C["card2"],) else C["text"]
    btn = tk.Label(parent, text=text, font=FB, fg=fg,
                   bg=color, padx=12, pady=7, cursor="hand2")
    btn.pack(side="left", padx=3)
    def darken(h):
        try:
            r,g,b = int(h[1:3],16),int(h[3:5],16),int(h[5:7],16)
            return f"#{max(0,r-30):02x}{max(0,g-30):02x}{max(0,b-30):02x}"
        except Exception:
            return h
    btn.bind("<Button-1>", lambda _: cmd())
    btn.bind("<Enter>",    lambda _: btn.config(bg=darken(color)))
    btn.bind("<Leave>",    lambda _: btn.config(bg=color))
    return btn

def scrollable_table(parent, cols, rows, color_fn=None, padx=24, on_click=None):
    wrap = tk.Frame(parent, bg=C["card"])
    wrap.pack(fill="both", expand=True, padx=padx)
    cv  = tk.Canvas(wrap, bg=C["card"], highlightthickness=0)
    sbv = tk.Scrollbar(wrap, orient="vertical",   command=cv.yview)
    sbh = tk.Scrollbar(wrap, orient="horizontal", command=cv.xview)
    sf  = tk.Frame(cv, bg=C["card"])
    sf.bind("<Configure>", lambda e: cv.configure(scrollregion=cv.bbox("all")))
    cv.create_window((0,0), window=sf, anchor="nw")
    cv.configure(yscrollcommand=sbv.set, xscrollcommand=sbh.set)
    sbv.pack(side="right",  fill="y")
    sbh.pack(side="bottom", fill="x")
    cv.pack(side="left",    fill="both", expand=True)
    cv.bind_all("<MouseWheel>", lambda e: cv.yview_scroll(-1*(e.delta//120),"units"))

    for ci, col in enumerate(cols):
        tk.Label(sf, text=col.upper(), font=("Helvetica Neue",8,"bold"),
                 fg=C["gold"], bg=C["header"], padx=12, pady=7, anchor="w").grid(
                     row=0, column=ci, sticky="nsew", padx=1, pady=1)

    if not rows:
        tk.Label(sf, text="   No records found.", font=FSM,
                 fg=C["sub"], bg=C["card"]).grid(
                     row=1, column=0, columnspan=max(len(cols),1), pady=20, sticky="w")
    else:
        for ri, row in enumerate(rows):
            bg = C["card"] if ri%2==0 else C["row_alt"]
            for ci, val in enumerate(row):
                fg = color_fn(ri, ci, val, rows) if color_fn else C["text"]
                lbl = tk.Label(sf, text=str(val), font=FM,
                               fg=fg, bg=bg, padx=12, pady=5, anchor="w")
                lbl.grid(row=ri+1, column=ci, sticky="nsew", padx=1, pady=0)
                if on_click:
                    lbl.bind("<Button-1>", lambda e, r=row: on_click(r))
                    lbl.config(cursor="hand2")
                lbl.bind("<Enter>", lambda e, r=ri: _row_hi(sf, r+1, len(cols)))
                lbl.bind("<Leave>", lambda e, r=ri, b=bg: _row_lo(sf, r+1, b))
    return len(rows)

def _row_hi(frame, row, ncols):
    for c in range(ncols):
        try: frame.grid_slaves(row=row, column=c)[0].config(bg=C["hover"])
        except Exception: pass

def _row_lo(frame, row, bg):
    for w in frame.grid_slaves(row=row):
        try: w.config(bg=bg)
        except Exception: pass

# ─────────────────────────────────────────────────────────────
#  MODAL DIALOGS
# ─────────────────────────────────────────────────────────────
class ConfirmDialog(tk.Toplevel):
    def __init__(self, parent, title, message, danger=False):
        super().__init__(parent)
        self.result = False
        self.title(title)
        self.configure(bg=C["card"])
        self.resizable(False, False)
        self.grab_set()
        p = tk.Frame(self, bg=C["card"])
        p.pack(padx=28, pady=24)
        icon  = "⚠" if danger else "?"
        color = C["red"] if danger else C["gold"]
        tk.Label(p, text=icon, font=("Helvetica Neue",26), fg=color, bg=C["card"]).pack()
        tk.Label(p, text=title, font=FB, fg=C["text"], bg=C["card"]).pack(pady=(4,2))
        tk.Label(p, text=message, font=FSM, fg=C["sub"], bg=C["card"],
                 wraplength=300, justify="center").pack(pady=4)
        tk.Frame(p, bg=C["border"], height=1).pack(fill="x", pady=10)
        btns = tk.Frame(p, bg=C["card"])
        btns.pack()
        cancel = tk.Label(btns, text="Cancel", font=FB, fg=C["text"],
                          bg=C["card2"], padx=16, pady=8, cursor="hand2")
        cancel.pack(side="left", padx=4)
        cancel.bind("<Button-1>", lambda _: self.destroy())
        ok_color = C["red"] if danger else C["gold"]
        ok = tk.Label(btns, text="Delete" if danger else "Confirm",
                      font=FB, fg=C["bg"], bg=ok_color, padx=16, pady=8, cursor="hand2")
        ok.pack(side="left", padx=4)
        ok.bind("<Button-1>", lambda _: self._ok())
        self.update_idletasks()
        x = parent.winfo_rootx() + (parent.winfo_width()  - self.winfo_width())  // 2
        y = parent.winfo_rooty() + (parent.winfo_height() - self.winfo_height()) // 2
        self.geometry(f"+{x}+{y}")
        parent.wait_window(self)

    def _ok(self):
        self.result = True
        self.destroy()


class InputDialog(tk.Toplevel):
    def __init__(self, parent, title, prompt, default="", secret=False):
        super().__init__(parent)
        self.result = None
        self.title(title)
        self.configure(bg=C["card"])
        self.resizable(False, False)
        self.grab_set()
        p = tk.Frame(self, bg=C["card"])
        p.pack(padx=28, pady=24)
        tk.Label(p, text=title, font=FB, fg=C["text"], bg=C["card"]).pack(anchor="w")
        tk.Label(p, text=prompt, font=FSM, fg=C["sub"], bg=C["card"]).pack(anchor="w", pady=(4,8))
        self._var = tk.StringVar(value=default)
        e = tk.Entry(p, textvariable=self._var, font=FIN,
                     bg=C["bg"], fg=C["text"], insertbackground=C["gold"],
                     relief="flat", bd=0, width=28, show="●" if secret else "")
        e.pack(ipady=7, pady=4)
        e.select_range(0, "end")
        e.focus()
        e.bind("<Return>", lambda _: self._ok())
        tk.Frame(p, bg=C["border"], height=1).pack(fill="x", pady=10)
        btns = tk.Frame(p, bg=C["card"])
        btns.pack()
        c = tk.Label(btns, text="Cancel", font=FB, fg=C["text"],
                     bg=C["card2"], padx=14, pady=7, cursor="hand2")
        c.pack(side="left", padx=4)
        c.bind("<Button-1>", lambda _: self.destroy())
        ok = tk.Label(btns, text="OK", font=FB, fg=C["bg"],
                      bg=C["gold"], padx=20, pady=7, cursor="hand2")
        ok.pack(side="left", padx=4)
        ok.bind("<Button-1>", lambda _: self._ok())
        self.update_idletasks()
        x = parent.winfo_rootx() + (parent.winfo_width()  - self.winfo_width())  // 2
        y = parent.winfo_rooty() + (parent.winfo_height() - self.winfo_height()) // 2
        self.geometry(f"+{x}+{y}")
        parent.wait_window(self)

    def _ok(self):
        self.result = self._var.get()
        self.destroy()


# ─────────────────────────────────────────────────────────────
#  ACCOUNT DETAIL VIEW
# ─────────────────────────────────────────────────────────────
class AccountDetailView(tk.Frame):
    def __init__(self, parent, card_number, app, on_back):
        super().__init__(parent, bg=C["bg"])
        self._card_no = card_number
        self._app     = app
        self._on_back = on_back
        self._active_subtab = "txn"
        self._build()

    def _build(self):
        acc = get_account(self._card_no)
        if not acc:
            tk.Label(self, text="Account not found.", font=FSM,
                     fg=C["red"], bg=C["bg"]).pack(pady=40)
            return
        name, card, pin, balance, frozen = acc

        # back bar
        topbar = tk.Frame(self, bg=C["bg"])
        topbar.pack(fill="x", padx=24, pady=(14,6))
        back = tk.Label(topbar, text="← Back to Accounts", font=FSM,
                        fg=C["blue"], bg=C["bg"], cursor="hand2")
        back.pack(side="left")
        back.bind("<Button-1>", lambda _: self._on_back())
        ts = datetime.datetime.now().strftime("%d %b %Y  %H:%M")
        tk.Label(topbar, text=ts, font=FSX, fg=C["sub"], bg=C["bg"]).pack(side="right")

        # header card
        hdr = tk.Frame(self, bg=C["card2"])
        hdr.pack(fill="x", padx=24, pady=(0,10))
        left = tk.Frame(hdr, bg=C["card2"])
        left.pack(side="left", padx=20, pady=16, fill="x", expand=True)

        name_row = tk.Frame(left, bg=C["card2"])
        name_row.pack(anchor="w")
        tk.Label(name_row, text=name, font=("Helvetica Neue",17,"bold"),
                 fg=C["text"], bg=C["card2"]).pack(side="left")
        status_color = C["red"] if frozen else C["green"]
        status_text  = "  FROZEN  " if frozen else "  ACTIVE  "
        sf = tk.Frame(name_row, bg=status_color)
        tk.Label(sf, text=status_text, font=("Helvetica Neue",8,"bold"),
                 fg="white", bg=status_color).pack(padx=2, pady=2)
        sf.pack(side="left", padx=(10,0), pady=6)

        tk.Label(left, text=card, font=FM2, fg=C["sub"], bg=C["card2"]).pack(anchor="w")
        tk.Label(left, text=f"₹ {balance:,.2f}",
                 font=("Helvetica Neue",20,"bold"),
                 fg=C["green"], bg=C["card2"]).pack(anchor="w", pady=(4,0))

        # PIN display (right side — full PIN visible to admin)
        right = tk.Frame(hdr, bg=C["card2"])
        right.pack(side="right", padx=24, pady=16)
        tk.Label(right, text="PIN", font=("Helvetica Neue",8,"bold"),
                 fg=C["sub"], bg=C["card2"]).pack()
        tk.Label(right, text=pin, font=FPIN, fg=C["gold"], bg=C["card2"]).pack()
        tk.Label(right, text="(visible to admin only)", font=FSX,
                 fg=C["sub"], bg=C["card2"]).pack()

        # action buttons row
        act_row = tk.Frame(self, bg=C["bg"])
        act_row.pack(fill="x", padx=24, pady=(0,10))
        action_btn(act_row, "⚠  Send Warning",  lambda: self._send_warning(name, card), C["orange"])
        action_btn(act_row, "🔑  Reset PIN",      lambda: self._reset_pin(card),         C["blue"])
        action_btn(act_row, "💰  Adjust Balance", lambda: self._adjust_balance(card),    C["green"])
        if frozen:
            action_btn(act_row, "🔓  Unfreeze", lambda: self._toggle_freeze(card, False), C["green"])
        else:
            action_btn(act_row, "🔒  Freeze",   lambda: self._toggle_freeze(card, True),  C["orange"])
        action_btn(act_row, "🗑  Delete",        lambda: self._delete(name, card),        C["red"])

        # sub-tabs
        tab_bar = tk.Frame(self, bg=C["bg"])
        tab_bar.pack(fill="x", padx=24, pady=(4,0))
        self._subtab_btns = {}
        for label, key in [("Transactions","txn"),("Warnings","warn"),("Admin Notes","notes")]:
            b = tk.Label(tab_bar, text=label, font=FB, padx=16, pady=8,
                         cursor="hand2", fg=C["sub"], bg=C["bg"])
            b.pack(side="left")
            b.bind("<Button-1>", lambda e, k=key: self._subtab(k))
            self._subtab_btns[key] = b

        self._subtab_content = tk.Frame(self, bg=C["bg"])
        self._subtab_content.pack(fill="both", expand=True)
        self._subtab(self._active_subtab)

    def _subtab(self, key):
        self._active_subtab = key
        for k, b in self._subtab_btns.items():
            b.config(fg=C["gold"] if k==key else C["sub"],
                     bg=C["card2"] if k==key else C["bg"])
        for w in self._subtab_content.winfo_children(): w.destroy()

        if key == "txn":
            _, rows = db_query(
                "SELECT ts,type,amount,balance,note FROM transactions "
                "WHERE card_number=? ORDER BY id DESC LIMIT 100", (self._card_no,))
            disp = [(ts,t,f"₹{a:,.2f}",f"₹{b:,.2f}",note or "—")
                    for ts,t,a,b,note in rows]
            scrollable_table(self._subtab_content,
                             ["Date","Type","Amount","Balance","Note"],
                             disp, color_fn=self._txn_color, padx=0)

        elif key == "warn":
            rows = get_warnings(self._card_no)
            disp = [(ts, msg, "✓ Seen" if seen else "● Unread")
                    for _,_,msg,ts,seen in rows]

            def warn_color(ri, ci, val, rows):
                if ci == 2:
                    return C["sub"] if "Seen" in str(val) else C["orange"]
                return C["text"]

            scrollable_table(self._subtab_content,
                             ["Date","Warning Message","Status"],
                             disp, color_fn=warn_color, padx=0)
            note_f = tk.Frame(self._subtab_content, bg=C["bg"])
            note_f.pack(fill="x", pady=4, padx=4)
            tk.Label(note_f,
                     text="  Warnings appear on the user's screen at their next login.",
                     font=FSX, fg=C["sub"], bg=C["bg"]).pack(anchor="w")

        elif key == "notes":
            rows = get_notes(self._card_no)
            disp = [(ts, note) for _, note, ts in rows]
            scrollable_table(self._subtab_content, ["Date","Admin Note"], disp,
                             color_fn=lambda ri,ci,v,r:
                                 C["sub"] if ci==0 else C["text"],
                             padx=0)
            add_f = tk.Frame(self._subtab_content, bg=C["card2"])
            add_f.pack(fill="x", padx=0, pady=6)
            inner = tk.Frame(add_f, bg=C["card2"])
            inner.pack(fill="x", padx=12, pady=10)
            self._note_var = tk.StringVar()
            e = tk.Entry(inner, textvariable=self._note_var, font=FIN,
                         bg=C["bg"], fg=C["text"], insertbackground=C["gold"],
                         relief="flat", bd=0)
            e.pack(side="left", fill="x", expand=True, ipady=5, padx=(0,8))
            e.bind("<Return>", lambda _: self._add_note())
            save = tk.Label(inner, text="Add Note", font=FB,
                            fg=C["bg"], bg=C["gold"], padx=12, pady=5, cursor="hand2")
            save.pack(side="right")
            save.bind("<Button-1>", lambda _: self._add_note())

    def _add_note(self):
        note = self._note_var.get().strip()
        if not note: return
        add_note(self._card_no, note)
        audit("NOTE ADDED", f"card={self._card_no}")
        self._note_var.set("")
        self._subtab("notes")

    def _send_warning(self, name, card):
        dlg = InputDialog(self._app, "Send Warning",
                          f"Message for {name}:\n(shown at their next login)")
        if dlg.result and dlg.result.strip():
            send_warning(card, dlg.result.strip())
            messagebox.showinfo("Sent", f"Warning sent to {name}.", parent=self._app)
            self._subtab("warn")

    def _reset_pin(self, card):
        dlg = InputDialog(self._app, "Reset PIN",
                          "Enter new 4-digit PIN:", secret=True)
        if dlg.result:
            p = dlg.result.strip()
            if len(p) == 4 and p.isdigit():
                reset_pin(card, p)
                messagebox.showinfo("Done", "PIN has been reset.", parent=self._app)
                self._refresh()
            else:
                messagebox.showerror("Error", "PIN must be 4 digits.", parent=self._app)

    def _adjust_balance(self, card):
        current = get_account(card)[3]
        dlg = InputDialog(self._app, "Adjust Balance",
                          f"Current: ₹{current:,.2f}\nEnter new balance:",
                          default=str(round(current, 2)))
        if dlg.result:
            try:
                new_bal = float(dlg.result.strip())
                assert new_bal >= 0
                adjust_balance(card, new_bal)
                ts = datetime.datetime.now().strftime("%d %b %Y %H:%M")
                db_exec("INSERT INTO transactions (card_number,type,amount,balance,note,ts) "
                        "VALUES (?,?,?,?,?,?)",
                        (card, "ADMIN_ADJUST", abs(new_bal-current), new_bal,
                         "Admin balance adjustment", ts))
                messagebox.showinfo("Done", f"Balance set to ₹{new_bal:,.2f}",
                                    parent=self._app)
                self._refresh()
            except Exception:
                messagebox.showerror("Error", "Invalid amount.", parent=self._app)

    def _toggle_freeze(self, card, state):
        acc = get_account(card)
        name = acc[0] if acc else card
        action = "freeze" if state else "unfreeze"
        dlg = ConfirmDialog(self._app,
                            f"{'Freeze' if state else 'Unfreeze'} Account",
                            f"Are you sure you want to {action} {name}'s account?",
                            danger=state)
        if dlg.result:
            freeze_account(card, state)
            messagebox.showinfo("Done",
                f"Account {'frozen' if state else 'unfrozen'}.",
                parent=self._app)
            self._refresh()

    def _delete(self, name, card):
        dlg = ConfirmDialog(self._app, "Delete Account",
                            f"Permanently delete {name}'s account?\n\n"
                            "All transactions, warnings, and notes will be erased. "
                            "This cannot be undone.",
                            danger=True)
        if dlg.result:
            delete_account(card)
            messagebox.showinfo("Deleted",
                f"{name}'s account has been deleted.", parent=self._app)
            self._on_back()

    def _refresh(self):
        for w in self.winfo_children(): w.destroy()
        self._build()

    @staticmethod
    def _txn_color(ri, ci, val, rows):
        if ci == 1:
            t = str(val)
            if "DEPOSIT" in t or "IN" in t:     return C["green"]
            if "WITHDRAWAL" in t or "OUT" in t: return C["red"]
            if "ADMIN" in t:                    return C["purple"]
        if ci == 2 and "₹" in str(val):
            t = str(rows[ri][1]) if len(rows[ri]) > 1 else ""
            return C["green"] if ("DEPOSIT" in t or "IN" in t) else C["red"]
        return C["text"]


# ─────────────────────────────────────────────────────────────
#  LOGIN WINDOW
# ─────────────────────────────────────────────────────────────
class LoginWindow(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Neetik's ATM — Admin")
        self.geometry("440x520")
        self.resizable(False, False)
        self.configure(bg=C["bg"])
        self._center()
        self._attempts = 0
        self._locked   = False
        self._build()

    def _center(self):
        self.update_idletasks()
        x = (self.winfo_screenwidth()  - 440) // 2
        y = (self.winfo_screenheight() - 520) // 2
        self.geometry(f"440x520+{x}+{y}")

    def _build(self):
        bar = tk.Frame(self, bg=C["bg"])
        bar.pack(fill="x", padx=28, pady=(22,0))
        dot = tk.Canvas(bar, width=10, height=10, bg=C["bg"], highlightthickness=0)
        dot.create_oval(0,0,10,10, fill=C["gold"], outline="")
        dot.pack(side="left", padx=(0,8), pady=2)
        tk.Label(bar, text="NEETIK'S ATM", font=("Helvetica Neue",10,"bold"),
                 fg=C["gold"], bg=C["bg"]).pack(side="left")

        self._panel = tk.Frame(self, bg=C["card"])
        self._panel.pack(fill="both", expand=True, padx=28, pady=16)

        sh = tk.Canvas(self._panel, width=72, height=82,
                       bg=C["card"], highlightthickness=0)
        sh.pack(pady=(30,0))
        pts = [36,4, 66,16, 66,40, 36,60, 6,40, 6,16]
        sh.create_polygon(pts, fill=C["card2"], outline=C["gold"], width=2)
        sh.create_rectangle(24,38,48,52, fill=C["gold"], outline="")
        sh.create_arc(27,27,45,43, start=0, extent=180,
                      outline=C["gold"], width=3, fill="")
        sh.create_oval(33,41,39,47, fill=C["card"], outline="")

        tk.Label(self._panel, text="Admin Panel", font=FT,
                 fg=C["text"], bg=C["card"]).pack(pady=(8,2))
        tk.Label(self._panel,
                 text="Restricted  •  Authorised personnel only",
                 font=FSM, fg=C["sub"], bg=C["card"]).pack()
        tk.Frame(self._panel, bg=C["border"], height=1).pack(
            fill="x", padx=30, pady=18)

        tk.Label(self._panel, text="ADMIN PASSWORD",
                 font=("Helvetica Neue",8,"bold"),
                 fg=C["sub"], bg=C["card"]).pack(anchor="w", padx=34)
        ef = tk.Frame(self._panel, bg=C["card"])
        ef.pack(fill="x", padx=30, pady=4)
        self._ul = tk.Canvas(ef, height=2, bg=C["card"], highlightthickness=0)
        self._ul.pack(fill="x", side="bottom")
        self._ul.create_line(0,1,500,1, fill=C["border"], width=2)

        self._pw = tk.StringVar()
        self._pw_entry = tk.Entry(ef, textvariable=self._pw, show="●",
                                  font=FIN, bg=C["card"], fg=C["text"],
                                  insertbackground=C["gold"], relief="flat", bd=0)
        self._pw_entry.pack(fill="x", ipady=8, side="left", expand=True)
        self._pw_entry.bind("<FocusIn>",
            lambda _: self._ul.create_line(0,1,500,1,fill=C["gold"],width=2))
        self._pw_entry.bind("<FocusOut>",
            lambda _: self._ul.create_line(0,1,500,1,fill=C["border"],width=2))
        self._pw_entry.bind("<Return>", lambda _: self._attempt())
        self._pw_entry.focus()

        self._show = False
        eye = tk.Label(ef, text="👁", font=FSM,
                       fg=C["sub"], bg=C["card"], cursor="hand2")
        eye.pack(side="right", padx=6)
        eye.bind("<Button-1>", lambda _: self._toggle(eye))

        self._err = tk.Label(self._panel, text="", font=FSM,
                             fg=C["red"], bg=C["card"])
        self._err.pack(pady=6)

        btn = tk.Label(self._panel, text="Unlock  →", font=FB,
                       bg=C["gold"], fg=C["bg"], pady=12,
                       cursor="hand2", width=22)
        btn.pack(pady=4)
        btn.bind("<Button-1>", lambda _: self._attempt())
        btn.bind("<Enter>",    lambda _: btn.config(bg=C["gold_dim"]))
        btn.bind("<Leave>",    lambda _: btn.config(bg=C["gold"]))

        tk.Label(self._panel, text=f"DB: {os.path.basename(DB_PATH)}",
                 font=("Helvetica Neue",7), fg=C["sub"],
                 bg=C["card"]).pack(side="bottom", pady=10)

    def _toggle(self, eye):
        self._show = not self._show
        self._pw_entry.config(show="" if self._show else "●")
        eye.config(fg=C["gold"] if self._show else C["sub"])

    def _attempt(self):
        if self._locked: return
        h = hashlib.sha256(self._pw.get().encode()).hexdigest()
        if h == ADMIN_HASH:
            audit("LOGIN SUCCESS")
            self.destroy()
            AdminPanel().mainloop()
        else:
            self._attempts += 1
            self._pw.set("")
            audit("LOGIN FAIL", f"attempt={self._attempts}")
            if self._attempts >= 5:
                self._locked = True
                self._err.config(text="Too many attempts. Locked.")
                self.after(2000, self.destroy)
            else:
                self._err.config(
                    text=f"Incorrect password — {5-self._attempts} attempt(s) left")
            # shake animation
            def shake(i=0):
                offsets = [12,-12,9,-9,6,-6,3,-3,0]
                if i >= len(offsets): return
                self._panel.place(x=28+offsets[i], y=16,
                                  width=self.winfo_width()-56,
                                  height=self.winfo_height()-56)
                if offsets[i] == 0:
                    self._panel.place_forget()
                    self._panel.pack(fill="both", expand=True, padx=28, pady=16)
                else:
                    self.after(36, lambda: shake(i+1))
            shake()


# ─────────────────────────────────────────────────────────────
#  MAIN ADMIN PANEL
# ─────────────────────────────────────────────────────────────
class AdminPanel(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Neetik's ATM — Admin Panel")
        self.geometry("1080x700")
        self.minsize(820, 560)
        self.configure(bg=C["bg"])
        self._center()
        ensure_schema()
        self._build()

    def _center(self):
        self.update_idletasks()
        x = (self.winfo_screenwidth()  - 1080) // 2
        y = (self.winfo_screenheight() - 700)  // 2
        self.geometry(f"1080x700+{x}+{y}")

    def _build(self):
        self._sb = tk.Frame(self, bg=C["panel"], width=215)
        self._sb.pack(side="left", fill="y")
        self._sb.pack_propagate(False)
        self._build_sidebar()
        self._main = tk.Frame(self, bg=C["bg"])
        self._main.pack(side="left", fill="both", expand=True)
        self._show_tab("overview")

    def _build_sidebar(self):
        sb = self._sb
        logo = tk.Frame(sb, bg=C["panel"])
        logo.pack(fill="x", padx=18, pady=(22,0))
        dot = tk.Canvas(logo, width=10, height=10, bg=C["panel"], highlightthickness=0)
        dot.create_oval(0,0,10,10, fill=C["gold"], outline="")
        dot.pack(side="left", padx=(0,7), pady=2)
        tk.Label(logo, text="NEETIK'S ATM", font=("Helvetica Neue",9,"bold"),
                 fg=C["gold"], bg=C["panel"]).pack(side="left")
        tk.Label(sb, text="ADMIN CONTROL PANEL",
                 font=("Helvetica Neue",7,"bold"),
                 fg=C["sub"], bg=C["panel"]).pack(anchor="w", padx=18, pady=(3,14))
        tk.Frame(sb, bg=C["border"], height=1).pack(fill="x", padx=14, pady=(0,10))

        self._nav_btns = {}
        nav = [
            ("📊", "Overview",      "overview"),
            ("👤", "Accounts",      "accounts"),
            ("💳", "Transactions",  "transactions"),
            ("⚠",  "Warnings",      "warnings"),
            ("📋", "Audit Log",     "audit"),
            ("🔍", "Search",        "search"),
            ("💾", "Export Data",   "export"),
        ]
        for icon, label, key in nav:
            f = tk.Frame(sb, bg=C["panel"], cursor="hand2")
            f.pack(fill="x", padx=8, pady=1)
            inner = tk.Frame(f, bg=C["panel"])
            inner.pack(fill="x", padx=10, pady=9)
            tk.Label(inner, text=icon, font=("Helvetica Neue",12),
                     bg=C["panel"], fg=C["text"]).pack(side="left", padx=(0,10))
            lbl = tk.Label(inner, text=label, font=FB,
                           bg=C["panel"], fg=C["text"])
            lbl.pack(side="left")
            self._nav_btns[key] = (f, lbl, inner)
            for w in [f, inner, lbl]:
                w.bind("<Button-1>", lambda e, k=key: self._show_tab(k))

        tk.Frame(sb, bg=C["border"], height=1).pack(
            fill="x", padx=14, side="bottom", pady=(0,6))
        db_ok = os.path.exists(DB_PATH)
        tk.Label(sb,
                 text="● DB Connected" if db_ok else "✗ DB Missing",
                 font=FSX,
                 fg=C["green"] if db_ok else C["red"],
                 bg=C["panel"]).pack(side="bottom", anchor="w", padx=18, pady=(0,4))
        tk.Label(sb, text=os.path.basename(DB_PATH),
                 font=("Helvetica Neue",7), fg=C["sub"],
                 bg=C["panel"]).pack(side="bottom", anchor="w", padx=18)

    def _show_tab(self, key):
        for k, (f, lbl, inner) in self._nav_btns.items():
            active = k == key
            col = C["card2"] if active else C["panel"]
            for w in [f, lbl, inner] + list(inner.winfo_children()):
                try: w.config(bg=col)
                except Exception: pass
            lbl.config(fg=C["gold"] if active else C["text"])
        for w in self._main.winfo_children(): w.destroy()
        {
            "overview":     self._tab_overview,
            "accounts":     self._tab_accounts,
            "transactions": self._tab_transactions,
            "warnings":     self._tab_warnings,
            "audit":        self._tab_audit,
            "search":       self._tab_search,
            "export":       self._tab_export,
        }[key]()

    def _hdr(self, title, subtitle, refresh_key=None):
        m = self._main
        hdr = tk.Frame(m, bg=C["bg"])
        hdr.pack(fill="x", padx=24, pady=(18,10))
        ts = datetime.datetime.now().strftime("%d %b %Y  %H:%M")
        right = tk.Frame(hdr, bg=C["bg"])
        right.pack(side="right")
        tk.Label(right, text=ts, font=FSX, fg=C["sub"], bg=C["bg"]).pack(side="right")
        if refresh_key:
            ref = tk.Label(right, text=" ⟳  Refresh  ", font=FSM,
                           fg=C["blue"], bg=C["bg"], cursor="hand2")
            ref.pack(side="right", padx=8)
            ref.bind("<Button-1>", lambda _: self._show_tab(refresh_key))
        tk.Label(hdr, text=title, font=FT, fg=C["text"], bg=C["bg"]).pack(anchor="w")
        tk.Label(hdr, text=subtitle, font=FSM, fg=C["sub"], bg=C["bg"]).pack(anchor="w")
        tk.Frame(m, bg=C["border"], height=1).pack(fill="x", padx=24, pady=(0,10))

    # ── OVERVIEW ─────────────────────────────────
    def _tab_overview(self):
        self._hdr("Overview", "Live ATM system snapshot", "overview")
        m = self._main
        stats = get_stats()
        row1 = tk.Frame(m, bg=C["bg"])
        row1.pack(fill="x", padx=24, pady=(0,12))
        stat_data = [
            ("👤", "Accounts",       str(stats["accounts"]),            C["blue"],   C["blue_bg"]),
            ("💳", "Transactions",    str(stats["transactions"]),        C["purple"], C["purple_bg"]),
            ("💰", "Total Balance",   f"₹{stats['total_balance']:,.2f}", C["green"],  C["green_bg"]),
            ("⬆",  "Total Deposited", f"₹{stats['deposits']:,.2f}",     C["gold"],   C["orange_bg"]),
            ("⬇",  "Total Withdrawn", f"₹{stats['withdrawals']:,.2f}",  C["red"],    C["red_bg"]),
            ("🔒", "Frozen",          str(stats["frozen"]),              C["orange"], C["orange_bg"]),
            ("⚠",  "Unread Warns",    str(stats["warnings"]),            C["orange"], C["orange_bg"]),
        ]
        for i, (icon, label, value, color, bg) in enumerate(stat_data):
            sc = tk.Frame(row1, bg=bg)
            sc.grid(row=0, column=i, padx=3, sticky="nsew")
            row1.columnconfigure(i, weight=1)
            tk.Label(sc, text=icon, font=("Helvetica Neue",15),
                     fg=color, bg=bg).pack(anchor="w", padx=10, pady=(9,0))
            tk.Label(sc, text=label, font=("Helvetica Neue",7,"bold"),
                     fg=C["sub"], bg=bg).pack(anchor="w", padx=10)
            tk.Label(sc, text=value, font=("Helvetica Neue",12,"bold"),
                     fg=C["text"], bg=bg).pack(anchor="w", padx=10, pady=(0,9))

        section_label(m, "RECENT TRANSACTIONS")
        _, rows = db_query(
            "SELECT ts, card_number, type, amount, balance FROM transactions "
            "ORDER BY id DESC LIMIT 8")
        disp = [(ts,"••••"+card.replace(" ","")[-4:],t,f"₹{a:,.2f}",f"₹{b:,.2f}")
                for ts,card,t,a,b in rows] if rows else []
        scrollable_table(m, ["Date","Card","Type","Amount","Balance"],
                         disp, color_fn=self._txn_color)

    # ── ACCOUNTS ─────────────────────────────────
    def _tab_accounts(self, _detail_card=None):
        if _detail_card:
            for w in self._main.winfo_children(): w.destroy()
            v = AccountDetailView(self._main, _detail_card, self,
                                  on_back=lambda: self._tab_accounts())
            v.pack(fill="both", expand=True)
            return

        self._hdr("Accounts",
                  "All registered accounts — click a row for full details & controls",
                  "accounts")
        m = self._main
        rows = get_all_accounts()
        disp = []
        for name, card, pin, balance, frozen, warns in rows:
            status = "🔒 Frozen" if frozen else "✓ Active"
            warn_s = f"⚠ {warns}" if warns else "—"
            disp.append((name, card, pin, f"₹{balance:,.2f}", status, warn_s))

        def acc_color(ri, ci, val, rows):
            if ci == 2: return C["gold"]
            if ci == 3: return C["green"]
            if ci == 4: return C["red"] if "Frozen" in str(val) else C["green"]
            if ci == 5 and val != "—": return C["orange"]
            return C["text"]

        count = scrollable_table(m,
            ["Name","Card Number","PIN","Balance","Status","Warnings"],
            disp, color_fn=acc_color,
            on_click=lambda row: self._tab_accounts(row[1]))
        tk.Label(m, text=f"  {count} account(s)  •  Click any row to manage",
                 font=FSX, fg=C["sub"], bg=C["bg"]).pack(anchor="w", padx=24, pady=4)

    # ── TRANSACTIONS ─────────────────────────────
    def _tab_transactions(self):
        self._hdr("Transactions", "Full ledger — last 500 entries", "transactions")
        m = self._main
        fbar = tk.Frame(m, bg=C["bg"])
        fbar.pack(fill="x", padx=24, pady=(0,8))
        self._txn_btns = {}
        self._txn_filter = "ALL"
        for label, val in [("All","ALL"),("Deposits","DEPOSIT"),
                           ("Withdrawals","WITHDRAWAL"),("Transfers","TRANSFER"),
                           ("Admin","ADMIN")]:
            b = tk.Label(fbar, text=label, font=FSM, padx=10, pady=5,
                         cursor="hand2",
                         fg=C["bg"] if val=="ALL" else C["sub"],
                         bg=C["gold"] if val=="ALL" else C["border"])
            b.pack(side="left", padx=(0,4))
            b.bind("<Button-1>", lambda e, v=val: self._filter_txn(v))
            self._txn_btns[val] = b
        self._txn_frame = tk.Frame(m, bg=C["bg"])
        self._txn_frame.pack(fill="both", expand=True)
        self._render_txn("ALL")

    def _filter_txn(self, val):
        self._txn_filter = val
        for v, b in self._txn_btns.items():
            b.config(fg=C["bg"] if v==val else C["sub"],
                     bg=C["gold"] if v==val else C["border"])
        for w in self._txn_frame.winfo_children(): w.destroy()
        self._render_txn(val)

    def _render_txn(self, filt):
        if filt == "ALL":
            _, rows = db_query(
                "SELECT ts,card_number,type,amount,balance,note "
                "FROM transactions ORDER BY id DESC LIMIT 500")
        elif filt == "TRANSFER":
            _, rows = db_query(
                "SELECT ts,card_number,type,amount,balance,note "
                "FROM transactions WHERE type LIKE 'TRANSFER%' "
                "ORDER BY id DESC LIMIT 500")
        elif filt == "ADMIN":
            _, rows = db_query(
                "SELECT ts,card_number,type,amount,balance,note "
                "FROM transactions WHERE type LIKE 'ADMIN%' "
                "ORDER BY id DESC LIMIT 500")
        else:
            _, rows = db_query(
                "SELECT ts,card_number,type,amount,balance,note "
                "FROM transactions WHERE type=? ORDER BY id DESC LIMIT 500",
                (filt,))
        disp = [(ts,"••••"+card.replace(" ","")[-4:],t,
                 f"₹{a:,.2f}",f"₹{b:,.2f}",note or "—")
                for ts,card,t,a,b,note in rows] if rows else []
        cnt = scrollable_table(self._txn_frame,
            ["Date","Card","Type","Amount","Balance","Note"],
            disp, color_fn=self._txn_color)
        tk.Label(self._txn_frame, text=f"  {cnt} record(s)",
                 font=FSX, fg=C["sub"], bg=C["bg"]).pack(
                     anchor="w", padx=24, pady=4)

    # ── WARNINGS ─────────────────────────────────
    def _tab_warnings(self):
        self._hdr("Warnings", "Send and manage warnings to users", "warnings")
        m = self._main

        comp = tk.Frame(m, bg=C["card2"])
        comp.pack(fill="x", padx=24, pady=(0,10))
        inner = tk.Frame(comp, bg=C["card2"])
        inner.pack(fill="x", padx=16, pady=12)
        tk.Label(inner, text="⚠  Send New Warning", font=FB,
                 fg=C["orange"], bg=C["card2"]).pack(anchor="w", pady=(0,8))
        r1 = tk.Frame(inner, bg=C["card2"])
        r1.pack(fill="x")
        tk.Label(r1, text="Card Number:", font=FSM,
                 fg=C["sub"], bg=C["card2"]).pack(side="left", padx=(0,6))
        self._warn_card = tk.StringVar()
        tk.Entry(r1, textvariable=self._warn_card, font=FIN,
                 bg=C["bg"], fg=C["text"], insertbackground=C["gold"],
                 relief="flat", bd=0, width=22).pack(side="left", ipady=5)
        r2 = tk.Frame(inner, bg=C["card2"])
        r2.pack(fill="x", pady=(8,0))
        tk.Label(r2, text="Message:", font=FSM,
                 fg=C["sub"], bg=C["card2"]).pack(side="left", padx=(0,6))
        self._warn_msg = tk.StringVar()
        me = tk.Entry(r2, textvariable=self._warn_msg, font=FIN,
                      bg=C["bg"], fg=C["text"], insertbackground=C["gold"],
                      relief="flat", bd=0, width=40)
        me.pack(side="left", ipady=5)
        me.bind("<Return>", lambda _: self._quick_warn())
        sb2 = tk.Label(inner, text="Send Warning", font=FB,
                       fg=C["bg"], bg=C["orange"], padx=14, pady=7, cursor="hand2")
        sb2.pack(side="right", pady=(8,0))
        sb2.bind("<Button-1>", lambda _: self._quick_warn())

        section_label(m, "ALL WARNINGS")
        _, rows = db_query(
            "SELECT w.id, a.name, w.card_number, w.message, w.ts, w.seen "
            "FROM warnings w LEFT JOIN accounts a ON a.card_number=w.card_number "
            "ORDER BY w.id DESC")
        disp = [(name or "Unknown",
                 "••••"+card.replace(" ","")[-4:],
                 msg, ts, "✓ Seen" if seen else "● Unread")
                for _,name,card,msg,ts,seen in rows] if rows else []
        scrollable_table(m, ["Account","Card","Message","Sent At","Status"],
                         disp,
                         color_fn=lambda ri,ci,v,r:
                             C["sub"]    if ci==4 and "Seen" in str(v) else
                             C["orange"] if ci==4 else C["text"])

    def _quick_warn(self):
        card = self._warn_card.get().strip()
        msg  = self._warn_msg.get().strip()
        if not card or not msg:
            messagebox.showwarning("Missing",
                "Enter both a card number and a message.", parent=self)
            return
        acc = get_account(card)
        if not acc:
            messagebox.showerror("Not Found",
                "No account with that card number.", parent=self)
            return
        send_warning(card, msg)
        messagebox.showinfo("Sent", f"Warning sent to {acc[0]}.", parent=self)
        self._show_tab("warnings")

    # ── AUDIT LOG ────────────────────────────────
    def _tab_audit(self):
        self._hdr("Audit Log", f"Admin actions recorded in  {LOG_PATH}", "audit")
        m = self._main
        tb = tk.Frame(m, bg=C["bg"])
        tb.pack(fill="x", padx=24, pady=(0,8))
        cl = tk.Label(tb, text="🗑  Clear Log", font=FSM,
                      fg=C["red"], bg=C["bg"], cursor="hand2")
        cl.pack(side="right")
        cl.bind("<Button-1>", lambda _: self._clear_log())

        if not os.path.exists(LOG_PATH):
            tk.Label(m, text="  No audit log yet. Actions will be recorded here.",
                     font=FSM, fg=C["sub"], bg=C["bg"]).pack(
                         pady=20, anchor="w", padx=24)
            return

        try:
            with open(LOG_PATH, "r", encoding="utf-8") as f:
                lines = f.readlines()[-200:]
        except Exception:
            lines = []

        lines = list(reversed(lines))
        wrap = tk.Frame(m, bg=C["card"])
        wrap.pack(fill="both", expand=True, padx=24)
        cv  = tk.Canvas(wrap, bg=C["card"], highlightthickness=0)
        sbv = tk.Scrollbar(wrap, orient="vertical", command=cv.yview)
        sf  = tk.Frame(cv, bg=C["card"])
        sf.bind("<Configure>", lambda e: cv.configure(scrollregion=cv.bbox("all")))
        cv.create_window((0,0), window=sf, anchor="nw")
        cv.configure(yscrollcommand=sbv.set)
        sbv.pack(side="right", fill="y")
        cv.pack(side="left",   fill="both", expand=True)
        cv.bind_all("<MouseWheel>",
                    lambda e: cv.yview_scroll(-1*(e.delta//120),"units"))

        for i, line in enumerate(lines):
            parts = line.strip().split(" | ")
            bg    = C["card"] if i%2==0 else C["row_alt"]
            row   = tk.Frame(sf, bg=bg)
            row.pack(fill="x")
            ts_col  = parts[0] if len(parts) > 0 else ""
            act_col = parts[1] if len(parts) > 1 else ""
            det_col = parts[2] if len(parts) > 2 else ""
            color = (C["red"]    if any(k in act_col for k in ("DELETE","FAIL")) else
                     C["orange"] if any(k in act_col for k in ("FREEZE","WARN")) else
                     C["green"]  if "LOGIN SUCCESS" in act_col else
                     C["blue"]   if any(k in act_col for k in ("RESET","ADJUST")) else
                     C["purple"] if "EXPORT" in act_col else C["text"])
            tk.Label(row, text=ts_col,  font=FM, fg=C["sub"],  bg=bg,
                     padx=12, pady=4, anchor="w", width=22).pack(side="left")
            tk.Label(row, text=act_col, font=FM, fg=color,     bg=bg,
                     padx=12, pady=4, anchor="w", width=26).pack(side="left")
            tk.Label(row, text=det_col, font=FM, fg=C["sub"],  bg=bg,
                     padx=12, pady=4, anchor="w").pack(side="left")

        tk.Label(m, text=f"  {len(lines)} entries",
                 font=FSX, fg=C["sub"], bg=C["bg"]).pack(
                     anchor="w", padx=24, pady=4)

    def _clear_log(self):
        dlg = ConfirmDialog(self, "Clear Audit Log",
                            "Permanently erase all logged admin actions?",
                            danger=True)
        if dlg.result:
            try:
                open(LOG_PATH, "w").close()
            except Exception:
                pass
            self._show_tab("audit")

    # ── SEARCH ───────────────────────────────────
    def _tab_search(self):
        self._hdr("Search", "Search by name, card, note, or transaction type")
        m = self._main
        sf = tk.Frame(m, bg=C["card2"])
        sf.pack(fill="x", padx=24, pady=(0,10))
        inner = tk.Frame(sf, bg=C["card2"])
        inner.pack(fill="x", padx=16, pady=12)
        tk.Label(inner, text="🔍", font=("Helvetica Neue",14),
                 fg=C["sub"], bg=C["card2"]).pack(side="left", padx=(0,8))
        self._sq = tk.StringVar()
        se = tk.Entry(inner, textvariable=self._sq, font=FIN,
                      bg=C["bg"], fg=C["text"],
                      insertbackground=C["gold"], relief="flat", bd=0)
        se.pack(side="left", fill="x", expand=True, ipady=5)
        se.bind("<Return>", lambda _: self._do_search())
        se.focus()
        sb2 = tk.Label(inner, text=" Search ", font=FB,
                       fg=C["bg"], bg=C["gold"], padx=12, pady=5, cursor="hand2")
        sb2.pack(side="right")
        sb2.bind("<Button-1>", lambda _: self._do_search())
        self._sr = tk.Frame(m, bg=C["bg"])
        self._sr.pack(fill="both", expand=True)

    def _do_search(self):
        q = self._sq.get().strip()
        for w in self._sr.winfo_children(): w.destroy()
        if not q: return
        t = f"%{q}%"

        _, ar = db_query(
            "SELECT name, card_number, pin, balance, COALESCE(frozen,0) "
            "FROM accounts WHERE name LIKE ? OR card_number LIKE ?", (t, t))
        if ar:
            section_label(self._sr, "ACCOUNTS")
            disp = [(n, card, pin, f"₹{b:,.2f}",
                     "🔒 Frozen" if frz else "✓ Active")
                    for n,card,pin,b,frz in ar]
            scrollable_table(self._sr,
                ["Name","Card Number","PIN","Balance","Status"], disp,
                color_fn=lambda ri,ci,v,r:
                    C["gold"]   if ci==2 else
                    C["green"]  if ci==3 else
                    C["red"]    if ci==4 and "Frozen" in str(v) else
                    C["green"]  if ci==4 else C["text"],
                on_click=lambda row: self._tab_accounts(row[1]))

        _, tr = db_query(
            "SELECT ts,card_number,type,amount,balance,note FROM transactions "
            "WHERE card_number LIKE ? OR note LIKE ? OR type LIKE ? "
            "ORDER BY id DESC LIMIT 100", (t, t, t))
        if tr:
            section_label(self._sr, "TRANSACTIONS")
            disp = [(ts,"••••"+card.replace(" ","")[-4:],typ,
                     f"₹{a:,.2f}",f"₹{b:,.2f}",note or "—")
                    for ts,card,typ,a,b,note in tr]
            scrollable_table(self._sr,
                ["Date","Card","Type","Amount","Balance","Note"],
                disp, color_fn=self._txn_color)

        if not ar and not tr:
            tk.Label(self._sr, text=f'  No results for "{q}"',
                     font=FSM, fg=C["sub"], bg=C["bg"]).pack(
                         pady=20, anchor="w", padx=24)

    # ── EXPORT ───────────────────────────────────
    def _tab_export(self):
        self._hdr("Export Data", "Download any table or log as a file")
        m = self._main
        exports = [
            ("👤  Export All Accounts",
             "accounts",
             "SELECT name, card_number, pin, balance, COALESCE(frozen,0) "
             "FROM accounts ORDER BY name",
             ["Name","Card Number","PIN","Balance","Frozen"]),
            ("💳  Export All Transactions",
             "transactions",
             "SELECT ts,card_number,type,amount,balance,note "
             "FROM transactions ORDER BY id DESC",
             ["Date","Card","Type","Amount","Balance","Note"]),
            ("⚠   Export All Warnings",
             "warnings",
             "SELECT w.ts, w.card_number, a.name, w.message, w.seen "
             "FROM warnings w LEFT JOIN accounts a ON a.card_number=w.card_number "
             "ORDER BY w.id DESC",
             ["Date","Card","Name","Message","Seen"]),
            ("📋  Export Audit Log",
             "audit_log", None, None),
        ]
        for label, fname, sql, cols in exports:
            row = tk.Frame(m, bg=C["card2"])
            row.pack(fill="x", padx=24, pady=5)
            inner = tk.Frame(row, bg=C["card2"])
            inner.pack(fill="x", padx=18, pady=14)
            tk.Label(inner, text=label, font=FB,
                     fg=C["text"], bg=C["card2"]).pack(side="left")
            btn = tk.Label(inner, text="Download CSV", font=FSM,
                           fg=C["bg"], bg=C["gold"], padx=12, pady=6, cursor="hand2")
            btn.pack(side="right")
            btn.bind("<Button-1>",
                     lambda e, f=fname, s=sql, c=cols: self._export(f, s, c))

        tk.Frame(m, bg=C["border"], height=1).pack(fill="x", padx=24, pady=14)
        tk.Label(m,
                 text="⚠  Exported files may contain sensitive data including PINs.\n"
                      "    Store securely and do not share.",
                 font=FSM, fg=C["orange"], bg=C["bg"],
                 justify="left").pack(anchor="w", padx=24)

    def _export(self, fname, sql, cols):
        path = filedialog.asksaveasfilename(
            parent=self,
            defaultextension=".csv",
            initialfile=f"neetik_{fname}_{datetime.date.today()}.csv",
            filetypes=[("CSV files","*.csv"),("All files","*.*")])
        if not path: return
        try:
            if fname == "audit_log":
                if os.path.exists(LOG_PATH):
                    shutil.copy(LOG_PATH, path)
                    messagebox.showinfo("Exported",
                        f"Audit log saved to:\n{path}", parent=self)
                else:
                    messagebox.showwarning("Empty",
                        "No audit log found.", parent=self)
                return
            _, rows = db_query(sql)
            with open(path, "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                w.writerow(cols)
                w.writerows(rows)
            audit("EXPORT", f"table={fname} path={path}")
            messagebox.showinfo("Exported",
                f"{len(rows)} records saved to:\n{path}", parent=self)
        except Exception as ex:
            messagebox.showerror("Error", str(ex), parent=self)

    # ── color helpers ─────────────────────────────
    @staticmethod
    def _txn_color(ri, ci, val, rows):
        if ci == 2:
            t = str(val)
            if "DEPOSIT" in t or "IN" in t:      return C["green"]
            if "WITHDRAWAL" in t or "OUT" in t:  return C["red"]
            if "ADMIN" in t:                     return C["purple"]
        if ci == 3 and "₹" in str(val):
            t = str(rows[ri][2]) if len(rows[ri]) > 2 else ""
            return C["green"] if ("DEPOSIT" in t or "IN" in t) else C["red"]
        return C["text"]


# ─────────────────────────────────────────────────────────────
#  ENTRY POINT
# ─────────────────────────────────────────────────────────────
if __name__ == "__main__":
    LoginWindow().mainloop()
