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
| 📞 **Get Number** | Request numbers from the Number Panel API using live services and countries, with a live OTP-feed fallback when the API has no rental inventory. |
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

| Variable | Required | Default | Description |
| :--- | :---: | :--- | :--- |
| `BOT_TOKEN` | ✅ | none | Telegram bot token used by the bot. |
| `API_KEY` | Optional | built-in panel key | OTP panel API key. Set this to override the default key in `bot.py`. |
| `DATA_DIR` | Optional | `.` | Directory for persistent JSON data, for example `/data`. |
| `ADMINS` | Optional | `8334581306` | Comma-separated numeric Telegram user IDs allowed to open the Admin Panel. Alias: `ADMIN_IDS`. |
| `OTP_GROUP_ID` | Optional | `-1003768160049` | Numeric Telegram group chat ID that receives OTP alerts. |
| `OTP_GROUP_LINK` | Optional | `SUPPORT_LINK` | URL for the **OTP GROUP** button. Alias: `OTP_GROUP`. |
| `CHANNEL_LINK` | Optional | `SUPPORT_LINK` | URL for the **CHANNEL** button. Alias: `CHANNEL`. |
| `PANEL_LINK` | Optional | `SUPPORT_LINK` | URL for the **PANEL** button. Alias: `PANEL`. |
| `SUPPORT_LINK` | Optional | `https://t.me/MinoXSupport0` | URL for the **SUPPORT** button. |
| `DEVELOPER_LINK` | Optional | `SUPPORT_LINK` | URL for the **DEVELOPER** button. |
| `PANEL_API_BASE` | Optional | `https://api.numberpanel.tech` | Base URL for the Number Panel API. |
| `MONITOR_INTERVAL` | Optional | `2.0` | Seconds between OTP monitor polls. |
| `PORT` | Optional | `8080` | Port for the built-in Codebox web app server. |
| `WEBAPP_URL` | Optional | none | Public HTTPS URL of the Codebox Mini App. When valid, the bot sets the Telegram menu button to **Codebox**. |
| `VERIFY_TG_INIT_DATA` | Optional | `false` | Set `true` to require valid Telegram `initData` on Codebox API calls. |
| `WEBAPP_BRAND_NAME` | Optional | `PIPS OTP Bot` | Brand name shown in the Codebox frontend. |
| `WEBAPP_BRAND_SUBTITLE` | Optional | `Fast OTP lookup & live codes` | Subtitle shown under the Codebox brand name. |
| `WEBAPP_TELEGRAM_URL` | Optional | `OTP_GROUP_LINK` | URL for the floating Telegram button in Codebox. |
| `LIVE_FEED_URL` | Optional | `https://api.numberpanel.tech/api/otp?count=200` | Public live OTP feed merged into Codebox. |
| `LIVE_FEED_CACHE_SECONDS` | Optional | `4` | Cache lifetime for the live OTP feed. |
| `LIVE_FEED_TIMEOUT` | Optional | `8` | Timeout in seconds for fetching the live OTP feed. |

> [!TIP]
> Set `OTP_GROUP`, `CHANNEL`, and `PANEL` to direct URLs if you prefer the short variable names. Use `OTP_GROUP_ID` for the numeric group chat ID that receives OTP alerts.

### 3. Persist data

> [!IMPORTANT]
> Railway's local filesystem is ephemeral. To keep the bot's JSON data across redeploys, attach a Railway volume at `/data` and set `DATA_DIR=/data`.

### 4. Deployment files

| File | Purpose |
| :--- | :--- |
| `bot.py` | Main bot application. |
| `requirements.txt` | Pinned Python dependencies. |
| `Procfile` | Web start command for the bot and Codebox server. |
| `railway.json` | Nixpacks build and deploy configuration. |
| `custom_services.json` | Fallback services/countries/ranges used when the live API returns no inventory and for range deep links. |
| `webapp_server.py` | Built-in HTTP server for the Codebox Mini App and its JSON APIs. |
| `webapp/index.html` | Single-page Telegram Mini App frontend. |
| `.env.example` | Example environment variables. |
| `.gitignore` | Keeps runtime data and secrets out of Git. |
| `README.md` | Project documentation. |

---

## 🛠️ Admin Management Guide

Admin access is controlled by `ADMINS`. The default admin ID is `8334581306`; set `ADMINS=123456789,987654321` in Railway to allow multiple admins.

### Panel API behavior

The bot now uses the current Number Panel API:

