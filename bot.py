import asyncio
import io
import re
import json
import html
import os
import httpx
import pyotp
import random
import string
from datetime import datetime, timedelta
from urllib.parse import urlparse
import webapp_server
from telegram import Update, ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardButton, InlineKeyboardMarkup, Message, Bot, CallbackQuery, CopyTextButton, MenuButtonWebApp, WebAppInfo
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, ContextTypes, filters, CallbackQueryHandler, ExtBot

# ==================== CONFIG SECTION ====================

BOT_TOKEN = os.environ.get("BOT_TOKEN", "").strip()
DEFAULT_API_KEY = "np_live_pLV988Vhrmn5V1lUI-lHraBzXZbNipRpqOqucHu9nwc"
API_KEY = (os.environ.get("API_KEY") or DEFAULT_API_KEY).strip()

if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN environment variable is required.")

PANEL_API_BASE = os.environ.get("PANEL_API_BASE", "https://api.numberpanel.tech").strip().rstrip("/") or "https://api.numberpanel.tech"
BASE_URL = PANEL_API_BASE

# Persistent data directory (set DATA_DIR=/data when using a Railway volume)
DATA_DIR = os.environ.get("DATA_DIR", ".").strip() or "."
os.makedirs(DATA_DIR, exist_ok=True)

USER_DATA_FILE = os.path.join(DATA_DIR, "users.json")
PAID_SMS_FILE = os.path.join(DATA_DIR, "paid_sms.json")
STATS_FILE = os.path.join(DATA_DIR, "user_stats.json")
REFERRAL_DATA_FILE = os.path.join(DATA_DIR, "referral_data.json")
BANNED_USERS_FILE = os.path.join(DATA_DIR, "banned_users.json")
WITHDRAW_DATA_FILE = os.path.join(DATA_DIR, "withdraw_requests.json")
ACTIVITY_LOGS_FILE = os.path.join(DATA_DIR, "activity_logs.json")
DATA_RANGE_FILE = os.path.join(DATA_DIR, "datarange.json")
CUSTOM_SERVICES_FILE = os.path.join(DATA_DIR, "custom_services.json")


# ==================== PREMIUM EMOJI & RICH HTML UI LAYER ====================

_PREMIUM_EMOJI_IDS = {
    "🦋": "5920049450402714189",
    "⭐": "5918258565004398657",
    "💀": "5917879632924776345",
    "☠": "5920139017650703862",
    "💔": "5920538599933087300",
    "🐍": "5920289895556845426",
    "🎸": "5920009601696140960",
    "🎵": "5920213535333290301",
    "💃": "5920310219342089719",
    "😆": "5920325767123701760",
    "👅": "5920373479915392949",
    "🐺": "5920225337903419080",
    "🐱": "5920174511260438151",
    "🍙": "5920495207878497031",
    "😎": "5920223851844734130",
    "❤": "5920184415455022311",
    "💙": "5920174446835928382",
    "💜": "5920241405376073110",
    "🌙": "5920110378808773993",
    "🌜": "5918093058439647614",
    "✨": "5920014038397357103",
    "☀": "5920236221350547046",
    "🌞": "5919984905634189032",
    "💎": "5920279261217820923",
    "⭕": "5920394920392134362",
    "❌": "5920447890223795327",
    "❗": "5920498678212071229",
    "💗": "5920252920183393552",
    "💖": "5920068086265812920",
    "💓": "5920436744783662684",
    "💘": "5918256700988592070",
    "❄": "5920391432878690157",
    "🎲": "5917982291233082734",
    "🪐": "5917764282988105194",
    "🌟": "5920333188827189204",
    "🌧": "5920339592623427269",
    "☁": "5918156095674650279",
    "🎀": "5920180257926680073",
    "🐾": "5920411430246420203",
    "💕": "5920052744642630170",
    "🥺": "5917878357319487610",
    "🐰": "5920326415663762971",
    "🐇": "5920041212655439876",
    "🕺": "5920277113734172769",
    "👼": "5920334949763780533",
    "🐹": "5920175219930041680",
    "🩸": "5920475455323901715",
}

_PREMIUM_EMOJI_RE = re.compile(
    "|".join(re.escape(k) + r"\ufe0f?" for k in sorted(_PREMIUM_EMOJI_IDS, key=len, reverse=True))
)
_PREMIUM_PROTECTED_RE = re.compile(
    r'(<code>.*?</code>|<pre>.*?</pre>|<a\b[^>]*>.*?</a>|<tg-emoji\b[^>]*>.*?</tg-emoji>)',
    re.DOTALL,
)

def pe(emoji, fallback=None):
    """Return an HTML Telegram premium emoji tag for a supported emoji."""
    base = str(emoji).replace("\ufe0f", "")
    emoji_id = _PREMIUM_EMOJI_IDS.get(base)
    if not emoji_id:
        return fallback or emoji
    return f'<tg-emoji emoji-id="{emoji_id}">{fallback or emoji}</tg-emoji>'

def pe_id(emoji):
    return _PREMIUM_EMOJI_IDS.get(str(emoji).replace("\ufe0f", ""))

def _premium_replacement(match):
    emoji = match.group(0)
    emoji_id = _PREMIUM_EMOJI_IDS.get(emoji.replace("\ufe0f", ""))
    return f'<tg-emoji emoji-id="{emoji_id}">{emoji}</tg-emoji>' if emoji_id else emoji

def premiumize(text):
    """Convert supported emojis into Telegram premium emoji tags, keeping code blocks intact."""
    if not isinstance(text, str) or not text:
        return text
    parts = _PREMIUM_PROTECTED_RE.split(text)
    for i in range(0, len(parts), 2):
        parts[i] = _PREMIUM_EMOJI_RE.sub(_premium_replacement, parts[i])
    return "".join(parts)

_BUTTON_ICON_ALIASES = {
    "🔙": "🌙",
    "◀": "🌙",
    "✅": "✨",
    "🎉": "✨",
    "💰": "💎",
    "💵": "💎",
    "💸": "💗",
    "🎁": "💕",
    "🏆": "⭐",
    "💬": "💙",
    "📢": "⭐",
    "📊": "🪐",
    "📈": "🪐",
    "⚙": "🪐",
    "🛠": "🐍",
    "👥": "🐺",
    "👤": "😎",
    "📱": "🎲",
    "📞": "🎲",
    "📶": "🎲",
    "🔍": "🪐",
    "⚠": "❗",
    "🚫": "💀",
    "🗑": "💀",
    "➕": "✨",
    "✏": "🎸",
    "📁": "🐍",
    "🔄": "⭐",
    "💳": "💎",
    "📝": "⭐",
    "🆔": "⭐",
    "📜": "⭐",
    "🔓": "✨",
    "⛔": "💀",
    "📂": "🐍",
    "👨‍💻": "😎",
    "🎧": "💙",
    "🏦": "💎",
    "➖": "💗",
    "🚀": "⭐",
    "🌍": "🪐",
    "🌐": "🪐",
    "🔥": "💗",
    "‼": "⭐",
    "📩": "💙",
    "🔑": "💎",
    "📞": "🎲",
    "🏷": "⭐",
    "🗝": "⭐",
}

def _button_icon(text):
    label = str(text)
    for alias, premium in sorted(_BUTTON_ICON_ALIASES.items(), key=lambda item: len(item[0]), reverse=True):
        if alias in label:
            return pe_id(premium)
    for ch in label:
        emoji_id = pe_id(ch)
        if emoji_id:
            return emoji_id
    return None

_VALID_BUTTON_STYLES = {"primary", "success", "danger"}

def _apply_button_style(text, kwargs, inline=True):
    label = str(text).upper()
    if inline and ("BACK" in label or "◀" in label) and "callback_data" in kwargs:
        kwargs["style"] = "primary"
    elif "style" not in kwargs:
        if any(word in label for word in ("CANCEL", "DELETE", "REJECT", "BAN", "REMOVE")):
            kwargs["style"] = "danger"
        else:
            kwargs["style"] = "primary"
    if kwargs.get("style") not in _VALID_BUTTON_STYLES:
        kwargs["style"] = "primary"
    return kwargs

def ui_kbtn(text, *args, **kwargs):
    kwargs = _apply_button_style(text, kwargs, inline=False)
    if "icon_custom_emoji_id" not in kwargs:
        icon = _button_icon(text)
        if icon:
            kwargs["icon_custom_emoji_id"] = icon
    return KeyboardButton(text, *args, **kwargs)

def ui_ibtn(text, *args, **kwargs):
    kwargs = _apply_button_style(text, kwargs, inline=True)
    if "icon_custom_emoji_id" not in kwargs:
        icon = _button_icon(text)
        if icon:
            kwargs["icon_custom_emoji_id"] = icon
    return InlineKeyboardButton(text, *args, **kwargs)

def _ui_prepare_text(text, kwargs):
    if not isinstance(text, str):
        return text, kwargs
    kwargs = dict(kwargs)
    if kwargs.get("parse_mode") is None:
        kwargs["parse_mode"] = "HTML"
    return premiumize(text), kwargs

def strip_html_tags(text):
    if not isinstance(text, str):
        return text
    cleaned = re.sub(r'<tg-emoji[^>]*>(.*?)</tg-emoji>', r'\1', text, flags=re.DOTALL | re.IGNORECASE)
    cleaned = re.sub(r'<[^>]+>', '', cleaned)
    return html.unescape(cleaned)

def _ui_prepare_caption(kwargs):
    caption = kwargs.get("caption")
    if isinstance(caption, str):
        kwargs = dict(kwargs)
        if "parse_mode" not in kwargs:
            kwargs["parse_mode"] = "HTML"
            kwargs["caption"] = premiumize(caption)
        elif kwargs.get("parse_mode") is None:
            # Explicitly plain caption: keep it as-is (used by export documents).
            return kwargs
        else:
            kwargs["caption"] = premiumize(caption)
    return kwargs

_ORIG_MESSAGE_REPLY_TEXT = Message.reply_text
async def _ui_message_reply_text(self, text, *args, **kwargs):
    text, kwargs = _ui_prepare_text(text, kwargs)
    return await _ORIG_MESSAGE_REPLY_TEXT(self, text, *args, **kwargs)
Message.reply_text = _ui_message_reply_text

_ORIG_MESSAGE_EDIT_TEXT = Message.edit_text
async def _ui_message_edit_text(self, text, *args, **kwargs):
    text, kwargs = _ui_prepare_text(text, kwargs)
    return await _ORIG_MESSAGE_EDIT_TEXT(self, text, *args, **kwargs)
Message.edit_text = _ui_message_edit_text

_ORIG_CALLBACK_EDIT_TEXT = CallbackQuery.edit_message_text
async def _ui_callback_edit_text(self, text, *args, **kwargs):
    text, kwargs = _ui_prepare_text(text, kwargs)
    return await _ORIG_CALLBACK_EDIT_TEXT(self, text, *args, **kwargs)
CallbackQuery.edit_message_text = _ui_callback_edit_text

_ORIG_BOT_SEND_MESSAGE = Bot.send_message
async def _ui_bot_send_message(self, chat_id, text, *args, **kwargs):
    text, kwargs = _ui_prepare_text(text, kwargs)
    return await _ORIG_BOT_SEND_MESSAGE(self, chat_id, text, *args, **kwargs)
Bot.send_message = _ui_bot_send_message

_ORIG_EXTBOT_SEND_MESSAGE = ExtBot.send_message
async def _ui_extbot_send_message(self, chat_id, text, *args, **kwargs):
    text, kwargs = _ui_prepare_text(text, kwargs)
    return await _ORIG_EXTBOT_SEND_MESSAGE(self, chat_id, text, *args, **kwargs)
ExtBot.send_message = _ui_extbot_send_message

def _wrap_caption_method(original):
    async def wrapper(self, *args, **kwargs):
        plain_caption = kwargs.pop("_plain_caption", False)
        if plain_caption:
            kwargs = dict(kwargs)
            kwargs["parse_mode"] = None
            if isinstance(kwargs.get("caption"), str):
                kwargs["caption"] = strip_html_tags(kwargs["caption"])
            return await original(self, *args, **kwargs)
        kwargs = _ui_prepare_caption(kwargs)
        return await original(self, *args, **kwargs)
    return wrapper

Bot.send_document = _wrap_caption_method(Bot.send_document)
Bot.send_photo = _wrap_caption_method(Bot.send_photo)
Bot.send_video = _wrap_caption_method(Bot.send_video)
Bot.send_audio = _wrap_caption_method(Bot.send_audio)
Bot.send_voice = _wrap_caption_method(Bot.send_voice)
Bot.send_animation = _wrap_caption_method(Bot.send_animation)

ExtBot.send_document = _wrap_caption_method(ExtBot.send_document)
ExtBot.send_photo = _wrap_caption_method(ExtBot.send_photo)
ExtBot.send_video = _wrap_caption_method(ExtBot.send_video)
ExtBot.send_audio = _wrap_caption_method(ExtBot.send_audio)
ExtBot.send_voice = _wrap_caption_method(ExtBot.send_voice)
ExtBot.send_animation = _wrap_caption_method(ExtBot.send_animation)

BANNED_MSG = f"{pe('💀')} <b>YOU ARE BANNED</b> {pe('💀')}"
PLEASE_USE_BUTTONS_MSG = f"{pe('🌙')} <b>PLEASE USE THE BUTTONS BELOW:</b>"

# ==================== MULTIPLE ADMINS CONFIGURATION ====================

def _parse_admin_ids(raw_value):
    ids = []
    for item in str(raw_value).split(","):
        item = item.strip()
        if not item:
            continue
        try:
            ids.append(int(item))
        except ValueError:
            pass
    return ids

_DEFAULT_ADMINS = [8334581306]
ADMINS = _parse_admin_ids(os.environ.get("ADMINS", os.environ.get("ADMIN_IDS", "8334581306"))) or _DEFAULT_ADMINS

try:
    OTP_GROUP_ID = int(os.environ.get("OTP_GROUP_ID", "-1003768160049").strip())
except (TypeError, ValueError):
    OTP_GROUP_ID = -1003768160049

# ==================== WELCOME MESSAGE CONFIGURATION ====================
WELCOME_MESSAGE = (
    f"{pe('🦋')} <b>𝗣𝗜𝗣𝗦 𝗢𝗧𝗣 𝗕𝗢𝗧</b> {pe('🦋')}\n"
    "━━━━━━━━━━━━━━━━━━━━━━\n"
    f"{pe('⭐️')} <b>𝗣𝗿𝗲𝗺𝗶𝘂𝗺 &amp; ⚡ 𝗙𝗮𝘀𝘁 𝗦𝗲𝗿𝘃𝗶𝗰𝗲</b> {pe('✨')}"
)

# ==================== OTP RATE CONFIGURATION ====================
OTP_RATE = 0.00

# ==================== REFERRAL / WITHDRAW CONFIGURATION ====================
REFERRAL_PRICE = 0
MIN_WITHDRAW = 50
MAX_WITHDRAW = 10000

# ==================== SUPPORT & LINK CONFIGURATION ====================

def _env_value(*names, default=""):
    for name in names:
        value = os.environ.get(name)
        if value is not None and value.strip():
            return value.strip()
    return default

_DEFAULT_SUPPORT_LINK = "https://t.me/MinoXSupport0"
SUPPORT_LINK = _env_value("SUPPORT_LINK", default=_DEFAULT_SUPPORT_LINK)
PANEL_LINK = _env_value("PANEL_LINK", "PANEL", default=SUPPORT_LINK)
CHANNEL_LINK = _env_value("CHANNEL_LINK", "CHANNEL", default=SUPPORT_LINK)
OTP_GROUP_LINK = _env_value("OTP_GROUP_LINK", "OTP_GROUP", default=SUPPORT_LINK)
DEVELOPER_LINK = _env_value("DEVELOPER_LINK", default=SUPPORT_LINK)

# ==================== CODEBOX MINI APP CONFIGURATION ====================
WEBAPP_URL = _env_value("WEBAPP_URL", default="")
try:
    PORT = int(os.environ.get("PORT", "8080"))
except ValueError:
    PORT = 8080
VERIFY_TG_INIT_DATA = _env_value("VERIFY_TG_INIT_DATA", default="false").lower() in ("1", "true", "yes", "on")
WEBAPP_BRAND_NAME = _env_value("WEBAPP_BRAND_NAME", default="PIPS OTP Bot")
WEBAPP_BRAND_SUBTITLE = _env_value("WEBAPP_BRAND_SUBTITLE", default="Fast OTP lookup & live codes")
WEBAPP_TELEGRAM_URL = _env_value("WEBAPP_TELEGRAM_URL", default=OTP_GROUP_LINK)

request_queue = asyncio.Queue()
MAX_WORKERS = 50000000000000000000000000000

# Optimized client settings and increased timeouts for very fast API requests
client_async = httpx.AsyncClient(
    http2=True,
    timeout=httpx.Timeout(connect=3.0, read=30.0, write=5.0, pool=15.0),
    headers={
        "X-API-Key": API_KEY,
        "api-key": API_KEY,
        "Authorization": f"Bearer {API_KEY}",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "application/json, text/plain, */*",
        "Connection": "keep-alive"
    },
    limits=httpx.Limits(max_connections=3000, max_keepalive_connections=1000)
)

active_numbers = {}
last_selection = {}
try:
    CHECK_INTERVAL = float(os.environ.get("MONITOR_INTERVAL", "2.0"))
except ValueError:
    CHECK_INTERVAL = 2.0
ACTIVE_NUMBER_TTL_SECONDS = 20 * 60

# ==================== HELPERS SECTION ====================

def get_bangladesh_time():
    """Returns the correct Bangladesh time regardless of where the server is hosted."""
    return datetime.utcnow() + timedelta(hours=6)

def normalize_number(number):
    if not number:
        return ""
    return re.sub(r'\D', '', str(number))

def mask_number(number):
    num_str = str(number)
    if len(num_str) <= 6:
        return num_str
    return num_str[:4] + "****" + num_str[-2:]

def is_valid_bangladesh_number(number):
    clean = re.sub(r'\D', '', str(number))
    if len(clean) == 11 and clean.startswith("01"):
        return True
    if len(clean) == 13 and clean.startswith("8801"):
        return True
    return False

def format_balance(balance):
    try:
        return f"{float(balance):.2f}"
    except:
        return "0.00"

def get_date_reset_time():
    bd_now = get_bangladesh_time()
    return datetime(bd_now.year, bd_now.month, bd_now.day)

def is_range_request(param):
    if re.match(r'^\d+[xX]+$', str(param)):
        return True
    return False

def is_referral_request(param):
    if str(param).isdigit():
        return True
    return False

def extract_link_and_otp(full_sms):
    if not full_sms:
        return None, None
    text = str(full_sms)
    otp = None
    split_match = re.search(r'\b(\d{3})[- ](\d{3})\b', text)
    if split_match:
        otp = split_match.group(1) + split_match.group(2)
    else:
        otp_match = re.search(r'\b\d{4,8}\b', text)
        otp = otp_match.group(0) if otp_match else None

    link_match = re.search(r'https?://[^\s]+', text)
    link = link_match.group(0) if link_match else None

    return otp, link

def numbers_match(num1, num2):
    n1 = re.sub(r'\D', '', str(num1))
    n2 = re.sub(r'\D', '', str(num2))
    if not n1 or not n2:
        return False
    return n1 in n2 or n2 in n1

# ==================== TEXT BOLD / STYLIZED UNICODE HELPER ====================

def make_bold_unicode(text):
    out = []
    for char in text:
        codepoint = ord(char)
        if 65 <= codepoint <= 90:  # A-Z
            out.append(chr(codepoint - 65 + 0x1D5D4))
        elif 97 <= codepoint <= 122:  # a-z
            out.append(chr(codepoint - 97 + 0x1D5EE))
        elif 48 <= codepoint <= 57:  # 0-9
            out.append(chr(codepoint - 48 + 0x1D7EC))
        else:
            out.append(char)
    return "".join(out)

def normalize_stylized_text(text):
    if not text:
        return ""
    out = []
    for char in text:
        cp = ord(char)
        # Mathematical Bold Sans-Serif Capital (A-Z)
        if 0x1D5D4 <= cp <= 0x1D5ED:
            out.append(chr(cp - 0x1D5D4 + 65))
        # Mathematical Bold Sans-Serif Lowercase (a-z)
        elif 0x1D5EE <= cp <= 0x1D607:
            out.append(chr(cp - 0x1D5EE + 97))
        # Mathematical Bold Sans-Serif Digits (0-9)
        elif 0x1D7EC <= cp <= 0x1D7F5:
            out.append(chr(cp - 0x1D7EC + 48))
        else:
            out.append(char)
    return "".join(out)

def clean_country_display(val):
    if not val:
        return ""
    return re.sub(r'\s+', ' ', str(val)).strip().lower()

# ==================== CHECK IF USER IS ADMIN ====================

def is_admin(user_id):
    return user_id in ADMINS

# ==================== WITHDRAW DATA FUNCTIONS ====================

def load_withdraw_requests():
    if not os.path.exists(WITHDRAW_DATA_FILE):
        with open(WITHDRAW_DATA_FILE, "w") as f:
            json.dump({}, f)
        return {}
    try:
        with open(WITHDRAW_DATA_FILE, "r") as f:
            return json.load(f)
    except:
        return {}

def save_withdraw_requests(data):
    with open(WITHDRAW_DATA_FILE, "w") as f:
        json.dump(data, f, indent=4)

def generate_payment_id():
    return ''.join(random.choices(string.ascii_lowercase + string.digits, k=20))

# ==================== BANNED USERS FUNCTIONS ====================

def load_banned_users():
    if not os.path.exists(BANNED_USERS_FILE):
        with open(BANNED_USERS_FILE, "w") as f:
            json.dump([], f)
        return []
    try:
        with open(BANNED_USERS_FILE, "r") as f:
            return json.load(f)
    except:
        return []

def save_banned_users(banned_list):
    with open(BANNED_USERS_FILE, "w") as f:
        json.dump(banned_list, f, indent=4)

def is_user_banned(uid):
    banned_list = load_banned_users()
    return str(uid) in banned_list

def ban_user(uid):
    banned_list = load_banned_users()
    uid_str = str(uid)
    if uid_str not in banned_list:
        banned_list.append(uid_str)
        save_banned_users(banned_list)
        return True
    return False

