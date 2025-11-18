import os
import requests
from flask import Flask, request

app = Flask(__name__)

BOT_TOKEN = os.getenv("BOT_TOKEN")
DEHASHED_API_KEY = os.getenv("DEHASHED_API_KEY")
DEHASHED_EMAIL = os.getenv("DEHASHED_EMAIL")

TELEGRAM_SEND_MESSAGE = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
TELEGRAM_SEND_DOCUMENT = f"https://api.telegram.org/bot{BOT_TOKEN}/sendDocument"


def send_text(chat_id, text):
    requests.post(TELEGRAM_SEND_MESSAGE, json={
        "chat_id": chat_id,
        "text": text
    })


def search_dehashed(query):
    url = "https://api.dehashed.com/search"
    headers = {"Accept": "application/json"}
    params = {"query": query}

    # مصادقة DeHashed (ايميل + API Key)
    resp = requests.get(url, headers=headers,
                        auth=(DEHASHED_EMAIL, DEHASHED_API_KEY),
                        params=params)

    if resp.status_code != 200:
        return None, f"خطأ من DeHashed: {resp.status_code} - {resp.text}"

    try:
        data = resp.json()
        return data, None
    except Exception as e:
        return None, f"فشل في قراءة الرد: {e}"


def build_html(query, data):
    entries = data.get("entries", [])

    rows = ""
    for e in entries:
        rows += f"""
        <tr>
            <td>{e.get("email", "")}</td>
            <td>{e.get("username", "")}</td>
            <td>{e.get("password", "")}</td>
            <td>{e.get("phone", "")}</td>
            <td>{e.get("name", "")}</td>
        </tr>
        """

    if not rows:
        rows = '<tr><td colspan="5">لا توجد نتائج</td></tr>'

    html = f"""
    <html>
    <head>
        <meta charset="UTF-8">
        <title>نتائج خفايا OSINT</title>
    </head>
    <body>
        <h2>نتائج البحث عن: {query}</h2>
        <table border="1" cellpadding="5" cellspacing="0">
            <thead>
                <tr>
                    <th>Email</th>
                    <th>Username</th>
                    <th>Password</th>
                    <th>Phone</th>
                    <th>Name</th>
                </tr>
            </thead>
            <tbody>
                {rows}
            </tbody>
        </table>
        <br><br>
        <p>جميع الحقوق محفوظة © خفايا</p>
        <p>تم إنشاء هذه الأداة بواسطة فريق خفايا</p>
    </body>
    </html>
    """
    return html


def process_query(chat_id, query, display_text):
    send_text(chat_id, f"⏳ جارٍ البحث عن: {display_text} …")

    data, err = search_dehashed(query)
    if err:
        send_text(chat_id, f"❌ {err}")
        return

    html = build_html(display_text, data)
    filename = f"khfaaya_result_{chat_id}.html"

    with open(filename, "w", encoding="utf-8") as f:
        f.write(html)

    with open(filename, "rb") as f:
        requests.post(
            TELEGRAM_SEND_DOCUMENT,
            data={"chat_id": chat_id},
            files={"document": f}
        )

    send_text(chat_id, "✅ تم إرسال ملف HTML بالنتائج.")


@app.route("/webhook", methods=["POST"])
def webhook():
    data = request.json

    if "message" not in data:
        return {"ok": True}

    chat_id = data["message"]["chat"]["id"]
    text = data["message"].get("text", "").strip()

    if text == "/start":
        msg = (
            "🔍 *أداة خفايا للبحث OSINT*\n\n"
            "تقدر تبحث عن:\n"
            "📱 رقم هاتف (مثال: +9665xxxxxxx)\n"
            "📧 بريد إلكتروني\n"
            "👤 اسم مستخدم (username)\n"
            "🆔 اسم شخص\n\n"
            "ارسل أي واحد منهم مباشرة، وأنا أجيب لك ملف HTML بالنتائج."
        )
        send_text(chat_id, msg)
        return {"ok": True}

    # رقم هاتف
    if text.startswith("+") and text[1:].replace(" ", "").isdigit():
        process_query(chat_id, f"phone:{text}", text)
        return {"ok": True}

    # إيميل
    if "@" in text and "." in text:
        process_query(chat_id, f"email:{text}", text)
        return {"ok": True}

    # يوزرنيم (بدون مسافات)
    if text.isalnum() and len(text) >= 3 and " " not in text:
        process_query(chat_id, f"username:{text}", text)
        return {"ok": True}

    # اسم شخص (فيه مسافة)
    if " " in text:
        process_query(chat_id, f"name:{text}", text)
        return {"ok": True}

    send_text(chat_id, "❌ ما قدرت أحدد نوع المدخل.\n"
                       "جرّب رقم يبدأ بـ + ، أو إيميل، أو يوزر، أو اسم كامل.")
    return {"ok": True}


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=10000)
