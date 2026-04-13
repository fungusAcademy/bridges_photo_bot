import logging
import pytesseract
import re
import platform
import os
from dotenv import load_dotenv
from PIL import Image, ImageEnhance, ImageFilter
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
import asyncio

load_dotenv()

# ========== НАСТРОЙКИ ==========
BOT_TOKEN = os.getenv('bot_token')

pytesseract.pytesseract.tesseract_cmd = r"C:\\Tesseract-OCR\\tesseract.exe"
# =================================

logging.basicConfig(level=logging.INFO)
bot = Bot(token=str(BOT_TOKEN))
dp = Dispatcher()

def preprocess_image(image):
    """Улучшает картинку перед распознаванием"""
    # Переводим в оттенки серого
    image = image.convert('L')
    
    # Увеличиваем контраст
    enhancer = ImageEnhance.Contrast(image)
    image = enhancer.enhance(2.0)
    
    # Увеличиваем резкость
    image = image.filter(ImageFilter.SHARPEN)
    
    # Увеличиваем размер (2x)
    width, height = image.size
    image = image.resize((width*2, height*2), Image.Resampling.LANCZOS)
    
    # Бинаризация: превращаем в чёрно-белое (только чёрный и белый)
    threshold = 150
    image = image.point(lambda p: 255 if p > threshold else 0)
    
    return image

def looks_like_receipt(text):
    """Проверяет, похож ли текст на чек (есть сумма)"""
    patterns = [
        r'\d+[\.,]\d{2}\s*р',
        r'\d+[\.,]\d{2}\s*руб',
        r'\d+\s*р\.',
        r'\d+\s*руб',
        r'ИТОГО\s*\d+',
        r'СУММА\s*\d+',
        r'\d+[\.,]\d{2}\s*₽',
    ]
    for pattern in patterns:
        if re.search(pattern, text, re.IGNORECASE):
            return True
    return False

@dp.message(Command("start"))
async def start_command(message: types.Message):
    await message.answer(
        "Привет!\n\n"
        "Отправь мне несколько фото одним сообщением (чек + фото товаров).\n"
        "Я сам найду чек и отправлю первые 2 строчки."
    )

@dp.message(lambda message: message.photo is not None)
async def handle_photos(message: types.Message):
    # Проверка на существование бота
    if message.bot is None:
        logging.error("Bot is None")
        return
    
    await message.bot.send_chat_action(chat_id=message.chat.id, action="typing")
    
    if not message.photo:
        return
    
    for photo in message.photo:
        try:
            file = await message.bot.get_file(photo.file_id)
            
            # Проверка, что file_path не None
            if file.file_path is None:
                logging.error("File path is None")
                continue
                
            file_path = await message.bot.download_file(file.file_path)
            
            # Проверка, что file_path не None
            if file_path is None:
                logging.error("Failed to download file")
                continue
            
            # Открываем изображение
            image = Image.open(file_path)
            image = preprocess_image(image)
            
            recognized_text = pytesseract.image_to_string(image, lang="rus")
            
            if looks_like_receipt(recognized_text):
                lines = recognized_text.split('\n')
                
                non_empty_lines = []
                for line in lines:
                    if line.strip():
                        non_empty_lines.append(line)
                    if len(non_empty_lines) >= 2:
                        break
                
                if len(non_empty_lines) >= 2:
                    result = f"{non_empty_lines[0].strip()}\n{non_empty_lines[1].strip()}"
                elif len(non_empty_lines) == 1:
                    result = non_empty_lines[0].strip()
                else:
                    result = ""
                
                if result:
                    await message.reply(f"📄 Чек:\n{result}")
                else:
                    await message.reply("❌ Нашёл чек, но не смог распознать текст.")
                return
                
        except Exception as e:
            logging.error(f"Ошибка: {e}")
            continue

async def main():
    print("Бот запущен!")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())