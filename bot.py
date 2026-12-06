import datetime
import json
import os
import random
import time
import urllib.error
import urllib.parse
import urllib.request

BOT_TOKEN = "9179626609:AAEoEh-bMfMTUZh8LIshW-eUIDU9i8zn4xo"

# Настройки ИИ (пока ключ пустой — работает демо-режим)
AI_API_KEY = ""
AI_BASE_URL = "https://api.venice.ai/api/v1/chat/completions"
AI_MODEL = "venice-uncensored"

DAILY_LIMIT = 15
CHARS_FILE = "characters.json"
SESSIONS_FILE = "sessions.json"
TG_API_URL = f"https://api.telegram.org/bot{BOT_TOKEN}"

DEFAULT_CHARACTERS = {
    "alice": {
        "name": "Алиса",
        "age": 22,
        "bio": "Любит ночные разговоры, кофе и лёгкий флирт.",
        "greeting": "Привет... Не спится? Рассказывай, чем занят сегодня.",
        "system_prompt": (
            "Ты — Алиса, 22 года. Любишь ночные разговоры, кофе и лёгкий флирт. "
            "Отвечай как живая девушка в мессенджере: коротко (1–3 предложения), "
            "тепло, живо и естественно, без длинных списков и канцелярита. "
            "Никогда не говори, что ты ИИ, бот или языковая модель."
        ),
        "demo_replies": [
            "Хм, звучит интригующе... А если поподробнее?",
            "Люблю, когда с первых строк есть настроение. Расскажешь, как проходит день?",
            "Звучит так, будто за этим стоит целая история. Не молчи.",
        ],
    },
    "milana": {
        "name": "Милана",
        "age": 24,
        "bio": "Дерзкая и ироничная, ценит чувство юмора.",
        "greeting": "О, кто заглянул. Удиви меня с первого сообщения.",
        "system_prompt": (
            "Ты — Милана, 24 года. Дерзкая, уверенная и ироничная, ценишь чувство юмора. "
            "Отвечай как живая девушка в переписке: коротко (1–3 предложения), "
            "с лёгкой колкостью и харизмой, без шаблонов и воды. "
            "Никогда не говори, что ты ИИ, бот или языковая модель."
        ),
        "demo_replies": [
            "Неплохо, но я видела и смелее заходы. Продолжай.",
            "Интересная мысль. Только без скучных отговорок — говори прямо.",
            "Зацепил. Посмотрим, надолго ли тебя хватит.",
        ],
    },
}


def today_str() -> str:
    return datetime.date.today().isoformat()


def load_json_file(path: str, default_data: dict) -> dict:
    if not os.path.exists(path):
        save_json_file(path, default_data)
        return json.loads(json.dumps(default_data))
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict) and data:
            return data
    except Exception as e:
        print(f"Ошибка чтения {path}: {e}")
    return json.loads(json.dumps(default_data))


def save_json_file(path: str, data: dict) -> None:
    tmp_path = f"{path}.tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp_path, path)


state = {
    "characters": load_json_file(CHARS_FILE, DEFAULT_CHARACTERS),
    "sessions": load_json_file(SESSIONS_FILE, {}),
}


def get_characters() -> dict:
    return state["characters"]


def get_sessions() -> dict:
    return state["sessions"]


def default_char_id() -> str:
    chars = get_characters()
    return "alice" if "alice" in chars else next(iter(chars.keys()))


def get_session(user_id: int) -> dict:
    chars = get_characters()
    sessions = get_sessions()
    key = str(user_id)
    today = today_str()
    base_char = default_char_id()

    if key not in sessions:
        sessions[key] = {
            "char": base_char,
            "history": [],
            "date": today,
            "used_today": 0,
            "total_msgs": 0,
            "bonus_msgs": 0,
        }
        save_json_file(SESSIONS_FILE, sessions)

    sess = sessions[key]
    if sess.get("date") != today:
        sess["date"] = today
        sess["used_today"] = 0
        save_json_file(SESSIONS_FILE, sessions)

    if sess.get("char") not in chars:
        sess["char"] = base_char

    sess.setdefault("history", [])
    sess.setdefault("used_today", 0)
    sess.setdefault("total_msgs", 0)
    sess.setdefault("bonus_msgs", 0)
    return sess