def unban_user(uid):
    banned_list = load_banned_users()
    uid_str = str(uid)
    if uid_str in banned_list:
        banned_list.remove(uid_str)
        save_banned_users(banned_list)
        return True
    return False

# ==================== REFERRAL DATA FUNCTIONS ====================

def load_referral_data():
    if not os.path.exists(REFERRAL_DATA_FILE):
        with open(REFERRAL_DATA_FILE, "w") as f:
            json.dump({}, f)
        return {}
    try:
        with open(REFERRAL_DATA_FILE, "r") as f:
            return json.load(f)
    except:
        return {}

def save_referral_data(data):
    with open(REFERRAL_DATA_FILE, "w") as f:
        json.dump(data, f, indent=4)

def update_referral_count(uid, count):
    referral_data = load_referral_data()
    uid_str = str(uid)
    if uid_str not in referral_data:
        referral_data[uid_str] = {"referral_count": 0}
    referral_data[uid_str]["referral_count"] = count
    save_referral_data(referral_data)

def get_referral_count(uid):
    referral_data = load_referral_data()
    uid_str = str(uid)
    return referral_data.get(uid_str, {}).get("referral_count", 0)

# ==================== DATA RANGE FILE ====================

def load_range_db():
    if not os.path.exists(DATA_RANGE_FILE):
        return {}
    try:
        with open(DATA_RANGE_FILE, "r") as f:
            return json.load(f)
    except:
        return {}

def save_range_db(data):
    with open(DATA_RANGE_FILE, "w") as f:
        json.dump(data, f, indent=4)

def save_number_range_info(uid, number, range_text):
    db = load_range_db()
    flag, name = get_country_info(number)
    db[normalize_number(number)] = {
        "user_id": str(uid),
        "number": f"+{normalize_number(number)}",
        "range": range_text,
        "country": f"{flag} {name}"
    }
    save_range_db(db)

# ==================== CUSTOM SERVICE CONFIG ====================

def load_custom_services():
    if not os.path.exists(CUSTOM_SERVICES_FILE):
        with open(CUSTOM_SERVICES_FILE, "w") as f:
            json.dump([], f)
        return []
    try:
        with open(CUSTOM_SERVICES_FILE, "r") as f:
            return json.load(f)
    except:
        return {}

def save_custom_services(data):
    with open(CUSTOM_SERVICES_FILE, "w") as f:
        json.dump(data, f, indent=4)

# ==================== COUNTRY MAPPING SECTION ====================

def get_country_info(number):
    number = str(number).strip()

    country_map = {
        "2376": ("🇨🇲", "Cameroon"),
        "2250": ("🇨🇮", "Ivory Coast"),
        "2613": ("🇲🇬", "Madagascar"),
        "4077": ("🇷🇴", "Romania"),
        "237": ("🇨🇲", "Cameroon"),
        "225": ("🇨🇮", "Ivory Coast"),
        "261": ("🇲🇬", "Madagascar"),
        "20": ("🇪🇬", "Egypt"),
        "27": ("🇿🇦", "South Africa"),
        "234": ("🇳🇬", "Nigeria"),
        "254": ("🇰🇪", "Kenya"),
        "233": ("🇬🇭", "Ghana"),
        "212": ("🇲🇦", "Morocco"),
        "213": ("🇩🇿", "Algeria"),
        "216": ("🇹🇳", "Tunisia"),
        "218": ("🇱🇾", "Libya"),
        "249": ("🇸🇩", "Sudan"),
        "251": ("🇪🇹", "Ethiopia"),
        "252": ("🇸🇴", "Somalia"),
        "253": ("🇩🇯", "Djibouti"),
        "255": ("🇹🇿", "Tanzania"),
        "256": ("🇺🇬", "Uganda"),
        "257": ("🇧🇮", "Burundi"),
        "258": ("🇲🇿", "Mozambique"),
        "260": ("🇿🇲", "Zambia"),
        "263": ("🇿🇼", "Zimbabwe"),
        "264": ("🇳🇦", "Namibia"),
        "265": ("🇲🇼", "Malawi"),
        "266": ("🇱🇸", "Lesotho"),
        "267": ("🇧🇼", "Botswana"),
        "268": ("🇸🇿", "Swaziland"),
        "269": ("🇰🇲", "Comoros"),
        "220": ("🇬🇲", "Gambia"),
        "221": ("🇸🇳", "Senegal"),
        "222": ("🇲🇷", "Mauritania"),
        "223": ("🇲🇱", "Mali"),
        "224": ("🇬🇳", "Guinea"),
        "226": ("🇧🇫", "Burkina Faso"),
        "227": ("🇳🇪", "Niger"),
        "228": ("🇹🇬", "Togo"),
        "229": ("🇧🇯", "Benin"),
        "230": ("🇲🇺", "Mauritius"),
        "231": ("🇱🇷", "Liberia"),
        "232": ("🇸🇱", "Sierra Leone"),
        "235": ("🇹🇩", "Chad"),
        "236": ("🇨🇫", "Central African Republic"),
        "238": ("🇨🇻", "Cape Verde"),
        "239": ("🇸🇹", "Sao Tome and Principe"),
        "240": ("🇬🇶", "Equatorial Guinea"),
        "241": ("🇬🇦", "Gabon"),
        "242": ("🇨🇬", "Congo"),
        "243": ("🇨🇩", "DR Congo"),
        "244": ("🇦🇴", "Angola"),
        "245": ("🇬🇼", "Guinea-Bissau"),
        "247": ("🇸🇭", "Saint Helena"),
        "248": ("🇸🇨", "Seychelles"),
        "250": ("🇷🇼", "Rwanda"),
        "290": ("🇸🇭", "Saint Helena"),
        "291": ("🇪🇷", "Eritrea"),
        "40": ("🇷🇴", "Romania"),
        "44": ("🇬🇧", "United Kingdom"),
        "33": ("🇫🇷", "France"),
        "49": ("🇩🇪", "Germany"),
        "39": ("🇮🇹", "Italy"),
        "34": ("🇪🇸", "Spain"),
        "31": ("🇳🇱", "Netherlands"),
        "32": ("🇧🇪", "Belgium"),
        "41": ("🇨🇭", "Switzerland"),
        "43": ("🇦🇹", "Austria"),
        "46": ("🇸🇪", "Sweden"),
        "47": ("🇳🇴", "Norway"),
        "45": ("🇩🇰", "Denmark"),
        "358": ("🇫🇮", "Finland"),
        "351": ("🇵🇹", "Portugal"),
        "353": ("🇮🇪", "Ireland"),
        "36": ("🇭🇺", "Hungary"),
        "48": ("🇵🇱", "Poland"),
        "380": ("🇺🇦", "Ukraine"),
        "370": ("🇱🇹", "Lithuania"),
        "371": ("🇱🇻", "Latvia"),
        "372": ("🇪🇪", "Estonia"),
        "373": ("🇲🇩", "Moldova"),
        "374": ("🇦🇲", "Armenia"),
        "375": ("🇧🇾", "Belarus"),
        "376": ("🇦🇩", "Andorra"),
        "377": ("🇲🇨", "Monaco"),
        "381": ("🇷🇸", "Serbia"),
        "382": ("🇲🇪", "Montenegro"),
        "385": ("🇭🇷", "Croatia"),
        "386": ("🇸🇮", "Slovenia"),
        "387": ("🇧🇦", "Bosnia and Herzegovina"),
        "389": ("🇲🇰", "North Macedonia"),
        "350": ("🇬🇮", "Gibraltar"),
        "352": ("🇱🇺", "Luxembourg"),
        "354": ("🇮🇸", "Iceland"),
        "355": ("🇦🇱", "Albania"),
        "356": ("🇲🇹", "Malta"),
        "357": ("🇨🇾", "Cyprus"),
        "359": ("🇧🇬", "Bulgaria"),
        "421": ("🇸🇰", "Slovakia"),
        "420": ("🇨🇿", "Czech Republic"),
        "298": ("🇫🇴", "Faroe Islands"),
        "299": ("🇬🇱", "Greenland"),
        "1": ("🇺🇸", "United States"),
        "7": ("🇷🇺", "Russia"),
        "91": ("🇮🇳", "India"),
        "92": ("🇵🇰", "Pakistan"),
        "880": ("🇧🇩", "Bangladesh"),
        "86": ("🇨🇳", "China"),
        "81": ("🇯🇵", "Japan"),
        "82": ("🇰🇷", "South Korea"),
        "84": ("🇻🇳", "Vietnam"),
        "66": ("🇹🇭", "Thailand"),
        "62": ("🇮🇩", "Indonesia"),
        "60": ("🇲🇾", "Malaysia"),
        "65": ("🇸🇬", "Singapore"),
        "63": ("🇵🇭", "Philippines"),
        "95": ("🇲🇲", "Myanmar"),
        "94": ("🇱🇰", "Sri Lanka"),
        "977": ("🇳🇵", "Nepal"),
        "93": ("🇦🇫", "Afghanistan"),
        "98": ("🇮🇷", "Iran"),
        "90": ("🇹🇷", "Turkey"),
        "964": ("🇮🇶", "Iraq"),
        "963": ("🇸🇾", "Syria"),
        "961": ("🇱🇧", "Lebanon"),
        "962": ("🇯🇴", "Jordan"),
        "965": ("🇰🇼", "Kuwait"),
        "966": ("🇸🇦", "Saudi Arabia"),
        "967": ("🇾🇪", "Yemen"),
        "960": ("🇲🇻", "Maldives"),
        "852": ("🇭🇰", "Hong Kong"),
        "853": ("🇲🇴", "Macau"),
        "968": ("🇴🇲", "Oman"),
        "971": ("🇦🇪", "United Arab Emirates"),
        "972": ("🇮🇱", "Israel"),
        "973": ("🇧🇭", "Bahrain"),
        "974": ("🇶🇦", "Qatar"),
        "994": ("🇦🇿", "Azerbaijan"),
        "995": ("🇬🇪", "Georgia"),
        "996": ("🇰🇬", "Kyrgyzstan"),
        "992": ("🇹🇯", "Tajikistan"),
        "993": ("🇹🇲", "Turkmenistan"),
        "998": ("🇺🇿", "Uzbekistan"),
        "855": ("🇰🇭", "Cambodia"),
        "856": ("🇱🇦", "Laos"),
        "976": ("🇲🇳", "Mongolia"),
        "850": ("🇰🇵", "North Korea"),
        "55": ("🇧🇷", "Brazil"),
        "52": ("🇲🇽", "Mexico"),
        "54": ("🇦🇷", "Argentina"),
        "57": ("🇨🇴", "Colombia"),
        "51": ("🇵🇪", "Peru"),
        "58": ("🇻🇪", "Venezuela"),
        "56": ("🇨🇱", "Chile"),
        "593": ("🇪🇨", "Ecuador"),
        "591": ("🇧🇴", "Bolivia"),
        "595": ("🇵🇾", "Paraguay"),
        "598": ("🇺🇾", "Uruguay"),
        "502": ("🇬🇹", "Guatemala"),
        "503": ("🇸🇻", "El Salvador"),
        "504": ("🇭🇳", "Honduras"),
        "506": ("🇨🇷", "Costa Rica"),
        "507": ("🇵🇦", "Panama"),
        "509": ("🇭🇹", "Haiti"),
        "501": ("🇧🇿", "Belize"),
        "61": ("🇦🇺", "Australia"),
        "64": ("🇳🇿", "New Zealand"),
        "675": ("🇵🇬", "Papua New Guinea"),
        "679": ("🇫🇯", "Fiji"),
        "1246": ("🇧🇧", "Barbados"),
        "1876": ("🇯🇲", "Jamaica"),
        "53": ("🇨🇺", "Cuba"),
        "592": ("🇬🇾", "Guyana"),
    }

    clean_num = str(number).replace('+', '').replace(' ', '').replace('-', '').strip()
    sorted_prefixes = sorted(country_map.keys(), key=len, reverse=True)

    for prefix in sorted_prefixes:
        if clean_num.startswith(prefix):
            return country_map[prefix]

    return ("🌍", "Unknown")

# ==================== SERVICE DETECTION SECTION ====================

def detect_service(full_sms):
    if not full_sms:
        return "SMS SERVICE"

    sms_lower = full_sms.lower()

    service_keywords = {
        "facebook": "FACEBOOK", "fb": "FACEBOOK",
        "instagram": "INSTAGRAM", "insta": "INSTAGRAM",
        "tiktok": "TIKTOK",
        "twitter": "TWITTER", "x.com": "TWITTER",
        "snapchat": "SNAPCHAT", "snap": "SNAPCHAT",
        "whatsapp": "WHATSAPP",
        "telegram": "TELEGRAM",
        "discord": "DISCORD",
        "messenger": "MESSENGER",
        "linkedin": "LINKEDIN",
        "google": "GOOGLE", "gmail": "GOOGLE",
        "amazon": "AMAZON",
        "microsoft": "MICROSOFT", "outlook": "MICROSOFT",
        "yahoo": "YAHOO",
        "paypal": "PAYPAL",
        "binance": "BINANCE",
        "coinbase": "COINBASE",
        "spotify": "SPOTIFY",
        "netflix": "NETFLIX",
        "uber": "UBER",
        "apple": "APPLE", "icloud": "APPLE",
        "bkash": "BKASH",
        "nagad": "NAGAD",
        "stripe": "STRIPE",
        "line": "LINE",
        "wechat": "WECHAT",
        "viber": "VIBER",
        "signal": "SIGNAL",
        "pubg": "PUBG",
        "free fire": "FREE FIRE",
    }

    for keyword, service_name in sorted(service_keywords.items(), key=lambda x: len(x[0]), reverse=True):
        if keyword in sms_lower:
            return service_name

    return "SMS SERVICE"

# ==================== KEYBOARDS SECTION ====================

def main_keyboard(user_id):
    keyboard = [
        [ui_kbtn(text=f"📞 {make_bold_unicode('GET NUMBER')}", style="primary")],
        [
            ui_kbtn(text=f"👥 {make_bold_unicode('REFER AND EARN')}", style="primary"),
            ui_kbtn(text=f"👤 {make_bold_unicode('PROFILE')}", style="primary")
        ],
        [ui_kbtn(text=f"🏆 {make_bold_unicode('LEADERBOARD')}", style="primary")],
        [ui_kbtn(text=f"💬 {make_bold_unicode('SUPPORT')}", style="primary")]
    ]

    if is_admin(user_id):
        keyboard.append([ui_kbtn(text=f"⚙️ {make_bold_unicode('ADMIN PANEL')} ⚙️", style="danger")])

    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

def cancel_keyboard():
    keyboard = [[ui_kbtn(f"❌ {make_bold_unicode('CANCEL')}", style="danger")]]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

def withdraw_method_keyboard():
    keyboard = ReplyKeyboardMarkup([
        [ui_kbtn(f"📱 {make_bold_unicode('BKASH')}", style="primary"), ui_kbtn(f"💵 {make_bold_unicode('NAGAD')}", style="primary")],
        [ui_kbtn(f"🚀 {make_bold_unicode('ROCKET')}", style="primary"), ui_kbtn(f"🏦 {make_bold_unicode('BINANCE')}", style="primary")],
        [ui_kbtn(f"❌ {make_bold_unicode('CANCEL')}", style="danger")]
    ], resize_keyboard=True)
    return keyboard

# ==================== DYNAMIC SERVICE COLOR MATCHING ====================

def get_service_button_style(service_name):
    return "primary"

# ==================== COMPREHENSIVE INLINE ADMIN PANEL FLOW ====================

def get_grouped_countries_for_service(service):
    grouped = {}
    for r in service.get("ranges", []):
        r_text = r.get("range", "")
        country_display = r.get("country", "")
        
        match = re.match(r'^([^\w\s]*)\s*(.*)$', country_display)
        if match:
            flag = match.group(1).strip()
            cname = match.group(2).strip()
        else:
            flag = "🌍"
            cname = "Unknown"
            
        if not cname:
            cname = "Unknown"
            
        if cname not in grouped:
            grouped[cname] = {"flag": flag, "ranges": []}
        if r_text not in grouped[cname]["ranges"]:
            grouped[cname]["ranges"].append(r_text)
    return grouped

def build_admin_main_inline_keyboard():
    buttons = [
        [ui_ibtn(make_bold_unicode("👥 USER MANAGEMENT"), callback_data="adm_menu_user_mgnt", style="primary")],
        [ui_ibtn(make_bold_unicode("⚙️ SYSTEM CONFIGURATION"), callback_data="adm_menu_sys_config", style="primary")],
        [ui_ibtn(make_bold_unicode("🛠️ MANAGE SERVICES"), callback_data="manage_svc_back_to_list", style="primary")],
        [ui_ibtn(make_bold_unicode("🔙 BACK TO MAIN MENU"), callback_data="adm_menu_back_to_main", style="danger")]
    ]
    return InlineKeyboardMarkup(buttons)

def build_user_management_inline_keyboard():
    buttons = [
        [ui_ibtn(make_bold_unicode("📢 BROADCAST TO ALL"), callback_data="adm_usermgnt_broadcast", style="primary")],
        [ui_ibtn(make_bold_unicode("🆔 GET ALL USER ID"), callback_data="adm_usermgnt_get_ids", style="primary")],
        [ui_ibtn(make_bold_unicode("💰 ALL USER BALANCE"), callback_data="adm_usermgnt_all_balance", style="primary")],
        [ui_ibtn(make_bold_unicode("🔙 BACK"), callback_data="adm_menu_back_to_admin", style="danger")]
    ]
    return InlineKeyboardMarkup(buttons)

def build_system_config_inline_keyboard():
    buttons = [
        [
            ui_ibtn(make_bold_unicode("📈 SYSTEM STATS"), callback_data="adm_sys_stats", style="primary"),
            ui_ibtn(make_bold_unicode("👤 USER CHECK"), callback_data="adm_sys_user_check", style="primary")
        ],
        [
            ui_ibtn(make_bold_unicode("⛔ BAN USER"), callback_data="adm_sys_ban", style="danger"),
            ui_ibtn(make_bold_unicode("🔓 UNBAN USER"), callback_data="adm_sys_unban", style="success")
        ],
        [ui_ibtn(make_bold_unicode("📜 BANNED LIST"), callback_data="adm_sys_banned_list", style="primary")],
        [
            ui_ibtn(make_bold_unicode("➕ ADD BALANCE"), callback_data="adm_sys_add_bal", style="success"),
            ui_ibtn(make_bold_unicode("➖ REMOVE BALANCE"), callback_data="adm_sys_rem_bal", style="danger")
        ],
        [ui_ibtn(make_bold_unicode("🔙 BACK"), callback_data="adm_menu_back_to_admin", style="danger")]
    ]
    return InlineKeyboardMarkup(buttons)

def build_manage_services_inline_keyboard():
    custom_svcs = load_custom_services()
    buttons = []
    for s in custom_svcs:
        sid = s.get("sid", "UNKNOWN")
        buttons.append([ui_ibtn(make_bold_unicode(f"📁 {sid.upper()}"), callback_data=f"manage_svc_view_{sid}", style="primary")])
    buttons.append([ui_ibtn(make_bold_unicode("➕ ADD SERVICE"), callback_data="manage_svc_add", style="success")])
    buttons.append([ui_ibtn(make_bold_unicode("🔙 BACK"), callback_data="adm_menu_back_to_admin", style="danger")])
    return InlineKeyboardMarkup(buttons)

def build_service_detail_keyboard(service_name):
    custom_svcs = load_custom_services()
    target_svc = next((s for s in custom_svcs if s.get("sid", "").upper() == service_name.upper()), None)
    if not target_svc:
        return None
        
    grouped = get_grouped_countries_for_service(target_svc)
    buttons = []
    
    for cname, info in grouped.items():
        flag = info["flag"]
        buttons.append([ui_ibtn(make_bold_unicode(f"{flag} {cname.upper()}"), callback_data=f"manage_svc_country_view_{service_name}_{cname}", style="primary")])
        
    buttons.append([
        ui_ibtn(make_bold_unicode("➕ ADD RANGE"), callback_data=f"manage_svc_add_range_{service_name}", style="success"),
        ui_ibtn(make_bold_unicode("✏️ RENAME"), callback_data=f"manage_svc_rename_init_{service_name}", style="primary")
    ])
    buttons.append([
        ui_ibtn(make_bold_unicode("🗑️ DELETE SERVICE"), callback_data=f"manage_svc_delete_init_{service_name}", style="danger")
    ])
    buttons.append([ui_ibtn(make_bold_unicode("🔙 BACK"), callback_data="manage_svc_back_to_list", style="danger")])
    return InlineKeyboardMarkup(buttons)

def build_country_detail_keyboard(service_name, country_name):
    custom_svcs = load_custom_services()
    target_svc = next((s for s in custom_svcs if s.get("sid", "").upper() == service_name.upper()), None)
    if not target_svc:
        return None
        
    grouped = get_grouped_countries_for_service(target_svc)
    info = grouped.get(country_name, {"flag": "🌍", "ranges": []})
    
    buttons = []
    for r_val in info["ranges"]:
        buttons.append([
            ui_ibtn(make_bold_unicode(f"❌ {r_val}"), callback_data=f"manage_svc_delete_range_{service_name}_{country_name}_{r_val}", style="danger"),
            ui_ibtn(make_bold_unicode("✏️ EDIT"), callback_data=f"manage_svc_edit_range_init_{service_name}_{country_name}_{r_val}", style="primary")
        ])
        
    buttons.append([
        ui_ibtn(make_bold_unicode("➕ ADD RANGE"), callback_data=f"manage_svc_add_range_{service_name}_{country_name}", style="success"),
        ui_ibtn(make_bold_unicode("✏️ RENAME COUNTRY"), callback_data=f"manage_svc_rename_country_init_{service_name}_{country_name}", style="primary")
    ])
    buttons.append([ui_ibtn(make_bold_unicode("🗑️ DELETE COUNTRY"), callback_data=f"manage_svc_delete_country_confirm_{service_name}_{country_name}", style="danger")])
    buttons.append([ui_ibtn(make_bold_unicode("🔙 BACK"), callback_data=f"manage_svc_view_{service_name}", style="primary")])
    return InlineKeyboardMarkup(buttons)

