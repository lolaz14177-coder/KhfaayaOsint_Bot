import os
import requests
from flask import Flask, request

app = Flask(__name__)

# متغيرات البيئة
BOT_TOKEN = os.getenv("BOT_TOKEN")
DEHASHED_API_KEY = os.getenv("DEHASHED_API_KEY")
DEHASHED_EMAIL = os.getenv("DEHASHED_EMAIL")

TELEGRAM_SEND_MESSAGE = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
TELEGRAM_SEND_DOCUMENT = f"https://api.telegram.org/bot{BOT_TOKEN}/sendDocument"


def send_text(chat_id: int, text: str) -> None:
    """إرسال رسالة نصية للتلقرام"""
    try:
        requests.post(
            TELEGRAM_SEND_MESSAGE,
            json={
                "chat_id": chat_id,
                "text": text,
            },
            timeout=15,
        )
    except Exception:
        # ما نرجّع خطأ للتلقرام حتى لو فشل الإرسال
        pass


def search_dehashed(query: str):
    """استعلام DeHashed"""
    url = "https://api.dehashed.com/search"
    headers = {"Accept": "application/json"}
    params = {"query": query}

    try:
        resp = requests.get(
            url,
            headers=headers,
            params=params,
            auth=(DEHASHED_EMAIL, DEHASHED_API_KEY),
            timeout=25,
        )
    except Exception:
        return None, "خدمة DeHashed ما تستجيب الآن، جرّب بعد شوي."

    if resp.status_code == 200:
        try:
            return resp.json(), None
        except Exception:
            return None, "رد غير مفهوم من DeHashed."
    elif resp.status_code == 404:
        return None, "ما فيه تسريبات لهذا المدخل في DeHashed."
    else:
        return None, f"مشكلة من DeHashed (كود {resp.status_code})."


def build_html(display_text: str, data: dict) -> str:
    """بناء ملف HTML من نتائج DeHashed"""
    entries = data.get("entries", [])

    html = """
<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
    <meta charset="utf-8">
    <title>نتائج خفايا OSINT</title>
    <style>
        body { font-family: Arial, sans-serif; background:#0f172a; color:#e5e7eb; direction:rtl; }
        h1 { color:#38bdf8; }
        table { border-collapse: collapse; width:100%; margin-top:20px; }
        th, td { border:1px solid #1f2937; padding:6px 8px; font-size:13px; }
        th { background:#111827; }
        tr:nth-child(even) { background:#020617; }
        tr:nth-child(odd) { background:#020617; }
        .meta { margin-top:15px; font-size:14px; }
        .footer { margin-top:25px; font-size:12px; color:#9ca3af; }
    </style>
</head>
<body>
"""
    html += f"<h1>نتائج البحث عن: {display_text}</h1>\n"

    if not entries:
        html += "<p>لا توجد أي نتائج لهذا البحث.</p>\n</body></html>"
        return html

    html += """
<table>
    <thead>
        <tr>
            <th>البريد</th>
            <th>اسم المستخدم</th>
            <th>الرقم</th>
            <th>الاسم</th>
            <th>العنوان</th>
            <th>IP</th>
            <th>قاعدة البيانات</th>
            <th>كلمة المرور</th>
            <th>الهاش</th>
        </tr>
    </thead>
    <tbody>
"""

    for e in entries:
        html += "<tr>"
        html += f"<td>{e.get('email', '')}</td>"
        html += f"<td>{e.get('username', '')}</td>"
        html += f"<td>{e.get('phone', '')}</td>"
        html += f"<td>{e.get('name', '')}</td>"
        html += f"<td>{e.get('address', '')}</td>"
        html += f"<td>{e.get('ip_address', '')}</td>"
        html += f"<td>{e.get('database_name', '')}</td>"
        html += f"<td>{e.get('password', '')}</td>"
        html += f"<td>{e.get('hashed_password', '')}</td>"
        html += "</tr>\n"

    html += """
    </tbody>
</table>

<p class="meta">عدد النتائج في هذه الصفحة: """ + str(len(entries)) + """</p>

<div class="footer">
    <p>جميع الحقوق محفوظة © خفايا.</p>
    <p>تم إنشاء هذه الأداة بواسطة فريق خفايا.</p>
</div>

</body>
</html>
"""
    return html


def process_query(chat_id: int, query: str, display_text: str):
    """تنفيذ البحث + إرسال ملف HTML"""
    send_text(chat_id, f"⏳ جاري البحث عن: {display_text} ...")

    data, err = search_dehashed(query)
    if err:
        send_text(chat_id, f"❌ {err}")
        return {"ok": True}

    if not data or not data.get("entries"):
        send_text(chat_id, "لم يتم العثور على أي سجلات لهذا المدخل.")
        return {"ok": True}

    html = build_html(display_text, data)
    filename = f"khfaaya_result_{chat_id}.html"

    with open(filename, "w", encoding="utf-8") as f:
        f.write(html)

    try:
        with open(filename, "rb") as f:
            requests.post(
                TELEGRAM_SEND_DOCUMENT,
                data={"chat_id": chat_id},
                files={"document": f},
                timeout=30,
            )
        send_text(chat_id, "✅ تم إرسال ملف HTML بالنتائج.")
    except Exception:
        send_text(chat_id, "تم إنشاء النتائج لكن فشل إرسال الملف.")

    return {"ok": True}


@app.route("/webhook", methods=["POST"])
def webhook():
    data = request.json or {}

    if "message" not in data:
        return {"ok": True}

    chat_id = data["message"]["chat"]["id"]
    text = data["message"].get("text", "").strip()

    # رسالة البداية
    if text == "/start":
        msg = (
            "*أداة خفايا للبحث OSINT*\n\n"
            "تقدر تبحث عن:\n"
            "📱 رقم هاتف (مثال: +9665xxxxxxx)\n"
            "✉️ بريد إلكتروني\n"
            "👤 اسم مستخدم (username)\n"
            "🆔 اسم شخص\n\n"
            "ارسل أي واحد منهم مباشرة وأنا أجيب لك ملف HTML بالنتائج."
        )
        send_text(chat_id, msg)
        return {"ok": True}

    # رقم هاتف (لازم يبدأ بـ + ورقم دولي)
    if text.startswith("+") and text[1:].replace(" ", "").isdigit():
        query = f"phone:{text}"
        return process_query(chat_id, query, text)

    # بريد إلكتروني
    if "@" in text and "." in text:
        query = f"email:{text}"
        return process_query(chat_id, query, text)

    # اسم مستخدم (username) - بدون مسافات وطوله >= 3
    if text.isalnum() and len(text) >= 3:
        query = f"username:{text}"
        return process_query(chat_id, query, text)

    # اسم شخص (فيه مسافة)
    if " " in text:
        query = f"name:\"{text}\""
        return process_query(chat_id, query, text)

    # مدخل غير مفهوم
    send_text(
        chat_id,
        "🚫 ما فهمت المدخل.\n"
        "ارسل رقم دولي يبدأ بـ + ، أو بريد إلكتروني، أو اسم مستخدم، أو اسم شخص كامل.",
    )
    return {"ok": True}


@app.route("/")
def index():
    return "Khfaaya OSINT bot is running."