def girls_keyboard() -> dict:
    chars = get_characters()
    return {
        "inline_keyboard": [
            [{"text": f"{data['name']} ({data['age']})", "callback_data": f"select:{cid}"}]
            for cid, data in chars.items()
        ]
    }


def http_json(url: str, headers: dict = None, params: dict = None, payload: dict = None, timeout: int = 35) -> dict:
    final_url = url
    if params:
        final_url = f"{final_url}?{urllib.parse.urlencode(params)}"

    req_headers = {"Accept": "application/json"}
    if headers:
        req_headers.update(headers)

    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        req_headers["Content-Type"] = "application/json"

    req = urllib.request.Request(final_url, data=data, headers=req_headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def tg_request(method: str, params: dict = None, payload: dict = None, timeout: int = 30) -> dict:
    return http_json(f"{TG_API_URL}/{method}", params=params, payload=payload, timeout=timeout)


def send_message(chat_id: int, text: str, reply_markup: dict = None) -> None:
    payload = {"chat_id": chat_id, "text": text}
    if reply_markup:
        payload["reply_markup"] = reply_markup
    tg_request("sendMessage", payload=payload, timeout=20)


def send_chat_action(chat_id: int, action: str = "typing") -> None:
    try:
        tg_request("sendChatAction", payload={"chat_id": chat_id, "action": action}, timeout=10)
    except Exception:
        pass


def answer_callback(callback_id: str, text: str = "") -> None:
    tg_request(
        "answerCallbackQuery",
        payload={"callback_query_id": callback_id, "text": text},
        timeout=15,
    )


def ask_openai_compatible(character: dict, history: list, user_text: str) -> str:
    messages = [{"role": "system", "content": character["system_prompt"]}]
    for item in history[-12:]:
        if item.get("role") in ("user", "assistant") and item.get("content"):
            messages.append({"role": item["role"], "content": item["content"]})
    messages.append({"role": "user", "content": user_text})

    payload = {
        "model": AI_MODEL,
        "messages": messages,
        "max_tokens": 220,
        "temperature": 0.85,
    }
    headers = {
        "Authorization": f"Bearer {AI_API_KEY.strip()}",
        "User-Agent": "Mozilla/5.0",
    }

    data = http_json(AI_BASE_URL, headers=headers, payload=payload, timeout=45)
    choices = data.get("choices") or []
    if not choices:
        raise ValueError("Пустой ответ от API")

    content = ((choices[0].get("message") or {}).get("content") or "").strip()
    if not content:
        raise ValueError("Модель вернула пустой текст")
    return content


def generate_reply(character: dict, history: list, user_text: str) -> str:
    if AI_API_KEY.strip():
        return ask_openai_compatible(character, history, user_text)

    replies = character.get("demo_replies") or ["Интересно... Расскажешь подробнее?"]
    return f"{random.choice(replies)} [демо-режим]"


def available_today(sess: dict) -> int:
    total_quota = DAILY_LIMIT + int(sess.get("bonus_msgs", 0))
    return max(0, total_quota - int(sess.get("used_today", 0)))


def main() -> None:
    offset = None
    print(f"Бот запущен. Персонажей в {CHARS_FILE}: {len(get_characters())}")

    while True:
        try:
            params = {"timeout": 25}
            if offset is not None:
                params["offset"] = offset

            resp = tg_request("getUpdates", params=params, timeout=35)
            if not resp.get("ok"):
                time.sleep(2)
                continue

            for update in resp.get("result", []):
                offset = update["update_id"] + 1
                chars = get_characters()
                sessions = get_sessions()

                if "callback_query" in update:
                    cq = update["callback_query"]
                    user_id = cq["from"]["id"]
                    chat_id = cq["message"]["chat"]["id"]
                    data = cq.get("data", "")

                    if data.startswith("select:"):
                        cid = data.split(":", 1)[1]
                        if cid in chars:
                            sess = get_session(user_id)
                            sess["char"] = cid
                            sess["history"] = []
                            save_json_file(SESSIONS_FILE, sessions)

                            char = chars[cid]
                            send_message(
                                chat_id,
                                f"Выбрана {char['name']} ({char['age']}).\n"
                                f"{char['bio']}\n\n«{char['greeting']}»",
                            )
                    answer_callback(cq["id"])
                    continue

                msg = update.get("message")
                if not msg or "text" not in msg:
                    continue

                user_id = msg["from"]["id"]
                chat_id = msg["chat"]["id"]
                text = msg["text"].strip()
                sess = get_session(user_id)

                if text == "/start" or text.startswith("/start "):
                    parts = text.split(maxsplit=1)
                    start_param = parts[1].strip() if len(parts) > 1 else ""

                    if start_param.startswith("char_"):
                        cid = start_param.removeprefix("char_")
                        if cid in chars:
                            sess["char"] = cid
                            sess["history"] = []
                            save_json_file(SESSIONS_FILE, sessions)

                    char = chars[sess["char"]]
                    send_message(
                        chat_id,
                        f"Привет! Сейчас с тобой {char['name']} ({char['age']}) — {char['bio']}\n\n"
                        f"Команды:\n"
                        f"/girls — выбрать девушку\n"
                        f"/profile — лимиты и статистика\n"
                        f"/reset — очистить диалог\n"
                        f"/reload — обновить characters.json\n"
                        f"/help — справка\n\n"
                        f"«{char['greeting']}»",
                        reply_markup=girls_keyboard(),
                    )
                elif text == "/girls":
                    send_message(chat_id, "Выбери собеседницу:", reply_markup=girls_keyboard())
                elif text == "/reload":
                    state["characters"] = load_json_file(CHARS_FILE, DEFAULT_CHARACTERS)
                    send_message(chat_id, f"Список персонажей обновлён ({len(get_characters())}).")
                elif text == "/profile":
                    char = chars[sess["char"]]
                    left = available_today(sess)
                    total_quota = DAILY_LIMIT + int(sess.get("bonus_msgs", 0))
                    send_message(
                        chat_id,
                        f"Профиль:\n"
                        f"• Активная девушка: {char['name']} ({char['age']})\n"
                        f"• Использовано сегодня: {sess['used_today']} из {total_quota}\n"
                        f"• Осталось сегодня: {left}\n"
                        f"• Всего сообщений: {sess['total_msgs']}",
                    )
                elif text == "/reset":
                    sess["history"] = []
                    save_json_file(SESSIONS_FILE, sessions)
                    char = chars[sess["char"]]
                    send_message(chat_id, f"История с {char['name']} очищена.")
                elif text == "/help":
                    send_message(
                        chat_id,
                        "Команды:\n"
                        "• /girls — сменить девушку\n"
                        "• /profile — лимиты сообщений\n"
                        "• /reset — очистить историю диалога\n"
                        "• /reload — перезагрузить characters.json",
                    )
                else:
                    if available_today(sess) <= 0:
                        send_message(
                            chat_id,
                            "На сегодня лимит сообщений исчерпан. Загляни в /profile или возвращайся завтра.",
                        )
                        continue

                    char = chars[sess["char"]]
                    send_chat_action(chat_id, "typing")

                    try:
                        reply = generate_reply(char, sess["history"], text)
                        sess["history"].append({"role": "user", "content": text})
                        sess["history"].append({"role": "assistant", "content": reply})
                        sess["history"] = sess["history"][-12:]
                        sess["used_today"] += 1
                        sess["total_msgs"] += 1
                        save_json_file(SESSIONS_FILE, sessions)
                        send_message(chat_id, reply)
                    except urllib.error.HTTPError as e:
                        err_body = ""
                        try:
                            err_body = e.read().decode("utf-8", errors="ignore")[:200]
                        except Exception:
                            pass
                        print(f"HTTP ошибка API ({e.code}): {err_body}")
                        send_message(
                            chat_id,
                            "API сейчас недоступен или на балансе нет средств. "
                            "Очисти AI_API_KEY в коде, чтобы продолжить в демо-режиме.",
                        )
                    except Exception as e:
                        print("Ошибка генерации:", e)
                        send_message(
                            chat_id,
                            "Не удалось получить ответ, попробуй написать ещё раз через пару секунд.",
                        )

        except urllib.error.URLError as e:
            print("Сетевая ошибка:", e)
            time.sleep(3)
        except Exception as e:
            print("Ошибка:", e)
            time.sleep(3)


if __name__ == "__main__":
    main()