def get_admin_panel_text():
    users_list = get_all_users()
    users = len(users_list)
    banned = len(load_banned_users())
    
    custom_svcs = load_custom_services()
    total_ranges = sum(len(s.get("ranges", [])) for s in custom_svcs)
    
    stats_data = load_stats()
    total_otps = 0
    for u in stats_data.values():
        total_otps += len(u.get("otps_received", []))
    
    text = (
        f"{pe('💎')} <b>ADMIN CONTROL PANEL</b> {pe('💎')}\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"{pe('⭐️')} <b>REAL-TIME DATABASE STATS</b>\n\n"
        f"🐺 <b>Total Users:</b> <code>{users}</code>\n"
        f"🪐 <b>Active Ranges:</b> <code>{total_ranges}</code>\n"
        f"🐍 <b>Processed OTPs:</b> <code>{total_otps}</code>\n"
        f"💀 <b>Banned Accounts:</b> <code>{banned}</code>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"{pe('✨')} <i>PIPS OTP Bot • Live &amp; Operating</i> {pe('✨')}"
    )
    return text

# ==================== CHAT GUARD AND SAFETY FILTER ====================

def is_state_cancelling_input(text_input):
    if not text_input:
        return False
    clean_text = text_input.strip().upper()
    if clean_text.startswith("/"):
        return True
    
    cancelling_keywords = [
        "👥 USER MANAGEMENT", "⚙️ SYSTEM CONFIGURATION", "🛠️ MANAGE SERVICES",
        "🔙 BACK TO MAIN", "⚙️ ADMIN PANEL ⚙️", "📞 GET NUMBER", "💰 BALANCE",
        "👥 REFER AND EARN", "👤 PROFILE", "🏆 LEADERBOARD", "💬 SUPPORT", "❌ CANCEL"
    ]
    return clean_text in cancelling_keywords

# ==================== DATABASE FUNCTIONS SECTION ====================

def load_data(filename=USER_DATA_FILE):
    if not os.path.exists(filename):
        with open(filename, "w") as f:
            json.dump({}, f)
        return {}
    try:
        with open(filename, "r") as f:
            return json.load(f)
    except:
        return {}

def save_data(data, filename=USER_DATA_FILE):
    with open(filename, "w") as f:
        json.dump(data, f, indent=4)

def get_user(uid):
    uid = str(uid)
    data = load_data()
    if uid not in data:
        data[uid] = {"user_id": uid, "balance": 0.0, "total_numbers": 0, "referral_count": 0}
        save_data(data)
    return data[uid]

async def update_db_balance(uid, amount):
    uid = str(uid)
    data = load_data()
    if uid in data:
        data[uid]["balance"] = round(data[uid].get("balance", 0.0) + amount, 2)
        save_data(data)
        return data[uid]["balance"]
    return 0.0

def get_all_users():
    data = load_data(USER_DATA_FILE)
    return list(data.keys()) if data else []

def user_exists(uid):
    data = load_data(USER_DATA_FILE)
    return str(uid) in data

# ==================== STATS FUNCTIONS SECTION ====================

def load_stats():
    if not os.path.exists(STATS_FILE):
        with open(STATS_FILE, "w") as f:
            json.dump({}, f)
        return {}
    try:
        with open(STATS_FILE, "r") as f:
            return json.load(f)
    except:
        return {}

def save_stats(stats):
    with open(STATS_FILE, "w") as f:
        json.dump(stats, f, indent=4)

def add_number_taken(uid, count=1):
    uid = str(uid)
    stats = load_stats()
    if uid not in stats:
        stats[uid] = {"numbers_taken": [], "otps_received": []}
    if "numbers_taken" not in stats[uid]:
        stats[uid]["numbers_taken"] = []
    now = get_bangladesh_time().isoformat()
    for _ in range(count):
        stats[uid]["numbers_taken"].append(now)
    log_global_activity(uid, "NUMBER_TAKEN", {"count": count})
    save_stats(stats)

def add_otp_received(uid):
    uid = str(uid)
    stats = load_stats()
    if uid not in stats:
        stats[uid] = {"numbers_taken": [], "otps_received": []}
    if "otps_received" not in stats[uid]:
        stats[uid]["otps_received"] = []
    stats[uid]["otps_received"].append(get_bangladesh_time().isoformat())
    save_stats(stats)

def get_user_stats(uid):
    uid = str(uid)
    stats = load_stats()
    user_stats = stats.get(uid, {"numbers_taken": [], "otps_received": []})

    now = get_bangladesh_time()
    today_midnight = get_date_reset_time()
    last_24h = now - timedelta(hours=24)
    last_7d = now - timedelta(days=7)

    numbers_taken = user_stats.get("numbers_taken", [])
    otps_received = user_stats.get("otps_received", [])

    today_numbers = 0
    today_otps = 0
    last24h_numbers = 0
    last24h_otps = 0
    last7d_numbers = 0
    last7d_otps = 0

    for t in numbers_taken:
        try:
            dt = datetime.fromisoformat(t)
            if dt >= today_midnight: today_numbers += 1
            if dt > last_24h: last24h_numbers += 1
            if dt > last_7d: last7d_numbers += 1
        except:
            continue

    for t in otps_received:
        try:
            dt = datetime.fromisoformat(t)
            if dt >= today_midnight: today_otps += 1
            if dt > last_24h: last24h_otps += 1
            if dt > last_7d: last7d_otps += 1
        except:
            continue

    total_numbers = len(numbers_taken)
    total_otps = len(otps_received)

    return {
        "total_numbers": total_numbers, "total_otps": total_otps,
        "today_numbers": today_numbers, "today_otps": today_otps,
        "last24h_numbers": last24h_numbers, "last24h_otps": last24h_otps,
        "last7d_numbers": last7d_numbers, "last7d_otps": last7d_otps
    }

def log_global_activity(uid, action, details):
    if not os.path.exists(ACTIVITY_LOGS_FILE):
        with open(ACTIVITY_LOGS_FILE, "w") as f:
            json.dump([], f)
    try:
        with open(ACTIVITY_LOGS_FILE, "r") as f:
            logs = json.load(f)
    except:
        logs = []
    now = get_bangladesh_time()
    logs.append({
        "uid": str(uid), "action": action, "details": details,
        "timestamp": now.isoformat(),
        "date": now.strftime("%d/%m/%Y"),
        "time": now.strftime("%H:%M:%S")
    })
    with open(ACTIVITY_LOGS_FILE, "w") as f:
        json.dump(logs, f, indent=4)

def get_global_system_stats():
    stats = load_stats()
    now = get_bangladesh_time()
    today_midnight = datetime(now.year, now.month, now.day)
    last_7d = now - timedelta(days=7)
    total_n = total_o = today_n = today_o = seven_n = seven_o = 0
    for uid in stats:
        u = stats[uid]
        n_list = u.get("numbers_taken", [])
        o_list = u.get("otps_received", [])
        total_n += len(n_list)
        total_o += len(o_list)
        for t in n_list:
            try:
                dt = datetime.fromisoformat(t)
                if dt >= today_midnight: today_n += 1
                if dt >= last_7d: seven_n += 1
            except:
                continue
        for t in o_list:
            try:
                dt = datetime.fromisoformat(t)
                if dt >= today_midnight: today_o += 1
                if dt >= last_7d: seven_o += 1
            except:
                continue
    return today_n, today_o, seven_n, seven_o, total_n, total_o

# ==================== LEADERBOARD SECTION ====================

async def leaderboard_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if is_user_banned(uid):
        await update.message.reply_text(BANNED_MSG, reply_markup=main_keyboard(uid))
        return

    stats_data = load_stats()
    today_midnight = get_date_reset_time()
    user_data_all = load_data(USER_DATA_FILE)

    user_today_counts = []

    for uid_str, user_stats in stats_data.items():
        otps_received = user_stats.get("otps_received", [])
        today_count = 0
        for ts in otps_received:
            try:
                dt = datetime.fromisoformat(ts)
                if dt >= today_midnight:
                    today_count += 1
            except:
                continue
        if today_count > 0:
            name = user_data_all.get(uid_str, {}).get("full_name")
            if not name:
                name = user_data_all.get(uid_str, {}).get("username")
            if not name:
                name = f"User {uid_str}"
            user_today_counts.append((uid_str, today_count, html.escape(name)))

    user_today_counts.sort(key=lambda x: x[1], reverse=True)
    top10 = user_today_counts[:10]

    if not top10:
        msg = (
            f"{pe('🌟')} <b>TOP 10 OTP LEADERBOARD</b> {pe('🌟')}\n"
            "━━━━━━━━━━━━━━━━━━━━\n\n"
            f"{pe('💔')} No one has received an OTP yet.\n"
        )
    else:
        msg = (
            f"{pe('🌟')} <b>TOP 10 OTP RECEIVERS (TODAY)</b> {pe('🌟')}\n"
            "━━━━━━━━━━━━━━━━━━━━\n\n"
        )
        for idx, (uid_str, count, name) in enumerate(top10, 1):
            if idx == 1:
                medal = "🥇"
            elif idx == 2:
                medal = "🥈"
            elif idx == 3:
                medal = "🥉"
            else:
                medal = f"{idx}️⃣"
            msg += f"{medal} <b>{name}</b>\n   {pe('💎')} <code>{count}</code> <b>OTPs</b>\n\n"
        msg += (
            "━━━━━━━━━━━━━━━━━━━━\n"
            f"{pe('🌙')} <i>Resets every night at 12:00 AM</i>"
        )

    await update.message.reply_text(msg, parse_mode="HTML", reply_markup=main_keyboard(uid))

# ==================== GET NUMBER — SERVICE SELECTION ====================

async def get_services_for_user():
    options = {}

    def add_service(sid, name=None, api_value=None, count=None, source="local", raw=None):
        sid = str(sid or "").strip()
        if not sid:
            return
        key = sid.upper()
        if key not in options:
            options[key] = {
                "sid": key,
                "name": str(name or key),
                "api_value": str(api_value or key).strip().lower(),
                "count": count,
                "source": source,
                "raw": raw,
            }
        else:
            if count is not None:
                old_count = options[key].get("count")
                options[key]["count"] = count if old_count is None else max(old_count, count)
            if source == "panel":
                options[key]["source"] = "panel"
            if raw and not options[key].get("raw"):
                options[key]["raw"] = raw

    for svc in load_custom_services():
        sid = str(svc.get("sid") or "").strip()
        if not sid:
            continue
        add_service(sid, sid, sid.lower(), len(svc.get("ranges", [])), "local", svc)

    live_services = await fetch_panel_services() or []
    for svc in live_services:
        add_service(
            svc.get("sid") or svc.get("name"),
            svc.get("name") or svc.get("sid"),
            svc.get("api_value"),
            svc.get("count"),
            "panel",
            None,
        )

    feed_entries = await fetch_live_feed_entries(count=200) or []
    feed_countries = {}
    for entry in feed_entries:
        svc_name = str(entry.get("service") or "").strip()
        if not svc_name:
            continue
        key = svc_name.upper()
        feed_countries.setdefault(key, set()).add(clean_country_display(entry.get("country_name", "")))
    for key in sorted(feed_countries):
        if key in options:
            if options[key].get("count") is None:
                options[key]["count"] = len(feed_countries[key])
        else:
            add_service(key, key, key.lower(), len(feed_countries[key]), "feed", None)

    return list(options.values())

def _local_countries_for_service(service):
    service_sid = str(service.get("sid") or service.get("name") or "").strip().upper()
    target = service.get("raw") if isinstance(service.get("raw"), dict) else None
    if not target:
        for svc in load_custom_services():
            if str(svc.get("sid") or "").strip().upper() == service_sid:
                target = svc
                break
    if not target:
        return []
    grouped = get_grouped_countries_for_service(target)
    countries = []
    for cname, info in grouped.items():
        countries.append({
            "name": cname,
            "code": cname,
            "api_value": cname.lower(),
            "flag": info.get("flag") or "🌍",
            "count": len(info.get("ranges", [])),
            "source": "local",
            "ranges": info.get("ranges", []),
        })
    return countries

async def get_countries_for_user(service):
    if service.get("source") == "local":
        return _local_countries_for_service(service)
    service_value = str(service.get("api_value") or service.get("sid") or service.get("name") or "").strip()
    live_countries = await fetch_panel_countries(service_value)
    if live_countries:
        return live_countries
    return _local_countries_for_service(service)

async def get_countries_for_service(service):
    service_sid = str(service.get("sid") or service.get("name") or "").strip().upper()
    service_value = str(service.get("api_value") or service_sid).strip().lower()
    options = {}

    for svc in load_custom_services():
        if str(svc.get("sid") or "").strip().upper() != service_sid:
            continue
        grouped = get_grouped_countries_for_service(svc)
        for cname, info in grouped.items():
            name = str(cname or "").strip()
            key = clean_country_display(name)
            if not key or key == "unknown":
                continue
            opt = options.setdefault(key, {
                "name": name,
                "flag": info.get("flag") or "🌍",
                "services": [service_sid],
                "ranges": [],
            })
            opt["ranges"].extend(info.get("ranges", []))

    if service.get("source") == "panel":
        live_countries = await fetch_panel_countries(service_value) or []
        for country in live_countries:
            name = str(country.get("name") or country.get("country") or "").strip()
            key = clean_country_display(name)
            if not key or key == "unknown":
                continue
            opt = options.setdefault(key, {
                "name": name,
                "flag": country.get("flag") or "🌍",
                "services": [service_sid],
                "ranges": [],
            })
            if country.get("flag") and opt.get("flag") in ("", "🌍"):
                opt["flag"] = country.get("flag")

    feed_entries = await fetch_live_feed_entries(count=200) or []
    for entry in feed_entries:
        if not _service_matches(entry.get("service", ""), service_sid):
            continue
        name = str(entry.get("country_name") or "").strip()
        key = clean_country_display(name)
        if not key or key == "unknown":
            continue
        flag = entry.get("country_flag") or "🌍"
        opt = options.get(key)
        if not opt:
            opt = {"name": name, "flag": flag, "services": [service_sid], "ranges": []}
            options[key] = opt
        elif flag and opt.get("flag") in ("", "🌍"):
            opt["flag"] = flag

    return sorted(options.values(), key=lambda item: str(item.get("name", "")).lower())

def _build_services_keyboard(services):
    temp_btns = []
    for i, svc in enumerate(services):
        sid = svc.get("sid") or svc.get("name") or f"Service {i+1}"
        count = svc.get("count")
        label = f"🚀 {sid} ({count})" if count is not None else f"🚀 {sid}"
        temp_btns.append(ui_ibtn(label, callback_data=f"svc_{i}", style="primary"))
    rows = [temp_btns[j:j+2] for j in range(0, len(temp_btns), 2)]
    return InlineKeyboardMarkup(rows)

def _build_countries_keyboard(countries):
    btns = []
    for i, country in enumerate(countries[:24]):
        flag = country.get("flag") or "🌍"
        name = country.get("name") or country.get("country") or f"Country {i+1}"
        count = country.get("count")
        label = f"{flag} {name} ({count})" if count is not None else f"{flag} {name}"
        btns.append(ui_ibtn(label, callback_data=f"ctr_{i}", style="primary"))
    rows = [btns[j:j+2] for j in range(0, len(btns), 2)]
    rows.append([ui_ibtn("◀️ BACK", callback_data="back_services", style="danger")])
    return InlineKeyboardMarkup(rows)

async def get_country_options():
    options = {}
    for svc in load_custom_services():
        sid = str(svc.get("sid") or "").strip()
        if not sid:
            continue
        grouped = get_grouped_countries_for_service(svc)
        for cname, info in grouped.items():
            name = str(cname or "").strip()
            key = clean_country_display(name)
            if not key or key == "unknown":
                continue
            opt = options.setdefault(key, {
                "name": name,
                "flag": info.get("flag") or "🌍",
                "services": [],
                "ranges": [],
            })
            if sid not in opt["services"]:
                opt["services"].append(sid)
            opt["ranges"].extend(info.get("ranges", []))

    feed_entries = await fetch_live_feed_entries(count=200)
    for entry in feed_entries or []:
        name = str(entry.get("country_name") or "").strip()
        key = clean_country_display(name)
        if not key or key == "unknown":
            continue
        flag = entry.get("country_flag") or "🌍"
        service_name = str(entry.get("service") or "").strip().upper()
        opt = options.get(key)
        if not opt:
            opt = {"name": name, "flag": flag, "services": [], "ranges": []}
            options[key] = opt
        elif flag and opt.get("flag") in ("", "🌍"):
            opt["flag"] = flag
        if service_name and service_name not in opt["services"]:
            opt["services"].append(service_name)

    return sorted(options.values(), key=lambda item: str(item.get("name", "")).lower())

def _build_country_options_keyboard(countries):
    btns = []
    for i, country in enumerate(countries[:24]):
        flag = country.get("flag") or "🌍"
        name = country.get("name") or country.get("country") or f"Country {i+1}"
        btns.append(ui_ibtn(f"{flag} {name}", callback_data=f"ctry_{i}", style="primary"))
    rows = [btns[j:j+2] for j in range(0, len(btns), 2)]
    return InlineKeyboardMarkup(rows)

def _assigned_panel_text(country, service=None):
    flag = html.escape(str(country.get("flag") or "🌍"))
    name = html.escape(str(country.get("name") or country.get("country") or "Unknown"))
    service_line = ""
    if service:
        service_name = html.escape(str(service.get("sid") or service.get("name") or "").upper())
        if service_name:
            service_line = f"<blockquote>📱 <b>Service:</b> <code>{service_name}</code></blockquote>\n"
    return (
        f"{pe('✨')} <b>Number Assigned Successfully!</b> {pe('✨')}\n\n"
        f"{service_line}"
        f"<blockquote>🌍 <b>Country:</b> <code>{flag} {name}</code></blockquote>\n\n"
        f"{pe('💙')} <i>Code will be received automatically here.</i>"
    )

def _build_assigned_panel_keyboard(panel):
    numbers = panel.get("numbers", [])
    codes = panel.get("codes", {})
    rows = []
    for num in numbers[:3]:
        code = str(codes.get(num) or "").strip()
        copy_btn = ui_ibtn(
            f"📋 +{num}",
            copy_text=CopyTextButton(text=f"+{num}"),
            style="primary",
        )
        code_label = f"🔄 Code ({code})" if code else "🔄 Code"
        code_btn = ui_ibtn(code_label, callback_data=f"code_{num}", style="primary")
        rows.append([copy_btn, code_btn])
    rows.append([
        ui_ibtn("🔄 Switch Number", callback_data="switch_number", style="primary"),
        ui_ibtn("🔄 Switch Country", callback_data="switch_country", style="primary"),
    ])
    rows.append([ui_ibtn("🔐 OTP GROUP", url=OTP_GROUP_LINK, style="primary")])
    return InlineKeyboardMarkup(rows)

def detach_user_panel(uid, context):
    panel = context.user_data.get("panel")
    if not panel:
        return
    for num in panel.get("numbers", []):
        entry = active_numbers.get(num)
        if entry and entry.get("uid") == uid:
            active_numbers.pop(num, None)

async def allocate_country_numbers(country, count=3, exclude=None, service=None):
    if service:
        services = [service]
    else:
        services = [
            {
                "sid": svc_name,
                "name": svc_name,
                "api_value": str(svc_name).lower(),
            }
            for svc_name in (country.get("services") or [])
        ]
    results = []
    picked = set()
    exclude_set = set(exclude or [])
    api_available = True
    for _ in range(max(1, min(int(count or 3), 3))):
        chosen = None
        if api_available:
            for svc in services:
                res = await request_panel_number(svc, country)
                if res.get("ok"):
                    res["service_display"] = svc.get("sid") or svc.get("name") or "SMS"
                    chosen = res
                    break
                error_text = str(res.get("error") or "").lower()
                if "no available numbers" in error_text or "unauthorized" in error_text:
                    api_available = False
                    break
        if not chosen:
            feed_entry = await fetch_live_feed_number(service or {}, country, exclude=picked | exclude_set)
            if feed_entry:
                chosen = {
                    "ok": True,
                    "number": feed_entry.get("number", ""),
                    "rental_id": "",
                    "otp": feed_entry.get("otp") or None,
                    "sms": feed_entry.get("message") or "",
                    "source": "live_feed",
                    "feed_timestamp": feed_entry.get("timestamp", ""),
                    "service_display": feed_entry.get("service") or (service.get("sid") if service else "") or "SMS",
                }
        if not chosen:
            break
        clean_num = normalize_number(chosen.get("number", ""))
        if clean_num:
            picked.add(clean_num)
            chosen["clean_number"] = clean_num
            results.append(chosen)
    return results

async def create_user_panel(uid, context, country, results, service=None):
    detach_user_panel(uid, context)
    numbers = []
    codes = {}
    services = {}
    country_flag = str(country.get("flag") or "🌍")
    country_name = str(country.get("name") or country.get("country") or "Unknown")
    for result in results:
        clean_num = result.get("clean_number") or normalize_number(result.get("number", ""))
        if not clean_num:
            continue
        service_display = str(result.get("service_display") or "SMS").upper()
        otp_value = result.get("otp") or ""
        active_numbers[clean_num] = {
            "uid": uid,
            "service": service_display,
            "country_flag": country_flag,
            "country_name": country_name,
            "rental_id": result.get("rental_id", ""),
            "source": result.get("source", "panel"),
            "feed_timestamp": result.get("feed_timestamp", ""),
            "last_code": otp_value,
            "timestamp": datetime.now(),
        }
        save_number_range_info(uid, clean_num, "")
        if result.get("source") == "live_feed" and otp_value:
            paid_data = load_data(PAID_SMS_FILE)
            feed_key = f"{clean_num}_{otp_value}_{result.get('feed_timestamp', '')}_{result.get('sms', '')}"
            paid_data[feed_key] = {"uid": uid, "otp": otp_value}
            save_data(paid_data, PAID_SMS_FILE)
        if otp_value:
            add_otp_received(uid)
        numbers.append(clean_num)
        codes[clean_num] = otp_value
        services[clean_num] = service_display

    if numbers:
        add_number_taken(uid, len(numbers))
    panel = {
        "service": service,
        "country": country,
        "numbers": numbers,
        "codes": codes,
        "services": services,
    }
    context.user_data["panel"] = panel
    last_selection[uid] = {"country": country, "service": service}
    return panel

