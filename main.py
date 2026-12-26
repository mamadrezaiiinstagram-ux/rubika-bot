import requests
import time
import json
import os

TOKEN = os.getenv("TOKEN", "DDFDFC0WJJLTQRNPXQGIZPIPTLBGIZVTSRFQXBWULYPVVJQNPJXMVXDCKQNGCOWD")
OWNER_ID = os.getenv("OWNER_ID", "u0Kcn5U0b30c747f72d4adcf96bc3ea9")

BASE_URL = f"https://botapi.rubika.ir/v3/{TOKEN}"
DATA_FILE = "bot_data.json"
OFFSET_FILE = "offset.txt"

def load_data():
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except:
        return {"groups": {}, "active_group": None}

def save_data(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def load_offset():
    try:
        with open(OFFSET_FILE, "r") as f:
            val = f.read().strip()
            return val if val else None
    except:
        return None

def save_offset(offset):
    if offset:
        with open(OFFSET_FILE, "w") as f:
            f.write(str(offset))

def call_api(method, payload=None):
    url = f"{BASE_URL}/{method}"
    try:
        response = requests.post(url, json=payload or {}, timeout=20)
        return response.json()
    except Exception as e:
        print("خطای شبکه:", e)
        return None

def send_message(chat_id, text):
    return call_api("sendMessage", {
        "chat_id": str(chat_id),
        "text": str(text)
    })

def get_updates(offset_id=None):
    payload = {"limit": 50}
    if offset_id:
        payload["offset_id"] = offset_id
    return call_api("getUpdates", payload)

def get_username(chat_id):
    try:
        res = call_api("getChat", {"chat_id": str(chat_id)})
        if res and res.get("status") == "OK":
            data = res.get("data", {})
            username = None
            if isinstance(data, dict):
                username = data.get("username")
                if not username and "chat" in data:
                    username = data["chat"].get("username")
                if not username and "user" in data:
                    username = data["user"].get("username")
            if username:
                return f"@{username}" if not str(username).startswith("@") else username
    except:
        pass
    return None

def is_owner(sender_id, chat_id):
    return str(sender_id) == str(OWNER_ID) or str(chat_id) == str(OWNER_ID)

def main():
    print("ربات با موفقیت شروع شد...")
    data = load_data()
    offset_id = load_offset()
    processed = set()

    OWNER_CHAT = None
    current_reply = None

    while True:
        try:
            result = get_updates(offset_id)

            if not result:
                time.sleep(2)
                continue

            if result.get("status") != "OK":
                time.sleep(3)
                continue

            api_data = result.get("data", {})
            updates = api_data.get("updates", [])
            next_offset = api_data.get("next_offset_id")

            if next_offset:
                offset_id = next_offset
                save_offset(offset_id)

            if not updates:
                time.sleep(1.5)
                continue

            for update in updates:
                message = update.get("new_message")
                if not message:
                    continue

                chat_id = update.get("chat_id")
                sender_id = message.get("sender_id")
                text = (message.get("text") or "").strip()
                msg_id = str(message.get("message_id", ""))

                unique_key = f"{chat_id}_{msg_id}"
                if unique_key in processed:
                    continue
                processed.add(unique_key)

                if len(processed) > 400:
                    processed.clear()

                if not text:
                    continue

                print(f"پیام جدید: {text[:60]}")

                if chat_id and str(chat_id).lower().startswith("g"):
                    if chat_id not in data["groups"]:
                        data["groups"][chat_id] = f"گروه {str(chat_id)[-8:]}"
                        save_data(data)

                if is_owner(sender_id, chat_id):
                    OWNER_CHAT = chat_id

                    if text in ["/start", "/help", "راهنما"]:
                        help_text = """راهنمای ربات:

/list → لیست گروه‌ها
/set آیدی_گروه → تنظیم گروه فعال
/active → نمایش گروه فعال
/clear → پاک کردن گروه فعال
/send آیدی_گروه متن → ارسال مستقیم
/cancel → لغو هدف جواب فعلی

نکته:
وقتی کاربر پیام بده، فقط جوابت رو بنویس و بفرست."""
                        send_message(chat_id, help_text)

                    elif text == "/list":
                        if not data["groups"]:
                            send_message(chat_id, "هنوز گروهی ثبت نشده")
                        else:
                            msg = "لیست گروه‌ها:\n\n"
                            for gid, name in data["groups"].items():
                                mark = " ✅" if gid == data.get("active_group") else ""
                                msg += f"`{gid}`{mark}\n{name}\n\n"
                            send_message(chat_id, msg)

                    elif text.startswith("/set "):
                        group_id = text.split(" ", 1)[1].strip()
                        data["active_group"] = group_id
                        data["groups"][group_id] = data["groups"].get(group_id, "گروه")
                        save_data(data)
                        send_message(chat_id, f"گروه فعال تنظیم شد:\n`{group_id}`")

                    elif text == "/active":
                        active = data.get("active_group")
                        if active:
                            send_message(chat_id, f"گروه فعال:\n`{active}`")
                        else:
                            send_message(chat_id, "گروه فعالی تنظیم نشده")

                    elif text == "/clear":
                        data["active_group"] = None
                        save_data(data)
                        send_message(chat_id, "گروه فعال پاک شد")

                    elif text == "/cancel":
                        current_reply = None
                        send_message(chat_id, "هدف جواب لغو شد")

                    elif text.startswith("/send "):
                        parts = text.split(" ", 2)
                        if len(parts) < 3:
                            send_message(chat_id, "فرمت درست:\n/send آیدی_گروه متن پیام")
                        else:
                            res = send_message(parts[1], parts[2])
                            if res and res.get("status") == "OK":
                                send_message(chat_id, "✅ ارسال شد")
                            else:
                                send_message(chat_id, f"❌ خطا در ارسال\n{res}")

                    else:
                        if current_reply:
                            res = send_message(current_reply, text)
                            if res and res.get("status") == "OK":
                                send_message(chat_id, "✅ جواب ارسال شد")
                            else:
                                send_message(chat_id, f"❌ خطا در ارسال جواب\n{res}")
                        elif data.get("active_group"):
                            res = send_message(data["active_group"], text)
                            if res and res.get("status") == "OK":
                                send_message(chat_id, "✅ به گروه فعال ارسال شد")
                            else:
                                send_message(chat_id, f"❌ خطا در ارسال به گروه\n{res}")
                        else:
                            send_message(chat_id, "نه هدف جوابی هست و نه گروه فعالی تنظیم شده")

                else:
                    current_reply = chat_id
                    username = get_username(chat_id) or get_username(sender_id)
                    username_text = username if username else "ندارد"

                    if OWNER_CHAT:
                        notify = f"""پیام جدید از کاربر:

یوزرنیم: {username_text}
آیدی روبیکا: `{sender_id}`

متن پیام:
{text}

────────────
فقط جوابت رو بنویس و بفرست.
برای لغو: /cancel"""
                        send_message(OWNER_CHAT, notify)
                    else:
                        print("مالک هنوز پیامی ارسال نکرده")

            time.sleep(1.2)

        except KeyboardInterrupt:
            print("\nربات متوقف شد.")
            break
        except Exception as e:
            print("خطای کلی:", e)
            time.sleep(3)

if __name__ == "__main__":
    main()
