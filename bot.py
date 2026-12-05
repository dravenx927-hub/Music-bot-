import os
import sqlite3
import requests
import yt_dlp
from flask import Flask, request
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes, CallbackQueryHandler
from mutagen.mp3 import MP3
from mutagen.id3 import ID3, APIC, TIT2, TPE1

# --- CONFIGURATION ---
BOT_TOKEN = "9030279723:AAE4PkbH2yef4A57kqcMhbu7vzYJPNcyrro"
OWNER_ID = 8409011251  
CHANNEL_ID = -1001004367752239 

# --- FLASK APP ---
app = Flask(__name__)

@app.route('/')
def home():
    return "Bot is Alive!"

# Telegram Webhook Endpoint
@app.route(f'/{BOT_TOKEN}', methods=['POST'])
def webhook():
    if request.method == "POST":
        update = Update.de_json(request.get_json(force=True), telegram_app.bot)
        telegram_app.update_queue.put_nowait(update)
        return "OK", 200
    return "Method Not Allowed", 405

# --- PREMIUM EMOJIS ---
EMOJI_MUSIC = '<tg-emoji emoji-id="5217933090483098080">🎵</tg-emoji>'
EMOJI_FIRE = '<tg-emoji emoji-id="5470135030393090150">🔥</tg-emoji>'
EMOJI_STAR = '<tg-emoji emoji-id="5258289810082111221">⭐</tg-emoji>'
EMOJI_DOWNLOAD = '<tg-emoji emoji-id="5348201978306509336">⚡</tg-emoji>'
EMOJI_HEADPHONE = '<tg-emoji emoji-id="5224377117680091430">🎧</tg-emoji>'
EMOJI_SPARKLE = '<tg-emoji emoji-id="5465198064270589308">✨</tg-emoji>'
EMOJI_CHECK = '<tg-emoji emoji-id="5400219504049409104">✔️</tg-emoji>'
EMOJI_PIN = '<tg-emoji emoji-id="5226858719718953055">📌</tg-emoji>'
EMOJI_CROWN = '<tg-emoji emoji-id="5226858719718953055">👑</tg-emoji>' 

# --- DATABASE SETUP ---
def setup_db():
    os.makedirs('/data', exist_ok=True)
    os.makedirs('/data/downloads', exist_ok=True)
    conn = sqlite3.connect('/data/music_bot.db')
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS my_music (user_id INTEGER, song_title TEXT, artist TEXT, file_id TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS cache (video_id TEXT PRIMARY KEY, title TEXT, artist TEXT, thumb TEXT)''')
    conn.commit()
    conn.close()

# --- SEARCH ---
def search_youtube(query):
    try:
        ydl_opts = {'quiet': True, 'extract_flat': True}
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(f"ytsearch5:{query} song", download=False)
        
        results = []
        if 'entries' in info:
            conn = sqlite3.connect('/data/music_bot.db')
            c = conn.cursor()
            for entry in info['entries']:
                video_id = entry.get('id')
                title = entry.get('title', 'Unknown')
                artist = entry.get('uploader', 'Unknown')
                duration = entry.get('duration', 0)
                if duration and duration > 600: continue 
                thumb = f"https://img.youtube.com/vi/{video_id}/hqdefault.jpg"
                results.append({'id': video_id, 'title': title, 'artist': artist, 'thumb': thumb})
                c.execute("INSERT OR REPLACE INTO cache VALUES (?, ?, ?, ?)", (video_id, title, artist, thumb))
            conn.commit()
            conn.close()
        return results
    except Exception as e:
        print(f"SEARCH ERROR: {e}")
        return []

# --- DOWNLOAD ---
def download_and_convert(video_id, title, artist, thumb_url):
    ydl_opts = {
        'format': 'bestaudio[ext=m4a]/bestaudio[ext=webm]/bestaudio',
        'postprocessors': [{'key': 'FFmpegExtractAudio', 'preferredcodec': 'mp3', 'preferredquality': '128'}],
        'outtmpl': f'/data/downloads/{video_id}.%(ext)s',
        'quiet': True,
        'noprogress': True, 
        'retries': 20, 
    }
    
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(f'https://www.youtube.com/watch?v={video_id}', download=True)
            filename = ydl.prepare_filename(info).replace('.webm', '.mp3').replace('.m4a', '.mp3')
        try:
            audio = MP3(filename, ID3=ID3)
            audio.add_tags()
            img_data = requests.get(thumb_url).content
            audio.tags.add(APIC(encoding=3, mime='image/jpeg', type=3, desc='Cover', data=img_data))
            audio.tags.add(TIT2(encoding=3, text=title))
            audio.tags.add(TPE1(encoding=3, text=artist))
            audio.save()
        except: pass
        return filename
    except Exception as e:
        print(f"DOWNLOAD ERROR: {e}")
        return None

# --- BOT HANDLERS ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(f"{EMOJI_MUSIC} <b>Welcome!</b>\nSend me a song name.", parse_mode='HTML')

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.message.text
    await update.message.reply_text(f"{EMOJI_DOWNLOAD} <b>Searching...</b>", parse_mode='HTML')
    results = search_youtube(query)
    if not results:
        await update.message.reply_text("❌ No songs found.")
        return
    keyboard = []
    for i, res in enumerate(results):
        keyboard.append([InlineKeyboardButton(f"🎵 {res['title'][:20]}", callback_data=f"dl|{res['id']}")])
    await update.message.reply_text(f"{EMOJI_STAR} <b>Results:</b>", reply_markup=InlineKeyboardMarkup(keyboard), parse_mode='HTML')

async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data.split('|')
    if data[0] == 'dl':
        video_id = data[1]
        conn = sqlite3.connect('/data/music_bot.db')
        c = conn.cursor()
        c.execute("SELECT title, artist, thumb FROM cache WHERE video_id = ?", (video_id,))
        row = c.fetchone()
        conn.close()
        if row:
            title, artist, thumb_url = row[0], row[1], row[2]
            await query.edit_message_text(f"{EMOJI_DOWNLOAD} <b>Downloading...</b>", parse_mode='HTML')
            file_path = download_and_convert(video_id, title, artist, thumb_url)
            if file_path:
                with open(file_path, 'rb') as audio:
                    await query.message.reply_audio(audio=audio, title=title, performer=artist, caption=f"{EMOJI_MUSIC} <b>{title}</b>", parse_mode='HTML')
                os.remove(file_path)
                await query.edit_message_text(f"{EMOJI_CHECK} <b>Done!</b>", parse_mode='HTML')

# --- MAIN ---
telegram_app = Application.builder().token(BOT_TOKEN).build()
telegram_app.add_handler(CommandHandler("start", start))
telegram_app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
telegram_app.add_handler(CallbackQueryHandler(button_callback))

def main():
    setup_db()
    
    # Set Webhook
    webhook_url = f"https://{os.environ.get('DEPLOYKA_DOMAIN', 'localhost')}/{BOT_TOKEN}"
    # Deployka automatically domain set karega
    requests.get(f"https://api.telegram.org/bot{BOT_TOKEN}/setWebhook?url={webhook_url}")
    
    # Start Flask
    port = int(os.environ.get("PORT", 8080))
    app.run(host='0.0.0.0', port=port)

if __name__ == '__main__':
    main()
