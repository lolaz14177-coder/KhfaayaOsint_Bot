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


def send_text(chat_id, text):
    """إرسال رسالة نصية لتليجرام"""
    requests.post(
        TELEGRAM_SEND_MESSAGE,
        json={
            "chat_id": chat_id,
            "text": text,
        },
    )


def search_dehashed(query):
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
            timeout=40,
        )
    except Exception as e:
        return None, f"خطأ في الاتصال بـ DeHashed: {e}"

    if resp.status_code != 200:
        return None, f"خطأ من DeHashed: {resp.status_code} - {resp.text}"

    try:
        data = resp.json()
    except Exception as e:
        return None, f"تعذر قراءة استجابة DeHashed: {e}"

    return data, None


def build_html(title, data):
    """بناء ملف HTML من نتائج DeHashed"""
    entries = data.get("entries", []) if data else []

    html = f"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="UTF-8">
<title>نتائج خفايا OSINT - {title}</title>
<style>
  body {{
    font-family: Arial, sans-serif;
    background: #0f172a;
    color: #e5e7eb;
    direction: rtl;
  }}
  h1 {{
    text-align: center;
    color: #38bdf8;
  }}
  table {{
    width: 100%;
    border-collapse: collapse;
    margin-top: 20px;
  }}
  th, td {{
    border: 1px solid #4b5563;
    padding: 6px;
    font-size: 13px;
  }}
  th {{
    background: #111827;
  }}
  tr:nth-child(even) {{
    background: #020617;
  }}
  .footer {{
    margin-top: 20px;
    font-size: 12px;
    color: #9ca3af;
    text-align: center;
  }}
</style>
</head>
<body>
  <h1>نتائج خفايا للبحث OSINT</h1>
  <h3>مدخل البحث: {title}</h3>
  <table>
    <thead>
      <tr>
        <th>البريد</th>
        <th>اسم المستخدم</th>
        <th>الاسم</th>
        <th>الهاتف</th>
        <th>عنوان IP</th>
        <th>كلمة المرور</th>
        <th>هاش</th>
        <th>المصدر</th>
      </tr>
    </thead>
    <tbody>
"""
    if not entries:
        html += "<tr><td colspan='8'>لا توجد نتائج لهذا المدخل.</td></tr>\n"
    else:
        for e in entries:
            html += f"""
      <tr>
        <td>{e.get('email', '')}</td>
        <td>{e.get('username', '')}</td>
        <td>{e.get('name', '')}</td>
        <td>{e.get('phone', '')}</td>
        <td>{e.get('ip_address', '')}</td>
        <td>{e.get('password', '')}</td>
        <td>{e.get('hashed_password', '')}</td>
        <td>{e.get('database_name', '')}</td>
      </tr>
"""

    html += """
    </tbody>
  </table>
  <div class="footer">
    <p>جميع الحقوق محفوظة © خفايا</p>
    <p>تم إنشاء هذه الأداة بواسطة فريق خفايا</p>
  </div>
</body>
</html>
"""
    return html


def process_query(chat_id, query, display_text):
    """استدعاء البحث وبناء ملف HTML وإرساله"""
    send_text(chat_id, f"⏳ جاري البحث عن: {display_text} ...")

    data, err = search_dehashed(query)
    if err:
        send_text(chat_id, f"❌ {err}")
        return

    entries = data.get("entries", []) if data else []
    if not entries:
        send_text(chat_id, "❌ ما فيه تسريبات لهذا المدخل في DeHashed.")
        return

    html = build_html(display_text, data)
    filename = f"khfaaya_result_{chat_id}.html"

    with open(filename, "w", encoding="utf-8") as f:
        f.write(html)

    with open(filename, "rb") as f:
        requests.post(
            TELEGRAM_SEND_DOCUMENT,
            data={"chat_id": chat_id},
            files={"document": f},
        )

    send_text(chat_id, "✅ تم إرسال ملف HTML بالنتائج.")


@app.route("/webhook", methods=["POST"])
def webhook():
    data = request.json

    if "message" not in data:
        return {"ok": True}

    chat_id = data["message"]["chat"]["id"]
    text = data["message"].get("text", "").strip()

    # رسالة /start
    if text == "/start":
        msg = (
            "*أداة خفايا للبحث OSINT*🔍\n\n"
            "تقدر تبحث عن:\n"
            "📱 رقم هاتف (مثال: +9665xxxxxxxx)\n"
            "📧 بريد إلكتروني\n"
            "👤 اسم مستخدم (username)\n"
            "🆔 اسم شخص\n\n"
            "ارسل أي واحد منهم مباشرة وأنا أجيب لك ملف HTML بالنتائج."
        )
        send_text(chat_id, msg)
        return {"ok": True}

    # رقم هاتف: يبدأ بـ + والباقي أرقام (مع تجاهل المسافات)
    if text.startswith("+") and text[1:].replace(" ", "").isdigit():
        query = text  # نفس الرقم بدون أي prefix
        process_query(chat_id, query, text)
        return {"ok": True}

    # بريد إلكتروني
    if "@" in text and "." in text:
        query = text  # نفس الإيميل
        process_query(chat_id, query, text)
        return {"ok": True}

    # اسم مستخدم (بدون مسافات)
    if " " not in text and len(text) >= 3:
        query = text  # نفس اليوزر
        process_query(chat_id, query, text)
        return {"ok": True}

    # اسم شخص (فيه مسافة)
    if " " in text:
        query = f"\"{text}\""  # نحطه بين علامتي اقتباس
        process_query(chat_id, query, text)
        return {"ok": True}

    # لو المدخل غير مفهوم
    send_text(
        chat_id,
        "⚠️ ما فهمت المدخل.\n"
        "أرسل رقم هاتف بصيغة دولية، أو إيميل، أو اسم مستخدم بدون مسافات، أو اسم شخص.",
    )
    return {"ok": True}


if __name__ == "__main__":
    # للتجربة المحلية
    app.run(host="0.0.0.0", port=8000)
