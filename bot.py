import os
import sqlite3
import requests
import yt_dlp
import asyncio
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes, CallbackQueryHandler
from mutagen.mp3 import MP3
from mutagen.id3 import ID3, APIC, TIT2, TPE1

# --- CONFIGURATION ---
BOT_TOKEN = "9030279723:AAGubF1M5VO1sc8-yA1HC_GUzISQ2xTRaVY"
API_ID = 34434775
API_HASH = "4eb2126c356396dec14ba961be9d2636"
OWNER_ID = 8409011251  
CHANNEL_ID = -1001004367752239 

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
    conn = sqlite3.connect('/data/music_bot.db')
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS my_music (user_id INTEGER, song_title TEXT, artist TEXT, file_id TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS cache (video_id TEXT PRIMARY KEY, title TEXT, artist TEXT, thumb TEXT)''')
    conn.commit()
    conn.close()

# --- SEARCH ---
def search_youtube(query):
    try:
        ydl_opts = {'quiet': True, 'extract_flat': True, 'js_runtimes': {'deno': {}}}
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

# --- DOWNLOAD (CLOUD READY) ---
def download_and_convert(video_id, title, artist, thumb_url):
    ydl_opts = {
        'format': 'bestaudio[ext=m4a]/bestaudio[ext=webm]/bestaudio',
        'postprocessors': [{
            'key': 'FFmpegExtractAudio',
            'preferredcodec': 'mp3',
            'preferredquality': '128',
        }],
        'outtmpl': f'downloads/{video_id}.%(ext)s',
        'quiet': True,
        'noprogress': True, 
        'nocheckcertificate': True,
        'js_runtimes': {'deno': {}},
        'concurrent_fragment_downloads': 1, 
        'http_chunk_size': 1048576,
        'retries': 50, 
        'fragment_retries': 50,
        'socket_timeout': 60, 
    }
    
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(f'https://www.youtube.com/watch?v={video_id}', download=True)
            filename = ydl.prepare_filename(info).replace('.webm', '.mp3').replace('.m4a', '.mp3')
            
        try:
            audio = MP3(filename, ID3=ID3)
            audio.tags = ID3()
            img_data = requests.get(thumb_url).content
            audio.tags.add(APIC(encoding=3, mime='image/jpeg', type=3, desc='Cover', data=img_data))
            audio.tags.add(TIT2(encoding=3, text=title))
            audio.tags.add(TPE1(encoding=3, text=artist))
            audio.save()
        except Exception as e: pass
            
        return filename
    except Exception as e:
        print(f"❌ ASLI DOWNLOAD ERROR: {e}")
        return None

# --- AUTO TRENDING ---
async def auto_trending(context: ContextTypes.DEFAULT_TYPE):
    results = search_youtube("Bollywood Top Hits 2024")
    if results:
        res = results[0] 
        try:
            file_path = download_and_convert(res['id'], res['title'], res['artist'], res['thumb'])
            if not file_path or not os.path.exists(file_path): return
            
            # Premium Font for Auto Trending
            caption_text = (
                f"{EMOJI_MUSIC} <b>𝐀𝐮𝐭𝐨-𝐓𝐫𝐞𝐧𝐝𝐢𝐧𝐠 𝐇𝐢𝐭</b>\n"
                f"🎤 <i>{res['title']}</i>\n"
                f"{EMOJI_HEADPHONE} {res['artist']}\n\n"
                f"{EMOJI_FIRE} <b>𝐓𝐫𝐞𝐧𝐝𝐢𝐧𝐠 𝐍𝐨𝐰!</b>"
            )
            with open(file_path, 'rb') as audio:
                await context.bot.send_audio(chat_id=OWNER_ID, audio=audio, title=res['title'], performer=res['artist'], caption=caption_text, parse_mode='HTML')
            os.remove(file_path)
        except Exception as e: print(f"Auto Post Error: {e}")

# --- MANUAL POST COMMAND (CHANNEL + BOT) ---
async def post_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != OWNER_ID: return
    await update.message.reply_text(f"{EMOJI_CROWN} <b>𝐀𝐝𝐦𝐢𝐧: 𝐅𝐞𝐭𝐜𝐡𝐢𝐧𝐠 𝐬𝐨𝐧𝐠𝐬...</b>", parse_mode='HTML')
    
    results = search_youtube("Trending Music 2024")
    if results:
        for res in results[:2]: # Sends 2 songs
            try:
                file_path = download_and_convert(res['id'], res['title'], res['artist'], res['thumb'])
                if not file_path or not os.path.exists(file_path): continue
                
                # Premium Font for Channel & User
                caption_text = (
                    f"{EMOJI_MUSIC} <b>𝐀𝐮𝐫𝐚 𝐌𝐮𝐬𝐢𝐜 𝐄𝐱𝐜𝐥𝐮𝐬𝐢𝐯𝐞</b>\n"
                    f"🎤 <i>{res['title']}</i>\n"
                    f"{EMOJI_HEADPHONE} {res['artist']}\n\n"
                    f"{EMOJI_SPARKLE} <b>𝟑𝟐𝟎𝐤𝐛𝐩𝐬 𝐐𝐮𝐚𝐥𝐢𝐭𝐲</b>"
                )
                
                # Send to Bot (User)
                with open(file_path, 'rb') as audio:
                    await update.message.reply_audio(audio=audio, title=res['title'], performer=res['artist'], caption=caption_text, parse_mode='HTML')
                
                # Send to Channel
                try:
                    with open(file_path, 'rb') as audio:
                        await context.bot.send_audio(chat_id=CHANNEL_ID, audio=audio, title=res['title'], performer=res['artist'], caption=caption_text, parse_mode='HTML')
                except Exception as e:
                    print(f"Channel Post Error: {e}")
                    
                os.remove(file_path)
                await asyncio.sleep(3)
            except Exception as e: 
                await update.message.reply_text(f"❌ Error: {e}")

# --- START COMMAND (PREMIUM FONT) ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        f"{EMOJI_MUSIC} <b>𝐖𝐞𝐥𝐜𝐨𝐦𝐞 𝐭𝐨 𝐀𝐮𝐫𝐚 𝐌𝐮𝐬𝐢𝐜 𝐁𝐨𝐭!</b>\n\n"
        f"<i>Send me any song name or link.</i>\n"
        f"{EMOJI_PIN} /mymusic - 𝐘𝐨𝐮𝐫 𝐒𝐨𝐧𝐠𝐬\n"
        f"{EMOJI_CROWN} /post - 𝐀𝐝𝐦𝐢𝐧 𝐎𝐧𝐥𝐲",
        parse_mode='HTML'
    )

# --- HANDLE MESSAGE ---
async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.message.text
    if "youtube.com" in query or "youtu.be" in query:
        await update.message.reply_text(f"{EMOJI_DOWNLOAD} <b>𝐏𝐫𝐨𝐜𝐞𝐬𝐬𝐢𝐧𝐠 𝐥𝐢𝐧𝐤...</b>", parse_mode='HTML')
        video_id = None
        if "youtu.be/" in query: video_id = query.split("youtu.be/")[1].split("?")[0]
        elif "watch?v=" in query: video_id = query.split("watch?v=")[1].split("&")[0]
        elif "shorts/" in query: video_id = query.split("shorts/")[1].split("?")[0]
        if not video_id:
            await update.message.reply_text("❌ Invalid link.")
            return
        try:
            ydl_opts = {'quiet': True, 'js_runtimes': {'deno': {}}}
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(f'https://www.youtube.com/watch?v={video_id}', download=False)
                title, artist = info.get('title'), info.get('uploader')
                thumb = f"https://img.youtube.com/vi/{video_id}/hqdefault.jpg"
            file_path = download_and_convert(video_id, title, artist, thumb)
            if not file_path:
                 await update.message.reply_text("❌ Download failed. Try again.")
                 return
            
            caption_text = f"{EMOJI_MUSIC} <b>{title}</b>\n{EMOJI_HEADPHONE} <i>{artist}</i>"
            
            with open(file_path, 'rb') as audio:
                sent_msg = await update.message.reply_audio(audio=audio, title=title, performer=artist, caption=caption_text, parse_mode='HTML')
                conn = sqlite3.connect('/data/music_bot.db')
                c = conn.cursor()
                c.execute("INSERT INTO my_music VALUES (?, ?, ?, ?)", (update.effective_user.id, title, artist, sent_msg.audio.file_id))
                conn.commit()
                conn.close()
            os.remove(file_path)
        except Exception as e:
            await update.message.reply_text(f"❌ Error: {e}")
        return

    await update.message.reply_text(f"{EMOJI_DOWNLOAD} <b>𝐒𝐞𝐚𝐫𝐜𝐡𝐢𝐧𝐠...</b>", parse_mode='HTML')
    results = search_youtube(query)
    if not results:
        await update.message.reply_text("❌ No songs found.")
        return
    keyboard = []
    for i, res in enumerate(results):
        button_text = f"🎵 {i+1}. {res['title'][:20]}..."
        keyboard.append([InlineKeyboardButton(button_text, callback_data=f"dl|{res['id']}")])
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text(f"{EMOJI_STAR} <b>𝐓𝐨𝐩 𝟓 𝐑𝐞𝐬𝐮𝐥𝐭𝐬:</b>", reply_markup=reply_markup, parse_mode='HTML')

# --- BUTTON CALLBACK ---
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
        if not row:
            await query.edit_message_text("❌ Details not found.")
            return
        title, artist, thumb_url = row[0], row[1], row[2]
        await query.edit_message_text(f"{EMOJI_DOWNLOAD} <b>𝐂𝐨𝐧𝐯𝐞𝐫𝐭𝐢𝐧𝐠...</b>", parse_mode='HTML')
        try:
            file_path = download_and_convert(video_id, title, artist, thumb_url)
            if not file_path:
                 await query.edit_message_text("❌ Download failed. Try again.")
                 return
            
            caption_text = f"{EMOJI_MUSIC} <b>{title}</b>\n{EMOJI_HEADPHONE} <i>{artist}</i>"
            
            with open(file_path, 'rb') as audio:
                sent_msg = await query.message.reply_audio(audio=audio, title=title, performer=artist, caption=caption_text, parse_mode='HTML')
                conn = sqlite3.connect('music_bot.db')
                c = conn.cursor()
                c.execute("INSERT INTO my_music VALUES (?, ?, ?, ?)", (query.from_user.id, title, artist, sent_msg.audio.file_id))
                conn.commit()
                conn.close()
            os.remove(file_path)
            await query.edit_message_text(f"{EMOJI_CHECK} <b>𝐃𝐨𝐧𝐞!</b>", parse_mode='HTML')
        except Exception as e:
            await query.edit_message_text(f"❌ Error: {e}")

# --- MY MUSIC ---
async def my_music(update: Update, context: ContextTypes.DEFAULT_TYPE):
    conn = sqlite3.connect('music_bot.db')
    c = conn.cursor()
    c.execute("SELECT song_title, artist, file_id FROM my_music WHERE user_id = ?", (update.effective_user.id,))
    rows = c.fetchall()
    conn.close()
    if not rows:
        await update.message.reply_text("❌ Empty list.")
        return
    await update.message.reply_text(f"{EMOJI_MUSIC} <b>𝐘𝐨𝐮𝐫 𝐒𝐨𝐧𝐠𝐬:</b>", parse_mode='HTML')
    for row in rows:
        await update.message.reply_audio(audio=row[2], title=row[0], performer=row[1], caption=f"{EMOJI_MUSIC} <b>{row[0]}</b>\n{EMOJI_HEADPHONE} <i>{row[1]}</i>", parse_mode='HTML')

# --- MAIN ---
def main():
    setup_db()
    os.makedirs('/tmp/downloads', exist_ok=True)
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("mymusic", my_music))
    app.add_handler(CommandHandler("post", post_command))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    app.add_handler(CallbackQueryHandler(button_callback))
    try:
        job_queue = app.job_queue
        if job_queue:
            job_queue.run_repeating(auto_trending, interval=21600, first=10)
            print("Auto-Trending Enabled.")
    except Exception as e: print(f"JobQueue Error: {e}")
    print("Bot is running perfectly!")
    app.run_polling()

if __name__ == '__main__':
    main()