async def fetch_latest_code_for_number(number):
    digits = normalize_number(number)
    if not digits:
        return None
    latest = await fetch_panel_latest_otp(f"+{digits}")
    if latest and latest.get("otp"):
        return latest["otp"]

    otps = await fetch_panel_otps(limit=200) or []
    matches = [otp for otp in otps if otp.get("otp") and numbers_match(otp.get("number", ""), digits)]
    if matches:
        matches.sort(key=lambda item: item.get("timestamp", ""), reverse=True)
        return matches[0]["otp"]

    feed_entries = await fetch_live_feed_entries(count=200) or []
    matches = [entry for entry in feed_entries if entry.get("otp") and numbers_match(entry.get("number", ""), digits)]
    if matches:
        matches.sort(key=lambda item: item.get("timestamp", ""), reverse=True)
        return matches[0]["otp"]

    active = active_numbers.get(digits)
    if active and active.get("last_code"):
        return active["last_code"]
    return None

async def show_app_selection(update, context):
    uid = update.effective_user.id
    if is_user_banned(uid):
        await update.message.reply_text(BANNED_MSG, reply_markup=main_keyboard(uid))
        return

    services = await get_services_for_user()
    if not services:
        await update.message.reply_text(
            f"{pe('💔')} <b>Sorry, no services are available right now.</b>\n⏳ Please try again later.",
            parse_mode="HTML",
            reply_markup=main_keyboard(uid)
        )
        return

    context.user_data["la_services"] = services
    context.user_data.pop("la_service", None)
    context.user_data.pop("country_options", None)
    keyboard = _build_services_keyboard(services)
    await update.message.reply_text(
        f"{pe('🎲')} <b>GET NUMBER</b> {pe('🎲')}\n\n"
        f"<blockquote>{pe('✨')} Select your preferred <b>Service</b> below:</blockquote>",
        parse_mode="HTML",
        reply_markup=keyboard
    )

# ==================== PANEL API HELPERS (NEW API) ====================

def _extract_api_items(payload, keys):
    if isinstance(payload, list):
        return payload
    if not isinstance(payload, dict):
        return None
    for key in keys:
        value = payload.get(key)
        if isinstance(value, list):
            return value
        if isinstance(value, dict):
            nested = _extract_api_items(value, keys)
            if nested is not None:
                return nested
            items = []
            for name, info in value.items():
                if isinstance(info, dict):
                    entry = dict(info)
                    entry.setdefault("name", name)
                    items.append(entry)
                else:
                    items.append({"name": name, "count": info})
            return items
    data = payload.get("data")
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        return _extract_api_items(data, keys)
    return None

def _first_api_value(mapping, keys, default=None):
    if not isinstance(mapping, dict):
        return default
    for key in keys:
        value = mapping.get(key)
        if value is not None and value != "":
            return value
    return default

def _coerce_count(value):
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, (int, float)):
        return int(value)
    if isinstance(value, list):
        return len(value)
    if isinstance(value, str) and value.strip().isdigit():
        return int(value.strip())
    return None

def _flag_from_code(code):
    letters = re.sub(r"[^A-Za-z]", "", str(code or "")).upper()
    if len(letters) == 2:
        return "".join(chr(0x1F1E6 + ord(ch) - 65) for ch in letters)
    return ""

def _normalize_service_item(item, index=0):
    if isinstance(item, str):
        name = item.strip()
        if not name:
            return None
        return {"sid": name, "name": name, "api_value": name, "count": None, "source": "panel"}
    if not isinstance(item, dict):
        return None
    base = item.get("service") if isinstance(item.get("service"), dict) else item
    name = _first_api_value(base, ["service", "name", "service_name", "slug", "id", "code"])
    if not name:
        name = f"Service {index + 1}"
    name = str(name).strip()
    count = _coerce_count(_first_api_value(base, ["count", "available", "available_count", "numbers", "stock", "total", "total_count"]))
    api_value = _first_api_value(base, ["service", "name", "slug", "id", "code"], default=name)
    return {
        "sid": name,
        "name": name,
        "api_value": str(api_value).strip().lower(),
        "count": count,
        "source": "panel",
        "raw": item,
    }

def _normalize_country_item(item, index=0):
    if isinstance(item, str):
        name = item.strip()
        if not name:
            return None
        return {"name": name, "code": name, "api_value": name, "flag": "🌍", "count": None, "source": "panel"}
    if not isinstance(item, dict):
        return None
    base = item.get("country") if isinstance(item.get("country"), dict) else item
    name = _first_api_value(base, ["name", "country", "country_name", "title", "label"])
    code = _first_api_value(base, ["code", "country_code", "iso", "iso_code", "slug", "id"], default="")
    if not name:
        name = code or f"Country {index + 1}"
    name = str(name).strip()
    code = str(code).strip() if code else ""
    flag = _first_api_value(base, ["flag", "emoji", "country_flag"], default="")
    if not flag:
        flag = _flag_from_code(code) or "🌍"
    count = _coerce_count(_first_api_value(base, ["count", "available", "available_count", "numbers", "stock", "total", "total_count"]))
    api_value = _first_api_value(base, ["country", "name", "country_name", "slug", "code", "iso"], default=name)
    return {
        "name": name,
        "code": code,
        "api_value": str(api_value).strip(),
        "flag": str(flag),
        "count": count,
        "source": "panel",
        "raw": item,
    }

def _normalize_otp_item(item, fallback_number=None):
    if not isinstance(item, dict):
        return None
    data = item.get("data") if isinstance(item.get("data"), dict) else item
    number = _first_api_value(data, ["number", "phone", "full_number", "msisdn", "to", "recipient"], default=fallback_number)
    if not number:
        return None
    otp_value = _first_api_value(data, ["otp", "otp_code", "code", "extracted_otp", "pin", "verification_code"])
    if isinstance(otp_value, dict):
        otp_code = _first_api_value(otp_value, ["code", "otp", "value"])
    else:
        otp_code = otp_value
    full_sms = _first_api_value(data, ["sms", "message", "text", "msg", "content", "full_sms", "body"], default="")
    if isinstance(full_sms, dict):
        full_sms = _first_api_value(full_sms, ["text", "message", "content", "body"], default="")
    if not otp_code and full_sms:
        otp_code, _ = extract_link_and_otp(str(full_sms))
    if not full_sms and otp_code:
        full_sms = str(otp_code)
    timestamp = _first_api_value(data, ["timestamp", "created_at", "received_at", "time", "date", "datetime"], default="")
    service = _first_api_value(data, ["service", "service_name", "app", "sender", "provider"], default="")
    otp_id = _first_api_value(data, ["otp_id", "message_id", "id", "rental_id", "uuid"], default="")
    return {
        "number": str(number),
        "otp": str(otp_code) if otp_code else None,
        "message": str(full_sms),
        "timestamp": str(timestamp),
        "service": str(service),
        "otp_id": str(otp_id),
    }

async def _panel_get(path, params=None):
    try:
        r = await client_async.get(f"{PANEL_API_BASE}{path}", params=params)
        if r.status_code != 200:
            print(f"Panel API error {path}: HTTP {r.status_code} {r.text[:200]}")
            return None
        return r.json()
    except Exception as e:
        print(f"Panel API error {path}: {e}")
        return None

async def _panel_post(path, payload):
    try:
        r = await client_async.post(f"{PANEL_API_BASE}{path}", json=payload)
        if r.status_code != 200:
            print(f"Panel API error {path}: HTTP {r.status_code} {r.text[:200]}")
            try:
                return r.json()
            except Exception:
                return None
        return r.json()
    except Exception as e:
        print(f"Panel API error {path}: {e}")
        return None

async def fetch_panel_services():
    data = await _panel_get("/api/services")
    if data is None:
        return None
    if isinstance(data, dict) and data.get("success") is False:
        print(f"Panel services error: {data.get('error') or data.get('message')}")
        return None
    items = _extract_api_items(data, ["services", "data"]) or []
    services = []
    for idx, item in enumerate(items):
        normalized = _normalize_service_item(item, idx)
        if normalized:
            services.append(normalized)
    return services

async def fetch_panel_countries(service_value):
    data = await _panel_get("/api/countries", {"service": service_value})
    if data is None:
        return None
    if isinstance(data, dict) and data.get("success") is False:
        print(f"Panel countries error: {data.get('error') or data.get('message')}")
        return None
    items = _extract_api_items(data, ["countries", "data"]) or []
    countries = []
    for idx, item in enumerate(items):
        normalized = _normalize_country_item(item, idx)
        if normalized:
            countries.append(normalized)
    return countries

async def fetch_panel_otps(limit=200):
    data = await _panel_get("/api/my_otps", {"limit": max(1, min(int(limit), 200))})
    if data is None:
        return None
    if isinstance(data, dict) and data.get("success") is False:
        print(f"Panel my_otps error: {data.get('error') or data.get('message')}")
        return None
    items = _extract_api_items(data, ["otps", "data", "history", "messages"]) or []
    otps = []
    for item in items:
        normalized = _normalize_otp_item(item)
        if normalized:
            otps.append(normalized)
    return otps

async def fetch_panel_my_numbers():
    data = await _panel_get("/api/my_numbers")
    if data is None:
        return None
    if isinstance(data, dict) and data.get("success") is False:
        print(f"Panel my_numbers error: {data.get('error') or data.get('message')}")
        return None
    items = _extract_api_items(data, ["numbers", "data"]) or []
    numbers = []
    for item in items:
        if isinstance(item, dict):
            numbers.append(item)
        elif isinstance(item, str):
            numbers.append({"number": item})
    return numbers

async def fetch_panel_latest_otp(number):
    data = await _panel_get("/api/latest_otp", {"number": number})
    if data is None:
        return None
    if isinstance(data, dict) and data.get("success") is False:
        return None
    if isinstance(data, dict) and data.get("has_otp") is False:
        return None
    return _normalize_otp_item(data, fallback_number=number)

async def request_panel_number(service, country):
    service_value = str(service.get("api_value") or service.get("sid") or service.get("name") or "").strip().lower()
    country_value = str(country.get("api_value") or country.get("name") or country.get("code") or "random").strip()
    data = await _panel_post("/api/request_number", {"service": service_value, "country": country_value})
    if not isinstance(data, dict):
        return {"ok": False, "error": "Panel API request failed"}
    if data.get("success") is False:
        return {"ok": False, "error": str(data.get("error") or data.get("message") or "Number request failed")}
    payload = data.get("data") if isinstance(data.get("data"), dict) else data
    number = _first_api_value(payload, ["number", "full_number", "phone", "msisdn"])
    if not number:
        return {"ok": False, "error": str(data.get("error") or data.get("message") or "No number returned")}
    return {
        "ok": True,
        "number": str(number),
        "rental_id": str(_first_api_value(payload, ["rental_id", "id", "uuid"], default="") or ""),
        "otp": _first_api_value(payload, ["otp", "otp_code", "code"]),
        "sms": str(_first_api_value(payload, ["sms", "message", "text"], default="") or ""),
        "source": "panel",
        "raw": data,
    }

def _normalize_live_feed_entry(item):
    if isinstance(item, list) and len(item) >= 5:
        raw_service, raw_number, raw_message, raw_timestamp, raw_country = item[:5]
    elif isinstance(item, dict):
        raw_service = _first_api_value(item, ["service", "service_name", "app"], default="")
        raw_number = _first_api_value(item, ["number", "phone", "full_number"], default="")
        raw_message = _first_api_value(item, ["message", "sms", "text", "full_sms"], default="")
        raw_timestamp = _first_api_value(item, ["timestamp", "time", "date", "created_at"], default="")
        raw_country = _first_api_value(item, ["country", "country_name"], default="")
    else:
        return None
    digits = normalize_number(raw_number)
    if not digits:
        return None
    message = html.unescape(str(raw_message or ""))
    otp_code, link = extract_link_and_otp(message)
    flag, detected_country = get_country_info(digits)
    feed_country = re.sub(r'^[^\w\s]+\s*', '', str(raw_country or '')).strip()
    country_name = detected_country if detected_country != "Unknown" else (feed_country or "Unknown")
    if country_name == "Unknown":
        flag = "🌐"
    return {
        "service": str(raw_service or "").strip(),
        "number": digits,
        "message": message,
        "timestamp": str(raw_timestamp or ""),
        "country_flag": flag,
        "country_name": country_name,
        "otp": otp_code or "",
        "link": link or "",
        "raw": item,
    }

def _service_matches(feed_service, selected_service):
    left = re.sub(r'[^a-z0-9]', '', str(feed_service or '').lower())
    right = re.sub(r'[^a-z0-9]', '', str(selected_service or '').lower())
    if not right or right in ("smsservice", "any"):
        return True
    if not left:
        return False
    return left == right or left in right or right in left

def _country_matches(feed_country, selected_country):
    left = clean_country_display(feed_country)
    right = clean_country_display(selected_country)
    if not right:
        return True
    if left == right:
        return True
    aliases = {
        "drc": "democraticrepublicofcongo",
        "drcongo": "democraticrepublicofcongo",
        "democraticrepublicofcongo": "democraticrepublicofcongo",
        "thedemocraticrepublicofcongo": "democraticrepublicofcongo",
        "congo": "congo",
        "cotedivoire": "ivorycoast",
        "ivorycoast": "ivorycoast",
        "uk": "unitedkingdom",
        "unitedkingdom": "unitedkingdom",
        "usa": "unitedstates",
        "unitedstates": "unitedstates",
        "uae": "unitedarabemirates",
        "unitedarabemirates": "unitedarabemirates",
    }
    left_key = re.sub(r'[^a-z0-9]', '', left)
    right_key = re.sub(r'[^a-z0-9]', '', right)
    left_key = aliases.get(left_key, left_key)
    right_key = aliases.get(right_key, right_key)
    return left_key == right_key or left_key in right_key or right_key in left_key

async def fetch_live_feed_entries(count=200):
    data = await _panel_get("/api/otp", {"count": count})
    if data is None:
        return None
    items = _extract_api_items(data, ["data", "otp", "otps", "entries"]) or []
    entries = []
    for item in items:
        normalized = _normalize_live_feed_entry(item)
        if normalized:
            entries.append(normalized)
    return entries

async def fetch_live_feed_number(service, country, exclude=None):
    entries = await fetch_live_feed_entries(count=200)
    if not entries:
        return None
    exclude_set = set(active_numbers.keys())
    if exclude:
        exclude_set.update(exclude)
    service_name = service.get("sid") or service.get("name") or service.get("api_value") or ""
    country_name = country.get("name") or country.get("country") or ""
    candidates = []
    for entry in entries:
        if not _service_matches(entry.get("service", ""), service_name):
            continue
        if country_name and not _country_matches(entry.get("country_name", ""), country_name):
            continue
        if entry.get("number") in exclude_set:
            continue
        candidates.append(entry)
    if not candidates:
        return None
    candidates.sort(key=lambda entry: entry.get("timestamp", ""), reverse=True)
    return random.choice(candidates[:10])

# ==================== AUTO OTP MONITOR SECTION ====================

async def monitor_loop(app):
    while True:
        try:
            if active_numbers:
                otps = await fetch_panel_otps(limit=200)
                if otps is None:
                    my_numbers = await fetch_panel_my_numbers()
                    otps = []
                    for entry in my_numbers or []:
                        normalized = _normalize_otp_item(entry)
                        if normalized and normalized.get("otp"):
                            otps.append(normalized)
                else:
                    otps = list(otps)

                feed_entries = await fetch_live_feed_entries(count=200)
                for entry in feed_entries or []:
                    if entry.get("otp"):
                        otps.append({
                            "number": entry.get("number", ""),
                            "otp": entry.get("otp") or None,
                            "message": entry.get("message", ""),
                            "timestamp": entry.get("timestamp", ""),
                            "service": entry.get("service", ""),
                            "otp_id": "",
                            "source": "live_feed",
                        })

                if otps:
                    paid_data = load_data(PAID_SMS_FILE)
                    range_db = load_data(DATA_RANGE_FILE)
                    paid_keys_set = set(paid_data.keys())
                    processed_in_session = set()

                    for otp in otps:
                        num = normalize_number(otp.get("number") or "")
                        if not num:
                            continue
                        full_sms = otp.get("message") or otp.get("otp") or "No SMS Content"
                        otp_code = otp.get("otp") or extract_link_and_otp(str(full_sms))[0]
                        otp_id = str(otp.get("otp_id") or "")
                        sms_key = otp_id if otp_id else f"{num}_{otp_code}_{otp.get('timestamp', '')}_{full_sms}"

                        matched_key = None
                        for active_num in active_numbers.keys():
                            if numbers_match(num, active_num):
                                matched_key = active_num
                                break

                        if matched_key is not None:
                            details = active_numbers[matched_key]
                            if (details.get("source") == "live_feed" and
                                    otp.get("source") == "live_feed" and
                                    details.get("feed_timestamp") and
                                    str(otp.get("timestamp", "")) <= str(details.get("feed_timestamp", ""))):
                                continue

                        if (matched_key is not None and
                                sms_key not in paid_keys_set and
                                sms_key not in processed_in_session):

                            details = active_numbers[matched_key]
                            paid_keys_set.add(sms_key)
                            processed_in_session.add(sms_key)
                            paid_data[sms_key] = {"uid": details["uid"], "otp": otp_code}

                            await update_db_balance(details["uid"], OTP_RATE)
                            add_otp_received(details["uid"])
                            log_global_activity(details["uid"], "OTP_RECEIVED", {"number": matched_key, "otp": otp_code, "sms": full_sms})

                            num_range_info = range_db.get(matched_key, {}).get("range", "") or details.get("range", "")
                            country_flag = details.get("country_flag")
                            country_name = details.get("country_name")
                            if not country_flag or not country_name:
                                country_flag, country_name = get_country_info(matched_key)
                            service_name = otp.get("service") or details.get("service") or detect_service(str(full_sms))
                            clean_num = matched_key.replace('+', '').strip()
                            full_number = f"+{clean_num}"
                            masked_number = f"+{mask_number(clean_num)}"

                            safe_full_sms = html.escape(str(full_sms))
                            safe_otp_code = html.escape(str(otp_code))

                            link_section = ""
                            ext_link = None
                            if full_sms:
                                _, ext_link = extract_link_and_otp(str(full_sms))
                            if ext_link:
                                safe_link = html.escape(str(ext_link), quote=True)
                                link_section = f"<blockquote>🔗 <b>LINK:</b> <a href='{safe_link}'>{safe_link}</a></blockquote>\n"

                            safe_country = html.escape(str(country_name))
                            safe_service = html.escape(str(service_name).upper())
                            safe_range = html.escape(str(num_range_info))
                            range_block = f"<blockquote>📶 RANGE: <code>{safe_range}</code></blockquote>\n" if safe_range else ""

                            user_msg = (
                                f"{pe('✨')} <b>OTP RECEIVE SUCCESSFUL</b> {pe('✨')}\n\n"
                                f"<blockquote>🌍 COUNTRY: <code>{country_flag} {safe_country}</code></blockquote>\n"
                                f"<blockquote>📱 SERVICE: <code>{safe_service}</code></blockquote>\n"
                                f"<blockquote>📞 NUMBER: <code>{full_number}</code></blockquote>\n"
                                f"<blockquote>🔑 OTP: <code>{safe_otp_code}</code></blockquote>\n"
                                f"{link_section}\n"
                                f"<blockquote>📩 FULL SMS:\n<code>{safe_full_sms}</code></blockquote>\n\n"
                                f"<b>{pe('💎')} ADD BALANCE FOR {OTP_RATE:.2f} BDT</b>"
                            )

                            group_msg = (
                                f"{pe('✨')} <b>OTP RECEIVE SUCCESSFUL</b> {pe('✨')}\n\n"
                                f"{range_block}"
                                f"<blockquote>🌍 COUNTRY: <code>{country_flag} {safe_country}</code></blockquote>\n"
                                f"<blockquote>📱 SERVICE: <code>{safe_service}</code></blockquote>\n"
                                f"<blockquote>📞 NUMBER: <code>{masked_number}</code></blockquote>\n"
                                f"<blockquote>🔑 OTP: <code>{safe_otp_code}</code></blockquote>\n"
                                f"{link_section}\n"
                                f"<blockquote>📩 FULL SMS:\n<code>{safe_full_sms}</code></blockquote>"
                            )

                            group_buttons = InlineKeyboardMarkup([
                                [
                                    ui_ibtn("‼️ PANEL", url=PANEL_LINK, style="primary"),
                                    ui_ibtn("📢 CHANNEL", url=CHANNEL_LINK, style="primary")
                                ]
                            ])

                            try:
                                await app.bot.send_message(details["uid"], user_msg, parse_mode="HTML")
                            except Exception as e:
                                print(f"❌ User Message Send Fail: {e}")

                            try:
                                await app.bot.send_message(OTP_GROUP_ID, group_msg, parse_mode="HTML", reply_markup=group_buttons)
                            except Exception as e:
                                print(f"❌ Group Send Fail: {e}")

                            save_data(paid_data, PAID_SMS_FILE)

                current_time = datetime.now()
                for num_key in list(active_numbers.keys()):
                    entry = active_numbers[num_key]
                    if 'timestamp' not in entry:
                        entry['timestamp'] = current_time
                    elif (current_time - entry['timestamp']).total_seconds() > ACTIVE_NUMBER_TTL_SECONDS:
                        del active_numbers[num_key]

        except Exception as e:
            print(f"Monitor Error: {e}")
        await asyncio.sleep(CHECK_INTERVAL)

# ==================== WORKER & API SECTION ====================

