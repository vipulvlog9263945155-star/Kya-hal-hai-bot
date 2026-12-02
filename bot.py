import json
import logging
import os
import threading
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import httpx
from flask import Flask
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

# ================= CONFIGURATION =================
BOT_TOKEN = os.getenv("BOT_TOKEN", "YOUR_TELEGRAM_BOT_TOKEN")
CHANNEL_ID = os.getenv("CHANNEL_ID", "@your_channel_username")  # or -100xxxxxxxxxx
ADMIN_IDS = {6054005253}  # Apna Telegram numeric user ID

PRE_SESSION_LEAD_MINUTES = 2
PRE_SESSION_PHOTO = os.getenv("PRE_SESSION_PHOTO", "https://ibb.co/Xx2DpkWx")

# Sticker IDs
WIN_STICKER_ID = "CAACAgIAAxkBAAESSOlrD4IRK5qAWC6HoysSK7uLVlal2AACoKgAAi_NOUspVoOQeNG96j0E"
LOSS_STICKER_ID = "CAACAgUAAxkBAAESSO1rD4Jd3TSpskwKSgN8EB3Zw-FWEQAClycAAhKz0FYmjTCAYk07tT0E"
SESSION_START_STICKER_ID = "CAACAgUAAxkBAAESSOlrD4L-aduy1mgUZz3oIcv4ZG3FtAACFxMAAr5k0FZ-IapQ2scvAAE9BA"
SESSION_CLOSE_STICKER_ID = "CAACAgUAAxkBAAESSPtrD4MUgdUJ1AHSQCVzOHDu5d49yQAC-RMAAjqHyFaLP8WW078i7D0E"

WIN_MILESTONE_STICKERS = {
    1: "CAACAgUAAxkBAAESSO9rD4KJWNDxScA1QsOwFXtVyL5qfgACaxUAAnULwFScPFuA8w5GbD0E",
    2: "CAACAgUAAxkBAAESSPFrD4KeFHEDreDUtAUJ__CnWX67OQACChcAAnkiwFRLIo2OlF72rD0E",
    3: "CAACAgUAAxkBAAESSPNrD4KwKfu7zNDn-jNuEA0eIajUXAACCxgAAkGNyVTSwNa4MOlq8D0E",
    4: "CAACAgUAAxkBAAESSPVrD4LNoqljeGAFtZsQmtFY-K0AAUQAAjEWAAJRycBUzYEmd85IQ-s9BA",
    5: "CAACAgUAAxkBAAESSPdrD4LgHaXvixCEVqZl1bs_IQbi9QACiBIAAqmfyFSndq3cgKgVzT0E",
}

DEFAULT_TELEMETRY_APIS = [
    "https://draw.ar-lottery01.com/WinGo/WinGo_1M/GetHistoryIssuePage.json",
    "https://draw.ar-lottery02.com/WinGo/WinGo_1M/GetHistoryIssuePage.json",
    "https://draw.ar-lottery03.com/WinGo/WinGo_1M/GetHistoryIssuePage.json",
    "https://draw.ar-lottery04.com/WinGo/WinGo_1M/GetHistoryIssuePage.json",
    "https://draw.ar-lottery05.com/WinGo/WinGo_1M/GetHistoryIssuePage.json",
]
TELEMETRY_API = DEFAULT_TELEMETRY_APIS[0]
IST = ZoneInfo("Asia/Kolkata")
STATE_FILE = "session_state.json"

BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Linux; Android 13; Mobile) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Mobile Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.9,hi;q=0.8",
    "Referer": "https://www.khelv19.com/",
    "Origin": "https://www.khelv19.com",
}

_last_403_log_time = 0.0

DEFAULT_GOOD_MORNING = (
    "GOOD MORNING TRADERS\n\n"
    "✅DAILY PREDICTION TIMMING ✅\n\n"
    "⏰8:00 AM\n\n"
    "⏰10:00AM\n\n"
    "⏰11:30AM\n\n"
    "⏰1:00PM\n\n"
    "⏰3:30 PM\n\n"
    "⏰4:30PM\n\n"
    "⏰7:30 PM\n\n\n"
    "⤵️PLAY IN WINGO QL1 MIN\n\n"
    "➡️REGISTRATION LINK ⤵️\n\n"
    "https://www.khelv19.com/#/register?invitationCode=89414517627\n\n"
    "🤩🤩🤩🤩:- TAP HERE👍\n\n"
    "💬SEND UID FOR VERIFICATION:- @myselfvipulkumar 🍂"
)

DEFAULT_GOOD_NIGHT = (
    "GOOD NIGHT TRADERS 🌙\n\n"
    "🏆 <b>𝐕𝐈𝐏𝐔𝐋 𝐗 𝐓𝐑𝐀𝐃𝐄𝐑 ᵛᶦᵖ</b>\n"
    "✅ Aaj ke sabhi sessions complete hue.\n"
    "⏰ Kal subah 6:00 AM Good Morning aur 8:00 AM session se milte hain!\n\n"
    "💬 UID Verification: @myselfvipulkumar"
)

