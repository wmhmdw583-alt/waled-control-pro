import json
import os
import urllib.request
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
API_BASE = os.getenv("API_BASE", "https://waled-control-pro.onrender.com").rstrip("/")


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "أهلاً بك في WALED CONTROL PRO\n"
        "الأوامر المتاحة:\n"
        "/status - فحص الخادم\n"
        "/devices - عرض الأجهزة المسجلة"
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


def main():
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN غير مضبوط في متغيرات البيئة")
    app = ApplicationBuilder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("status", status))
    app.add_handler(CommandHandler("devices", devices))
    app.run_polling()


if __name__ == "__main__":
    main()
