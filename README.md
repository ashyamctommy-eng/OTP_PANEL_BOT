<p align="center">
  <img src="https://img.shields.io/badge/PIPS-OTP%20BOT-2CA5E0?style=for-the-badge&logo=telegram&logoColor=white" alt="PIPS OTP Bot" />
</p>

<h1 align="center">🚀 PIPS OTP Bot</h1>

<p align="center">
  <b>⚡ Fast • Reliable • Telegram-Native OTP Management</b><br/>
  <sub>Built for smooth OTP delivery, user management, and Railway deployments.</sub>
</p>

<p align="center">
  <a href="https://t.me/Poriot_ke">
    <img src="https://img.shields.io/badge/Owner-%40Poriot__ke-26A5E4?style=for-the-badge&logo=telegram&logoColor=white" alt="Owner: @Poriot_ke" />
  </a>
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.10+" />
  <img src="https://img.shields.io/badge/Railway-Ready-0B0D0E?style=for-the-badge&logo=railway&logoColor=white" alt="Railway Ready" />
</p>

---

> ### 👑 Owner & Credits
> **PIPS OTP Bot** is owned and maintained exclusively by **[@Poriot_ke](https://t.me/Poriot_ke)**.

---

## ✨ Overview

**PIPS OTP Bot** is a Telegram bot for managing OTP numbers, balances, referrals, withdrawals, and administrative operations from a clean Telegram interface. It is built with `python-telegram-bot`, stores its data in JSON files, and includes ready-to-use Railway deployment configuration.

---

## 🧩 Feature Map

| Feature | Description |
| :--- | :--- |
| 📞 **Get Number** | Request numbers from the OTP panel and receive incoming codes in Telegram. |
| 🔐 **OTP Monitor** | Background monitor loop watches for new OTPs and processes them automatically. |
| 💰 **Balance** | Check current balance and account activity from the bot menu. |
| 👥 **Refer & Earn** | Share a referral link and track referral counts. |
| 🏆 **Leaderboard** | View top users ranked by usage and OTP activity. |
| 💳 **Withdrawals** | Submit withdrawal requests and manage payout status. |
| 🛠️ **Admin Panel** | Admin controls for users, balances, logs, broadcasts, and bot settings. |
| 📊 **User Stats** | Profile stats and activity logs stored locally as JSON data. |
| 🧾 **Custom Services** | Manage custom service entries from the admin side. |

---

## 💬 Telegram-Style Interface

```text
╭──────────────────────────────────────╮
│  🤖  PIPS OTP BOT                    │
│  ──────────────────────────────────  │
│  ⚡  Fast OTP delivery               │
│  🔐  Smooth bot workflow             │
│  📈  Referrals & leaderboard         │
│  🛠️  Admin control panel             │
╰──────────────────────────────────────╯
```

### Bot Commands

| Command | Description |
| :--- | :--- |
| `/start` | Open the main menu. |
| `/get1number` | Request a number. |
| `/balance` | Show the current balance. |
| `/profile` | View profile and usage stats. |
| `/refer` | Get the referral link. |
| `/leaderboard` | View the top users. |

---

## 🚂 Railway Deployment

### 1. Connect the repository

Create a Railway service from this repository. Railway uses **Nixpacks** and starts the bot with:

```bash
python bot.py
```

### 2. Add variables

| Variable | Required | Description |
| :--- | :---: | :--- |
| `BOT_TOKEN` | ✅ | Telegram bot token used by the bot. |
| `API_KEY` | ✅ | API key for the OTP number panel. |
| `DATA_DIR` | Optional | Directory for persistent JSON data, for example `/data`. |

### 3. Persist data

> [!IMPORTANT]
> Railway's local filesystem is ephemeral. To keep the bot's JSON data across redeploys, attach a Railway volume at `/data` and set `DATA_DIR=/data`.

### 4. Deployment files

| File | Purpose |
| :--- | :--- |
| `bot.py` | Main bot application. |
| `requirements.txt` | Pinned Python dependencies. |
| `Procfile` | Worker start command. |
| `railway.json` | Nixpacks build and deploy configuration. |
| `.gitignore` | Keeps runtime data and secrets out of Git. |
| `README.md` | Project documentation. |

---

## 📦 Dependencies

```txt
python-telegram-bot==22.8
httpx[http2]==0.28.1
pyotp==2.12.5
```

> [!NOTE]
> The dependencies are pinned so the bot runs with the Telegram keyboard button styles used in `bot.py`.

---

## 🧑‍💻 Local Development

From the project root:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

export BOT_TOKEN="your-telegram-bot-token"
export API_KEY="your-panel-api-key"
export DATA_DIR="./data"

python bot.py
```

---

## 🗂️ Project Structure

```text
.
├── bot.py
├── requirements.txt
├── Procfile
├── railway.json
├── README.md
└── .gitignore
```

---

<div align="center">

<h3>💙 PIPS OTP Bot</h3>

<p><strong>Owned &amp; maintained exclusively by <a href="https://t.me/Poriot_ke">@Poriot_ke</a></strong></p>

<a href="https://t.me/Poriot_ke">
  <img src="https://img.shields.io/badge/Telegram-@Poriot__ke-26A5E4?style=for-the-badge&logo=telegram&logoColor=white" alt="Telegram @Poriot_ke" />
</a>

</div>
