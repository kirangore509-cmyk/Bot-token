
import os
import json
import logging
import openai
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, InputMediaPhoto
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters, ContextTypes, CallbackQueryHandler

BOT_TOKEN = os.getenv("BOT_TOKEN")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
CHANNEL_ID = os.getenv("DEST_CHANNEL", "@lGgu4ADEqeYyNTg1")

openai.api_key = OPENAI_API_KEY
logging.basicConfig(level=logging.INFO)

# Area and gender filters
AREAS = [
    "Sadashiv Peth", "Narayan Peth", "Karve Nagar", "Kothrud", "Shivajinagar",
    "Gokhalenagar", "Wakad", "Pimpri", "Chinchwad", "Balewadi", "Aundh", "Bavdhan"
]
GENDERS = ["male", "female", "family", "couples"]

# Store cleaned posts for search/filtering
ADS_FILE = "ads.json"
ads = []

def load_ads():
    global ads
    try:
        with open(ADS_FILE, "r") as f:
            ads = json.load(f)
    except FileNotFoundError:
        ads = []

def save_ads():
    with open(ADS_FILE, "w") as f:
        json.dump(ads, f)

async def extract_info(text):
    prompt = f"Extract area, rent, flat/pg, gender, contact no, and amenities from this ad:
'{text}'
Reply in JSON."
    try:
        response = openai.ChatCompletion.create(
            model="gpt-3.5-turbo",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3
        )
        data = json.loads(response.choices[0].message.content)
        return data
    except Exception as e:
        logging.error(f"OpenAI error: {e}")
        return None

async def repost_ad(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.message
    text = message.text or message.caption or ""
    images = []

    if message.photo:
        for photo in message.photo[-1:]:
            images.append(photo.file_id)

    data = await extract_info(text)
    if not data: return

    formatted = (
        f"**Area:** {data.get('area', 'N/A')}
"
        f"**Rent:** ₹{data.get('rent', 'N/A')}
"
        f"**Type:** {data.get('type', 'N/A')}
"
        f"**Gender:** {data.get('gender', 'N/A')}
"
        f"**Contact:** {data.get('contact', 'N/A')}
"
        f"**Amenities:** {data.get('amenities', 'N/A')}

"
        f"#{data.get('area', 'Unknown').replace(' ', '')} "
        f"#{data.get('gender', '').capitalize()} #{data.get('type', '').capitalize()}"
    )

    # Save ad for filtering
    ads.append({"text": formatted, "area": data.get("area", ""), "gender": data.get("gender", "")})
    save_ads()

    try:
        if images:
            await context.bot.send_media_group(CHANNEL_ID, media=[
                InputMediaPhoto(media=images[0], caption=formatted, parse_mode="Markdown")
            ])
        else:
            await context.bot.send_message(CHANNEL_ID, formatted, parse_mode="Markdown")
    except Exception as e:
        logging.error(f"Failed to post: {e}")

async def filter_ads(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    tag = query.data
    filtered = [a["text"] for a in ads if tag.lower() in a["area"].lower() or tag.lower() in a["gender"].lower()]
    response = "\n\n".join(filtered[:5]) if filtered else "No ads found."
    await query.edit_message_text(response[:4000], parse_mode="Markdown")

async def search_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = " ".join(context.args).lower()
    matches = [a["text"] for a in ads if query in a["text"].lower()]
    reply = "\n\n".join(matches[:5]) if matches else "No matching ads found."
    await update.message.reply_text(reply[:4000], parse_mode="Markdown")

async def filter_buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    buttons = [
        [InlineKeyboardButton(area, callback_data=area)] for area in AREAS[:6]
    ] + [[InlineKeyboardButton(g, callback_data=g)] for g in GENDERS]
    await update.message.reply_text("Filter ads by:", reply_markup=InlineKeyboardMarkup(buttons))

def main():
    load_ads()
    app = ApplicationBuilder().token(BOT_TOKEN).build()
    app.add_handler(MessageHandler(filters.TEXT | filters.PHOTO, repost_ad))
    app.add_handler(CommandHandler("search", search_command))
    app.add_handler(CommandHandler("filter", filter_buttons))
    app.add_handler(CallbackQueryHandler(filter_ads))
    app.run_polling()

if __name__ == "__main__":
    main()