DEFAULT_PREDICTION_TEMPLATE = (
    "╭━━━ 𝐕𝐈𝐏𝐔𝐋 𝐗 𝐓𝐑𝐀𝐃𝐄𝐑 ᵛᶦᵖ ━━━╮\n\n"
    "  🔱 𝗪𝗜𝗡𝗚𝗢 • 1 MIN.🔱\n\n"
    "🎲 𝗣𝗘𝗥𝗜𝗢𝗗 : {period_last_3}⏳\n\n"
    "🎯 𝗣𝗥𝗘𝗗𝗜𝗖𝗧𝗜𝗢𝗡\n"
    "💎{prediction}💎\n\n"
    "╰━━━ 💠 𝐕𝐈𝐏𝐔𝐋 𝐗 𝐓𝐑𝐀𝐃𝐄𝐑 ᵛᶦᵖ 💠 ━━━╯"
)

DEFAULT_SLOTS = [
    {"start": "08:00", "end": "08:45", "target_wins": 10},
    {"start": "10:00", "end": "10:45", "target_wins": 10},
    {"start": "11:30", "end": "12:15", "target_wins": 10},
    {"start": "13:00", "end": "13:45", "target_wins": 10},
    {"start": "15:30", "end": "16:15", "target_wins": 10},
    {"start": "16:30", "end": "17:15", "target_wins": 10},
    {"start": "19:30", "end": "19:58", "target_wins": 10},
]

PERSONAL_TARGET_MAP = {
    0: {"BIG": [6, 5], "SMALL": [4]},
    1: {"BIG": [9], "SMALL": [4, 0]},
    2: {"BIG": [6], "SMALL": [4]},
    3: {"BIG": [7], "SMALL": [4]},
    4: {"BIG": [8], "SMALL": [0]},
    5: {"BIG": [8], "SMALL": [0]},
    6: {"BIG": [9], "SMALL": [1]},
    7: {"BIG": [9], "SMALL": [3]},
    8: {"BIG": [6], "SMALL": [1]},
    9: {"BIG": [5], "SMALL": [4]},
}

RECOGNIZED_SEQUENCES = [
    ["S", "S", "B", "B", "B", "S", "B", "S", "B", "S"],
    ["B", "S", "B", "S", "B", "S", "B", "S", "B", "S", "S"],
    ["S", "S", "S", "S", "B", "S", "B", "B"],
    ["S", "S", "S", "B", "S", "S", "B", "B", "S", "B"],
    ["S", "S", "B", "S", "S", "B", "B", "S"],
    ["S", "B", "S", "S", "B", "B", "B"],
    ["B", "B", "B", "B", "S", "B", "S", "S", "B"],
    ["B", "B", "B", "S", "B", "S", "S"],
    ["B", "S", "B", "B", "S", "S", "S"],
    ["B", "B", "S", "S", "B", "S", "S", "B", "S"],
    ["S", "B", "B", "B", "S", "S", "B"],
    ["B", "B", "B", "B", "B", "B", "S", "B", "S", "S"],
    ["S", "B", "S", "B", "S", "B", "S", "B"],
    ["B", "S", "B", "S", "B", "S", "B", "S"],
    ["S", "S", "B", "B", "S", "S", "B", "B"],
    ["B", "B", "S", "S", "B", "B", "S", "S"],
]
# =================================================

# Flask health server for Render Free Web Service
flask_app = Flask(__name__)


@flask_app.route("/")
def health_check():
    return "VIPUL X TRADER VIP Bot is Running!", 200


def run_flask():
    port = int(os.getenv("PORT", "10000"))
    flask_app.run(host="0.0.0.0", port=port)


def default_state() -> dict:
    return {
        "active": False,
        "manual_override": False,
        "current_slot_index": None,
        "wins": 0,
        "losses": 0,
        "jackpots": 0,
        "consecutive_losses": 0,
        "target_wins": 10,
        "last_gm_date": None,
        "last_gn_date": None,
        "last_pre_alert_slot": None,
        "last_triggered_slot": None,
        "last_settled_issue": None,
        "current_prediction": None,
        "slots": [dict(s) for s in DEFAULT_SLOTS],
        "messages": {
            "good_morning": DEFAULT_GOOD_MORNING,
            "good_night": DEFAULT_GOOD_NIGHT,
            "prediction": DEFAULT_PREDICTION_TEMPLATE,
        },
        "pending_action": {},
    }


def load_state() -> dict:
    base = default_state()
    if not os.path.exists(STATE_FILE):
        save_state(base)
        return base
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            base.update(data)
            if not isinstance(base.get("messages"), dict):
                base["messages"] = default_state()["messages"]
            else:
                merged = default_state()["messages"]
                merged.update(base["messages"])
                base["messages"] = merged
            if not isinstance(base.get("slots"), list):
                base["slots"] = [dict(s) for s in DEFAULT_SLOTS]
            if not isinstance(base.get("pending_action"), dict):
                base["pending_action"] = {}
            return base
    except Exception as e:
        logger.error("Failed to load state: %s", e)
        return base