- `GET /api/services` — lists available services and counts.
- `GET /api/countries?service=NAME` — lists available countries for a service.
- `POST /api/request_number` — requests a number with `{"service": "...", "country": "..."}`.
- `GET /api/my_otps` and `GET /api/my_numbers` — monitor active numbers and OTP history.
- `GET /api/latest_otp?number=...` — checks the latest OTP for one number.
- `GET /api/otp?count=200` — public live OTP feed used as the active number inventory for GET NUMBER and as a fallback when `request_number` has no inventory.

The legacy `/api/getnumber` and `/api/success_otp` endpoints are not used. The feed fallback follows the same number-feed/OTP-monitor pattern used by the attached `loveportal.py` source: it picks a live number from the public feed, returns the number and latest OTP, then keeps polling the feed for new OTPs.

### Add a local fallback service

Local entries are used as fallback/deep-link helpers and admin reference. They do not create dead-end countries in GET NUMBER unless those numbers are active in the live `/api/otp` feed.

1. Open **⚙️ ADMIN PANEL ⚙️** from the main reply keyboard.
2. Tap **🛠️ MANAGE SERVICES**.
3. Tap **➕ ADD SERVICE**.
4. Send the service name, for example `FACEBOOK`.
5. The service is created and the Manage Services menu returns.

### Add more number services

The GET NUMBER menu is driven by **active live-feed inventory**: only services and countries with active numbers in `GET https://api.numberpanel.tech/api/otp?count=200` are shown, ordered by active number count.

- To make a service/country appear in GET NUMBER, it needs active numbers in the live feed.
- Local ranges in `custom_services.json` remain useful as fallback/deep-link helpers and can be managed from **⚙️ ADMIN PANEL ⚙️ → 🛠️ MANAGE SERVICES → ➕ ADD SERVICE / ➕ ADD RANGE**.
- You can also edit `custom_services.json` directly:

```json
[
  {
    "sid": "FACEBOOK",
    "ranges": [
      { "range": "249112886XXX", "country": "🇸🇩 Sudan" }
    ]
  }
]
```

To populate local ranges from the live feed, call `GET https://api.numberpanel.tech/api/otp?count=200`, take a live number, keep its prefix, and replace the last three digits with `XXX` (example: `249112886868` → `249112886XXX`).

### Add a fallback range (number prefix)

1. In **MANAGE SERVICES**, tap the service button, for example **📁 FACEBOOK**.
2. Tap **➕ ADD RANGE**.
3. Send one range pattern, for example `23672XXX`.
4. The bot detects the country and flag automatically, adds the range under that country, and opens the country's range screen.
5. Repeat **➕ ADD RANGE** for each additional range. Each submission adds one range.

### Add multiple ranges or numbers

The admin panel accepts one range per submission. The live API allocates by service and country, not by range, so these local ranges are only a fallback and deep-link helper. Each user request currently allocates one number at a time.

### Manage countries and ranges

- **Service screen:** tap a country button to open that country's ranges.
- **Country screen:** each range has **❌ {range}** to delete it and **✏️ EDIT** to change it.
- **➕ ADD RANGE:** adds another range to the selected country.
- **✏️ RENAME COUNTRY:** changes the country display name.
- **🗑️ DELETE COUNTRY:** asks for confirmation, then removes all ranges in that country.
- **🗑️ DELETE SERVICE:** asks for confirmation, then removes the service and all of its ranges.
- **✏️ RENAME:** changes a service name from the service screen.

### How users get numbers

Users tap **📞 GET NUMBER** and see only services with active numbers in the live `/api/otp` feed, ordered by active number count. Next, the bot shows only countries that currently have active numbers for that service, also ordered by activity with counts. Selecting a country assigns up to three numbers from the live feed matching that exact service and country, then shows:

- **📋 +number** buttons that copy the number to the clipboard.
- **🔄 Code (xxxx)** buttons that refresh the latest OTP for that number.
- **🔄 Switch Number** (same service and country) and **🔄 Switch Country** (back to the country list for that service).
- **🔐 OTP GROUP** link.

The background monitor polls `/api/my_otps`, falls back to `/api/my_numbers`, and watches the public feed for new OTPs on feed-sourced numbers. New codes are pushed to the user automatically; tapping a **Code** button also refreshes on demand and alerts when no code is found. The live feed numbers are shared public numbers, so a code only arrives if that number actually receives one.

### How to get working services, countries, and ranges

