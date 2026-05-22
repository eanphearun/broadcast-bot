import os
import time
import json
import requests
from flask import Flask, request
import gspread
from oauth2client.service_account import ServiceAccountCredentials

TOKEN = os.environ.get("BOT_TOKEN")
OWNER_ID = int(os.environ.get("OWNER_ID", 0))
GSPREAD_CREDENTIALS_JSON = os.environ.get("GSPREAD_CREDENTIALS_JSON")
SHEET_NAME = os.environ.get("SHEET_NAME", "Bird Nest Leads")

app = Flask(__name__)

def get_sheet():
    scope = ['https://spreadsheets.google.com/feeds', 'https://www.googleapis.com/auth/drive']
    creds_dict = json.loads(GSPREAD_CREDENTIALS_JSON)
    creds = ServiceAccountCredentials.from_json_keyfile_dict(creds_dict, scope)
    client = gspread.authorize(creds)
    return client.open(SHEET_NAME).sheet1

def send_message(chat_id, text, reply_markup=None, parse_mode="Markdown"):
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    payload = {"chat_id": chat_id, "text": text}
    if reply_markup:
        payload["reply_markup"] = reply_markup
    if parse_mode:
        payload["parse_mode"] = parse_mode
    return requests.post(url, json=payload, timeout=10).json()

def get_all_chat_ids():
    sheet = get_sheet()
    records = sheet.get_all_values()
    ids = set()
    for row in records[1:]:   # skip header
        if len(row) > 7 and row[7].isdigit():
            ids.add(int(row[7]))
    return list(ids)

@app.route('/webhook', methods=['POST'])
def webhook():
    data = request.get_json()
    msg = data.get("message", {})
    if not msg:
        return 'ok', 200

    chat_id = msg.get("chat", {}).get("id")
    text = msg.get("text", "").strip()

    if chat_id != OWNER_ID:
        send_message(chat_id, "This bot is private. Only the owner can use it.")
        return 'ok', 200

    # --- /broadcast <message> ---
    if text.startswith("/broadcast"):
        parts = text.split(" ", 1)
        if len(parts) < 2:
            send_message(chat_id, "Usage: `/broadcast <message>`", parse_mode="Markdown")
            return 'ok', 200

        message_text = parts[1]
        user_ids = get_all_chat_ids()
        if not user_ids:
            send_message(chat_id, "No leads found in the sheet.")
            return 'ok', 200

        send_message(chat_id, f"Starting broadcast to {len(user_ids)} users...")
        success, failed = 0, 0
        for uid in user_ids:
            try:
                res = send_message(uid, message_text)
                if res.get("ok"):
                    success += 1
                else:
                    failed += 1
            except:
                failed += 1
            time.sleep(0.05)   # ~20 messages/second, safe for Telegram limits

        send_message(chat_id, f"Broadcast finished: {success} sent, {failed} failed.")
        return 'ok', 200

    # --- /list ---
    if text == "/list":
        user_ids = get_all_chat_ids()
        send_message(chat_id, f"Total leads: {len(user_ids)}")
        return 'ok', 200

    # --- /help ---
    if text == "/help":
        send_message(chat_id,
            "Commands:\n"
            "/broadcast <message> – send to all leads\n"
            "/list – show lead count\n"
            "/help – this message"
        )
        return 'ok', 200

    return 'ok', 200

@app.route('/')
def home():
    return 'Broadcast Bot is running'