def save_state(state: dict) -> None:
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2, ensure_ascii=False)


def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS


def admin_panel_keyboard(state: dict) -> InlineKeyboardMarkup:
    if state.get("active"):
        mode = "MANUAL" if state.get("manual_override") else "SCHEDULED"
        status_label = f"🟢 Prediction: ON ({mode})"
    else:
        status_label = "🔴 Prediction: OFF (Auto Timing Ready)"

    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("▶️ Start Now Prediction", callback_data="act_start"),
            InlineKeyboardButton("⏹ Stop Current Prediction", callback_data="act_stop"),
        ],
        [
            InlineKeyboardButton("✏️ Edit Good Morning", callback_data="act_edit_gm"),
            InlineKeyboardButton("✏️ Edit Good Night", callback_data="act_edit_gn"),
        ],
        [
            InlineKeyboardButton("✏️ Edit Prediction Msg", callback_data="act_edit_pred"),
            InlineKeyboardButton("⏰ Timing Slots", callback_data="act_slots"),
        ],
        [
            InlineKeyboardButton("☀️ Send GM Now", callback_data="act_send_gm"),
            InlineKeyboardButton("🌙 Send GN Now", callback_data="act_send_gn"),
        ],
        [
            InlineKeyboardButton(status_label, callback_data="act_status"),
        ],
    ])


def pick_targets_for_bias(bias: str, last_num: int) -> list[int]:
    mapped = PERSONAL_TARGET_MAP.get(last_num)
    if mapped and mapped.get(bias):
        targets = mapped[bias]
        primary = targets[0]
        secondary = targets[1] if len(targets) > 1 else (7 if bias == "BIG" else 2)
        return [primary, secondary]
    return [7, 8] if bias == "BIG" else [2, 3]


def match_sequence_patterns(sizes: list[str]) -> str | None:
    current_strip = "".join("B" if s == "BIG" else "S" for s in reversed(sizes[:10]))
    for seq in RECOGNIZED_SEQUENCES:
        pat_str = "".join(seq)
        for length in range(6, 2, -1):
            sub = current_strip[-length:]
            if len(sub) < length:
                continue
            idx = pat_str.find(sub)
            if idx != -1 and idx + length < len(pat_str):
                return pat_str[idx + length]
    return None


def evaluate_prediction(draw_list: list[dict], consecutive_losses: int) -> dict:
    if not draw_list or len(draw_list) < 3:
        return {"bias": "BIG", "numbers": [6, 7], "reason": "NEURAL INITIALIZATION"}

    nums = [int(item["number"]) for item in draw_list]
    sizes = ["BIG" if n >= 5 else "SMALL" for n in nums]
    last_num = nums[0]
    last_side = sizes[0]

    if nums[0] == 5 and nums[1] == 5:
        return {"bias": "BIG", "numbers": [6, 7], "reason": "⚡ 5→5 REPEAT TRIGGER"}

    if nums[0] == 4 and nums[1] == 4:
        return {"bias": "SMALL", "numbers": [0, 1], "reason": "⚡ 4→4 REPEAT TRIGGER"}

    if nums[0] == 4 or nums[0] == 6:
        tg = pick_targets_for_bias("SMALL", last_num)
        return {"bias": "SMALL", "numbers": tg, "reason": "🔄 4/6 BRIDGE → STABILIZE SMALL"}

    if len(sizes) >= 3:
        if sizes[0] == "SMALL" and sizes[1] == "BIG" and sizes[2] == "BIG":
            tg = pick_targets_for_bias("BIG", last_num)
            return {"bias": "BIG", "numbers": tg, "reason": "🔥 BB→S HIGH-PRIORITY ALTERNATE"}
        if sizes[0] == "BIG" and sizes[1] == "SMALL" and sizes[2] == "SMALL":
            tg = pick_targets_for_bias("SMALL", last_num)
            return {"bias": "SMALL", "numbers": tg, "reason": "🔥 SS→B HIGH-PRIORITY ALTERNATE"}

    streak_count = 1
    for i in range(1, len(sizes)):
        if sizes[i] == sizes[0]:
            streak_count += 1
        else:
            break

    if last_side == "SMALL" and streak_count >= 7:
        tg = pick_targets_for_bias("BIG", last_num)
        return {"bias": "BIG", "numbers": tg, "reason": "🐉 7+ SMALL DRAGON BREAK"}

    if last_side == "BIG" and streak_count >= 6:
        tg = pick_targets_for_bias("SMALL", last_num)
        return {"bias": "SMALL", "numbers": tg, "reason": "🐉 6+ BIG DRAGON BREAK"}

    if streak_count == 3:
        opp = "SMALL" if last_side == "BIG" else "BIG"
        tg = pick_targets_for_bias(opp, last_num)
        return {"bias": opp, "numbers": tg, "reason": f"⚡ 3x {last_side} → REVERSAL PIVOT"}

    if streak_count >= 4:
        tg = pick_targets_for_bias(last_side, last_num)
        return {"bias": last_side, "numbers": tg, "reason": f"🐉 DRAGON STREAK {streak_count}x CONTINUITY"}

    matched_seq = match_sequence_patterns(sizes)
    if matched_seq:
        side = "BIG" if matched_seq == "B" else "SMALL"
        tg = pick_targets_for_bias(side, last_num)
        return {"bias": side, "numbers": tg, "reason": "📐 SEQUENCE RECEPTOR MATCH"}

    if consecutive_losses >= 2:
        inv = "SMALL" if last_side == "BIG" else "BIG"
        tg = pick_targets_for_bias(inv, last_num)
        return {"bias": inv, "numbers": tg, "reason": "🛡 2-LOSS OPPOSITE RECOVERY"}

    tg = pick_targets_for_bias(last_side, last_num)
    return {"bias": last_side, "numbers": tg, "reason": "NEURAL PATTERN ALIGNED"}


