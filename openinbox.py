#!/usr/bin/env python3
"""
======================================================================
  📬 OpenInbox TempMail — 10-minute disposable email in your terminal
  ─────────────────────────────────────────────────────────────────────
  INTERACTIVE (humans):
      openinbox                     → full-screen menu

  CLI (AI agents / scripts):
      openinbox --new [USERNAME]    → stdout = address only
      openinbox --status            → address, time left, inbox count
      openinbox --inbox [--json]    → message list
      openinbox --otp [--timeout N] → stdout = OTP code only
      openinbox --watch [--json]    → live event stream
      openinbox --engine mailtm|openinbox
      openinbox --delete            → destroy account
  Exit codes: 0 = ok · 1 = timeout/error · 2 = bad usage

  ENGINES
    mailtm    (default) — full features: new/custom addresses, +10 min extend
    openinbox — the real openinbox.io anonymous API (one inbox per IP)

  Pure Python standard library — ZERO dependencies, no pip install.
  Works on Termux / Linux / macOS / Windows (Git Bash & WSL).

  Unofficial client. Not affiliated with openinbox.io — just inspired
  by their clean product. mailtm backend via the public mail.tm API.
======================================================================
"""

import argparse
import json
import os
import random
import re
import string
import subprocess
import sys
import threading
import time
import unicodedata
import urllib.error
import urllib.request
import shutil

# ------------------------------- config -------------------------------
HOME        = os.path.expanduser("~")
APP_DIR     = os.path.join(HOME, ".openinbox")
CONFIG_FILE = os.path.join(APP_DIR, "config.json")
LIFE_SEC    = 10 * 60
POLL_SEC    = 4
WORDLIST = ["mint", "lime", "sage", "fern", "ivy", "aqua", "wave", "reef",
            "pine", "leaf", "sky", "bay", "glen", "mist", "dawn", "nova"]

IS_TTY   = sys.stdin.isatty() and sys.stdout.isatty()
NO_COLOR = (not IS_TTY) or os.environ.get("NO_COLOR")
if os.name == "nt" and not NO_COLOR:
    os.system("")

# ------------------------------- colors (openinbox green/cyan theme) -------------------------------
def _tc(r, g, b):
    return "" if NO_COLOR else f"\033[38;2;{r};{g};{b}m"

class C:
    GREEN   = _tc(74, 222, 128)     # #4ade80  brand green
    CYAN    = _tc(34, 211, 238)     # #22d3ee  brand cyan
    BLUE    = _tc(59, 130, 246)     # #3b82f6
    YELLOW  = _tc(251, 188, 5)      # #fbbc05
    RED     = _tc(234, 67, 53)      # #ea4335
    GRAY    = _tc(156, 163, 175)    # #9ca3af
    DIM     = _tc(107, 114, 128)    # #6b7280
    WHITE   = "" if NO_COLOR else "\033[97m"
    BOLD    = "" if NO_COLOR else "\033[1m"
    RESET   = "" if NO_COLOR else "\033[0m"

PRINT_LOCK = threading.Lock()
def safe_print(*a, **k):
    with PRINT_LOCK:
        print(*a, **k, flush=True)

def beep():
    if not NO_COLOR:
        with PRINT_LOCK:
            sys.stdout.write("\a"); sys.stdout.flush()

# ------------------------------- terminal width helpers -------------------------------
def term_width():
    try:
        return shutil.get_terminal_size((60, 24)).columns
    except Exception:
        return 60

ANSI_RE = re.compile(r"\033\[[0-9;]*[A-Za-z]")

def wlen(s):
    s = ANSI_RE.sub("", s); w = 0
    for ch in s:
        if unicodedata.combining(ch) or ord(ch) in (0x200D, 0xFE0F):
            continue
        w += 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1
    return w

def trunc(s, width):
    out, w, i = [], 0, 0
    while i < len(s):
        m = ANSI_RE.match(s, i)
        if m:
            out.append(m.group(0)); i = m.end(); continue
        ch = s[i]
        cw = 0 if (unicodedata.combining(ch) or ord(ch) in (0x200D, 0xFE0F)) \
             else (2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1)
        if w + cw > width:
            break
        out.append(ch); w += cw; i += 1
    return "".join(out) + C.RESET

def hr():
    return C.DIM + "─" * min(56, term_width() - 2) + C.RESET

# ------------------------------- HTTP core -------------------------------
class ApiError(Exception):
    pass

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"

def http(method, url, body=None, token=None, patch=False, timeout=20, extra=None):
    headers = {"Accept": "application/json", "User-Agent": UA}
    if extra:
        headers.update(extra)
    data = None
    if body is not None:
        headers["Content-Type"] = "application/merge-patch+json" if patch else "application/json"
        data = json.dumps(body).encode()
    if token:
        headers["Authorization"] = "Bearer " + token
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as res:
            raw = res.read().decode() or "{}"
            return json.loads(raw) if raw.strip() else {}
    except urllib.error.HTTPError as e:
        detail = ""
        try:
            err = json.loads(e.read().decode() or "{}")
            detail = err.get("message") or err.get("detail") or ""
            if not detail and err.get("violations"):
                detail = err["violations"][0].get("message", "")
        except Exception:
            pass
        raise ApiError(detail or f"HTTP {e.code}", ) from None
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise ApiError(f"network error: {getattr(e, 'reason', e)}") from None

