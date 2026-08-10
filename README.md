# 📬 OpenInbox TempMail — 10-Minute Disposable Email CLI

> **A blazing-fast temporary email client for your terminal — with the clean look of [openinbox.io](https://openinbox.io).**
> Instant OTP alerts · live ticking countdown · dual engine · zero dependencies.

<p>
  <img src="https://img.shields.io/badge/Python-3.7%2B-blue?style=for-the-badge&logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/Dependencies-ZERO-brightgreen?style=for-the-badge" alt="Zero deps">
  <img src="https://img.shields.io/badge/Platform-Termux%20%7C%20Linux%20%7C%20macOS%20%7C%20Windows-orange?style=for-the-badge" alt="Platform">
  <img src="https://img.shields.io/badge/License-MIT-yellow?style=for-the-badge" alt="License">
</p>

<p>
  <img src="https://img.shields.io/github/stars/Saurabh-gzp/openinbox-tempmail?style=social" alt="Stars">
  <img src="https://img.shields.io/github/forks/Saurabh-gzp/openinbox-tempmail?style=social" alt="Forks">
  <img src="https://img.shields.io/github/last-commit/Saurabh-gzp/openinbox-tempmail?style=flat" alt="Last commit">
</p>

Type one command → get a **10-minute disposable inbox**. OTP codes land **instantly** (4-second live polling + 🔔 alert + auto clipboard copy) while a **live countdown bar** runs at the top. Fully scriptable for **AI agents, CI/CD and QA automation**.

> ⚠️ Unofficial community client. Not affiliated with openinbox.io — this project is **inspired by** their product and can optionally use their real anonymous API as a backend.

---

## ✨ Why OpenInbox TempMail?

| | |
|---|---|
| ⚡ **Inbox in ~1 second** | No signup, no CAPTCHA — launch and copy your address |
| 🔑 **OTP auto-detect** | 4–8 digit codes (incl. `G-290931` style) extracted & shown in a big box with one-tap copy |
| ⏳ **Live countdown** | The 10-minute timer ticks every second — smooth, flicker-free, auto-regenerates at 0:00 |
| ⌨️ **Your command, your choice** | During setup you pick the launch command (`openinbox`, `oi`, `mail`, whatever) — change it anytime inside the app |
| 🔀 **Dual engine** | **mail.tm** (default — unlimited addresses, custom names, extend) ↔ **OpenInbox.io** anonymous API (one toggle away) |
| 🤖 **Agent-first CLI** | `--new` prints *only* the address, `--otp` prints *only* the code, `--json` everywhere, stable exit codes |
| 📱 **Runs everywhere** | Termux (Android), Linux, macOS, Windows (Git Bash / WSL) |
| 🆓 **Zero deps** | Pure Python standard library — nothing to `pip install` |

---

## 🚀 Install — one paste

### 📱 Android (Termux)
```bash
pkg update -y && pkg install git python -y
git clone https://github.com/Saurabh-gzp/openinbox-tempmail.git
cd openinbox-tempmail
bash setup.sh
```

### 🐧 Linux (Debian / Ubuntu / Kali)
```bash
sudo apt update && sudo apt install git python3 -y
git clone https://github.com/Saurabh-gzp/openinbox-tempmail.git
cd openinbox-tempmail && bash setup.sh
```

### 🐧 Fedora / RHEL
```bash
sudo dnf install git python3 -y
git clone https://github.com/Saurabh-gzp/openinbox-tempmail.git
cd openinbox-tempmail && bash setup.sh
```

### 🐧 Arch / Manjaro
```bash
sudo pacman -S --noconfirm git python
git clone https://github.com/Saurabh-gzp/openinbox-tempmail.git
cd openinbox-tempmail && bash setup.sh
```

### 🍎 macOS
```bash
brew install git python
git clone https://github.com/Saurabh-gzp/openinbox-tempmail.git
cd openinbox-tempmail && bash setup.sh
```

### 🪟 Windows
Install [Python](https://www.python.org/downloads/) *(tick ✅ "Add Python to PATH")* and [Git](https://git-scm.com/), then in **Git Bash**:
```bash
git clone https://github.com/Saurabh-gzp/openinbox-tempmail.git
cd openinbox-tempmail && bash setup.sh
```
*(WSL users: follow the Linux steps. Or skip setup entirely and run `python openinbox.py`.)*

> 💡 If your command isn't found right after install, restart the terminal or run `source ~/.bashrc`.

---

## ⌨️ Your Own Launch Command

During setup, **you** choose how the app starts:

```
  ⌨️  Which command should launch the app?
     Pick anything you like — e.g. openinbox, oi, mail, tmp
  👉 Command name [default: openinbox]: oi
```

From that moment, typing **`oi`** (your word) launches the app from anywhere.
Changed your mind? Either:
- **inside the app** → menu option `7` (renames it live), or
- re-run `bash setup.sh` and pick a new one.

---

## 🎮 Interactive Menu

```
  📬 OPENINBOX · TEMPMAIL
  ──────────────────────────────────────────
  ✉️  mintwave4821@inboxopen.space   [OpenInbox.io]
  ⏳ ▓▓▓▓▓▓▓▓▓▓▓▓▓▓░░░░░ 07:42 left
  📥 1 mail(s) (1 unread)   🔑 OTP: 482916
  ──────────────────────────────────────────
  🔔 📩 noreply@service.com — OTP 482916

   [1]  📋 Show / Copy email address
   [2]  🔄 New address (random)
   [3]  ✏️  Custom username address
   [4]  📥 Check inbox — read messages
   [5]  📡 LIVE OTP watch (Ctrl+C to exit)
   [6]  ⏱️  Extend time +10 minutes
   [7]  ⌨️  Change launch command
   [8]  🔀 Switch engine (mail.tm ↔ OpenInbox)
   [9]  🗑️  Delete & reset
   [0]  ❌ Exit
```

- 📩 **New mails + OTPs pop up instantly** on the dashboard's notice line (with a 🔔 bell)
- Quick actions (extend / delete / new address) flash a **2-second confirmation and auto-return** — the countdown never pauses while you click around
- In LIVE mode there's exactly **one** status bar at the bottom; mail events stack above it
- On the OpenInbox engine, menu entries that need mail.tm show a subtle `· mail.tm only` hint

---

## 🤖 CLI & AI-Agent Automation

Sessions persist per engine in `~/.openinbox/session-*.json`, so separate invocations share the live inbox.

```bash
openinbox --new                 # → stdout: ONLY the address
openinbox --new myhandle        # custom username (mail.tm engine)
openinbox --status              # address, engine, time left, inbox count
openinbox --inbox               # message list
openinbox --otp                 # waits → stdout: ONLY the OTP code
openinbox --otp --timeout 180   # wait up to 180s (default 120)
openinbox --watch               # live event stream (mail/expiry)
openinbox --inbox --json        # machine-readable
openinbox --engine openinbox --status   # use the real OpenInbox API
openinbox --delete              # destroy the current account
```

**Exit codes:** `0` success · `1` timeout/error · `2` bad usage

**CI/CD / bot example:**
```bash
EMAIL=$(openinbox --new)
# ... your script signs up somewhere with $EMAIL ...
OTP=$(openinbox --otp --timeout 120)
echo "verification code captured: $OTP"
```

---

## 🔀 Two Engines, One Switch

| | 🟢 **mail.tm** (default) | 🔵 **OpenInbox.io** |
|---|---|---|
| Address domains | Rotating pool | `@inboxopen.space` |
| New address on demand | ✅ Unlimited | ⛔ One per IP (anonymous tier) |
| Custom username | ✅ | ⛔ (paid plans only) |
| Extend +10 minutes | ✅ | ⛔ |
| Expiry | 10 min | 10 min |

Switch anytime: menu option `8`, or `openinbox --engine openinbox`. Current choice is remembered in `~/.openinbox/config.json`.

---

## 🔄 Update / 🗑️ Uninstall

```bash
cd openinbox-tempmail && git pull && bash setup.sh     # update
bash setup.sh --uninstall                               # remove completely
```

---

## 🧩 How It Works

- **mail.tm engine** uses the free public [mail.tm API](https://docs.mail.tm) (auto-failover to `mail.gw`).
- **OpenInbox engine** uses the anonymous inbox API that powers [openinbox.io](https://openinbox.io) itself.
- Accounts are anonymous. A client-side 10-minute window is enforced; on expiry the inbox is deleted / rotated and a fresh one is minted automatically.
- OTPs are extracted locally with pattern matching (4–8 digit codes).

> ⚠️ **Disclaimer:** Disposable inboxes are **public** — anyone holding the address can read it. Never use them for banking, primary accounts or sensitive data. Some websites block disposable domains; that's their policy. This tool is for testing, QA, learning and spam-avoidance only.

---

## ❓ FAQ

**Q. A website rejected my address.**
A. It blocks disposable domains. Try a custom username on the mail.tm engine — or respect their policy and use your real email.

**Q. How do I rename my launch command again?**
A. Menu option `7` inside the app, or re-run `bash setup.sh`.

**Q. OTP copy didn't work.**
A. Termux → `pkg install termux-api` · Linux → `sudo apt install xclip` · or `pip install pyperclip`.

**Q. The bar shows the wrong time after my laptop slept.**
A. It's a client-side window — the next poll (≤4s) resyncs and, if expired, mints a fresh inbox automatically.

---

## 🤝 Contributing

PRs welcome — open an issue first for big changes.
Ideas: QR-code address sharing, webhook forwarding, `.exe` build, more engines.

## 💖 Support

- 🐛 Bug → [**open an issue**](https://github.com/Saurabh-gzp/openinbox-tempmail/issues)
- ⭐ Useful? → **Star the repo** — it keeps the project alive!
- 🥷 Older sibling project: [temp-mail](https://github.com/Saurabh-gzp/temp-mail)

## 📜 Credits & License

Made with ❤️ & ☕ by **[Saurabh-gzp](https://github.com/Saurabh-gzp)**

- UI/theme inspiration: [openinbox.io](https://openinbox.io) (not affiliated)
- Backends: [mail.tm](https://mail.tm) & OpenInbox anonymous API
- License: [MIT](LICENSE)

---

<p align="center">
  <b>📬 Own your inbox. Ten minutes at a time.</b><br>
  <sub>If OpenInbox TempMail saved you from spam — drop a ⭐ on the way out!</sub>
</p>