def get_telemetry_urls() -> list[str]:
    custom_urls = os.getenv("WINGO_API_URLS", "").strip()
    if custom_urls:
        parsed = [u.strip() for u in custom_urls.split(",") if u.strip()]
        if parsed:
            return parsed
    return list(DEFAULT_TELEMETRY_APIS)


async def fetch_draw_history() -> list[dict]:
    global _last_403_log_time
    ts_ms = int(datetime.now().timestamp() * 1000)
    urls = get_telemetry_urls()
    last_exc: Exception | None = None

    async with httpx.AsyncClient(
        headers=BROWSER_HEADERS,
        timeout=10.0,
        follow_redirects=True,
    ) as client:
        for base_url in urls:
            sep = "&" if "?" in base_url else "?"
            url = f"{base_url}{sep}t={ts_ms}"
            try:
                resp = await client.get(url)
                resp.raise_for_status()
                payload = resp.json()
                data = payload.get("data") or {}
                draw_list = data.get("list") or []
                if draw_list:
                    return draw_list
            except httpx.HTTPStatusError as exc:
                last_exc = exc
                status = exc.response.status_code
                now = time.monotonic()
                if status == 403 and now - _last_403_log_time < 30:
                    continue
                if status == 403:
                    _last_403_log_time = now
                logger.warning("Telemetry HTTP %s from %s", status, base_url)
            except Exception as exc:
                last_exc = exc
                logger.warning("Telemetry request error from %s: %s", base_url, exc)

    if last_exc:
        raise last_exc
    return []


async def safe_send_html(context: ContextTypes.DEFAULT_TYPE, text: str) -> None:
    try:
        await context.bot.send_message(chat_id=CHANNEL_ID, text=text, parse_mode="HTML")
    except Exception as e:
        logger.warning("HTML send failed, retrying plain text: %s", e)
        await context.bot.send_message(chat_id=CHANNEL_ID, text=text)


async def safe_send_sticker(context: ContextTypes.DEFAULT_TYPE, sticker_id: str | None) -> None:
    if not sticker_id or sticker_id.startswith("YOUR_"):
        return
    try:
        await context.bot.send_sticker(chat_id=CHANNEL_ID, sticker=sticker_id)
    except Exception as e:
        logger.warning("Failed to send sticker %s: %s", sticker_id, e)


async def send_pre_session_alert(
    context: ContextTypes.DEFAULT_TYPE, start_time_str: str, target_wins: int
) -> None:
    caption = (
        f"⏳ <b>SESSION STARTING SOON</b>\n\n"
        f"🏆 Channel: <b>𝐕𝐈𝐏𝐔𝐋 𝐗 𝐓𝐑𝐀𝐃𝐄𝐑 ᵛᶦᵖ</b>\n"
        f"⏰ Start Time: <b>{start_time_str} IST</b>\n"
        f"🎯 Target Wins: <b>{target_wins}</b>\n"
        f"⚡ Taiyar rahein, session turant start hoga!"
    )
    if PRE_SESSION_PHOTO and os.path.exists(PRE_SESSION_PHOTO):
        with open(PRE_SESSION_PHOTO, "rb") as photo_file:
            await context.bot.send_photo(
                chat_id=CHANNEL_ID, photo=photo_file, caption=caption, parse_mode="HTML"
            )
    elif PRE_SESSION_PHOTO:
        await context.bot.send_photo(
            chat_id=CHANNEL_ID, photo=PRE_SESSION_PHOTO, caption=caption, parse_mode="HTML"
        )
    else:
        await safe_send_html(context, caption)


async def send_outcome_sticker(
    context: ContextTypes.DEFAULT_TYPE, is_win: bool, total_wins: int
) -> None:
    sticker_id = WIN_MILESTONE_STICKERS.get(total_wins, WIN_STICKER_ID) if is_win else LOSS_STICKER_ID
    await safe_send_sticker(context, sticker_id)


