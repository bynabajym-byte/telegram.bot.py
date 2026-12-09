
import os
import httpx

from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters
)

TOKEN ="9189573150:AAHFCtNMTP3jipCNlZKAtM7GP1PkeY6HJFI"

MUSICBRAINZ_URL = "https://musicbrainz.org/ws/2/recording/"

HEADERS = {
    "User-Agent": "MyMusicBot/1.0 (musicbot@example.com)"
}


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "سلام! 🎵\n"
        "نام آهنگ یا خواننده موردنظرت رو بفرست "
        "تا برات جست‌وجو کنم."
    )


async def search_music(update: Update, context: ContextTypes.DEFAULT_TYPE):

    song_name = update.message.text.strip()

    await update.message.reply_text("🔎 در حال جست‌وجوی موسیقی...")

    params = {
        "query": song_name,
        "fmt": "json",
        "limit": 5
    }

    try:
        async with httpx.AsyncClient(timeout=20) as client:

            response = await client.get(
                MUSICBRAINZ_URL,
                params=params,
                headers=HEADERS
            )

            response.raise_for_status()
            data = response.json()

        recordings = data.get("recordings", [])

        if not recordings:
            await update.message.reply_text(
                "متأسفانه آهنگی پیدا نشد."
            )
            return

        result = "🎵 نتایج جست‌وجو:\n\n"

        for index, song in enumerate(recordings, start=1):

            title = song.get("title", "نامشخص")

            artists = song.get("artist-credit", [])
            artist_names = []

            for artist in artists:
                if isinstance(artist, dict):
                    name = artist.get("name")
                    if name:
                        artist_names.append(name)

            artist_name = ", ".join(artist_names) or "نامشخص"

            releases = song.get("releases", [])
            album = (
                releases[0].get("title", "نامشخص")
                if releases else "نامشخص"
            )

            duration = song.get("length")

            if duration:
                minutes = duration // 60000
                seconds = (duration % 60000) // 1000
                duration_text = f"{minutes}:{seconds:02d}"
            else:
                duration_text = "نامشخص"

            result += (
                f"🔹 نتیجه {index}\n"
                f"🎵 آهنگ: {title}\n"
                f"🎤 خواننده: {artist_name}\n"
                f"💿 آلبوم: {album}\n"
                f"⏱ مدت: {duration_text}\n\n"
            )

        await update.message.reply_text(result)

    except httpx.HTTPError:
        await update.message.reply_text(
            "خطا در ارتباط با پایگاه موسیقی. دوباره تلاش کن."
        )

    except Exception:
        await update.message.reply_text(
            "یک خطای غیرمنتظره رخ داد."
        )


def main():

    if not TOKEN:
        raise RuntimeError("TELEGRAM_BOT_TOKEN تنظیم نشده است.")

    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))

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