Use the panel API directly with your `API_KEY`:

```bash
# List live services
curl -H "Authorization: Bearer $API_KEY" https://api.numberpanel.tech/api/services

# List live countries for one service
curl -H "Authorization: Bearer $API_KEY" "https://api.numberpanel.tech/api/countries?service=whatsapp"

# Request a number
curl -X POST https://api.numberpanel.tech/api/request_number \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"service":"whatsapp","country":"random"}'

# Check the latest OTP for a number
curl -H "Authorization: Bearer $API_KEY" "https://api.numberpanel.tech/api/latest_otp?number=+18005550192"

# List active numbers and OTP history
curl -H "Authorization: Bearer $API_KEY" https://api.numberpanel.tech/api/my_numbers
curl -H "Authorization: Bearer $API_KEY" "https://api.numberpanel.tech/api/my_otps?limit=50"
```

The live API uses service and country names. It does not return a range list. For the bot's local fallback file, ranges can be derived from the public live OTP feed:

```bash
curl "https://api.numberpanel.tech/api/otp?count=200"
```

Take a live number such as `249112886868`, keep its prefix, and replace the last three digits with `XXX` to get `249112886XXX`. Group that range under the matching service and country. The included `custom_services.json` was built from the live feed and currently contains WhatsApp, TikTok, Facebook, IMO, and Telegram ranges.

---

## 🌐 Codebox Telegram Mini App

The bot now starts a lightweight HTTP server in the same process as `python bot.py` and serves the **Codebox** Mini App from `/` and `/webapp`.

### API endpoints

| Endpoint | Purpose |
| :--- | :--- |
| `GET /` or `GET /webapp` | Serves the dark mobile-first Codebox frontend. |
| `GET /api/codes?number=...` | Normalizes the phone number and returns matching OTP records newest-first. |
| `GET /api/feed?limit=30` | Returns `{today_count, items}` merging local OTP logs with the live panel feed. |
| `GET /health` | Basic health check. |

The `/api/codes` endpoint is rate-limited and all responses include CORS and security headers. Both `/api/feed` and `/api/codes` merge local `activity_logs.json` records with records from `LIVE_FEED_URL`, deduplicated by number + code and sorted newest-first. The live feed is cached briefly so the 5-second frontend refresh is efficient. SMS text is rendered through `textContent` in the frontend to prevent XSS. Set `VERIFY_TG_INIT_DATA=true` to require valid Telegram `initData` on API requests.

### Local run

```bash
pip install -r requirements.txt
PORT=8080 WEBAPP_URL="https://your-https-tunnel.example" python bot.py
```

Open `http://localhost:8080` for the Mini App. For Telegram testing, expose the local port with an HTTPS tunnel and set `WEBAPP_URL` to that HTTPS URL.

### Railway deployment

1. Deploy this repository on Railway. The bot and Codebox HTTP server start together with `python bot.py`.
2. Set `WEBAPP_URL` to your Railway HTTPS domain, for example `https://your-app.up.railway.app`.
3. Optionally set `PORT` if Railway provides one; Railway normally sets `PORT` automatically.
4. On startup, the bot calls `setChatMenuButton` with text **Codebox** and a `web_app` URL pointing to `WEBAPP_URL`.

### @BotFather fallback

If automatic menu-button setup fails:

1. Open **@BotFather** → `/setmenubutton`.
2. Select your bot.
3. Send the exact HTTPS `WEBAPP_URL`.
4. Send the button text `Codebox`.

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
export ADMINS="8334581306"
export OTP_GROUP_ID="-1003768160049"
export OTP_GROUP_LINK="https://t.me/your_otp_group"
export CHANNEL_LINK="https://t.me/your_channel"
export PANEL_LINK="https://t.me/your_panel"
export SUPPORT_LINK="https://t.me/your_support"
export PANEL_API_BASE="https://api.numberpanel.tech"
export MONITOR_INTERVAL="2.0"
export PORT="8080"
export WEBAPP_URL="https://your-https-webapp-url"
export VERIFY_TG_INIT_DATA="false"
export WEBAPP_BRAND_NAME="PIPS OTP Bot"
export WEBAPP_BRAND_SUBTITLE="Fast OTP lookup & live codes"
export WEBAPP_TELEGRAM_URL="https://t.me/Poriot_ke"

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
├── custom_services.json
├── webapp_server.py
├── webapp/
│   └── index.html
├── .env.example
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