async def fast_allocate_number(query, context, service, country):
    uid = query.from_user.id

    if is_user_banned(uid):
        await query.message.edit_text(BANNED_MSG)
        return

    try:
        await query.message.edit_text(
            f"{pe('🎲')} <b>ALLOCATING YOUR NUMBER</b> {pe('🎲')}\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            f"{pe('🪐')} <i>Requesting a number from the panel API... Please wait.</i>",
            parse_mode="HTML"
        )
    except Exception as e:
        print(f"Edit loading state error: {e}")

    result = await request_panel_number(service, country)
    if not result.get("ok"):
        feed_entry = await fetch_live_feed_number(service, country)
        if feed_entry:
            result = {
                "ok": True,
                "number": feed_entry.get("number", ""),
                "rental_id": "",
                "otp": feed_entry.get("otp") or None,
                "sms": feed_entry.get("message") or "",
                "source": "live_feed",
                "feed_timestamp": feed_entry.get("timestamp", ""),
            }
    if not result.get("ok"):
        error_text = html.escape(str(result.get("error") or "No number available."))
        try:
            await query.message.edit_text(
                f"{pe('💔')} <b>No number available.</b>\n\n"
                f"<blockquote>{pe('❗️')} {error_text}\n"
                "Try another service or country.</blockquote>",
                parse_mode="HTML",
                reply_markup=InlineKeyboardMarkup([[
                    ui_ibtn("🔙 BACK", callback_data="back_services", style="danger")
                ]])
            )
        except Exception:
            pass
        return

    clean_num = normalize_number(result["number"])
    service_display = str(service.get("sid") or service.get("name") or "SERVICE")
    country_flag = str(country.get("flag") or "🌍")
    country_name = str(country.get("name") or country.get("country") or "Unknown")
    if not clean_num:
        try:
            await query.message.edit_text(f"{pe('❌')} <b>Invalid number returned by panel API.</b>", parse_mode="HTML")
        except Exception:
            pass
        return

    add_number_taken(uid, 1)
    last_selection[uid] = {"service": service, "country": country}
    active_numbers[clean_num] = {
        "uid": uid,
        "service": service_display,
        "country_flag": country_flag,
        "country_name": country_name,
        "rental_id": result.get("rental_id", ""),
        "source": result.get("source", "panel"),
        "feed_timestamp": result.get("feed_timestamp", ""),
        "timestamp": datetime.now(),
    }
    save_number_range_info(uid, clean_num, "")

    source_label = "Live OTP feed" if result.get("source") == "live_feed" else "Number Panel API"
    if result.get("otp"):
        otp_safe = html.escape(str(result["otp"]))
        sms_safe = html.escape(str(result.get("sms") or ""))
        add_otp_received(uid)
        if result.get("source") == "live_feed":
            paid_data = load_data(PAID_SMS_FILE)
            feed_key = f"{clean_num}_{result.get('otp')}_{result.get('feed_timestamp', '')}_{result.get('sms', '')}"
            paid_data[feed_key] = {"uid": uid, "otp": result.get("otp")}
            save_data(paid_data, PAID_SMS_FILE)
        text = (
            f"{pe('✨')} <b>YOUR NUMBER</b> {pe('✨')}\n\n"
            f"<blockquote>🌍 COUNTRY: <code>{html.escape(country_flag)} {html.escape(country_name)}</code></blockquote>\n"
            f"<blockquote>📱 SERVICE: <code>{html.escape(service_display.upper())}</code></blockquote>\n"
            f"<blockquote>📡 SOURCE: <code>{source_label}</code></blockquote>\n"
            f"<blockquote>📞 NUMBER: <code>+{clean_num}</code></blockquote>\n"
            f"<blockquote>🔑 OTP: <code>{otp_safe}</code></blockquote>"
            + (f"\n<blockquote>📩 SMS: <code>{sms_safe}</code></blockquote>" if sms_safe else "")
            + f"\n\n<b>{pe('🌟')} OTP RECEIVED INSTANTLY!</b>"
        )
    else:
        text = (
            f"{pe('✨')} <b>YOUR NUMBER</b> {pe('✨')}\n\n"
            f"<blockquote>🌍 COUNTRY: <code>{html.escape(country_flag)} {html.escape(country_name)}</code></blockquote>\n"
            f"<blockquote>📱 SERVICE: <code>{html.escape(service_display.upper())}</code></blockquote>\n"
            f"<blockquote>📡 SOURCE: <code>{source_label}</code></blockquote>\n"
            f"<blockquote>📞 NUMBER: <code>+{clean_num}</code></blockquote>\n\n"
            f"<b>{pe('🌙')} SMS STATUS: ⏳ WAITING...</b>"
        )

    keyboard = InlineKeyboardMarkup([
        [ui_ibtn("🔄 SAME COUNTRY", callback_data="same_range", style="primary")],
        [ui_ibtn("📢 OTP GROUP", url=OTP_GROUP_LINK, style="primary")]
    ])
    try:
        await query.message.edit_text(text, parse_mode="HTML", reply_markup=keyboard)
    except Exception as e:
        print(f"fast_allocate edit error: {e}")

async def worker():
    while True:
        task = await request_queue.get()
        try:
            if task['type'] == 'process_numbers':
                await process_numbers(task['update'], task['context'], task['service'], task['country'], task.get('count', 1))
            elif task['type'] == 'auto_number':
                await process_auto_number(task['update'], task['context'], task['range_text'])
        except Exception as e:
            print(f"Worker Error: {e}")
        finally:
            request_queue.task_done()

# ==================== AUTO NUMBER FROM LINK / DEEP LINK ====================

def _country_from_display(country_display):
    display = str(country_display or "").strip()
    match = re.match(r'^([^\w\s]*)\s*(.*)$', display)
    if match:
        flag = match.group(1).strip() or "🌍"
        name = match.group(2).strip() or "Unknown"
    else:
        flag, name = "🌍", display or "Unknown"
    return {
        "name": name,
        "code": name,
        "api_value": name.lower(),
        "flag": flag,
        "count": None,
        "source": "local",
    }

def resolve_range_selection(range_text):
    target = str(range_text or "").strip().upper()
    if not target:
        return None
    for svc in load_custom_services():
        sid = str(svc.get("sid", "")).strip()
        if not sid:
            continue
        for range_item in svc.get("ranges", []):
            r_text = str(range_item.get("range", "")).strip().upper()
            if r_text == target:
                service = {
                    "sid": sid,
                    "name": sid,
                    "api_value": sid.lower(),
                    "count": None,
                    "source": "local",
                }
                country = _country_from_display(range_item.get("country", ""))
                return {"service": service, "country": country}
    return None

async def process_auto_number(update, context, range_text):
    uid = update.effective_user.id
    chat_id = update.effective_chat.id

    if is_user_banned(uid):
        await context.bot.send_message(chat_id=chat_id, text=BANNED_MSG, reply_markup=main_keyboard(uid))
        return

    selection = resolve_range_selection(range_text)
    if not selection:
        await context.bot.send_message(
            chat_id=chat_id,
            text=(
                f"{pe('💔')} <b>This range link is no longer supported.</b>\n\n"
                f"<blockquote>{pe('❗️')} The panel API now uses service and country instead of ranges.\n"
                "Tap GET NUMBER to choose a service and country.</blockquote>"
            ),
            parse_mode="HTML",
            reply_markup=main_keyboard(uid)
        )
        return

    await process_numbers(update, context, selection["service"], selection["country"], 1)

# ==================== USER PANEL — PROCESS NUMBERS ====================

async def process_numbers(update_or_query, context, service, country, count=1):
    if isinstance(update_or_query, Update) and update_or_query.callback_query:
        uid = update_or_query.callback_query.from_user.id
        chat_id = update_or_query.callback_query.message.chat_id
    else:
        uid = update_or_query.effective_user.id
        chat_id = update_or_query.effective_chat.id

    if is_user_banned(uid):
        await context.bot.send_message(chat_id=chat_id, text=BANNED_MSG, reply_markup=main_keyboard(uid))
        return

    status_msg = await context.bot.send_message(
        chat_id=chat_id,
        text=f"{pe('🪐')} <b>REQUESTING YOUR NUMBER . . .</b>",
        parse_mode="HTML"
    )

    try:
        count = max(1, min(int(count or 1), 5))
        results = []
        errors = []
        picked_numbers = set()
        for _ in range(count):
            result = await request_panel_number(service, country)
            if not result.get("ok"):
                feed_entry = await fetch_live_feed_number(service, country, exclude=picked_numbers)
                if feed_entry:
                    result = {
                        "ok": True,
                        "number": feed_entry.get("number", ""),
                        "rental_id": "",
                        "otp": feed_entry.get("otp") or None,
                        "sms": feed_entry.get("message") or "",
                        "source": "live_feed",
                        "feed_timestamp": feed_entry.get("timestamp", ""),
                    }
            if result.get("ok"):
                clean_candidate = normalize_number(result.get("number", ""))
                if clean_candidate:
                    picked_numbers.add(clean_candidate)
                results.append(result)
            else:
                errors.append(str(result.get("error") or "Number request failed"))

        if not results:
            error_text = html.escape(errors[0] if errors else "No number available.")
            await status_msg.edit_text(
                f"{pe('💔')} <b>NO NUMBERS FOUND.</b>\n\n"
                f"<blockquote>{pe('❗️')} {error_text}</blockquote>",
                parse_mode="HTML",
                reply_markup=main_keyboard(uid)
            )
            return

        add_number_taken(uid, len(results))
        last_selection[uid] = {"service": service, "country": country}
        service_display = str(service.get("sid") or service.get("name") or "SERVICE")
        country_flag = str(country.get("flag") or "🌍")
        country_name = str(country.get("name") or country.get("country") or "Unknown")

        num_entries = []
        for result in results:
            clean_num = normalize_number(result["number"])
            if not clean_num:
                continue
            active_numbers[clean_num] = {
                "uid": uid,
                "service": service_display,
                "country_flag": country_flag,
                "country_name": country_name,
                "rental_id": result.get("rental_id", ""),
                "source": result.get("source", "panel"),
                "feed_timestamp": result.get("feed_timestamp", ""),
                "timestamp": datetime.now(),
            }
            save_number_range_info(uid, clean_num, "")
            if result.get("source") == "live_feed" and result.get("otp"):
                paid_data = load_data(PAID_SMS_FILE)
                feed_key = f"{clean_num}_{result.get('otp')}_{result.get('feed_timestamp', '')}_{result.get('sms', '')}"
                paid_data[feed_key] = {"uid": uid, "otp": result.get("otp")}
                save_data(paid_data, PAID_SMS_FILE)
            num_entries.append({
                "num": clean_num,
                "otp_now": bool(result.get("otp")),
                "otp": result.get("otp"),
                "sms": result.get("sms"),
                "source": result.get("source", "panel"),
            })

        if not num_entries:
            await status_msg.edit_text(f"{pe('❌')} <b>NO VALID NUMBERS RETURNED BY THE PANEL API.</b>", parse_mode="HTML")
            return

        num_lines = []
        for entry in num_entries:
            if entry["otp_now"] and entry["otp"]:
                otp_safe = html.escape(str(entry["otp"]))
                sms_safe = html.escape(str(entry.get("sms") or ""))
                add_otp_received(uid)
                line = (
                    f"<blockquote>📞 NUMBER: <code>+{entry['num']}</code>\n"
                    f"🔑 OTP: <code>{otp_safe}</code>"
                    + (f"\n📩 SMS: <code>{sms_safe}</code>" if sms_safe else "")
                    + "</blockquote>"
                )
            else:
                line = f"<blockquote>📞 NUMBER: <code>+{entry['num']}</code></blockquote>"
            num_lines.append(line)

        num_list_text = "\n".join(num_lines)
        any_instant = any(e["otp_now"] and e["otp"] for e in num_entries)
        sms_status = "OTP RECEIVED INSTANTLY!" if any_instant else "SMS STATUS: ⏳ WAITING..."

        source_label = "Live OTP feed" if any(e.get("source") == "live_feed" for e in num_entries) else "Number Panel API"
        final_text = (
            f"{pe('✨')} <b>YOUR NUMBER DETAILS</b> {pe('✨')}\n\n"
            f"<blockquote>🌍 COUNTRY: <code>{html.escape(country_flag)} {html.escape(country_name)}</code></blockquote>\n"
            f"<blockquote>📱 SERVICE: <code>{html.escape(service_display.upper())}</code></blockquote>\n"
            f"<blockquote>📡 SOURCE: <code>{source_label}</code></blockquote>\n\n"
            f"{num_list_text}\n\n"
            f"<b>{pe('🌟') if any_instant else pe('🌙')} {html.escape(sms_status)}</b>"
        )

        keyboard = InlineKeyboardMarkup([
            [ui_ibtn("🔄 SAME COUNTRY", callback_data="same_range", style="primary")],
            [ui_ibtn("📢 OTP GROUP", url=OTP_GROUP_LINK, style="primary")]
        ])

        await status_msg.edit_text(final_text, parse_mode="HTML", reply_markup=keyboard)

    except Exception as e:
        print(f"Process Number Error: {e}")
        await status_msg.edit_text(f"{pe('❌')} <b>System Error:</b> <code>{html.escape(str(e))}</code>", parse_mode="HTML")

# ==================== REFER AND EARN SECTION ====================

async def refer_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id

    if is_user_banned(uid):
        await update.message.reply_text(BANNED_MSG, reply_markup=main_keyboard(uid))
        return

    user_data = get_user(uid)
    bot_info = await context.bot.get_me()

    referral_link = f"https://t.me/{bot_info.username}?start={uid}"
    successful_refers = get_referral_count(uid)
    total_reward = float(successful_refers) * REFERRAL_PRICE

    refer_msg = (
        f"{pe('💕')} <b>REFER AND EARN SYSTEM</b> {pe('💕')}\n\n"
        f"<blockquote>{pe('💗')} INVITE FRIENDS &amp; EARN {int(REFERRAL_PRICE)} BDT EACH! {pe('💗')}</blockquote>\n\n"
        f"<b>🔗 YOUR REFERRAL LINK:</b>\n"
        f"<blockquote><code>{referral_link}</code></blockquote>\n\n"
        f"<b>{pe('🎀')} YOUR STATS:</b>\n"
        f"<blockquote>🐺 TOTAL REFERS: {successful_refers}\n"
        f"💎 TOTAL EARNED: {format_balance(total_reward)} BDT</blockquote>\n\n"
        f"{pe('✨')} <b>SHARE LINK &amp; EARN MONEY!</b> {pe('✨')}"
    )

    await update.message.reply_text(
        refer_msg,
        parse_mode="HTML",
        disable_web_page_preview=True,
        reply_markup=InlineKeyboardMarkup([[
            ui_ibtn("👥 YOUR REFERRAL", callback_data=f"my_ref_{uid}", style="primary")
        ]])
    )

# ==================== WITHDRAW FUNCTIONS ====================