def get_upcoming_slot_info(state: dict, current_idx: int | None = None) -> str:
    slots = state.get("slots") or []
    if not slots:
        return "Koi timing slot set nahi hai."

    now_hm = datetime.now(IST).strftime("%H:%M")
    sorted_slots = sorted(enumerate(slots), key=lambda item: item[1]["start"])
    for orig_idx, slot in sorted_slots:
        if slot["start"] > now_hm:
            return (
                f"Slot #{orig_idx + 1} ({slot['start']} - {slot['end']} IST, "
                f"Target: {slot['target_wins']} wins)"
            )

    first_idx, first_slot = sorted_slots[0]
    return (
        f"Kal Slot #{first_idx + 1} ({first_slot['start']} - {first_slot['end']} IST, "
        f"Target: {first_slot['target_wins']} wins)"
    )


async def stop_session(
    context: ContextTypes.DEFAULT_TYPE, reason: str = "TARGET HIT"
) -> bool:
    state = load_state()
    if not state.get("active"):
        return False

    wins = state["wins"]
    target = state["target_wins"]
    finished_slot_idx = state.get("current_slot_index")
    next_slot_summary = get_upcoming_slot_info(state, finished_slot_idx)

    state["active"] = False
    state["manual_override"] = False
    state["current_slot_index"] = None
    state["current_prediction"] = None
    save_state(state)

    msg = (
        f"🛑 <b>PREDICTION STOPPED — {reason}</b>\n\n"
        f"🏆 Channel: <b>𝐕𝐈𝐏𝐔𝐋 𝐗 𝐓𝐑𝐀𝐃𝐄𝐑 ᵛᶦᵖ</b>\n"
        f"✅ Total Wins: <b>{wins}/{target}</b>\n"
        f"⏰ Next Scheduled Timing: <b>{next_slot_summary}</b>"
    )
    await safe_send_html(context, msg)
    await safe_send_sticker(context, SESSION_CLOSE_STICKER_ID)
    return True


async def post_prediction_for_issue(
    context: ContextTypes.DEFAULT_TYPE, issue_no: str, draw_list: list[dict]
) -> None:
    state = load_state()
    if not state["active"]:
        return

    if state["wins"] >= state["target_wins"]:
        await stop_session(context, reason="TARGET HIT")
        return

    eval_res = evaluate_prediction(draw_list, state.get("consecutive_losses", 0))
    pred = {
        "issue": issue_no,
        "bias": eval_res["bias"],
        "numbers": eval_res["numbers"],
        "reason": eval_res["reason"],
    }
    state["current_prediction"] = pred
    save_state(state)

    period_last_3 = str(issue_no)[-3:]
    prediction_text = pred["bias"]
    template = state["messages"].get("prediction") or DEFAULT_PREDICTION_TEMPLATE

    try:
        msg = template.format(
            period=issue_no,
            period_last_3=period_last_3,
            prediction=prediction_text,
            numbers=" , ".join(str(n) for n in pred["numbers"]),
            wins=state["wins"],
            target_wins=state["target_wins"],
        )
    except Exception:
        msg = DEFAULT_PREDICTION_TEMPLATE.format(
            period_last_3=period_last_3,
            prediction=prediction_text,
        )

    await safe_send_html(context, msg)


async def start_session(
    context: ContextTypes.DEFAULT_TYPE,
    target_wins: int = 10,
    slot_label: str = "START NOW PREDICTION",
    slot_index: int | None = None,
    send_pre_alert_first: bool = True,
    manual_override: bool = False,
) -> None:
    if send_pre_alert_first:
        now_hm = datetime.now(IST).strftime("%H:%M")
        await send_pre_session_alert(context, now_hm, target_wins)

    state = load_state()
    state["active"] = True
    state["manual_override"] = manual_override
    state["current_slot_index"] = slot_index
    state["wins"] = 0
    state["losses"] = 0
    state["jackpots"] = 0
    state["consecutive_losses"] = 0
    state["target_wins"] = target_wins
    state["current_prediction"] = None
    save_state(state)

    now_ist = datetime.now(IST).strftime("%I:%M %p IST")
    msg = (
        f"🚀 <b>PREDICTION SESSION STARTED ({slot_label})</b>\n\n"
        f"🏆 Channel: <b>𝐕𝐈𝐏𝐔𝐋 𝐗 𝐓𝐑𝐀𝐃𝐄𝐑 ᵛᶦᵖ</b>\n"
        f"⏰ Time: <b>{now_ist}</b>\n"
        f"🎯 Target Wins: <b>{target_wins}</b>\n"
        f"⚡ Live WinGo_1M engine active hai."
    )
    await safe_send_html(context, msg)
    await safe_send_sticker(context, SESSION_START_STICKER_ID)

    try:
        draw_list = await fetch_draw_history()
        if draw_list:
            latest_issue = str(draw_list[0]["issueNumber"])
            next_issue = str(int(latest_issue) + 1)
            await post_prediction_for_issue(context, next_issue, draw_list)
    except Exception as e:
        logger.error("Initial prediction fetch failed: %s", e)


