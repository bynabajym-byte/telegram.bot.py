
import os
import re
import io
import httpx

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    InputFile
)
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters
)

# توکن جدید ربات را اینجا قرار بده
TOKEN = "9189573150:AAHFCtNMTP3jipCNlZKAtM7GP1PkeY6HJFI"

# کلید API آدیوس (اختیاری برای درخواست‌های عمومی)
AUDIUS_API_KEY = os.getenv("AUDIUS_API_KEY", "")

AUDIUS_URL = "https://api.audius.co/v1"

MAX_FILE_SIZE = 49 * 1024 * 1024


def get_headers():
    headers = {}
    if AUDIUS_API_KEY:
        headers["x-api-key"] = AUDIUS_API_KEY
    return headers


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "سلام! 🎵\n"
        "نام آهنگ یا خواننده را بفرست.\n"
        "من در Audius جست‌وجو می‌کنم و آهنگ‌های قابل دریافت را به تو نشان می‌دهم."
    )


async def search_music(update: Update, context: ContextTypes.DEFAULT_TYPE):

    query = update.message.text.strip()

    if not query:
        return

    status = await update.message.reply_text(
        "🔎 در حال جست‌وجو در Audius..."
    )

    try:
        async with httpx.AsyncClient(timeout=30) as client:

            response = await client.get(
                f"{AUDIUS_URL}/tracks/search",
                params={
                    "query": query,
                    "limit": 5,
                    "only_downloadable": "true"
                },
                headers=get_headers()
            )

            response.raise_for_status()
            data = response.json()

        tracks = data.get("data", [])

        if not tracks:
            await status.edit_text(
                "متأسفانه آهنگ قابل دریافتی پیدا نشد."
            )
            return

        keyboard = []
        context.user_data["tracks"] = {}

        result = "🎵 آهنگ‌های پیدا شده:\n\n"

        for index, track in enumerate(tracks, start=1):

            track_id = str(track.get("id", ""))
            title = track.get("title", "نامشخص")

            artist = track.get("user", {})
            artist_name = artist.get("name", "نامشخص")

            duration = track.get("duration", 0)

            minutes = int(duration // 60)
            seconds = int(duration % 60)

            duration_text = f"{minutes}:{seconds:02d}"

            if not track_id:
                continue

            context.user_data["tracks"][track_id] = {
                "title": title,
                "artist": artist_name
            }

            result += (
                f"🔹 {index}. {title}\n"
                f"🎤 خواننده: {artist_name}\n"
                f"⏱ مدت: {duration_text}\n\n"
            )

            keyboard.append([
                InlineKeyboardButton(
                    f"⬇️ دریافت {index}",
                    callback_data=f"track_{track_id}"
                )
            ])

        if not keyboard:
            await status.edit_text(
                "نتیجه قابل استفاده‌ای پیدا نشد."
            )
            return

        await status.edit_text(
            result + "برای دریافت آهنگ روی دکمه موردنظر بزن:",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )

    except httpx.HTTPError as error:
        print("Audius search error:", error)

        await status.edit_text(
            "خطا در اتصال به Audius. دوباره تلاش کن."
        )

    except Exception as error:
        print("Search error:", error)

        await status.edit_text(
            "یک خطای غیرمنتظره رخ داد."
        )


async def download_track(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    query = update.callback_query
    await query.answer()

    track_id = query.data.replace("track_", "", 1)

    track = context.user_data.get("tracks", {}).get(track_id)

    if not track:
        await query.message.reply_text(
            "اطلاعات آهنگ پیدا نشد. دوباره جست‌وجو کن."
        )
        return

    title = track["title"]
    artist = track["artist"]

    status = await query.message.reply_text(
        f"⏳ در حال دریافت آهنگ:\n{title}"
    )

    try:
        async with httpx.AsyncClient(
            timeout=60,
            follow_redirects=True
        ) as client:

            async with client.stream(
                "GET",
                f"{AUDIUS_URL}/tracks/{track_id}/stream",
                headers=get_headers()
            ) as response:

                response.raise_for_status()

                content_length = response.headers.get("content-length")

                if content_length and int(content_length) > MAX_FILE_SIZE:
                    await status.edit_text(
                        "حجم این آهنگ برای ارسال در تلگرام بیش از حد مجاز است."
                    )
                    return

                audio_data = bytearray()

                async for chunk in response.aiter_bytes():
                    audio_data.extend(chunk)

                    if len(audio_data) > MAX_FILE_SIZE:
                        await status.edit_text(
                            "حجم فایل بیشتر از محدودیت ارسال تلگرام است."
                        )
                        return

        if not audio_data:
            await status.edit_text(
                "فایل صوتی خالی دریافت شد."
            )
            return

        safe_title = re.sub(
            r'[\\/:*?"<>|]',
            "_",
            title
        )

        filename = f"{safe_title}.mp3"

        audio_file = InputFile(
            io.BytesIO(audio_data),
            filename=filename
        )

        await query.message.reply_audio(
            audio=audio_file,
            title=title,
            performer=artist,
            caption=f"🎵 {title}\n🎤 {artist}"
        )

        await status.delete()

    except httpx.HTTPError as error:
        print("Download error:", error)

        await status.edit_text(
            "دریافت فایل ناموفق بود. ممکن است این آهنگ دیگر قابل دریافت نباشد."
        )

    except Exception as error:
        print("Telegram upload error:", error)

        await status.edit_text(
            "خطا در ارسال آهنگ به تلگرام."
        )


def main():

    if not TOKEN or TOKEN == "PASTE_NEW_TELEGRAM_TOKEN_HERE":
        raise RuntimeError("توکن ربات را وارد کن.")

    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))

    app.add_handler(
        CallbackQueryHandler(
            download_track,
            pattern=r"^track_"
        )
    )

    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            search_music
        )
    )

    print("Music Bot is running...")

    app.run_polling()


if __name__ == "__main__":
    main()