async def withdraw_method_selected(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    uid = update.effective_user.id

    if text == "❌ CANCEL":
        context.user_data["withdraw_mode"] = None
        await update.message.reply_text(f"{pe('❌')} <b>WITHDRAW CANCELLED</b>", reply_markup=main_keyboard(uid))
        return

    method_map = {"📱 BKASH": "BKASH", "💵 NAGAD": "NAGAD", "🚀 ROCKET": "ROCKET", "🏦 BINANCE": "BINANCE"}
    if text in method_map:
        balance = get_user(uid)['balance']
        context.user_data["withdraw_method"] = method_map[text]
        context.user_data["withdraw_mode"] = "amount"
        msg = (
            f"{pe('💗')} <b>SEND YOUR AMOUNT!</b>\n"
            f"<blockquote>💎 TOTAL BALANCE: {format_balance(balance)} BDT</blockquote>\n\n"
            f"<blockquote>{pe('🌙')} MINIMUM WITHDRAW {MIN_WITHDRAW} BDT</blockquote>"
        )
        await update.message.reply_text(msg, parse_mode="HTML", reply_markup=cancel_keyboard())
    else:
        await update.message.reply_text(f"{pe('❗️')} <b>PLEASE SELECT A VALID PAYMENT METHOD!</b>", reply_markup=withdraw_method_keyboard())

async def withdraw_amount_received(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    uid = update.effective_user.id

    if text == "❌ CANCEL":
        context.user_data["withdraw_mode"] = None
        await update.message.reply_text(f"{pe('❌')} <b>WITHDRAW CANCELLED</b>", reply_markup=main_keyboard(uid))
        return

    try:
        amount = float(text)
    except:
        await update.message.reply_text(f"{pe('❗️')} <b>PLEASE SEND A VALID AMOUNT!</b>", reply_markup=cancel_keyboard())
        return

    balance = get_user(uid)['balance']
    if amount < MIN_WITHDRAW or amount > MAX_WITHDRAW:
        await update.message.reply_text(f"{pe('❗️')} <b>MIN:</b> {MIN_WITHDRAW} BDT | <b>MAX:</b> {MAX_WITHDRAW} BDT", reply_markup=cancel_keyboard())
        return
    if amount > balance:
        await update.message.reply_text(f"{pe('💔')} <b>INSUFFICIENT BALANCE!</b>", reply_markup=cancel_keyboard())
        return

    context.user_data["withdraw_amount"] = amount
    context.user_data["withdraw_mode"] = "number"
    await update.message.reply_text(
        f"{pe('🎲')} <b>PLEASE SEND YOUR PAYMENT NUMBER!</b>\n\n<blockquote>🔢 EXAMPLE: 017XXXXXXXX</blockquote>",
        parse_mode="HTML", reply_markup=cancel_keyboard()
    )

async def withdraw_number_received(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    uid = update.effective_user.id

    if text == "❌ CANCEL":
        context.user_data["withdraw_mode"] = None
        await update.message.reply_text(f"{pe('❌')} <b>WITHDRAW CANCELLED</b>", reply_markup=main_keyboard(uid))
        return

    if not is_valid_bangladesh_number(text):
        await update.message.reply_text(f"{pe('❗️')} <b>PLEASE SEND VALID NUMBER! 017XXXXXXXX</b>", reply_markup=cancel_keyboard())
        return

    method = context.user_data.get("withdraw_method")
    amount = context.user_data.get("withdraw_amount")
    payment_number = text
    payment_id = generate_payment_id()

    context.user_data["temp_withdraw"] = {
        "method": method, "amount": amount,
        "number": payment_number, "payment_id": payment_id
    }

    msg = (
        f"{pe('🎀')} <b>YOUR PAYMENT DETAILS!</b> {pe('🎀')}\n\n"
        f"<blockquote>📝 METHOD: {html.escape(str(method))}\n"
        f"📞 NUMBER: {html.escape(str(payment_number))}\n\n"
        f"✅ CORRECT → CONFIRM\n❌ WRONG → CANCEL</blockquote>"
    )
    await update.message.reply_text(
        msg, parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup([[
            ui_ibtn("❌ CANCEL", callback_data="withdraw_cancel", style="danger"),
            ui_ibtn("✅ CONFIRM", callback_data="withdraw_confirm", style="success")
        ]])
    )

async def process_withdraw_confirm(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    uid = query.from_user.id
    await query.answer()

    temp_data = context.user_data.get("temp_withdraw")
    if not temp_data:
        await query.message.reply_text(f"{pe('❗️')} <b>SESSION EXPIRED.</b>", reply_markup=main_keyboard(uid))
        return

    method = temp_data["method"]
    amount = temp_data["amount"]
    payment_number = temp_data["number"]
    payment_id = temp_data["payment_id"]

    new_balance = await update_db_balance(uid, -amount)
    wr = load_withdraw_requests()
    wr[str(payment_id)] = {
        "user_id": uid, "method": method, "amount": amount,
        "number": payment_number, "payment_id": payment_id,
        "status": "pending", "timestamp": datetime.now().isoformat()
    }
    save_withdraw_requests(wr)

    await query.message.edit_text(
        f"{pe('✨')} <b>WITHDRAWAL REQUEST SUBMITTED</b> {pe('✨')}\n\n"
        f"<blockquote>📝 METHOD: <code>{html.escape(str(method))}</code>\n"
        f"📞 NUMBER: <code>{html.escape(str(payment_number))}</code>\n"
        f"💎 AMOUNT: <code>{format_balance(amount)} BDT</code>\n"
        f"🆔 ID: <code>{payment_id}</code></blockquote>",
        parse_mode="HTML"
    )
    await context.bot.send_message(uid, f"{pe('🌟')} <b>WITHDRAW REQUEST SUBMITTED!</b>", parse_mode="HTML", reply_markup=main_keyboard(uid))

    admin_msg = (
        f"{pe('⭐️')} <b>NEW WITHDRAWAL REQUEST</b> {pe('⭐️')}\n\n"
        f"<blockquote>👼 USER: <code>{uid}</code>\n"
        f"📝 METHOD: <code>{html.escape(str(method))}</code>\n"
        f"📞 NUMBER: <code>{html.escape(str(payment_number))}</code>\n"
        f"💎 AMOUNT: <code>{format_balance(amount)} BDT</code>\n"
        f"🆔 ID: <code>{payment_id}</code></blockquote>"
    )
    admin_kb = InlineKeyboardMarkup([[
        ui_ibtn("❌ REJECT", callback_data=f"admin_reject_{payment_id}", style="danger"),
        ui_ibtn("✅ APPROVE", callback_data=f"admin_approve_{payment_id}", style="success")
    ]])
    for admin_id in ADMINS:
        try:
            await context.bot.send_message(admin_id, admin_msg, parse_mode="HTML", reply_markup=admin_kb)
        except Exception as e:
            print(f"Admin notify fail {admin_id}: {e}")

    context.user_data["temp_withdraw"] = None
    context.user_data["withdraw_mode"] = None

async def process_withdraw_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    uid = query.from_user.id
    await query.answer()
    context.user_data["temp_withdraw"] = None
    context.user_data["withdraw_mode"] = None
    await query.message.edit_text(f"{pe('❌')} <b>WITHDRAW CANCELLED</b>")
    await context.bot.send_message(uid, PLEASE_USE_BUTTONS_MSG, reply_markup=main_keyboard(uid))

# ==================== ADMIN PANEL - WITHDRAW APPROVAL ====================

async def admin_approve_withdraw(update, context, payment_id):
    query = update.callback_query
    await query.answer()
    wr = load_withdraw_requests()
    if payment_id not in wr:
        await query.message.reply_text(f"{pe('❗️')} <b>REQUEST NOT FOUND!</b>")
        return
    rd = wr[payment_id]
    uid = rd["user_id"]
    method = rd["method"]
    amount = rd["amount"]
    payment_number = rd["number"]
    wr[payment_id]["status"] = "approved"
    save_withdraw_requests(wr)

    try:
        await context.bot.send_message(
            uid,
            f"{pe('🌟')} <b>WITHDRAWAL APPROVED!</b> {pe('🌟')}\n\n"
            f"<blockquote>📝 METHOD: <code>{html.escape(str(method))}</code>\n"
            f"📞 NUMBER: <code>{html.escape(str(payment_number))}</code>\n"
            f"💎 AMOUNT: <code>{format_balance(amount)} BDT</code></blockquote>",
            parse_mode="HTML"
        )
    except:
        pass
    await query.message.edit_text(f"{pe('✨')} <b>APPROVED</b> | User: <code>{uid}</code> | Amount: <code>{format_balance(amount)} BDT</code>")

async def admin_reject_withdraw(update, context, payment_id):
    query = update.callback_query
    await query.answer()
    wr = load_withdraw_requests()
    if payment_id not in wr:
        await query.message.reply_text(f"{pe('❗️')} <b>REQUEST NOT FOUND!</b>")
        return
    rd = wr[payment_id]
    uid = rd["user_id"]
    amount = rd["amount"]
    wr[payment_id]["status"] = "rejected"
    save_withdraw_requests(wr)

    try:
        await context.bot.send_message(uid, f"{pe('💀')} <b>WITHDRAWAL REQUEST REJECTED</b> {pe('💀')}\n\nContact admin for more info.", parse_mode="HTML")
    except:
        pass
    await query.message.edit_text(f"{pe('💀')} <b>REJECTED</b> | User: <code>{uid}</code> | Amount: <code>{format_balance(amount)} BDT</code>")

# ==================== ADMIN PANEL - BAN/UNBAN & BALANCE ====================

async def process_add_balance_user(update, context):
    uid_to_add = update.message.text.strip()
    if not uid_to_add.isdigit():
        await update.message.reply_text(f"{pe('❌')} <b>INVALID USER ID!</b>")
        return
    uid_to_add_int = int(uid_to_add)
    if not user_exists(uid_to_add_int):
        await update.message.reply_text(f"{pe('❌')} <b>USER NOT FOUND!</b>")
        context.user_data["add_balance_mode"] = False
        return
    context.user_data["pending_add_user"] = uid_to_add_int
    await update.message.reply_text(f"{pe('💎')} <b>SEND AMOUNT TO ADD:</b>")

async def process_remove_balance_user(update, context):
    uid_to_remove = update.message.text.strip()
    if not uid_to_remove.isdigit():
        await update.message.reply_text(f"{pe('❌')} <b>INVALID USER ID!</b>")
        return
    uid_to_remove_int = int(uid_to_remove)
    if not user_exists(uid_to_remove_int):
        await update.message.reply_text(f"{pe('❌')} <b>USER NOT FOUND!</b>")
        context.user_data["remove_balance_mode"] = False
        return
    context.user_data["pending_remove_user"] = uid_to_remove_int
    await update.message.reply_text(f"{pe('💗')} <b>SEND AMOUNT TO REMOVE:</b>")

async def process_add_balance_amount(update, context):
    try:
        amount = float(update.message.text.strip())
        if amount <= 0: raise ValueError
    except:
        await update.message.reply_text(f"{pe('❌')} <b>INVALID AMOUNT!</b>")
        return
    uid = context.user_data.get("pending_add_user")
    if not uid:
        context.user_data["add_balance_mode"] = False
        await update.message.reply_text(f"{pe('❗️')} <b>SESSION EXPIRED.</b>")
        return
    old_balance = get_user(uid).get("balance", 0)
    new_balance = await update_db_balance(uid, amount)
    await update.message.reply_text(
        f"{pe('✨')} <b>ADD BALANCE SUCCESSFUL</b> {pe('✨')}\n"
        f"🆔 USER: <code>{uid}</code>\n"
        f"💎 ADDED: <code>{format_balance(amount)} BDT</code>\n"
        f"⭐️ NEW BALANCE: <code>{format_balance(new_balance)} BDT</code>",
        parse_mode="HTML"
    )
    try:
        await context.bot.send_message(uid, f"{pe('💗')} <b>ADMIN ADDED</b> <code>{format_balance(amount)} BDT</code> <b>TO YOUR ACCOUNT!</b>\n💎 <b>NEW BALANCE:</b> <code>{format_balance(new_balance)} BDT</code>", parse_mode="HTML")
    except:
        pass
    context.user_data["add_balance_mode"] = False
    context.user_data["pending_add_user"] = None

async def process_remove_balance_amount(update, context):
    try:
        amount = float(update.message.text.strip())
        if amount <= 0: raise ValueError
    except:
        await update.message.reply_text(f"{pe('❌')} <b>INVALID AMOUNT!</b>")
        return
    uid = context.user_data.get("pending_remove_user")
    if not uid:
        context.user_data["remove_balance_mode"] = False
        await update.message.reply_text(f"{pe('❗️')} <b>SESSION EXPIRED.</b>")
        return
    old_balance = get_user(uid).get("balance", 0)
    if amount > old_balance:
        await update.message.reply_text(f"{pe('💔')} <b>INSUFFICIENT BALANCE!</b> Current: <code>{format_balance(old_balance)} BDT</code>")
        context.user_data["remove_balance_mode"] = False
        context.user_data["pending_remove_user"] = None
        return
    new_balance = await update_db_balance(uid, -amount)
    await update.message.reply_text(
        f"{pe('⭐️')} <b>REMOVE BALANCE SUCCESSFUL</b> {pe('⭐️')}\n"
        f"🆔 USER: <code>{uid}</code>\n"
        f"💗 REMOVED: <code>{format_balance(amount)} BDT</code>\n"
        f"💎 NEW BALANCE: <code>{format_balance(new_balance)} BDT</code>",
        parse_mode="HTML"
    )
    try:
        await context.bot.send_message(uid, f"{pe('❗️')} <b>ADMIN REMOVED</b> <code>{format_balance(amount)} BDT</code> <b>FROM YOUR ACCOUNT!</b>\n💎 <b>NEW BALANCE:</b> <code>{format_balance(new_balance)} BDT</code>", parse_mode="HTML")
    except:
        pass
    context.user_data["remove_balance_mode"] = False
    context.user_data["pending_remove_user"] = None

async def process_ban_user(update, context):
    uid_to_ban = update.message.text.strip()
    if not uid_to_ban.isdigit():
        await update.message.reply_text(f"{pe('❌')} <b>INVALID USER ID!</b>")
        return
    uid_to_ban_int = int(uid_to_ban)
    if not user_exists(uid_to_ban_int):
        await update.message.reply_text(f"{pe('❌')} <b>USER NOT FOUND!</b>")
        context.user_data["admin_ban_mode"] = False
        return
    if is_user_banned(uid_to_ban_int):
        await update.message.reply_text(f"{pe('❗️')} <b>USER IS ALREADY BANNED!</b>")
        context.user_data["admin_ban_mode"] = False
        return
    ban_user(uid_to_ban_int)
    try:
        await context.bot.send_message(uid_to_ban_int, f"{pe('💀')} <b>YOU HAVE BEEN BANNED</b> {pe('💀')}\n📞 Contact support.", parse_mode="HTML")
    except:
        pass
    await update.message.reply_text(f"{pe('💀')} USER <code>{uid_to_ban}</code> <b>BANNED!</b>", parse_mode="HTML")
    context.user_data["admin_ban_mode"] = False

async def process_unban_user(update, context):
    uid_to_unban = update.message.text.strip()
    if not uid_to_unban.isdigit():
        await update.message.reply_text(f"{pe('❌')} <b>INVALID USER ID!</b>")
        return
    uid_to_unban_int = int(uid_to_unban)
    if not is_user_banned(uid_to_unban_int):
        await update.message.reply_text(f"{pe('❗️')} <b>THIS USER IS NOT BANNED!</b>")
        context.user_data["admin_unban_mode"] = False
        return
    unban_user(uid_to_unban_int)
    try:
        await context.bot.send_message(uid_to_unban_int, f"{pe('✨')} <b>YOU HAVE BEEN UNBANNED!</b> Use /start", parse_mode="HTML")
    except:
        pass
    await update.message.reply_text(f"{pe('✨')} USER <code>{uid_to_unban}</code> <b>UNBANNED!</b>", parse_mode="HTML")
    context.user_data["admin_unban_mode"] = False

# ==================== MESSAGE HANDLER SECTION ====================

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message:
        return
    uid = update.effective_user.id
    raw_text = update.message.text.strip() if update.message.text else ""
    
    # Smart method to decode stylized bold Unicode text back to normal text
    text = normalize_stylized_text(raw_text).strip()

    # 🛡️ SMART CHAT GUARD
    if is_state_cancelling_input(text):
        context.user_data["admin_state"] = None
        context.user_data["temp_target_service"] = None
        context.user_data["temp_target_country"] = None
        context.user_data["temp_target_range"] = None
        context.user_data["add_balance_mode"] = False
        context.user_data["remove_balance_mode"] = False
        context.user_data["pending_add_user"] = None
        context.user_data["pending_remove_user"] = None
        context.user_data["admin_ban_mode"] = False
        context.user_data["admin_unban_mode"] = False
        context.user_data["withdraw_mode"] = None
        context.user_data["broadcast_mode"] = False
        context.user_data["mode"] = None

    admin_state = context.user_data.get("admin_state")
    if admin_state and is_admin(uid):
        # 1. ADD SERVICE (Inline Flow)
        if admin_state == "waiting_for_add_service_name_inline":
            svc_name = text.strip().upper()
            custom_svcs = load_custom_services()
            exists = any(s.get("sid", "").upper() == svc_name for s in custom_svcs)
            if exists:
                await update.message.reply_text(f"{pe('❌')} <b>Service '{html.escape(svc_name)}' already exists!</b>", parse_mode="HTML")
            else:
                custom_svcs.append({"sid": svc_name, "ranges": []})
                save_custom_services(custom_svcs)
                await update.message.reply_text(f"{pe('✨')} <b>Service '{html.escape(svc_name)}' added successfully!</b>", parse_mode="HTML")
            
            context.user_data["admin_state"] = None
            kb = build_manage_services_inline_keyboard()
            await update.message.reply_text(
                f"{pe('🐍')} <b>MANAGE SERVICES</b>\n"
                "───────────────────\n"
                f"{pe('⭐️')} <b>SELECT A SERVICE:</b>",
                reply_markup=kb
            )
            return

        # 2. RENAME SERVICE (Inline Flow)
        elif admin_state == "waiting_for_rename_service_inline":
            new_name = text.strip().upper()
            old_name = context.user_data.get("temp_target_service")
            
            custom_svcs = load_custom_services()
            for s in custom_svcs:
                if s.get("sid", "").upper() == old_name.upper():
                    s["sid"] = new_name
                    break
            save_custom_services(custom_svcs)
            
            await update.message.reply_text(f"{pe('✨')} <b>Service renamed from '{html.escape(old_name)}' to '{html.escape(new_name)}' successfully!</b>", parse_mode="HTML")
            context.user_data["admin_state"] = None
            context.user_data["temp_target_service"] = None
            
            kb = build_manage_services_inline_keyboard()
            await update.message.reply_text(
                f"{pe('🐍')} <b>MANAGE SERVICES</b>\n"
                "───────────────────\n"
                f"{pe('⭐️')} <b>SELECT A SERVICE:</b>",
                reply_markup=kb
            )
            return

        # 3. ADD RANGE (Inline Flow)
        elif admin_state == "waiting_for_add_range_inline":
            range_val = text.strip().upper()
            svc_name = context.user_data.get("temp_target_service")
            country_name = context.user_data.get("temp_target_country")
            
            custom_svcs = load_custom_services()
            target_svc = next((s for s in custom_svcs if s.get("sid", "").upper() == svc_name.upper()), None)
            
            if not target_svc:
                await update.message.reply_text(f"{pe('❌')} <b>Service not found!</b>")
                context.user_data["admin_state"] = None
                return
                
            dup = any(r.get("range", "").upper() == range_val for r in target_svc.get("ranges", []))
            if dup:
                await update.message.reply_text(f"{pe('❌')} <b>Range '{html.escape(range_val)}' already exists under '{html.escape(svc_name)}'!</b>", parse_mode="HTML")
            else:
                prefix = re.sub(r'[xX]+$', '', range_val).strip()
                prefix_clean = re.sub(r'\D', '', prefix)
                
                if country_name:
                    cname = country_name
                    flag, _ = get_country_info(prefix_clean)
                else:
                    flag, cname = get_country_info(prefix_clean)
                
                target_svc["ranges"].append({
                    "range": range_val,
                    "country": f"{flag} {cname}"
                })
                save_custom_services(custom_svcs)
                await update.message.reply_text(f"{pe('✨')} <b>Range '{html.escape(range_val)}' ({html.escape(flag)} {html.escape(cname)}) added to '{html.escape(svc_name)}' successfully!</b>", parse_mode="HTML")
                
            context.user_data["admin_state"] = None
            context.user_data["temp_target_service"] = None
            context.user_data["temp_target_country"] = None
            
            kb = build_country_detail_keyboard(svc_name, cname)
            if kb:
                await update.message.reply_text(
                    f"{pe('🐍')} <b>RANGES</b> → {html.escape(svc_name.upper())} → {html.escape(cname.upper())}\n"
                    f"───────────────────\n"
                    f"{pe('⭐️')} <b>TAP TO DELETE / EDIT:</b>",
                    reply_markup=kb
                )
            return

        # 4. RENAME COUNTRY (Inline Flow)
        elif admin_state == "waiting_for_rename_country_inline":
            new_country_name = text.strip()
            svc_name = context.user_data.get("temp_target_service")
            old_country_name = context.user_data.get("temp_target_country")
            
            custom_svcs = load_custom_services()
            target_svc = next((s for s in custom_svcs if s.get("sid", "").upper() == svc_name.upper()), None)
            
            if target_svc:
                flag = "🌍"
                for r in target_svc.get("ranges", []):
                    country_display = r.get("country", "")
                    match = re.match(r'^([^\w\s]*)\s*(.*)$', country_display)
                    cname = match.group(2).strip() if match else "Unknown"
                    if cname.upper() == old_country_name.upper():
                        flag = match.group(1).strip() if match else "🌍"
                        r["country"] = f"{flag} {new_country_name}"
                
                save_custom_services(custom_svcs)
                await update.message.reply_text(f"{pe('✨')} <b>Country renamed from '{html.escape(old_country_name)}' to '{html.escape(new_country_name)}' successfully!</b>", parse_mode="HTML")
                
            context.user_data["admin_state"] = None
            context.user_data["temp_target_service"] = None
            context.user_data["temp_target_country"] = None
            
            kb = build_country_detail_keyboard(svc_name, new_country_name)
            if kb:
                await update.message.reply_text(
                    f"{pe('🐍')} <b>RANGES</b> → {html.escape(svc_name.upper())} → {html.escape(new_country_name.upper())}\n"
                    f"───────────────────\n"
                    f"{pe('⭐️')} <b>TAP TO DELETE / EDIT:</b>",
                    reply_markup=kb
                )
            return

        # 5. EDIT RANGE (Inline Flow)
        elif admin_state == "waiting_for_edit_range_inline":
            new_range = text.strip().upper()
            svc_name = context.user_data.get("temp_target_service")
            country_name = context.user_data.get("temp_target_country")
            old_range = context.user_data.get("temp_target_range")
            
            custom_svcs = load_custom_services()
            target_svc = next((s for s in custom_svcs if s.get("sid", "").upper() == svc_name.upper()), None)
            
            if target_svc:
                for r in target_svc.get("ranges", []):
                    if r.get("range", "").upper() == old_range.upper():
                        r["range"] = new_range
                        prefix = re.sub(r'[xX]+$', '', new_range).strip()
                        prefix_clean = re.sub(r'\D', '', prefix)
                        flag, _ = get_country_info(prefix_clean)
                        r["country"] = f"{flag} {country_name}"
                        break
                
                save_custom_services(custom_svcs)
                await update.message.reply_text(f"{pe('✨')} <b>Range edited from '{html.escape(old_range)}' to '{html.escape(new_range)}' successfully!</b>", parse_mode="HTML")
                
            context.user_data["admin_state"] = None
            context.user_data["temp_target_service"] = None
            context.user_data["temp_target_country"] = None
            context.user_data["temp_target_range"] = None
            
            kb = build_country_detail_keyboard(svc_name, country_name)
            if kb:
                await update.message.reply_text(
                    f"{pe('🐍')} <b>RANGES</b> → {html.escape(svc_name.upper())} → {html.escape(country_name.upper())}\n"
                    f"───────────────────\n"
                    f"{pe('⭐️')} <b>TAP TO DELETE / EDIT:</b>",
                    reply_markup=kb
                )
            return

    # Withdraw flow
    if context.user_data.get("withdraw_mode") == "select_method":
        await withdraw_method_selected(update, context)
        return
    if context.user_data.get("withdraw_mode") == "amount":
        await withdraw_amount_received(update, context)
        return
    if context.user_data.get("withdraw_mode") == "number":
        await withdraw_number_received(update, context)
        return

    # Admin Balance & Ban configuration
    if context.user_data.get("add_balance_mode") and is_admin(uid):
        if context.user_data.get("pending_add_user"):
            await process_add_balance_amount(update, context)
        else:
            await process_add_balance_user(update, context)
        return
    if context.user_data.get("remove_balance_mode") and is_admin(uid):
        if context.user_data.get("pending_remove_user"):
            await process_remove_balance_amount(update, context)
        else:
            await process_remove_balance_user(update, context)
        return
    if context.user_data.get("admin_ban_mode") and is_admin(uid):
        await process_ban_user(update, context)
        return
    if context.user_data.get("admin_unban_mode") and is_admin(uid):
        await process_unban_user(update, context)
        return

    # User Status Checking
    if context.user_data.get("mode") == "input_user_id" and is_admin(uid):
        target_uid = text.strip()
        if not target_uid.isdigit():
            await update.message.reply_text(f"{pe('❌')} <b>INVALID ID!</b>")
            return
        context.user_data["mode"] = None
        stats = get_user_stats(target_uid)
        msg = (
            f"{pe('🐺')} <b>USER STATUS</b> — <code>{target_uid}</code>\n━━━━━━━━━━━━━━━━━━━━━━\n\n"
            f"{pe('✨')} <b>TODAY:</b> 📱 {stats['today_numbers']} | 🔑 {stats['today_otps']}\n"
            f"{pe('🌟')} <b>7 DAYS:</b> 📱 {stats['last7d_numbers']} | 🔑 {stats['last7d_otps']}\n"
            f"{pe('⭐️')} <b>ALL TIME:</b> 📱 {stats['total_numbers']} | 🔑 {stats['total_otps']}"
        )
        await update.message.reply_text(
            msg, parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup([
                [ui_ibtn(make_bold_unicode("📂 CHECK ALL DATA"), callback_data=f"full_logs_{target_uid}", style="primary")],
                [ui_ibtn(make_bold_unicode("🔙 BACK"), callback_data="adm_menu_back_to_admin", style="danger")]
            ])
        )
        return

    # Ban check
    if not is_admin(uid) and is_user_banned(uid):
        await update.message.reply_text(BANNED_MSG, reply_markup=main_keyboard(uid))
        return

    # Cancel
    if text == "❌ CANCEL":
        context.user_data.clear()
        await update.message.reply_text(f"{pe('❌')} <b>CANCELLED</b>", reply_markup=main_keyboard(uid))
        return

    # PROFILE button detection (balance and withdraw inline button are handled here)
    if "PROFILE" in text:
        user_data = get_user(uid)
        stats = get_user_stats(uid)
        user = update.effective_user
        full_name = html.escape(user.full_name)
        username = html.escape(user.username or "No username")
        balance = user_data.get('balance', 0)
        
        profile_text = (
            f"{pe('😎')} <b>ACCOUNT PROFILE</b> {pe('😎')}\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━\n"
            f"⭐️ <b>Name:</b> <code>{full_name}</code>\n"
            f"🆔 <b>Username:</b> <code>@{username}</code>\n"
            f"🌟 <b>ID:</b> <code>{uid}</code>\n\n"
            f"💎 <b>Current Balance:</b> <code>{format_balance(balance)} BDT</code>\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━\n"
            f"{pe('🐾')} <b>ACTIVITY STATS:</b>\n\n"
            f"🌞 <b>Today:</b>\n"
            f"├ 📱 Numbers: <code>{stats['today_numbers']}</code>\n"
            f"└ 🔑 Received OTPs: <code>{stats['today_otps']}</code>\n\n"
            f"🌙 <b>Last 7 Days:</b>\n"
            f"├ 📱 Numbers: <code>{stats['last7d_numbers']}</code>\n"
            f"└ 🔑 Received OTPs: <code>{stats['last7d_otps']}</code>\n\n"
            f"🪐 <b>All-Time:</b>\n"
            f"├ 📱 Numbers: <code>{stats['total_numbers']}</code>\n"
            f"└ 🔑 Received OTPs: <code>{stats['total_otps']}</code>\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━"
        )
        
        keyboard = InlineKeyboardMarkup([
            [ui_ibtn(f"💸 {make_bold_unicode('WITHDRAW')}", callback_data="withdraw_start")]
        ])
        
        await update.message.reply_text(profile_text, parse_mode="HTML", reply_markup=keyboard)
        return

    if "REFER AND EARN" in text:
        await refer_command(update, context)
        return

    if "GET NUMBER" in text:
        await show_app_selection(update, context)
        return

    if "LEADERBOARD" in text:
        await leaderboard_command(update, context)
        return

    if "SUPPORT" in text:
        support_text = f"{pe('💙')} <b>SUPPORT PANEL</b> {pe('💙')}\n\nCLICK THE BUTTONS BELOW TO CONTACT SUPPORT"
        keyboard = InlineKeyboardMarkup([
            [ui_ibtn("💬 SUPPORT", url=SUPPORT_LINK, style="primary")],
            [ui_ibtn("👨‍💻 DEVELOPER", url=DEVELOPER_LINK, style="danger")]
        ])
        await update.message.reply_text(support_text, reply_markup=keyboard, parse_mode="HTML")
        return

    # Admin Panel (Pure Inline Transition)
    if "ADMIN PANEL" in text and is_admin(uid):
        context.user_data["admin_mode"] = "main"
        admin_text = get_admin_panel_text()
        await update.message.reply_text(
            admin_text,
            parse_mode="HTML",
            reply_markup=build_admin_main_inline_keyboard()
        )
        return

    # ==================== BROADCAST ====================
    if context.user_data.get("broadcast_mode") and is_admin(uid):
        context.user_data["broadcast_mode"] = False
        
        user_db = load_data(USER_DATA_FILE)
        all_uids = list(user_db.keys())
        
        if not all_uids:
            await update.message.reply_text(f"{pe('💔')} <b>No users found to send the message to!</b>")
            return

        success_ids, fail_ids = [], []
        status_msg = await update.message.reply_text(f"{pe('🎸')} <b>Broadcast started...</b>\n{pe('⭐️')} <b>Target:</b> {len(all_uids)} users.", parse_mode="HTML")

        def format_broadcast_caption(caption_text):
            if not caption_text:
                return f"<blockquote>{pe('⭐️')} <b>ADMIN NOTICE :</b></blockquote>"
            formatted = re.sub(r'(\d{3,}[xX]{3,})', r'<code>\1</code>', str(caption_text))
            return f"<blockquote>{pe('⭐️')} <b>ADMIN NOTICE :</b></blockquote>\n\n{formatted}"

        for user_id_str in all_uids:
            try:
                target_id = int(user_id_str)
                
                # Text message
                if update.message.text:
                    await context.bot.send_message(
                        chat_id=target_id, 
                        text=format_broadcast_caption(update.message.text), 
                        parse_mode="HTML"
                    )
                # Photo
                elif update.message.photo:
                    caption = format_broadcast_caption(update.message.caption) if update.message.caption else None
                    await context.bot.send_photo(
                        chat_id=target_id,
                        photo=update.message.photo[-1].file_id,
                        caption=caption,
                        parse_mode="HTML" if caption else None
                    )
                # Video
                elif update.message.video:
                    caption = format_broadcast_caption(update.message.caption) if update.message.caption else None
                    await context.bot.send_video(
                        chat_id=target_id,
                        video=update.message.video.file_id,
                        caption=caption,
                        parse_mode="HTML" if caption else None
                    )
                # Document
                elif update.message.document:
                    caption = format_broadcast_caption(update.message.caption) if update.message.caption else None
                    await context.bot.send_document(
                        chat_id=target_id,
                        document=update.message.document.file_id,
                        caption=caption,
                        parse_mode="HTML" if caption else None
                    )
                # Audio
                elif update.message.audio:
                    caption = format_broadcast_caption(update.message.caption) if update.message.caption else None
                    await context.bot.send_audio(
                        chat_id=target_id,
                        audio=update.message.audio.file_id,
                        caption=caption,
                        parse_mode="HTML" if caption else None
                    )
                # Voice
                elif update.message.voice:
                    caption = format_broadcast_caption(update.message.caption) if update.message.caption else None
                    await context.bot.send_voice(
                        chat_id=target_id,
                        voice=update.message.voice.file_id,
                        caption=caption,
                        parse_mode="HTML" if caption else None
                    )
                # Animation
                elif update.message.animation:
                    caption = format_broadcast_caption(update.message.caption) if update.message.caption else None
                    await context.bot.send_animation(
                        chat_id=target_id,
                        animation=update.message.animation.file_id,
                        caption=caption,
                        parse_mode="HTML" if caption else None
                    )
                # Sticker
                elif update.message.sticker:
                    await context.bot.send_sticker(
                        chat_id=target_id,
                        sticker=update.message.sticker.file_id
                    )
                else:
                    try:
                        await context.bot.copy_message(
                            chat_id=target_id,
                            from_chat_id=update.message.chat_id,
                            message_id=update.message.message_id
                        )
                    except:
                        await context.bot.send_message(
                            chat_id=target_id,
                            text=f"{pe('⭐️')} <b>ADMIN NOTICE :</b>\n\nYou have a new message, but it could not be displayed.",
                            parse_mode="HTML"
                        )
                success_ids.append(user_id_str)
            except Exception as e:
                print(f"Broadcast fail to {user_id_str}: {e}")
                fail_ids.append(user_id_str)
            
            await asyncio.sleep(0.05)

        report_text = (
            f"{pe('✨')} <b>ADMIN NOTICE COMPLETE !</b> {pe('✨')}\n\n"
            f"{pe('⭐️')} <b>BROADCAST REPORT:</b>\n\n"
            f"<blockquote>🌟 SUCCESSFULLY SENT: {len(success_ids)} USERS !</blockquote>\n"
            f"<blockquote>💀 FAILED TO SEND: {len(fail_ids)} USERS !</blockquote>"
        )
        
        await status_msg.delete()
        await context.bot.send_message(chat_id=uid, text=report_text, parse_mode="HTML", reply_markup=main_keyboard(uid))

        random_suffix = ''.join(random.choices(string.ascii_uppercase + string.digits, k=5))
        if success_ids:
            s_file = io.BytesIO(strip_html_tags("\n".join(success_ids)).encode()); s_file.name = f"SUCCESS_{random_suffix}.txt"
            await context.bot.send_document(chat_id=uid, document=s_file, caption="Success User List", _plain_caption=True)
        if fail_ids:
            f_file = io.BytesIO(strip_html_tags("\n".join(fail_ids)).encode()); f_file.name = f"FAILED_{random_suffix}.txt"
            await context.bot.send_document(chat_id=uid, document=f_file, caption="Failed User List", _plain_caption=True)
        
        return

    await update.message.reply_text(PLEASE_USE_BUTTONS_MSG, reply_markup=main_keyboard(uid))

# ==================== COMMAND HANDLERS SECTION ====================

async def get1number_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if is_user_banned(uid):
        await update.message.reply_text(BANNED_MSG, reply_markup=main_keyboard(uid))
        return
    await show_app_selection(update, context)

async def balance_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if is_user_banned(uid):
        await update.message.reply_text(BANNED_MSG, reply_markup=main_keyboard(uid))
        return
    balance = get_user(uid)['balance']
    await update.message.reply_text(f"{pe('💎')} <b>BALANCE:</b> <code>{format_balance(balance)} BDT</code>", parse_mode="HTML", reply_markup=main_keyboard(uid))

async def profile_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if is_user_banned(uid):
        await update.message.reply_text(BANNED_MSG, reply_markup=main_keyboard(uid))
        return
    user_data = get_user(uid)
    stats = get_user_stats(uid)
    user = update.effective_user
    profile_text = (
        f"{pe('🐺')} <b>YOUR PROFILE</b> {pe('🐺')}\n"
        "━━━━━━━━━━━━━━━━━━━━━━\n\n"
        f"🏷️ <b>NAME:</b> <code>{html.escape(user.full_name)}</code>\n"
        f"🆔 <b>USERNAME:</b> @{html.escape(user.username or 'No username')}\n"
        f"🗝️ <b>ID:</b> <code>{uid}</code>\n\n"
        f"💎 <b>BALANCE:</b> <code>{format_balance(user_data.get('balance', 0))} BDT</code>\n\n"
        f"✨ <b>TODAY:</b> 📱 {stats['today_numbers']} | 🔑 {stats['today_otps']}\n"
        f"🌟 <b>7 DAYS:</b> 📱 {stats['last7d_numbers']} | 🔑 {stats['last7d_otps']}\n"
        f"⭐️ <b>ALL TIME:</b> 📱 {stats['total_numbers']} | 🔑 {stats['total_otps']}"
    )
    keyboard = InlineKeyboardMarkup([
        [ui_ibtn(f"💸 {make_bold_unicode('WITHDRAW')}", callback_data="withdraw_start")]
    ])
    await update.message.reply_text(profile_text, parse_mode="HTML", reply_markup=keyboard)

async def refer_command_slash(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if is_user_banned(uid):
        await update.message.reply_text(BANNED_MSG, reply_markup=main_keyboard(uid))
        return
    await refer_command(update, context)

async def leaderboard_command_slash(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if is_user_banned(uid):
        await update.message.reply_text(BANNED_MSG, reply_markup=main_keyboard(uid))
        return
    await leaderboard_command(update, context)

# ==================== START & CALLBACK SECTION ====================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    uid_str = str(uid)

    existing_data = load_data(USER_DATA_FILE)
    is_new_user = uid_str not in existing_data
    if is_new_user:
        get_user(uid)

    args = context.args
    if args:
        param = args[0]
        if is_range_request(param):
            await request_queue.put({'type': 'auto_number', 'update': update, 'context': context, 'range_text': param})
            return
        elif is_referral_request(param) and is_new_user:
            try:
                referrer_id = int(param)
                if referrer_id != uid and str(referrer_id) in existing_data:
                    current_count = get_referral_count(referrer_id)
                    new_count = current_count + 1
                    update_referral_count(referrer_id, new_count)
                    await update_db_balance(referrer_id, REFERRAL_PRICE)
                    log_global_activity(referrer_id, "REFERRAL_JOINED", {"referred_user": uid})
                    try:
                        await context.bot.send_message(
                            referrer_id,
                            f"{pe('💕')} <b>NEW REFERRAL!</b> {pe('💕')}\n\n<blockquote>🗝️ ID: <code>{uid}</code>\n💎 REWARD: {format_balance(REFERRAL_PRICE)} BDT\n🐺 TOTAL REFERS: {new_count}</blockquote>",
                            parse_mode="HTML"
                        )
                    except:
                        pass
            except Exception as e:
                print(f"Referral error: {e}")

    context.user_data.clear()
    await update.message.reply_text(WELCOME_MESSAGE, parse_mode="HTML")
    await update.message.reply_text(PLEASE_USE_BUTTONS_MSG, reply_markup=main_keyboard(uid))

async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    uid = query.from_user.id
    data = query.data
    if not (data.startswith("ctry_") or data.startswith("code_") or data in ("switch_number", "switch_country")):
        await query.answer()

    if not is_admin(uid) and is_user_banned(uid):
        await query.edit_message_text(BANNED_MSG)
        return

    # 🛡️ SMART INLINE GUARD
    context.user_data["admin_state"] = None
    context.user_data["add_balance_mode"] = False
    context.user_data["remove_balance_mode"] = False
    context.user_data["admin_ban_mode"] = False
    context.user_data["admin_unban_mode"] = False
    context.user_data["withdraw_mode"] = None
    context.user_data["broadcast_mode"] = False
    context.user_data["mode"] = None

    # ==================== COHERENT INLINE ADMIN ROUTING ====================

    # 1. Back to admin main menu
    if data == "adm_menu_back_to_admin":
        admin_text = get_admin_panel_text()
        await query.message.edit_text(
            admin_text,
            parse_mode="HTML",
            reply_markup=build_admin_main_inline_keyboard()
        )
        return

    # 2. Back to normal user keyboard
    if data == "adm_menu_back_to_main":
        await query.message.delete()
        await context.bot.send_message(
            chat_id=uid,
            text=f"{pe('🌙')} <b>Returned to main user panel.</b>",
            reply_markup=main_keyboard(uid)
        )
        return

    # 3. Inline user management submenu
    if data == "adm_menu_user_mgnt":
        await query.message.edit_text(
            f"{pe('🐺')} <b>USER MANAGEMENT PANEL</b>\n───────────────────\n{pe('⭐️')} <b>Select an action from below:</b>",
            parse_mode="HTML",
            reply_markup=build_user_management_inline_keyboard()
        )
        return

    # 4. Inline system configuration submenu
    if data == "adm_menu_sys_config":
        await query.message.edit_text(
            f"{pe('🪐')} <b>SYSTEM CONFIGURATION PANEL</b>\n───────────────────\n{pe('⭐️')} <b>Select an action from below:</b>",
            parse_mode="HTML",
            reply_markup=build_system_config_inline_keyboard()
        )
        return

    # 5. User management options
    if data == "adm_usermgnt_broadcast":
        context.user_data["broadcast_mode"] = True
        await query.message.edit_text(
            f"{pe('🎸')} <b>ADMIN BROADCAST SYSTEM</b>\n───────────────────\n"
            f"{pe('💙')} Please send the message (Text/Photo/Video/Document etc.) - which will be sent to all users with a professional notification header.",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup([[ui_ibtn(make_bold_unicode("❌ CANCEL"), callback_data="adm_menu_user_mgnt", style="danger")]])
        )
        return

    if data == "adm_usermgnt_get_ids":
        users = get_all_users()
        if users:
            content = strip_html_tags("\n".join(f"{i}. {u}" for i, u in enumerate(users, 1)))
            f = io.BytesIO(content.encode()); f.name = f"ALL_USERS_{len(users)}.txt"
            await context.bot.send_document(chat_id=uid, document=f, caption=f"Total Users: {len(users)}", _plain_caption=True)
        else:
            await query.message.reply_text(f"{pe('💔')} <b>No users found.</b>")
        return

    if data == "adm_usermgnt_all_balance":
        user_db = load_data(USER_DATA_FILE)
        if user_db:
            total_bal = sum(v.get("balance", 0) for v in user_db.values())
            lines = [f"{i}. {uid_}: {v.get('balance', 0):.2f} BDT" for i, (uid_, v) in enumerate(user_db.items(), 1)]
            content = strip_html_tags(f"💰 TOTAL BALANCE: {total_bal:.2f} BDT\n\n" + "\n".join(lines))
            f = io.BytesIO(content.encode()); f.name = f"BALANCES_{total_bal:.0f}.txt"
            await context.bot.send_document(chat_id=uid, document=f, caption=f"Total Balance: {total_bal:.2f} BDT", _plain_caption=True)
        else:
            await query.message.reply_text(f"{pe('💔')} <b>No data.</b>")
        return

    # 6. System configuration options
    if data == "adm_sys_stats":
        t_n, t_o, s_n, s_o, tot_n, tot_o = get_global_system_stats()
        msg = (
            f"{pe('🪐')} <b>SYSTEM STATUS</b> {pe('🪐')}\n━━━━━━━━━━━━━━━━━━━━━━\n\n"
            f"{pe('✨')} <b>TODAY</b>\n📱 NUMBERS: {t_n}\n🔑 OTPS: {t_o}\n\n"
            f"{pe('🌟')} <b>LAST 7 DAYS</b>\n📱 NUMBERS: {s_n}\n🔑 OTPS: {s_o}\n\n"
            f"{pe('⭐️')} <b>ALL TIME</b>\n📱 NUMBERS: {tot_n}\n🔑 OTPS: {tot_o}"
        )
        await query.message.edit_text(msg, parse_mode="HTML", reply_markup=InlineKeyboardMarkup([[ui_ibtn(make_bold_unicode("🔙 BACK"), callback_data="adm_menu_sys_config", style="danger")]]))
        return

    if data == "adm_sys_user_check":
        context.user_data["mode"] = "input_user_id"
        await query.message.edit_text(
            f"{pe('🪐')} <b>USER STATUS CHECK</b>\n───────────────────\n{pe('⭐️')} Please send the target Telegram ID:",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup([[ui_ibtn(make_bold_unicode("❌ CANCEL"), callback_data="adm_menu_sys_config", style="danger")]])
        )
        return

    if data == "adm_sys_ban":
        context.user_data["admin_ban_mode"] = True
        await query.message.edit_text(
            f"{pe('💀')} <b>BAN USER</b>\n───────────────────\n{pe('⭐️')} Please send the Telegram ID to BAN:",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup([[ui_ibtn(make_bold_unicode("❌ CANCEL"), callback_data="adm_menu_sys_config", style="danger")]])
        )
        return

    if data == "adm_sys_unban":
        context.user_data["admin_unban_mode"] = True
        await query.message.edit_text(
            f"{pe('✨')} <b>UNBAN USER</b>\n───────────────────\n{pe('⭐️')} Please send the Telegram ID to UNBAN:",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup([[ui_ibtn(make_bold_unicode("❌ CANCEL"), callback_data="adm_menu_sys_config", style="danger")]])
        )
        return

    if data == "adm_sys_banned_list":
        banned_list = load_banned_users()
        if not banned_list:
            await query.message.edit_text(f"{pe('⭐️')} <b>NO BANNED USERS.</b>", reply_markup=InlineKeyboardMarkup([[ui_ibtn(make_bold_unicode("🔙 BACK"), callback_data="adm_menu_sys_config", style="danger")]]))
            return
        text = f"{pe('💀')} <b>BANNED USER LIST</b>\n━━━━━━━━━━━━━━━━━━━━\n\n"
        for i, b_id in enumerate(banned_list, 1):
            text += f"{i}. <code>{b_id}</code>\n"
        text += f"\n⭐️ <b>Total:</b> {len(banned_list)}"
        await query.message.edit_text(text, parse_mode="HTML", reply_markup=InlineKeyboardMarkup([[ui_ibtn(make_bold_unicode("🔙 BACK"), callback_data="adm_menu_sys_config", style="danger")]]))
        return

    if data == "adm_sys_add_bal":
        context.user_data["add_balance_mode"] = True
        await query.message.edit_text(
            f"{pe('💎')} <b>ADD BALANCE</b>\n───────────────────\n{pe('⭐️')} Please send the Telegram ID to add balance:",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup([[ui_ibtn(make_bold_unicode("❌ CANCEL"), callback_data="adm_menu_sys_config", style="danger")]])
        )
        return

    if data == "adm_sys_rem_bal":
        context.user_data["remove_balance_mode"] = True
        await query.message.edit_text(
            f"{pe('💗')} <b>REMOVE BALANCE</b>\n───────────────────\n{pe('⭐️')} Please send the Telegram ID to remove balance:",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup([[ui_ibtn(make_bold_unicode("❌ CANCEL"), callback_data="adm_menu_sys_config", style="danger")]])
        )
        return

    # 7. Services back to list
    if data == "manage_svc_back_to_list":
        kb = build_manage_services_inline_keyboard()
        await query.message.edit_text(
            f"{pe('🐍')} <b>MANAGE SERVICES</b>\n"
            "───────────────────\n"
            f"{pe('⭐️')} <b>SELECT A SERVICE:</b>",
            reply_markup=kb
        )
        return

    # 8. Trigger add service input
    if data == "manage_svc_add":
        context.user_data["admin_state"] = "waiting_for_add_service_name_inline"
        await query.message.edit_text(
            f"{pe('🐍')} <b>Send the new service name (e.g. FACEBOOK):</b>",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup([[ui_ibtn(make_bold_unicode("❌ CANCEL"), callback_data="manage_svc_back_to_list", style="danger")]])
        )
        return

    # 9. Initiate service rename
    if data.startswith("manage_svc_rename_init_"):
        svc_name = data.replace("manage_svc_rename_init_", "")
        context.user_data["admin_state"] = "waiting_for_rename_service_inline"
        context.user_data["temp_target_service"] = svc_name
        await query.message.edit_text(
            f"{pe('🎸')} <b>RENAME SERVICE: {html.escape(svc_name.upper())}</b>\n───────────────────\n"
            f"{pe('⭐️')} Please send the new name for this service:",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup([[ui_ibtn(make_bold_unicode("❌ CANCEL"), callback_data=f"manage_svc_view_{svc_name}", style="danger")]])
        )
        return

    # 10. Initiate service delete
    if data.startswith("manage_svc_delete_init_"):
        svc_name = data.replace("manage_svc_delete_init_", "")
        kb = InlineKeyboardMarkup([
            [
                ui_ibtn(make_bold_unicode("✅ CONFIRM"), callback_data=f"manage_svc_delete_do_{svc_name}", style="danger"),
                ui_ibtn(make_bold_unicode("❌ CANCEL"), callback_data=f"manage_svc_view_{svc_name}", style="primary")
            ]
        ])
        await query.message.edit_text(
            f"{pe('💀')} <b>Are you sure you want to delete service {html.escape(svc_name.upper())} and all of its countries/ranges?</b>",
            parse_mode="HTML",
            reply_markup=kb
        )
        return

    # 11. Final service delete process
    if data.startswith("manage_svc_delete_do_"):
        svc_name = data.replace("manage_svc_delete_do_", "")
        custom_svcs = load_custom_services()
        custom_svcs = [s for s in custom_svcs if s.get("sid", "").upper() != svc_name.upper()]
        save_custom_services(custom_svcs)
        await query.answer(f"Deleted {svc_name}", show_alert=True)
        
        kb = build_manage_services_inline_keyboard()
        await query.message.edit_text(
            f"{pe('🐍')} <b>MANAGE SERVICES</b>\n"
            "───────────────────\n"
            f"{pe('⭐️')} <b>SELECT A SERVICE:</b>",
            reply_markup=kb
        )
        return

    # 12. Service details view
    if data.startswith("manage_svc_view_"):
        svc_name = data.replace("manage_svc_view_", "")
        kb = build_service_detail_keyboard(svc_name)
        if not kb:
            await query.answer("Service not found!", show_alert=True)
            return
            
        await query.message.edit_text(
            f"{pe('🐍')} <b>SERVICE: {html.escape(svc_name.upper())}</b>\n"
            f"───────────────────\n"
            f"{pe('⭐️')} <b>SELECT A COUNTRY TO MANAGE RANGES:</b>",
            parse_mode="HTML",
            reply_markup=kb
        )
        return

    # 13. View ranges under a country
    if data.startswith("manage_svc_country_view_"):
        parts = data.replace("manage_svc_country_view_", "").split("_", 1)
        svc_name = parts[0]
        country_name = parts[1]
        
        custom_svcs = load_custom_services()
        target_svc = next((s for s in custom_svcs if s.get("sid", "").upper() == svc_name.upper()), None)
        if not target_svc:
            await query.answer("Service not found!", show_alert=True)
            return
            
        grouped = get_grouped_countries_for_service(target_svc)
        info = grouped.get(country_name, {"flag": "🌍", "ranges": []})
        flag = info["flag"]
        
        kb = build_country_detail_keyboard(svc_name, country_name)
        await query.message.edit_text(
            f"{pe('🐍')} {flag} <b>RANGES</b> → {html.escape(svc_name.upper())} → {html.escape(country_name.upper())}\n"
            f"───────────────────\n"
            f"{pe('⭐️')} <b>TAP TO DELETE / EDIT:</b>",
            reply_markup=kb
        )
        return

    # 14. Add range prompt
    if data.startswith("manage_svc_add_range_"):
        parts = data.replace("manage_svc_add_range_", "").split("_", 1)
        svc_name = parts[0]
        country_name = parts[1] if len(parts) > 1 else None
        
        context.user_data["admin_state"] = "waiting_for_add_range_inline"
        context.user_data["temp_target_service"] = svc_name
        context.user_data["temp_target_country"] = country_name
        
        cancel_cb = f"manage_svc_country_view_{svc_name}_{country_name}" if country_name else f"manage_svc_view_{svc_name}"
        
        await query.message.edit_text(
            f"{pe('🐍')} <b>SERVICE: {html.escape(svc_name.upper())}</b>\n"
            f"───────────────────\n"
            f"{pe('⭐️')} Please send the new range value (e.g. <code>23672XXX</code>):\n"
            f"<i>(Country and flag will be auto-detected instantly)</i>",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup([[ui_ibtn(make_bold_unicode("❌ CANCEL"), callback_data=cancel_cb, style="danger")]])
        )
        return

    # 15. Delete range action
    if data.startswith("manage_svc_delete_range_"):
        parts = data.replace("manage_svc_delete_range_", "").rsplit("_", 2)
        if len(parts) < 3:
            await query.answer("Invalid request!", show_alert=True)
            return
        svc_name, country_name, range_val = parts[0], parts[1], parts[2]
        
        custom_svcs = load_custom_services()
        target_svc = next((s for s in custom_svcs if s.get("sid", "").upper() == svc_name.upper()), None)
        if target_svc:
            target_svc["ranges"] = [r for r in target_svc.get("ranges", []) if r.get("range", "").upper() != range_val.upper()]
            save_custom_services(custom_svcs)
            await query.answer(f"Deleted range {range_val}", show_alert=True)
            
            grouped = get_grouped_countries_for_service(target_svc)
            if country_name in grouped:
                kb = build_country_detail_keyboard(svc_name, country_name)
                flag = grouped[country_name]["flag"]
                await query.message.edit_text(
                    f"{pe('🐍')} {flag} <b>RANGES</b> → {html.escape(svc_name.upper())} → {html.escape(country_name.upper())}\n"
                    f"───────────────────\n"
                    f"{pe('⭐️')} <b>TAP TO DELETE / EDIT:</b>",
                    reply_markup=kb
                )
            else:
                kb = build_service_detail_keyboard(svc_name)
                await query.message.edit_text(
                    f"{pe('🐍')} <b>SERVICE: {html.escape(svc_name.upper())}</b>\n"
                    f"───────────────────\n"
                    f"{pe('⭐️')} <b>SELECT A COUNTRY TO MANAGE RANGES:</b>",
                    parse_mode="HTML",
                    reply_markup=kb
                )
        return

    # 16. Full country delete confirmation screen
    if data.startswith("manage_svc_delete_country_confirm_"):
        parts = data.replace("manage_svc_delete_country_confirm_", "").split("_", 1)
        svc_name = parts[0]
        country_name = parts[1]
        
        kb = InlineKeyboardMarkup([
            [
                ui_ibtn(make_bold_unicode("✅ CONFIRM"), callback_data=f"manage_svc_delete_country_do_{svc_name}_{country_name}", style="danger"),
                ui_ibtn(make_bold_unicode("❌ CANCEL"), callback_data=f"manage_svc_country_view_{svc_name}_{country_name}", style="primary")
            ]
        ])
        await query.message.edit_text(
            f"{pe('💀')} <b>Are you sure you want to delete {html.escape(country_name.upper())} and all of its ranges from {html.escape(svc_name.upper())}?</b>",
            parse_mode="HTML",
            reply_markup=kb
        )
        return

    # 17. Final country delete process
    if data.startswith("manage_svc_delete_country_do_"):
        parts = data.replace("manage_svc_delete_country_do_", "").split("_", 1)
        svc_name = parts[0]
        country_name = parts[1]
        
        custom_svcs = load_custom_services()
        target_svc = next((s for s in custom_svcs if s.get("sid", "").upper() == svc_name.upper()), None)
        if target_svc:
            new_ranges = []
            for r in target_svc.get("ranges", []):
                country_display = r.get("country", "")
                match = re.match(r'^([^\w\s]*)\s*(.*)$', country_display)
                cname = match.group(2).strip() if match else "Unknown"
                if cname.upper() != country_name.upper():
                    new_ranges.append(r)
            target_svc["ranges"] = new_ranges
            save_custom_services(custom_svcs)
            
            await query.answer(f"Deleted {country_name}", show_alert=True)
            kb = build_service_detail_keyboard(svc_name)
            await query.message.edit_text(
                f"{pe('🐍')} <b>SERVICE: {html.escape(svc_name.upper())}</b>\n"
                f"───────────────────\n"
                f"{pe('⭐️')} <b>SELECT A COUNTRY TO MANAGE RANGES:</b>",
                parse_mode="HTML",
                reply_markup=kb
            )
        return

    # 18. Initiate country rename
    if data.startswith("manage_svc_rename_country_init_"):
        parts = data.replace("manage_svc_rename_country_init_", "").split("_", 1)
        svc_name = parts[0]
        country_name = parts[1]
        
        context.user_data["admin_state"] = "waiting_for_rename_country_inline"
        context.user_data["temp_target_service"] = svc_name
        context.user_data["temp_target_country"] = country_name
        
        await query.message.edit_text(
            f"{pe('🎸')} <b>RENAME COUNTRY: {html.escape(country_name.upper())}</b>\n"
            f"───────────────────\n"
            f"{pe('⭐️')} Please send the new name for this country:",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup([[ui_ibtn(make_bold_unicode("❌ CANCEL"), callback_data=f"manage_svc_country_view_{svc_name}_{country_name}", style="danger")]])
        )
        return

    # 19. Initiate range edit
    if data.startswith("manage_svc_edit_range_init_"):
        parts = data.replace("manage_svc_edit_range_init_", "").rsplit("_", 2)
        svc_name, country_name, range_val = parts[0], parts[1], parts[2]
        
        context.user_data["admin_state"] = "waiting_for_edit_range_inline"
        context.user_data["temp_target_service"] = svc_name
        context.user_data["temp_target_country"] = country_name
        context.user_data["temp_target_range"] = range_val
        
        await query.message.edit_text(
            f"{pe('🎸')} <b>EDIT RANGE: {html.escape(str(range_val))}</b>\n"
            f"───────────────────\n"
            f"{pe('⭐️')} Please send the new range value (e.g. <code>23672XXX</code>):",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup([[ui_ibtn(make_bold_unicode("❌ CANCEL"), callback_data=f"manage_svc_country_view_{svc_name}_{country_name}", style="danger")]])
        )
        return

    # ==================== USER COHERENT BOT CALLBACKS ====================

    # COUNTRY-FIRST NUMBER PANEL
    if data.startswith("ctry_"):
        try:
            idx = int(data.replace("ctry_", ""))
        except ValueError:
            await query.answer("Country not found. Please try again.", show_alert=True)
            return
        countries = context.user_data.get("country_options", [])
        if not countries:
            countries = await get_country_options()
            context.user_data["country_options"] = countries
        if idx < 0 or idx >= len(countries):
            await query.answer("Country not found. Please try again.", show_alert=True)
            return

        country = countries[idx]
        selected_service = context.user_data.get("la_service")
        flag = str(country.get("flag") or "🌍")
        name = str(country.get("name") or "Unknown")
        service_label = str((selected_service or {}).get("sid") or (selected_service or {}).get("name") or "").upper()
        await query.answer()
        detach_user_panel(uid, context)
        try:
            loading_text = f"{pe('🪐')} <i>Assigning numbers for {html.escape(service_label + ' / ' if service_label else '')}{html.escape(flag)} {html.escape(name)}...</i>"
            await query.message.edit_text(loading_text, parse_mode="HTML")
        except Exception:
            pass

        results = await allocate_country_numbers(country, 3, service=selected_service)
        if not results:
            await query.message.edit_text(
                f"{pe('💔')} <b>No numbers available for {html.escape(service_label + ' / ' if service_label else '')}{html.escape(flag)} {html.escape(name)}.</b>",
                parse_mode="HTML",
                reply_markup=InlineKeyboardMarkup([[
                    ui_ibtn("🔄 Switch Country", callback_data="switch_country", style="primary")
                ]])
            )
            return

        panel = await create_user_panel(uid, context, country, results, service=selected_service)
        await query.message.edit_text(
            _assigned_panel_text(country, selected_service),
            parse_mode="HTML",
            reply_markup=_build_assigned_panel_keyboard(panel)
        )
        return

    if data == "switch_number":
        panel = context.user_data.get("panel") or {}
        country = panel.get("country")
        service = panel.get("service") or context.user_data.get("la_service")
        if not country:
            selection = last_selection.get(uid) or {}
            country = selection.get("country")
            service = service or selection.get("service")
        if not country:
            await query.answer("Session expired. Tap GET NUMBER again.", show_alert=True)
            return

        flag = str(country.get("flag") or "🌍")
        name = str(country.get("name") or "Unknown")
        service_label = str((service or {}).get("sid") or (service or {}).get("name") or "").upper()
        old_numbers = list(panel.get("numbers", []))
        await query.answer()
        detach_user_panel(uid, context)
        try:
            await query.message.edit_text(
                f"{pe('🪐')} <i>Assigning new numbers for {html.escape(service_label + ' / ' if service_label else '')}{html.escape(flag)} {html.escape(name)}...</i>",
                parse_mode="HTML"
            )
        except Exception:
            pass

        results = await allocate_country_numbers(country, 3, exclude=old_numbers, service=service)
        if len(results) < 3:
            existing_numbers = {r.get("clean_number") for r in results if r.get("clean_number")}
            extra = await allocate_country_numbers(country, 3 - len(results), exclude=existing_numbers, service=service)
            results.extend(extra)
        if not results:
            await query.message.edit_text(
                f"{pe('💔')} <b>No numbers available for {html.escape(service_label + ' / ' if service_label else '')}{html.escape(flag)} {html.escape(name)}.</b>",
                parse_mode="HTML",
                reply_markup=InlineKeyboardMarkup([[
                    ui_ibtn("🔄 Switch Country", callback_data="switch_country", style="primary")
                ]])
            )
            return

        panel = await create_user_panel(uid, context, country, results, service=service)
        await query.message.edit_text(
            _assigned_panel_text(country, service),
            parse_mode="HTML",
            reply_markup=_build_assigned_panel_keyboard(panel)
        )
        return

    if data == "switch_country":
        panel = context.user_data.get("panel") or {}
        service = panel.get("service") or context.user_data.get("la_service")
        await query.answer()
        if service:
            countries = await get_countries_for_service(service)
            context.user_data["la_service"] = service
        else:
            countries = await get_country_options()
        if not countries:
            await query.message.edit_text(f"{pe('💔')} <b>No countries are available right now.</b>", parse_mode="HTML")
            return
        context.user_data["country_options"] = countries
        service_label = str((service or {}).get("sid") or (service or {}).get("name") or "").upper()
        heading = f"<blockquote>📱 Service: <b>{html.escape(service_label)}</b></blockquote>\n" if service_label else ""
        await query.message.edit_text(
            f"{pe('🌍')} <b>Select a country from list:</b>\n{heading}",
            parse_mode="HTML",
            reply_markup=_build_country_options_keyboard(countries)
        )
        return

    if data.startswith("code_"):
        number = normalize_number(data.replace("code_", "", 1))
        if not number:
            await query.answer("Invalid number.", show_alert=True)
            return
        code = await fetch_latest_code_for_number(number)
        panel = context.user_data.get("panel") or {}
        if code:
            active = active_numbers.get(number)
            if active is not None:
                active["last_code"] = code
            if number in panel.get("numbers", []):
                panel.setdefault("codes", {})[number] = code
                context.user_data["panel"] = panel
                try:
                    await query.message.edit_text(
                        _assigned_panel_text(panel.get("country") or {}, panel.get("service")),
                        parse_mode="HTML",
                        reply_markup=_build_assigned_panel_keyboard(panel)
                    )
                except Exception as e:
                    print(f"Code refresh edit error: {e}")
                await query.answer(f"Code refreshed: {code}")
            else:
                await query.answer(f"Code: {code}", show_alert=True)
        else:
            if number in panel.get("numbers", []):
                panel.setdefault("codes", {})[number] = ""
                context.user_data["panel"] = panel
                try:
                    await query.message.edit_text(
                        _assigned_panel_text(panel.get("country") or {}, panel.get("service")),
                        parse_mode="HTML",
                        reply_markup=_build_assigned_panel_keyboard(panel)
                    )
                except Exception:
                    pass
            await query.answer("❌ Code not found", show_alert=True)
        return

    # SERVICE SELECT CALLBACK
    if data.startswith("svc_"):
        idx = int(data.replace("svc_", ""))
        services = context.user_data.get("la_services", [])
        if not services:
            services = await get_services_for_user()
            context.user_data["la_services"] = services
        if idx >= len(services):
            await query.answer("Service not found. Please try again.", show_alert=True)
            return

        svc = services[idx]
        sid = svc.get("sid") or svc.get("name") or "Service"
        try:
            countries = await get_countries_for_service(svc)
        except Exception as e:
            print(f"Service select error: {e}")
            await query.answer("Could not load countries. Please try again.", show_alert=True)
            return
        if not countries:
            await query.answer("No countries available for this service.", show_alert=True)
            return

        context.user_data["la_svc_idx"] = idx
        context.user_data["la_service"] = svc
        context.user_data["la_sid"] = sid
        context.user_data["country_options"] = countries

        keyboard = _build_country_options_keyboard(countries)
        await query.message.edit_text(
            f"{pe('🎲')} <b>GET NUMBER</b> {pe('🎲')}\n\n"
            f"<blockquote>📱 Service: <b>{html.escape(str(sid).upper())}</b></blockquote>\n"
            f"<blockquote>🌍 Select your preferred <b>Country</b>:</blockquote>",
            parse_mode="HTML",
            reply_markup=keyboard
        )
        return

    # COUNTRY SELECT CALLBACK (ctr_; rng_ kept for older messages)
    if data.startswith("ctr_") or data.startswith("rng_"):
        try:
            idx = int(data.replace("ctr_", "").replace("rng_", ""))
        except ValueError:
            await query.answer("Country not found. Please try again.", show_alert=True)
            return
        countries = context.user_data.get("la_countries", [])
        if idx >= len(countries):
            await query.answer("Country not found. Please try again.", show_alert=True)
            return

        country = countries[idx]
        service = context.user_data.get("la_service") or {
            "sid": context.user_data.get("la_sid", "SERVICE"),
            "name": context.user_data.get("la_sid", "SERVICE"),
            "api_value": context.user_data.get("la_sid", "SERVICE"),
        }
        asyncio.create_task(fast_allocate_number(query, context, service, country))
        return

    # BACK TO SERVICES
    if data == "back_services":
        services = await get_services_for_user()
        if not services:
            await query.message.edit_text(f"{pe('💔')} <b>No services are available right now.</b>", parse_mode="HTML")
            return
        context.user_data["la_services"] = services
        context.user_data.pop("la_service", None)
        context.user_data.pop("country_options", None)
        keyboard = _build_services_keyboard(services)
        await query.message.edit_text(
            f"{pe('🎲')} <b>GET NUMBER</b> {pe('🎲')}\n\n"
            "<blockquote>📱 Select a <b>Service</b> below:</blockquote>",
            parse_mode="HTML",
            reply_markup=keyboard
        )
        return

    # SAME COUNTRY / SERVICE
    if data == "same_range":
        selection = last_selection.get(uid)
        if selection:
            try:
                await query.message.edit_reply_markup(reply_markup=InlineKeyboardMarkup([[
                    ui_ibtn("📢 OTP GROUP", url=OTP_GROUP_LINK, style="primary")
                ]]))
            except Exception:
                pass
            await process_numbers(update, context, selection["service"], selection["country"], 1)
        return

    # WITHDRAW CALLBACKS
    if data == "withdraw_start":
        balance = get_user(uid)['balance']
        if balance < MIN_WITHDRAW:
            await query.message.reply_text(
                f"<blockquote>{pe('💎')} BALANCE: {format_balance(balance)} BDT\n{pe('🌙')} MIN WITHDRAW: {MIN_WITHDRAW} BDT</blockquote>",
                parse_mode="HTML"
            )
            return
        context.user_data["withdraw_mode"] = "select_method"
        await query.message.reply_text(f"{pe('💎')} <b>SELECT YOUR PAYMENT METHOD!</b>", reply_markup=withdraw_method_keyboard())
        return

    if data == "withdraw_confirm":
        await process_withdraw_confirm(update, context)
        return

    if data == "withdraw_cancel":
        await process_withdraw_cancel(update, context)
        return

    if data.startswith("admin_approve_"):
        await admin_approve_withdraw(update, context, data.replace("admin_approve_", ""))
        return

    if data.startswith("admin_reject_"):
        await admin_reject_withdraw(update, context, data.replace("admin_reject_", ""))
        return

    # REPORTS / LOGS CALLBACKS
    if data.startswith("my_ref_"):
        target_uid = data.replace("my_ref_", "")
        all_logs = load_data(ACTIVITY_LOGS_FILE)
        my_referrals = [log for log in all_logs if str(log.get('uid')) == str(target_uid) and log.get('action') == "REFERRAL_JOINED"]
        content = f"👥 REFERRAL REPORT — {target_uid}\n━━━━━━━━━━━━\nTOTAL: {len(my_referrals)}\n\n"
        for i, log in enumerate(my_referrals, 1):
            try:
                dt_obj = datetime.fromisoformat(log['timestamp'])
                ref_id = log.get('details', {}).get('referred_user', 'N/A')
                content += f"{i}. ID: {ref_id} | {dt_obj.strftime('%d/%m/%Y %I:%M %p')}\n"
            except:
                continue
        f = io.BytesIO(strip_html_tags(content).encode())
        f.name = f"REF_{target_uid}.txt"
        await context.bot.send_document(chat_id=uid, document=f, caption="REFERRAL DATA", _plain_caption=True)
        return

    if data.startswith("full_logs_"):
        target_uid = data.replace("full_logs_", "")
        stats = get_user_stats(target_uid)
        all_logs = load_data(ACTIVITY_LOGS_FILE)
        user_db = load_data(USER_DATA_FILE)
        user_info = user_db.get(str(target_uid), {})
        user_otps = [log for log in all_logs if str(log.get('uid')) == str(target_uid) and log.get('action') == "OTP_RECEIVED"]
        content = (
            f"📊 USER DATA REPORT — {target_uid}\n"
            f"💰 BALANCE: {user_info.get('balance', 0):.2f} BDT\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"TODAY NUMBERS: {stats['today_numbers']}\n"
            f"TODAY OTPS: {stats['today_otps']}\n"
            f"7D NUMBERS: {stats['last7d_numbers']}\n"
            f"7D OTPS: {stats['last7d_otps']}\n"
            f"TOTAL NUMBERS: {stats['total_numbers']}\n"
            f"TOTAL OTPS: {stats['total_otps']}\n"
            f"━━━━━━━━━━━━━━━━━━\n\nOTP LOGS:\n"
        )
        for i, log in enumerate(user_otps, 1):
            try:
                dt_obj = datetime.fromisoformat(log['timestamp'])
                d = log.get('details', {})
                content += f"{i}. {dt_obj.strftime('%d/%m/%Y %I:%M %p')}\n   📞 {d.get('number', 'N/A')}\n   🔑 {d.get('otp', 'N/A')}\n\n"
            except:
                continue
        f = io.BytesIO(strip_html_tags(content).encode())
        f.name = f"USER_{target_uid}.txt"
        await context.bot.send_document(
            chat_id=uid, document=f,
            caption=f"DATA FOR USER: {target_uid}",
            _plain_caption=True
        )
        return

# ==================== MAIN & POST INIT SECTION ====================

_WEBAPP_SERVER = None

def _is_valid_https_url(url):
    try:
        parsed = urlparse(str(url or "").strip())
        return parsed.scheme == "https" and bool(parsed.netloc)
    except Exception:
        return False

def start_codebox_webapp_server():
    global _WEBAPP_SERVER
    if _WEBAPP_SERVER is not None:
        return _WEBAPP_SERVER
    try:
        _WEBAPP_SERVER = webapp_server.start_webapp_server(
            port=PORT,
            activity_logs_file=ACTIVITY_LOGS_FILE,
            get_country_info_fn=get_country_info,
            detect_service_fn=detect_service,
            now_fn=get_bangladesh_time,
            verify_init_data=VERIFY_TG_INIT_DATA,
            bot_token=BOT_TOKEN,
            brand_name=WEBAPP_BRAND_NAME,
            brand_subtitle=WEBAPP_BRAND_SUBTITLE,
            telegram_url=WEBAPP_TELEGRAM_URL,
            webapp_dir=os.path.join(os.path.dirname(os.path.abspath(__file__)), "webapp"),
        )
        print(f"🌐 Codebox web app listening on 0.0.0.0:{PORT}")
    except Exception as e:
        print(f"Codebox web app server error: {e}")
    return _WEBAPP_SERVER

async def configure_codebox_menu_button(application):
    if not _is_valid_https_url(WEBAPP_URL):
        print("ℹ️ WEBAPP_URL is not a valid https URL; skipping Codebox menu button setup.")
        return
    try:
        await application.bot.set_chat_menu_button(
            menu_button=MenuButtonWebApp(text="Codebox", web_app=WebAppInfo(url=WEBAPP_URL))
        )
        print("✅ Codebox menu button set.")
    except Exception as e:
        print(f"Codebox menu button error: {e}")

async def post_init(application):
    for _ in range(20):
        asyncio.create_task(worker())
    asyncio.create_task(monitor_loop(application))
    start_codebox_webapp_server()
    await configure_codebox_menu_button(application)

def main():
    app = ApplicationBuilder().token(BOT_TOKEN).concurrent_updates(True).post_init(post_init).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("get1number", get1number_command))
    app.add_handler(CommandHandler("balance", balance_command))
    app.add_handler(CommandHandler("profile", profile_command))
    app.add_handler(CommandHandler("refer", refer_command_slash))
    app.add_handler(CommandHandler("leaderboard", leaderboard_command_slash))

    app.add_handler(CallbackQueryHandler(button_callback))
    app.add_handler(MessageHandler(filters.TEXT & (~filters.COMMAND), handle_message))

    print("🚀 BOT RUNNING...")
    app.run_polling(allowed_updates=Update.ALL_TYPES, drop_pending_updates=True)

if __name__ == "__main__":
    main()