async def telemetry_loop(context: ContextTypes.DEFAULT_TYPE) -> None:
    now_dt = datetime.now(IST)
    current_hm = now_dt.strftime("%H:%M")
    today_str = now_dt.strftime("%Y-%m-%d")

    state = load_state()

    if current_hm == "06:00" and state.get("last_gm_date") != today_str:
        state["last_gm_date"] = today_str
        save_state(state)
        await safe_send_html(context, state["messages"]["good_morning"])

    if current_hm == "20:00" and state.get("last_gn_date") != today_str:
        state["last_gn_date"] = today_str
        save_state(state)
        await safe_send_html(context, state["messages"]["good_night"])

    slots = state.get("slots") or []
    for idx, slot in enumerate(slots):
        start_dt = datetime.strptime(f"{today_str} {slot['start']}", "%Y-%m-%d %H:%M").replace(tzinfo=IST)
        pre_dt = start_dt - timedelta(minutes=PRE_SESSION_LEAD_MINUTES)
        pre_hm = pre_dt.strftime("%H:%M")
        pre_key = f"{today_str}_{idx}_{slot['start']}_PRE"

        # Pre-session alert sirf tab bhejein jab koi manual session already active na ho
        if (
            not state.get("active")
            and current_hm == pre_hm
            and state.get("last_pre_alert_slot") != pre_key
        ):
            state["last_pre_alert_slot"] = pre_key
            save_state(state)
            await send_pre_session_alert(context, slot["start"], slot["target_wins"])

        # Scheduled timing tabhi trigger hoga jab current prediction band (active == False) ho
        slot_key = f"{today_str}_{idx}_{slot['start']}"
        if (
            not state.get("active")
            and current_hm == slot["start"]
            and state.get("last_triggered_slot") != slot_key
        ):
            state["last_triggered_slot"] = slot_key
            save_state(state)
            await start_session(
                context,
                target_wins=int(slot["target_wins"]),
                slot_label=f"SLOT #{idx + 1} ({slot['start']})",
                slot_index=idx,
                send_pre_alert_first=False,
                manual_override=False,
            )
            return

        # Scheduled end time par sirf usi scheduled slot ko band karein (manual session ko nahi)
        if (
            current_hm == slot["end"]
            and state.get("active")
            and not state.get("manual_override")
            and state.get("current_slot_index") == idx
        ):
            await stop_session(context, reason="SCHEDULE TIME COMPLETED")
            return

    state = load_state()
    if not state.get("active"):
        return

    try:
        draw_list = await fetch_draw_history()
    except Exception as e:
        logger.warning("Telemetry poll error: %s", e)
        return

    if not draw_list:
        return

    latest = draw_list[0]
    settled_issue = str(latest["issueNumber"])
    actual_num = int(latest["number"])
    actual_side = "BIG" if actual_num >= 5 else "SMALL"
    next_issue = str(int(settled_issue) + 1)

    pred = state.get("current_prediction")

    if pred and str(pred.get("issue")) == settled_issue and state.get("last_settled_issue") != settled_issue:
        state["last_settled_issue"] = settled_issue
        is_jackpot = actual_num in pred.get("numbers", [])
        is_win = is_jackpot or (pred.get("bias") == actual_side)

        if is_jackpot:
            outcome = "JACKPOT 🎯"
            state["jackpots"] += 1
            state["wins"] += 1
            state["consecutive_losses"] = 0
        elif is_win:
            outcome = "WIN 🏆"
            state["wins"] += 1
            state["consecutive_losses"] = 0
        else:
            outcome = "LOSS 💀"
            state["losses"] += 1
            state["consecutive_losses"] += 1

        current_wins_count = state["wins"]
        state["current_prediction"] = None
        save_state(state)

        res_msg = (
            f"📌 <b>RESULT — PERIOD {settled_issue[-3:]}</b>\n"
            f"🎲 Number: <b>{actual_num} ({actual_side})</b>\n"
            f"📣 Status: <b>{outcome}</b>\n"
            f"✅ Wins: <b>{state['wins']}/{state['target_wins']}</b>"
        )
        await safe_send_html(context, res_msg)
        await send_outcome_sticker(context, is_win=is_win, total_wins=current_wins_count)

        if state["wins"] >= state["target_wins"]:
            await stop_session(context, reason="TARGET HIT")
            return

    state = load_state()
    if state.get("active") and (
        not state.get("current_prediction") or str(state["current_prediction"].get("issue")) != next_issue
    ):
        await post_prediction_for_issue(context, next_issue, draw_list)


# ================= PANEL & CALLBACK HANDLERS =================
async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_user or not update.message:
        return
    if is_admin(update.effective_user.id):
        await cmd_panel(update, context)
    else:
        await update.message.reply_text("Welcome to 𝐕𝐈𝐏𝐔𝐋 𝐗 𝐓𝐑𝐀𝐃𝐄𝐑 ᵛᶦᵖ Official Bot!")


