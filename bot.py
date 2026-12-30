import json
import os
import secrets
import urllib.request
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
API_BASE = os.getenv("API_BASE", "https://waled-control-pro.onrender.com").rstrip("/")
ADMIN_KEY = os.getenv("ADMIN_KEY", "WALED-ADMIN-2026").strip()


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "أهلاً بك في WALED CONTROL PRO\n"
        "الأوامر المتاحة:\n"
        "/status - فحص الخادم\n"
        "/devices - عرض الأجهزة المسجلة\n"
        "/gen_key [plan] [max_devices] - إنشاء وتفعيل مفتاح جديد"
    )


async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        with urllib.request.urlopen(f"{API_BASE}/health", timeout=30) as resp:
            data = json.loads(resp.read().decode())
        await update.message.reply_text(f"حالة الخادم: {data}")
    except Exception as e:
        await update.message.reply_text(f"خطأ في الاتصال: {e}")


async def devices(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        with urllib.request.urlopen(f"{API_BASE}/devices", timeout=30) as resp:
            data = json.loads(resp.read().decode())
        devs = data.get("devices", [])
        if not devs:
            await update.message.reply_text("لا توجد أجهزة مسجلة حتى الآن.")
            return
        lines = [
            f"- {d['device_id']} | {d.get('model', '')} | بطارية: {d.get('battery', '?')}"
            for d in devs
        ]
        await update.message.reply_text("\n".join(lines))
    except Exception as e:
        await update.message.reply_text(f"خطأ في جلب الأجهزة: {e}")


async def gen_key(update: Update, context: ContextTypes.DEFAULT_TYPE):
    args = context.args or []
    plan = args[0] if len(args) >= 1 else "pro"
    try:
        max_devices = int(args[1]) if len(args) >= 2 else 1
    except ValueError:
        max_devices = 1

    new_key = f"WALED-{secrets.token_hex(4).upper()}"
    payload = json.dumps({
        "admin_key": ADMIN_KEY,
        "license_key": new_key,
        "plan": plan,
        "max_devices": max_devices,
    }).encode("utf-8")

    req = urllib.request.Request(
        f"{API_BASE}/licenses/create",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            res = json.loads(resp.read().decode())
        if res.get("ok"):
            await update.message.reply_text(
                f"تم إنشاء المفتاح وحفظه في السيرفر:\n`{new_key}`\nالخطة: {plan} | الأجهزة: {max_devices}",
                parse_mode="Markdown",
            )
        else:
            await update.message.reply_text(f"فشل حفظ المفتاح: {res}")
    except Exception as e:
        await update.message.reply_text(f"خطأ أثناء إرسال المفتاح للسيرفر: {e}")


def main():
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN غير مضبوط في متغيرات البيئة")
    app = ApplicationBuilder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("status", status))
    app.add_handler(CommandHandler("devices", devices))
    app.add_handler(CommandHandler("gen_key", gen_key))
    app.run_polling()


if __name__ == "__main__":
    main()