OTP_RE = re.compile(r"\b(\d{4,8})\b")
TAG_RE = re.compile(r"<[^>]+>")

def find_otp(*texts):
    hay = TAG_RE.sub(" ", " ".join(t or "" for t in texts))
    m = OTP_RE.search(hay)
    return m.group(1) if m else None

def copy_clipboard(text):
    try:
        import pyperclip
        pyperclip.copy(text); return True
    except Exception:
        pass
    cmds = []
    if "com.termux" in os.environ.get("PREFIX", ""):
        cmds.append(["termux-clipboard-set"])
    if os.name == "nt":
        cmds.append(["clip"])
    elif sys.platform == "darwin":
        cmds.append(["pbcopy"])
    else:
        cmds += [["xclip", "-selection", "clipboard"], ["xsel", "--clipboard", "--input"]]
    for cmd in cmds:
        try:
            subprocess.run(cmd, input=text.encode(), timeout=3,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
        except Exception:
            continue
    return False

# ======================================================================
#  ENGINES
# ======================================================================
class Unsupported(ApiError):
    pass

class BaseEngine:
    name = "base"
    can_custom  = False      # custom username
    can_new     = False      # brand-new address on demand
    can_extend  = False      # +10 minutes
    label       = "?"

    def __init__(self):
        self.expires_at = 0.0
        self.address    = None

    # subclasses implement:
    #   create(custom=None) → address
    #   extend()
    #   list_messages() → [{"id","sender","subject","intro","date","unread"}]
    #   read_message(id)→ {"sender","subject","text","date"}
    #   delete_message(id) / destroy()

# -------------------------------- mail.tm (full features) --------------------------------
class MailTmEngine(BaseEngine):
    name, label = "mailtm", "mail.tm"
    can_custom = can_new = can_extend = True
    HOSTS = ["https://api.mail.tm", "https://api.mail.gw"]

    def __init__(self):
        super().__init__()
        self.host_i = 0
        self.account_id = self.password = self.token = None

    @property
    def base(self):
        return self.HOSTS[self.host_i]

    def api(self, method, path, body=None, patch=False, auth=True):
        token = self.token if auth else None
        try:
            return http(method, self.base + path, body, token, patch)
        except ApiError as e:
            if "network error" in str(e) and self.host_i + 1 < len(self.HOSTS):
                self.host_i += 1
                return http(method, self.base + path, body, token, patch)
            raise

    def create(self, custom=None):
        doms = self.api("GET", "/domains?page=1", auth=False)
        members = doms.get("hydra:member", []) if isinstance(doms, dict) else doms
        active = [d["domain"] for d in members if d.get("isActive", True)]
        if not active:
            raise ApiError("no active mail domains right now")
        if custom:
            user = re.sub(r"[^a-z0-9._-]", "", custom.lower())
            if not user:
                raise ApiError("invalid username")
            domain = active[0]
        else:
            user   = random.choice(WORDLIST) + random.choice(WORDLIST) + str(random.randint(1000, 9999))
            domain = random.choice(active)
        address  = f"{user}@{domain}"
        password = "".join(random.choices(string.ascii_letters + string.digits, k=16))
        acc = self.api("POST", "/accounts", {"address": address, "password": password}, auth=False)
        tok = self.api("POST", "/token",    {"address": address, "password": password}, auth=False)
        self.account_id, self.password, self.token = acc["id"], password, tok["token"]
        self.address    = address
        self.expires_at = time.time() + LIFE_SEC
        return address

    def extend(self):
        self.expires_at = min(self.expires_at + LIFE_SEC, time.time() + LIFE_SEC * 3)

    def list_messages(self):
        data = self.api("GET", "/messages?page=1")
        msgs = data.get("hydra:member", []) if isinstance(data, dict) else data
        out = []
        for m in msgs:
            frm = (m.get("from") or {})
            out.append({
                "id": m["id"], "sender": frm.get("address") or frm.get("name") or "?",
                "subject": m.get("subject") or "(no subject)", "intro": m.get("intro") or "",
                "date": (m.get("createdAt") or "")[:19].replace("T", " "),
                "unread": not bool(m.get("seen")),
            })
        return out

    def read_message(self, mid):
        m = self.api("GET", "/messages/" + mid)
        try:
            self.api("PATCH", "/messages/" + mid, {"seen": True}, patch=True)
        except Exception:
            pass
        body = m.get("text") or TAG_RE.sub(" ", " ".join(m.get("html") or []))
        return {"sender": (m.get("from") or {}).get("address", "?"),
                "subject": m.get("subject") or "(no subject)",
                "text": body.strip() or "(empty mail)",
                "date": (m.get("createdAt") or "")[:19].replace("T", " ")}

    def delete_message(self, mid):
        try:
            self.api("DELETE", "/messages/" + mid)
        except Exception:
            pass

    def destroy(self):
        if self.account_id and self.token:
            try:
                self.api("DELETE", "/accounts/" + self.account_id)
            except Exception:
                pass

# -------------------------------- OpenInbox (real openinbox.io anonymous API) --------------------------------
class OpenInboxEngine(BaseEngine):
    name, label = "openinbox", "OpenInbox.io"
    BASE = "https://api.openinbox.io/api"
    # anonymous tier: one inbox per IP · no extend · no custom names
    can_custom = can_new = can_extend = False
    HDRS = {"Origin": "https://openinbox.io", "Referer": "https://openinbox.io/"}

    def __init__(self):
        super().__init__()
        self.inbox_id = None

    def oi(self, method, path, body=None):
        return http(method, self.BASE + path, body, extra=self.HDRS)

    def create(self, custom=None):
        if custom:
            raise Unsupported("custom usernames need an OpenInbox paid plan — switch engine for that")
        d = self.oi("POST", "/inbox", {})
        self.inbox_id = d["id"]
        self.address  = d["email"]
        existing = bool(d.get("isExisting"))
        now = time.time()
        if existing:
            # An already-running inbox may have partial life left.
            # Reset our own 10-min window: real messages disappear server-side
            # at the true expiry and our next watcher cycle just mints a fresh one.
            self.expires_at = now + LIFE_SEC
        else:
            try:
                import calendar   # expiresAt (UTC ISO) → epoch
                self.expires_at = calendar.timegm(time.strptime(d["expiresAt"][:19], "%Y-%m-%dT%H:%M:%S"))
            except Exception:
                self.expires_at = now + LIFE_SEC
        return self.address

    def extend(self):
        raise Unsupported("the anonymous OpenInbox API can't extend — switch engine (menu 8) to mail.tm")

    def _sender(self, e):
        f = e.get("from")
        if isinstance(f, dict):
            return f.get("address") or f.get("email") or f.get("name") or "?"
        return str(f) if f else "?"

    def list_messages(self):
        if not self.inbox_id:
            return []
        d = self.oi("GET", f"/emails/inbox/{self.inbox_id}")
        mails = d.get("emails", []) if isinstance(d, dict) else d
        out = []
        for e in mails:
            out.append({
                "id": e.get("id", "?"),
                "sender": self._sender(e),
                "subject": e.get("subject") or "(no subject)",
                "intro": e.get("textPreview") or e.get("intro") or e.get("preview") or "",
                "date": (e.get("createdAt") or e.get("date") or "")[:19].replace("T", " "),
                "unread": not bool(e.get("isRead") or e.get("read")),
            })
        return out

    def read_message(self, mid):
        e = self.oi("GET", f"/emails/{mid}")
        try:
            self.oi("PATCH", f"/emails/{mid}/read", {})
        except Exception:
            pass
        body = (e.get("text") or e.get("textBody") or e.get("body")
                or TAG_RE.sub(" ", e.get("html") or e.get("htmlBody") or ""))
        return {"sender": self._sender(e),
                "subject": e.get("subject") or "(no subject)",
                "text": (body or "").strip() or "(empty mail)",
                "date": (e.get("createdAt") or e.get("date") or "")[:19].replace("T", " ")}

    def delete_message(self, mid):
        try:
            self.oi("DELETE", f"/emails/{mid}")
        except Exception:
            pass

    def destroy(self):
        try:
            self.oi("DELETE", f"/inbox/{self.inbox_id}")
        except Exception:
            pass

ENGINES = {"mailtm": MailTmEngine, "openinbox": OpenInboxEngine}

# ======================================================================
#  APP  (session, watcher, state)
# ======================================================================
class App:
    def __init__(self, engine_name="mailtm"):
        self.engine_name = engine_name if engine_name in ENGINES else "mailtm"
        self.engine      = ENGINES[self.engine_name]()
        self.known_ids   = set()
        self.messages    = []
        self.latest_otp  = None
        self.last_event  = None        # dashboard notice line
        self.event_seq   = 0
        self.lock        = threading.Lock()
        self.session_file = os.path.join(APP_DIR, f"session-{self.engine_name}.json")

    def set_event(self, text):
        with self.lock:
            self.last_event = text
            self.event_seq += 1

    @property
    def address(self):
        return self.engine.address

    def time_left(self):
        return max(0, int(self.engine.expires_at - time.time()))

    def expired(self):
        return self.time_left() <= 0

    # ---- session persistence (agents share the address across invocations) ----
    def save_session(self):
        try:
            os.makedirs(APP_DIR, exist_ok=True)
            data = {"engine": self.engine_name, "address": self.engine.address,
                    "expires_at": self.engine.expires_at}
            if isinstance(self.engine, MailTmEngine):
                data.update(account_id=self.engine.account_id, password=self.engine.password,
                            token=self.engine.token, host_i=self.engine.host_i)
            if isinstance(self.engine, OpenInboxEngine):
                data.update(inbox_id=self.engine.inbox_id)
            with open(self.session_file, "w") as f:
                json.dump(data, f)
            try:
                os.chmod(self.session_file, 0o600)
            except OSError:
                pass
        except OSError:
            pass

    def load_session(self):
        try:
            with open(self.session_file) as f:
                d = json.load(f)
            e = self.engine
            e.address    = d.get("address")
            e.expires_at = d.get("expires_at", 0)
            if isinstance(e, MailTmEngine):
                e.account_id, e.password, e.token = d["account_id"], d["password"], d["token"]
                e.host_i = d.get("host_i", 0)
                self.engine.list_messages()          # verify token still valid
            elif isinstance(e, OpenInboxEngine):
                e.inbox_id = d.get("inbox_id")
                self.engine.list_messages()
            return bool(e.address) and not self.expired()
        except Exception:
            return False

    def drop_session(self):
        try:
            os.remove(self.session_file)
        except OSError:
            pass

    # ---- lifecycle ----
    def create(self, custom=None, silent=False):
        addr = self.engine.create(custom)
        with self.lock:
            self.known_ids, self.messages = set(), []
            self.latest_otp = None
        self.save_session()
        return addr

    def destroy_and_new(self, custom=None):
        old = self.address
        try:
            self.engine.destroy()
        except Exception:
            pass
        self.drop_session()
        addr = self.create(custom)
        if old:
            self.set_event(f"🔄 Address changed → {addr}")
        return addr

# ======================================================================
#  UI  (openinbox-inspired: green/cyan, clean cards)
# ======================================================================
UI = {"mode": "boot", "tty": IS_TTY, "stop": False, "top_up": 0}

def fmt_clock(sec):
    return f"{sec // 60:02d}:{sec % 60:02d}"

def progress_bar(left, total=LIFE_SEC, width=None):
    width = width or min(20, max(8, term_width() - 38))
    fill = int(width * left / total)
    color = C.RED if left <= 60 else (C.YELLOW if left <= 120 else C.GREEN)
    return color + "▓" * fill + C.DIM + "░" * (width - fill) + C.RESET

def engine_chip(app):
    return C.GRAY + "[" + C.CYAN + app.engine.label + C.GRAY + "]" + C.RESET

MENU = [
    ("1", "📋 Show / Copy email address",       None),
    ("2", "🔄 New address (random)",            "can_new"),
    ("3", "✏️  Custom username address",        "can_custom"),
    ("4", "📥 Check inbox — read messages",     None),
    ("5", "📡 LIVE OTP watch (Ctrl+C to exit)", None),
    ("6", "⏱️  Extend time +10 minutes",        "can_extend"),
    ("7", "⌨️  Change launch command",          None),
    ("8", "🔀 Switch engine (mail.tm ↔ OpenInbox)", None),
    ("9", "🗑️  Delete & reset",                 None),
    ("0", "❌ Exit",                             None),
]

TIME_IDX = 3

def build_dashboard(app):
    """Fixed line count — the live ticker rewrites THIS block in place."""
    with app.lock:
        addr    = app.address or "(creating…)"
        left    = app.time_left()
        n       = len(app.messages)
        unread  = sum(1 for m in app.messages if m.get("unread"))
        otp     = app.latest_otp
        notice  = app.last_event or "receiver live — new OTPs appear here instantly"
    w = term_width() - 2
    otp_txt = C.GREEN + C.BOLD + otp + C.RESET if otp else C.GRAY + "—" + C.RESET
    return [
        trunc("  📬 " + C.GREEN + C.BOLD + "OPENINBOX" + C.RESET + C.GRAY + " · " + C.CYAN + "TEMPMAIL" + C.RESET, w),
        hr(),
        trunc("  ✉️  " + C.WHITE + C.BOLD + addr + C.RESET + "  " + engine_chip(app), w),
        trunc("  ⏳ " + progress_bar(left) + " " + C.WHITE + C.BOLD + fmt_clock(left) + C.RESET
              + " " + C.GRAY + "left" + C.RESET, w),
        trunc("  📥 " + C.WHITE + f"{n} mail(s)" + C.RESET + C.YELLOW + f" ({unread} unread)" + C.RESET
              + "   🔑 " + C.GRAY + "OTP: " + C.RESET + otp_txt, w),
        hr(),
        trunc("  🔔 " + C.GRAY + notice + C.RESET, w),
        hr(),
    ]

def draw_frame(app):
    dash = build_dashboard(app)
    menu = []
    for key, label, cap in MENU:
        locked = cap and not getattr(app.engine, cap, False)
        shown  = label + (C.GRAY + "  · mail.tm only" + C.RESET if locked else "")
        menu.append(f"   [{C.GREEN}{key}{C.RESET}]  {shown}")
    blocks = [""] + dash + [""] + menu + [""]
    with PRINT_LOCK:
        if UI["tty"]:
            os.system("cls" if os.name == "nt" else "clear")
        else:
            print()
        sys.stdout.write("\n".join(blocks) + "\n")
        sys.stdout.flush()
    UI["top_up"] = len(blocks) - 1

def ticker_loop(app):
    """Every 1s: rewrite ONLY the dashboard block in place — live clock, no flicker."""
    last_seq = -1
    while not UI["stop"]:
        time.sleep(1)
        if UI["mode"] != "menu" or not UI["tty"] or UI["top_up"] <= 0:
            continue
        with PRINT_LOCK:
            if UI["mode"] != "menu":
                continue
            if app.event_seq != last_seq:
                last_seq = app.event_seq
                sys.stdout.write("\a")
            dash = build_dashboard(app)
            sys.stdout.write("\033[s" + f"\033[{UI['top_up']}A")
            for i, line in enumerate(dash):
                sys.stdout.write("\r\033[2K" + line)
                if i < len(dash) - 1:
                    sys.stdout.write("\n")
            sys.stdout.write("\033[u")
            sys.stdout.flush()

# ------------------------------- watcher -------------------------------
def watcher_cycle(app):
    """One poll → [(kind, data), ...]; auto-regenerates after the 10 minutes."""
    evs = []
    if not app.address:
        return evs
    if app.expired():
        old = app.address
        app.destroy_and_new()
        app.set_event(f"⌛ expired → fresh inbox: {app.address}")
        evs.append(("expired", {"old": old, "address": app.address}))
        return evs
    try:
        msgs = app.engine.list_messages()
    except ApiError:
        return evs
    with app.lock:
        app.messages = msgs
    fresh = [m for m in msgs if m["id"] not in app.known_ids]
    for m in fresh:
        app.known_ids.add(m["id"])
    if not getattr(app, "_warmed", False):
        app._warmed = True
        return evs
    for m in fresh:
        ev = dict(m)
        try:
            full = app.engine.read_message(m["id"])
            ev["otp"] = find_otp(full["subject"], full["text"])
            if ev["otp"]:
                with app.lock:
                    app.latest_otp = ev["otp"]
        except Exception:
            ev["otp"] = None
        app.set_event(f"📩 {m['sender']} — {m['subject']}" + (f" · OTP {ev['otp']}" if ev["otp"] else ""))
        evs.append(("mail", ev))
    return evs

def watcher_loop(app):
    while not UI["stop"]:
        try:
            watcher_cycle(app)
        except Exception:
            pass
        time.sleep(POLL_SEC)

# ------------------------------- actions -------------------------------
FLASH = 2.0

def pause():
    try:
        input(C.GRAY + "\n  ⏎ Press Enter to return to the menu…" + C.RESET)
    except (EOFError, KeyboardInterrupt):
        pass

def flash(app, text, secs=FLASH, color=None):
    app.set_event(text)
    print((color or C.GREEN) + "\n  " + text + C.RESET)
    time.sleep(secs)

def action_show(app):
    print(f"\n  ✉️  {C.CYAN}{C.BOLD}{app.address}{C.RESET}\n")
    print(C.GREEN + "  ✅ Copied to clipboard!" + C.RESET if copy_clipboard(app.address)
          else C.GRAY + "  (no clipboard tool — copy it manually)" + C.RESET)
    pause()

def action_new(app, custom=False):
    if not app.engine.can_new:
        flash(app, "⚠ On the OpenInbox engine you get one inbox per IP — switch engine (menu 8) for unlimited addresses.", 3, C.YELLOW)
        return
    try:
        user = None
        if custom:
            user = input("\n  Username (blank = random): ").strip() or None
        print(C.GRAY + "  ⏳ Minting a fresh address…" + C.RESET)
        addr = app.destroy_and_new(user)
        app._warmed = False
        beep()
        flash(app, f"✅ New address: {addr}", 1.8)
    except (ApiError, Unsupported) as e:
        flash(app, f"⚠ {e}", 2.5, C.RED)

def action_inbox(app):
    try:
        msgs = app.engine.list_messages()
        with app.lock:
            app.messages = msgs
    except ApiError as e:
        flash(app, f"⚠ {e}", 2, C.RED); return
    if not msgs:
        flash(app, "📭 Inbox is empty — send any email here, the receiver catches it instantly.", 2.4, C.GRAY)
        return
    print()
    for i, m in enumerate(msgs, 1):
        tag = "" if not m["unread"] else " " + C.YELLOW + "●NEW" + C.RESET
        print(trunc(f"  [{i}] {C.BOLD}{m['subject']}{C.RESET}{tag}", term_width() - 2))
        print(C.GRAY + f"      from {m['sender']} · {m['date']}" + C.RESET)
    print()
    try:
        n = int(input("  Open which mail? number: ").strip())
        m = msgs[n - 1]
    except (ValueError, IndexError):
        flash(app, "⚠ Invalid number.", 1.5, C.RED); return
    print(C.GRAY + "  ⏳ Opening…" + C.RESET)
    try:
        full = app.engine.read_message(m["id"])
        m["unread"] = False
        print("\n  " + hr())
        print(C.BOLD + "  Subject : " + full["subject"] + C.RESET)
        print("  From    : " + full["sender"] + "   " + C.GRAY + full["date"] + C.RESET)
        print("  " + hr())
        import textwrap
        for line in full["text"].splitlines():
            for wl in (textwrap.wrap(line, term_width() - 6) or [""]):
                print("   " + wl)
        otp = find_otp(full["subject"], full["text"])
        if otp:
            with app.lock:
                app.latest_otp = otp
            print("\n  " + C.GREEN + C.BOLD + f"🔑 OTP: {otp}" + C.RESET)
            if copy_clipboard(otp):
                print(C.GRAY + "     (copied to clipboard)" + C.RESET)
        if input("\n  Delete this mail? (y/N): ").strip().lower() == "y":
            app.engine.delete_message(m["id"])
            with app.lock:
                app.messages = [x for x in app.messages if x["id"] != m["id"]]
            print(C.GREEN + "  🗑️  Deleted." + C.RESET)
    except ApiError as e:
        print(C.RED + f"  ⚠ {e}" + C.RESET)
    pause()

def action_live(app):
    print(C.CYAN + "\n  📡 LIVE MODE — every new OTP appears here instantly." + C.RESET)
    print(C.GRAY + "     Press Ctrl+C to return to the menu." + C.RESET)
    seen = set(app.known_ids)
    sys.stdout.write("\n")
    try:
        while True:
            with app.lock:
                left, n = app.time_left(), len(app.messages)
            sys.stdout.write("\r\033[2K  ⏳ " + progress_bar(left)
                             + " " + C.WHITE + fmt_clock(left) + C.RESET
                             + C.GRAY + f"  inbox: {n}" + C.RESET)
            sys.stdout.flush()
            with app.lock:
                msgs = list(app.messages)
            for m in msgs:
                if m["id"] in seen:
                    continue
                seen.add(m["id"])
                sys.stdout.write("\r\033[2K")
                print("  📩 " + C.BOLD + m["sender"] + C.RESET + f" — {m['subject']}", flush=True)
                try:
                    full = app.engine.read_message(m["id"])
                    otp = find_otp(full["subject"], full["text"])
                    if otp:
                        with app.lock:
                            app.latest_otp = otp
                        print("  " + C.GREEN + C.BOLD + "╔" + "═" * 28 + "╗")
                        print("  ║   🔑 OTP: " + f"{otp:^17}" + "║")
                        print("  ╚" + "═" * 28 + "╝" + C.RESET)
                        beep()
                except Exception:
                    pass
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n\n  " + C.GRAY + "Live mode stopped — back to menu." + C.RESET)
        time.sleep(0.8)

def action_extend(app):
    if not app.engine.can_extend:
        flash(app, "⚠ Extension isn't available on the anonymous OpenInbox engine — switch engine (menu 8).", 2.6, C.YELLOW)
        return
    app.engine.extend()
    app.save_session()
    flash(app, "⏱️  +10 minutes extended!", 1.8)

def action_command(app):
    """Change the launch command — rewrites the wrapper, updates config."""
    try:
        with open(CONFIG_FILE) as f:
            cfg = json.load(f)
    except Exception:
        flash(app, "⚠ No install found — run setup.sh first.", 2.2, C.YELLOW); return
    cur = cfg.get("command", "openinbox")
    print(C.GRAY + f"  Current launch command: {cur}" + C.RESET)
    new = input("  New command name: ").strip().lower()
    if not re.fullmatch(r"[a-z][a-z0-9-]{0,20}", new or ""):
        flash(app, "⚠ Invalid name — letters/digits/dash, must start with a letter.", 2.6, C.RED); return
    bin_dir = cfg.get("bin_dir")
    script  = cfg.get("script", os.path.join(APP_DIR, "openinbox.py"))
    if not bin_dir or not os.path.isdir(bin_dir):
        flash(app, "⚠ Bin folder missing — re-run setup.sh.", 2.2, C.RED); return
    try:
        with open(os.path.join(bin_dir, new), "w") as f:
            f.write(f'#!/usr/bin/env bash\nexec python3 "{script}" "$@"\n')
        os.chmod(os.path.join(bin_dir, new), 0o755)
        if new != cur:
            try:
                os.remove(os.path.join(bin_dir, cur))
            except OSError:
                pass
        cfg["command"] = new
        with open(CONFIG_FILE, "w") as f:
            json.dump(cfg, f, indent=2)
        flash(app, f"✅ Launch command changed: `{cur}` → `{new}`", 2.4)
    except OSError as e:
        flash(app, f"⚠ Failed: {e}", 2.4, C.RED)

def action_engine(app):
    new = "openinbox" if app.engine_name == "mailtm" else "mailtm"
    try:
        app.engine.destroy()
    except Exception:
        pass
    app.drop_session()
    app.__init__(new)                    # re-init with the other engine
    app._warmed = False
    try:
        addr = app.create()
        save_engine_choice(new)
        flash(app, f"🔀 Engine switched → {app.engine.label}  ·  {addr}", 2.6)
    except (ApiError, Unsupported) as e:
        flash(app, f"⚠ Switch failed: {e} — staying usable, try again.", 3, C.RED)

def save_engine_choice(name):
    try:
        cfg = {}
        if os.path.exists(CONFIG_FILE):
            with open(CONFIG_FILE) as f:
                cfg = json.load(f)
        cfg["engine"] = name
        os.makedirs(APP_DIR, exist_ok=True)
        with open(CONFIG_FILE, "w") as f:
            json.dump(cfg, f, indent=2)
    except OSError:
        pass

def load_engine_choice():
    try:
        with open(CONFIG_FILE) as f:
            return json.load(f).get("engine", "mailtm")
    except Exception:
        return "mailtm"

# ======================================================================
#  CLI MODE (agents)
# ======================================================================
def cli_ready_app(args):
    app = App(getattr(args, "engine", None) or load_engine_choice())
    ok = app.load_session()
    if not ok:
        custom = args.new if isinstance(getattr(args, "new", None), str) else None
        app.create(custom)
    return app

def emit(obj, as_json):
    if as_json:
        print(json.dumps(obj, ensure_ascii=False))
        return True
    return False

def run_cli(args):
    cfg_engine = getattr(args, "engine", None) or load_engine_choice()
    app = App(cfg_engine)

    if args.delete:
        if app.load_session():
            try:
                app.engine.destroy()
            except Exception:
                pass
        app.drop_session()
        if not emit({"deleted": True}, args.json):
            print("deleted")
        return 0

    if args.new is not None or args.status or args.inbox or args.otp or args.watch:
        try:
            if args.new is not None:
                custom = args.new if isinstance(args.new, str) else None
                if custom and not app.engine.can_custom:
                    raise Unsupported("custom usernames need the mailtm engine (default)")
                if not app.engine.can_new:
                    app.load_session()           # OpenInbox: one-per-IP; reuse or wait expiry
                    if not app.address:
                        app.create()
                else:
                    app.load_session()
                    app.destroy_and_new(custom)
            else:
                app = cli_ready_app(args)
        except (ApiError, Unsupported) as e:
            print(f"error: {e}", file=sys.stderr)
            return 1

        if args.new is not None:
            if not emit({"address": app.address, "engine": app.engine_name,
                         "expires_in_sec": LIFE_SEC}, args.json):
                print(app.address)
            return 0

        if args.status:
            if not emit({"address": app.address, "seconds_left": app.time_left(),
                         "inbox": len(app.messages), "engine": app.engine_name}, args.json):
                print(f"address : {app.address}")
                print(f"engine  : {app.engine.label}")
                print(f"time    : {fmt_clock(app.time_left())}")
                print(f"inbox   : {len(app.messages)}")
            return 0

        if args.inbox:
            msgs = app.engine.list_messages()
            out = [{"n": i, "from": m["sender"], "subject": m["subject"],
                    "id": m["id"], "unread": m["unread"]} for i, m in enumerate(msgs, 1)]
            if not emit(out, args.json):
                for o in out:
                    print(f"[{o['n']}] {o['subject']} <{o['from']}>" + ("  *NEW" if o["unread"] else ""))
                if not out:
                    print("(inbox empty)")
            return 0

        if args.otp:
            deadline = time.time() + args.timeout
            app.known_ids = set(m["id"] for m in app.engine.list_messages())
            while time.time() < deadline:
                try:
                    for m in app.engine.list_messages():
                        if m["id"] in app.known_ids:
                            continue
                        app.known_ids.add(m["id"])
                        full = app.engine.read_message(m["id"])
                        otp = find_otp(full["subject"], full["text"])
                        if otp:
                            if not emit({"otp": otp, "from": m["sender"],
                                         "subject": m["subject"]}, args.json):
                                print(otp)
                            return 0
                except ApiError:
                    pass
                time.sleep(POLL_SEC)
            print("error: timeout — no OTP received", file=sys.stderr)
            return 1

        if args.watch:
            deadline = time.time() + args.timeout if args.timeout else None
            app._warmed = False
            try:
                while True:
                    if deadline and time.time() > deadline:
                        return 0
                    try:
                        for kind, ev in watcher_cycle(app):
                            if not emit({"event": kind, **ev}, args.json):
                                if kind == "expired":
                                    print(f"[expired] new address: {ev['address']}", flush=True)
                                else:
                                    otp = f"  OTP: {ev['otp']}" if ev.get("otp") else ""
                                    print(f"[mail] {ev['sender']} — {ev['subject']}{otp}", flush=True)
                    except ApiError:
                        pass
                    time.sleep(POLL_SEC)
            except KeyboardInterrupt:
                return 0
    return 2

# ======================================================================
#  interactive main
# ======================================================================
BANNER = C.GREEN + C.BOLD + r"""
   ╔═╗┌─┐┌─┐┌┐┌╦╔╗╔╔╗ ╔═╗─┐ ┬
   ║ ║├─┘├┤ │││║║║║╠╩╗║ ║┌┴┬┘
   ╚═╝┴  └─┘┘└┘╩╝╚╝╚═╝╚═╝┴ └─   TEMPMAIL · 10 MIN
""" + C.RESET

def interactive(default_engine):
    print(BANNER if UI["tty"] else "  📬 OPENINBOX TEMPMAIL")
    app = App(default_engine)
    app._warmed = False

    print("  ⏳ Creating your inbox…\n")
    if not app.load_session():
        for attempt in range(3):
            try:
                app.create()
                break
            except (ApiError, Unsupported) as e:
                print(C.YELLOW + f"  retry {attempt + 1}/3… ({e})" + C.RESET)
                time.sleep(2)
        else:
            print(C.RED + "  ❌ Cannot reach the mail service. Check your connection." + C.RESET)
            sys.exit(1)

    UI["mode"] = "busy"
    threading.Thread(target=watcher_loop, args=(app,), daemon=True).start()
    threading.Thread(target=ticker_loop,  args=(app,), daemon=True).start()

    print(C.GREEN + f"  ✅ Inbox ready: {app.address}  " + C.GRAY + f"[{app.engine.label}]" + C.RESET)
    print(C.GRAY + "  📡 Live receiver + ticking timer ON.\n" + C.RESET)
    time.sleep(1.0)

    while True:
        UI["mode"] = "menu"
        draw_frame(app)
        try:
            choice = input(C.BOLD + "  👉 Choose an option (0-9): " + C.RESET).strip()
        except (EOFError, KeyboardInterrupt):
            choice = "0"
        UI["mode"] = "busy"

        if   choice == "1": action_show(app)
        elif choice == "2": action_new(app)
        elif choice == "3": action_new(app, custom=True)
        elif choice == "4": action_inbox(app)
        elif choice == "5": action_live(app)
        elif choice == "6": action_extend(app)
        elif choice == "7": action_command(app)
        elif choice == "8": action_engine(app)
        elif choice == "9":
            try:
                if input("\n  Really delete & reset? (y/N): ").strip().lower() == "y":
                    action_new(app) if app.engine.can_new else flash(
                        app, "🗑️ Deleted. A fresh inbox appears automatically after expiry.", 2.2)
            except (EOFError, KeyboardInterrupt):
                pass
        elif choice == "0":
            UI["stop"] = True
            print(C.GRAY + "\n  👋 Destroying the inbox before exit…" + C.RESET)
            try:
                app.engine.destroy(); app.drop_session()
            except Exception:
                pass
            print(C.GREEN + "  Stay private. 📬\n" + C.RESET)
            break
        else:
            print(C.RED + "  Please choose 0-9." + C.RESET)
            time.sleep(0.8)

def main():
    ap = argparse.ArgumentParser(prog="openinbox",
        description="📬 OpenInbox TempMail — 10-minute disposable email (menu + agent CLI)")
    ap.add_argument("--new", nargs="?", const=True, default=None, metavar="USERNAME",
                    help="new address (optional custom name); stdout = address only")
    ap.add_argument("--status", action="store_true", help="address + time left + inbox count")
    ap.add_argument("--inbox",  action="store_true", help="list inbox messages")
    ap.add_argument("--otp",    action="store_true", help="wait for the next OTP; stdout = code only")
    ap.add_argument("--watch",  action="store_true", help="live event stream (mail/expiry)")
    ap.add_argument("--delete", action="store_true", help="destroy the account")
    ap.add_argument("--engine", choices=["mailtm", "openinbox"], default=None,
                    help="backend engine (default: saved choice / mailtm)")
    ap.add_argument("--timeout", type=int, default=120, help="seconds for --otp/--watch")
    ap.add_argument("--json",   action="store_true", help="machine-readable JSON output")
    args = ap.parse_args()

    if any([args.new is not None, args.status, args.inbox, args.otp, args.watch, args.delete]):
        sys.exit(run_cli(args))
    save_engine_choice(args.engine) if args.engine else None
    interactive(args.engine or load_engine_choice())

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n  👋 Bye!")