async def cmd_panel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_user or not is_admin(update.effective_user.id) or not update.message:
        return
    state = load_state()
    await update.message.reply_text(
        "🎛️ <b>𝐕𝐈𝐏𝐔𝐋 𝐗 𝐓𝐑𝐀𝐃𝐄𝐑 ᵛᶦᵖ — LIVE CONTROL PANEL</b>\n\n"
        "• <b>▶️ Start Now Prediction:</b> Turant prediction start karein\n"
        "• <b>⏹ Stop Current Prediction:</b> Chal rahi prediction band karein (phir scheduled timing ke hisaab se chalegi)",
        reply_markup=admin_panel_keyboard(state),
        parse_mode="HTML",
    )


async def on_panel_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not query or not query.from_user or not is_admin(query.from_user.id):
        return
    await query.answer()

    uid_str = str(query.from_user.id)
    state = load_state()
    data = query.data or ""

    if data == "act_edit_gm":
        state["pending_action"][uid_str] = "edit_gm"
        save_state(state)
        await query.message.reply_text(
            "✏️ <b>Good Morning Editor:</b>\n"
            "Ab apna naya Good Morning message bhejein (Telegram Premium emojis bhi use kar sakte hain).\n\n"
            "<b>Current GM:</b>\n" + state["messages"]["good_morning"],
            parse_mode="HTML",
        )

    elif data == "act_edit_gn":
        state["pending_action"][uid_str] = "edit_gn"
        save_state(state)
        await query.message.reply_text(
            "✏️ <b>Good Night Editor:</b>\n"
            "Ab apna naya Good Night message bhejein (Telegram Premium emojis bhi use kar sakte hain).\n\n"
            "<b>Current GN:</b>\n" + state["messages"]["good_night"],
            parse_mode="HTML",
        )

    elif data == "act_edit_pred":
        state["pending_action"][uid_str] = "edit_pred"
        save_state(state)
        await query.message.reply_text(
            "✏️ <b>Prediction Format Editor:</b>\n"
            "Apna naya Prediction message bhejein. Tags use kar sakte hain:\n"
            "<code>{period_last_3}</code>, <code>{prediction}</code>, <code>{period}</code>, <code>{wins}</code>, <code>{target_wins}</code>",
            parse_mode="HTML",
        )

    elif data == "act_slots":
        slots = state.get("slots") or []
        lines = ["⏰ <b>Current Timing Slots (IST):</b>"]
        for i, s in enumerate(slots, start=1):
            lines.append(f"{i}. <code>{s['start']}</code> - <code>{s['end']}</code> (Target: {s['target_wins']})")
        lines.append("\nNaya slot add karne ke liye bhejein:\n<code>HH:MM HH:MM TARGET</code> (jaise <code>21:00 21:45 10</code>)\nSlot delete karne ke liye: <code>DEL 1</code>")
        state["pending_action"][uid_str] = "add_slot"
        save_state(state)
        await query.message.reply_text("\n".join(lines), parse_mode="HTML")

    elif data == "act_send_gm":
        await safe_send_html(context, state["messages"]["good_morning"])
        await query.message.reply_text("✅ Good Morning channel par bhej diya gaya.")

    elif data == "act_send_gn":
        await safe_send_html(context, state["messages"]["good_night"])
        await query.message.reply_text("✅ Good Night channel par bhej diya gaya.")

    elif data == "act_start":
        if state.get("active"):
            await query.message.reply_text(
                "⚠️ Prediction pehle se chal rahi hai! Pehle <b>⏹ Stop Current Prediction</b> dabayein.",
                reply_markup=admin_panel_keyboard(state),
                parse_mode="HTML",
            )
            return
        await start_session(
            context,
            target_wins=state.get("target_wins", 10),
            slot_label="START NOW PREDICTION",
            slot_index=None,
            send_pre_alert_first=False,
            manual_override=True,
        )
        updated_state = load_state()
        await query.message.reply_text(
            "✅ <b>Start Now Prediction</b> chalu ho gaya hai! Channel par signals bheje ja rahe hain.",
            reply_markup=admin_panel_keyboard(updated_state),
            parse_mode="HTML",
        )

    elif data == "act_stop":
        stopped = await stop_session(context, reason="STOPPED BY ADMIN")
        updated_state = load_state()
        next_slot_msg = get_upcoming_slot_info(updated_state)
        if stopped:
            await query.message.reply_text(
                f"🛑 <b>Current Prediction band kar di gayi hai.</b>\n"
                f"⏰ Ab aage scheduled timing ke hisaab se chalegi:\n<b>{next_slot_msg}</b>",
                reply_markup=admin_panel_keyboard(updated_state),
                parse_mode="HTML",
            )
        else:
            await query.message.reply_text(
                f"ℹ️ Abhi koi prediction active nahi hai.\n"
                f"⏰ Agla scheduled slot: <b>{next_slot_msg}</b>",
                reply_markup=admin_panel_keyboard(updated_state),
                parse_mode="HTML",
            )

    elif data == "act_status":
        now_ist = datetime.now(IST).strftime("%I:%M:%S %p IST")
        mode_text = "Manual (Start Now)" if state.get("manual_override") else "Scheduled Timing"
        await query.message.reply_text(
            f"📊 <b>Status</b>\n"
            f"• Active: <code>{state['active']}</code> ({mode_text if state['active'] else 'Idle'})\n"
            f"• Wins: <code>{state['wins']}/{state['target_wins']}</code>\n"
            f"• Next Scheduled Slot: <code>{get_upcoming_slot_info(state, state.get('current_slot_index'))}</code>\n"
            f"• IST: <code>{now_ist}</code>",
            reply_markup=admin_panel_keyboard(state),
            parse_mode="HTML",
        )


