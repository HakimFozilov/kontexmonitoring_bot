import logging
import asyncio
import sqlite3
import os
from telegram import Bot
from GoogleNews import GoogleNews
from textblob import TextBlob
from telethon import TelegramClient

# --- СОЗЛАМАЛАР ---
TELEGRAM_TOKEN = '8538865471:AAEgiVUXeJE3amktiROgeq0t8l8lXeEy7F4'
CHAT_ID = '3313699'
API_ID = '25573417'
API_HASH = 'b56082f4d86578c5a6948c7b964008f9'

# Ижтимоий тармоқларни қамраб олувчи кенгайтирилган калит сўзлар
KEYWORDS = {
    'uz': '( "Тоғ-кон саноати ва геология соҳасини назорат қилиш инспекцияси" OR "Кон-геология инспекцияси" OR "Kon-geologiya inspeksiyasi" ) (site:facebook.com OR site:linkedin.com OR site:instagram.com OR site:t.me)',
    
    'ru': '( "Инспекция по контролю в горнодобывающей промышленности и геологии" OR "Горно-геологическая инспекция" ) (site:facebook.com OR site:linkedin.com OR site:vk.com)',
    
    'en': '( "Inspectorate for Control in Mining and Geology" OR "Mining and Geology Inspection Uzbekistan" ) (site:facebook.com OR site:linkedin.com OR site:twitter.com)'
}

logging.basicConfig(format='%(asctime)s - %(message)s', level=logging.INFO)

# --- БАЗА БИЛАН ИШЛАШ ---
def init_db():
    conn = sqlite3.connect('monitoring_db.sqlite')
    cursor = conn.cursor()
    cursor.execute('''CREATE TABLE IF NOT EXISTS seen_news (link TEXT PRIMARY KEY)''')
    conn.commit()
    conn.close()

def is_seen(link):
    conn = sqlite3.connect('monitoring_db.sqlite')
    cursor = conn.cursor()
    cursor.execute('SELECT 1 FROM seen_news WHERE link = ?', (link,))
    result = cursor.fetchone()
    conn.close()
    return result is not None

def add_to_db(link):
    conn = sqlite3.connect('monitoring_db.sqlite')
    cursor = conn.cursor()
    try:
        cursor.execute('INSERT INTO seen_news VALUES (?)', (link,))
        conn.commit()
    except:
        pass
    conn.close()

# --- ФУНКЦИЯЛАР ---
async def send_to_telegram(text):
    bot = Bot(token=TELEGRAM_TOKEN)
    try:
        await bot.send_message(chat_id=CHAT_ID, text=text, parse_mode='Markdown', disable_web_page_preview=False)
    except Exception as e:
        logging.error(f"Юборишда хато: {e}")

def get_sentiment(text):
    negatives = ['айбдор', 'коррупция', 'жарима', 'ноқонуний', 'хато', 'бузилиш', 'камчилик', 'авария', 'пора', 'ўғирлик']
    score = TextBlob(text).sentiment.polarity
    if any(word in text.lower() for word in negatives):
        return "⚠️ 🔴 НЕГАТИВ"
    return "✅ 🟢 ИЖОБИЙ" if score > 0 else "ℹ️ ⚪️ НЕЙТРАЛ"

async def monitor_google_and_social():
    logging.info("Google ва Ижтимоий тармоқлар текширилмоқда...")
    for lang, query in KEYWORDS.items():
        gn = GoogleNews(lang=lang, period='1h')
        gn.search(query)
        articles = gn.result()
        for art in articles:
            link = art.get('link')
            title = art.get('title', 'Сарлавҳасиз')
            if link and not is_seen(link):
                sentiment = get_sentiment(title)
                source = art.get('media', 'Интернет')
                msg = f"🔍 **Янгилик аниқланди!**\n\n📝 {title}\n📊 Тоналлик: {sentiment}\n🌐 Манба: {source}\n🔗 [Ҳавола]({link})"
                await send_to_telegram(msg)
                add_to_db(link)
        gn.clear()

async def monitor_telegram(client):
    logging.info("Telegram каналлар текширилмоқда...")
    for lang, query in KEYWORDS.items():
        # Фақат асосий калит сўзни қолдирамиз (сайтларсиз)
        clean_query = query.split(' site:')[0]
        async for message in client.iter_messages(None, search=clean_query, limit=5):
            if message.chat and message.text:
                link = f"https://t.me/{message.chat.username}/{message.id}" if hasattr(message.chat, 'username') and message.chat.username else f"ID: {message.chat_id}"
                if not is_seen(link):
                    sentiment = get_sentiment(message.text[:100])
                    msg = f"📱 **Telegram Пост:**\n\n📝 {message.text[:200]}...\n📊 Тоналлик: {sentiment}\n🔗 [Кўриш]({link})"
                    await send_to_telegram(msg)
                    add_to_db(link)

async def main():
    init_db()
    client = TelegramClient('monitoring_session', API_ID, API_HASH)
    await client.start()
    
    print("🚀 Бот Koyeb учун тайёр ва ишга тушди!")
    
    while True:
        try:
            await monitor_google_and_social()
            await monitor_telegram(client)
            logging.info("30 дақиқа танаффус...")
            await asyncio.sleep(1800)
        except Exception as e:
            logging.error(f"Хатолик: {e}")
            await asyncio.sleep(60)

if __name__ == "__main__":
    asyncio.run(main())