async def handle_admin_input(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_user or not is_admin(update.effective_user.id) or not update.message:
        return

    if update.message.sticker:
        fid = update.message.sticker.file_id
        await update.message.reply_text(f"Sticker file_id:\n<code>{fid}</code>", parse_mode="HTML")
        return

    if not update.message.text:
        return

    uid_str = str(update.effective_user.id)
    state = load_state()
    pending = state.get("pending_action", {}).get(uid_str)

    if not pending:
        return

    text_val = update.message.text.strip()
    html_val = update.message.text_html or update.message.text

    if pending == "edit_gm":
        state["messages"]["good_morning"] = html_val
        del state["pending_action"][uid_str]
        save_state(state)
        await update.message.reply_text(
            "✅ <b>Good Morning message update ho gaya!</b>\nAb agla GM isi text aur emojis ke saath jayega.",
            reply_markup=admin_panel_keyboard(state),
            parse_mode="HTML",
        )

    elif pending == "edit_gn":
        state["messages"]["good_night"] = html_val
        del state["pending_action"][uid_str]
        save_state(state)
        await update.message.reply_text(
            "✅ <b>Good Night message update ho gaya!</b>\nAb agla GN isi text aur emojis ke saath jayega.",
            reply_markup=admin_panel_keyboard(state),
            parse_mode="HTML",
        )

    elif pending == "edit_pred":
        state["messages"]["prediction"] = html_val
        del state["pending_action"][uid_str]
        save_state(state)
        await update.message.reply_text(
            "✅ <b>Prediction message format update ho gaya!</b>",
            reply_markup=admin_panel_keyboard(state),
            parse_mode="HTML",
        )

    elif pending == "add_slot":
        parts = text_val.split()
        if len(parts) == 2 and parts[0].upper() == "DEL":
            try:
                del_idx = int(parts[1]) - 1
                if 0 <= del_idx < len(state["slots"]):
                    removed = state["slots"].pop(del_idx)
                    del state["pending_action"][uid_str]
                    save_state(state)
                    await update.message.reply_text(
                        f"🗑️ Slot deleted: <code>{removed['start']} - {removed['end']}</code>",
                        reply_markup=admin_panel_keyboard(state),
                        parse_mode="HTML",
                    )
                    return
            except ValueError:
                pass
            await update.message.reply_text("Valid slot number dein (e.g. <code>DEL 1</code>).", parse_mode="HTML")
            return

        if len(parts) < 2:
            await update.message.reply_text("Format: <code>HH:MM HH:MM TARGET</code> (e.g. <code>21:00 21:45 10</code>)", parse_mode="HTML")
            return
        start_hm, end_hm = parts[0], parts[1]
        target = int(parts[2]) if len(parts) >= 3 else 10
        try:
            datetime.strptime(start_hm, "%H:%M")
            datetime.strptime(end_hm, "%H:%M")
        except ValueError:
            await update.message.reply_text("Time 24-hour HH:MM mein dein (e.g. <code>08:00 08:45 10</code>).", parse_mode="HTML")
            return

        state["slots"].append({"start": start_hm, "end": end_hm, "target_wins": max(1, target)})
        state["slots"].sort(key=lambda x: x["start"])
        del state["pending_action"][uid_str]
        save_state(state)
        await update.message.reply_text(
            f"✅ Naya slot add ho gaya: <code>{start_hm} - {end_hm}</code> (Target: <b>{target}</b>)",
            reply_markup=admin_panel_keyboard(state),
            parse_mode="HTML",
        )


def main() -> None:
    if BOT_TOKEN == "YOUR_TELEGRAM_BOT_TOKEN":
        raise RuntimeError("Please set BOT_TOKEN before running the bot.")

    # Start Flask health server in background thread for Render
    threading.Thread(target=run_flask, daemon=True).start()

    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("panel", cmd_panel))
    app.add_handler(CallbackQueryHandler(on_panel_callback))
    app.add_handler(MessageHandler(filters.Sticker.ALL, handle_admin_input))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_admin_input))

    if app.job_queue:
        app.job_queue.run_repeating(telemetry_loop, interval=5, first=2)

    logger.info("VIPUL X TRADER VIP button-controlled bot running...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
