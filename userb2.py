from telethon import TelegramClient, events
from telethon.tl.functions.channels import CreateChannelRequest
from telethon.tl.functions.messages import SendMessageRequest
from telethon.tl.types import InputPeerUser
from telethon.errors import FloodWaitError
import asyncio
import re
import os
import logging
from dotenv import load_dotenv

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Загрузка переменных окружения
load_dotenv()

api_id = int(os.getenv('API_ID'))
api_hash = os.getenv('API_HASH')
phone = os.getenv('PHONE')

client = TelegramClient('userbot_session', api_id, api_hash)

import datetime

# Флаг для остановки создания
STOP_CREATION = False
IS_BUSY = False

# Функция умного ожидания с проверкой флага
async def smart_sleep(seconds):
    global STOP_CREATION
    for _ in range(int(seconds)):
        if STOP_CREATION: return False
        await asyncio.sleep(1)
    status = True
    if STOP_CREATION: status = False
    return status

# ==== Новая команда .Ncrc ... #X ====
@client.on(events.NewMessage(pattern=r'\.(\d+)crc\s+(.+?)\s+#(\d+)'))
async def mass_create_groups(event):
    global STOP_CREATION, IS_BUSY
    
    if IS_BUSY:
        await event.reply("⚠️ Процесс уже запущен! Используй .stopcrc для остановки.")
        return

    STOP_CREATION = False # Сброс флага
    IS_BUSY = True
    
    try:
        count = int(event.pattern_match.group(1))   # Сколько чатов
        base_title = event.pattern_match.group(2).strip()  # Название до #
        start_num = int(event.pattern_match.group(3))

        status_msg = await event.reply(f'🚀 Начинаю создавать {count} групп, начиная с #{start_num}...')
        logger.info(f"STARTING: Creating {count} groups '{base_title}', starting from #{start_num}")
        
        for i in range(count):
            # Проверка флага перед началом итерации
            if STOP_CREATION:
                now_time = datetime.datetime.now().strftime("%H:%M:%S")
                await status_msg.edit(f"⛔ Остановлено на группе {i}/{count} в {now_time}.")
                IS_BUSY = False
                return

            group_num = start_num + i
            title = f"{base_title} #{group_num}"
            try:
                # Цикл создания с обработкой FloodWait
                while True:
                    if STOP_CREATION: break 
                    
                    try:
                        result = await client(CreateChannelRequest(
                            title=title,
                            about='Авто-группа от бота',
                            megagroup=True
                        ))
                        break # Успех
                    except FloodWaitError as e:
                        logger.warning(f"FloodWait: ждем {e.seconds} секунд...")
                        await status_msg.edit(f"⏳ FloodWait: ждем {e.seconds} сек... (Создано {i}/{count})")
                        # Умное ожидание, которое можно прервать
                        if not await smart_sleep(e.seconds + 5):
                            break # Прервано флагом STOP_CREATION

                if STOP_CREATION:
                    now_time = datetime.datetime.now().strftime("%H:%M:%S")
                    await status_msg.edit(f"⛔ Остановлено на группе {i}/{count} в {now_time}.")
                    IS_BUSY = False
                    return

                chat = result.chats[0]
                
                # Пауза между созданиями (тоже прерываемая)
                if not await smart_sleep(2):
                     now_time = datetime.datetime.now().strftime("%H:%M:%S")
                     await status_msg.edit(f"⛔ Остановлено на группе {i+1}/{count} в {now_time}.")
                     IS_BUSY = False
                     return

                await client.send_message(chat, f"Привет! Ты создан ботом. Группа №{group_num}")
                
                # Обновляем статусное сообщение
                await status_msg.edit(f"✅ Создано: {title} (id: {chat.id}) [{i+1}/{count}]")
                logger.info(f"Created group: {title} ({chat.id})")
                
            except Exception as err:
                logger.error(f"Ошибка при создании '{title}': {err}")
                await status_msg.edit(f"❌ Ошибка с '{title}': {err}")
                if not await smart_sleep(2): 
                    IS_BUSY = False
                    return
        
        await status_msg.edit(f"✅ Готово! Все {count} групп созданы.")
    except Exception as outer_err:
        logger.error(f"Global error in mass_create: {outer_err}")
        await event.reply(f"Ошибка разбора команды: {outer_err}")
    finally:
        IS_BUSY = False

# ==== Старый .crc на одно создание ====
@client.on(events.NewMessage(pattern=r'^\.crc (.+)'))
async def create_group(event):
    group_name = event.pattern_match.group(1).strip()
    if not group_name:
        await event.reply("Пожалуйста, укажи название группы после .crc")
        return
    try:
        result = await client(CreateChannelRequest(
            title=group_name,
            about='Приватная группа',
            megagroup=True
        ))
        chat = result.chats[0]
        await event.reply(f"Группа '{group_name}' успешно создана! (id: {chat.id})")
        await client.send_message(chat, "Привет! Это я, создатель группы 👋")
    except Exception as e:
        await event.reply(f"Ошибка при создании группы: {str(e)}")

# ==== Авто-приветствие в «Избранное» при запуске ====
async def send_startup_message():
    me = await client.get_me()
    name = me.first_name
    message_text = f"Здравствуйте {name}! я готов к работе"
    image_url = "https://img.freepik.com/premium-vector/hello-world-is-simple-word-programmer-s-first-programming_48644-298.jpg"
    await client.send_file('me', image_url, caption=message_text)

# ==== Команда .stopcrc (Остановка) ====
@client.on(events.NewMessage(pattern=r'\.stopcrc'))
async def stop_creation_handler(event):
    global STOP_CREATION, IS_BUSY
    
    if not IS_BUSY:
        await event.reply("Сейчас ничего не создается 🤷‍♂️")
        return

    STOP_CREATION = True
    logger.info("STOP command received. Stopping creation process...")
    await event.delete() # Удаляем сообщение команды, чтобы не мусорить

# ==== Команда /start ====
@client.on(events.NewMessage(pattern=r'/start'))
async def start_command(event):
    await event.reply("Юзербот активен! 🚀")

# ==== Команда /stop ====
@client.on(events.NewMessage(pattern=r'/stop'))
async def stop_command(event):
    await event.reply("Юзербот остановлен! 🛑")
    await client.disconnect()

# ==== Команда /help ====
@client.on(events.NewMessage(pattern=r'/help'))
async def help_command(event):
    text = (
        "<code>/stop</code> - <b>Остановить юзербота</b>\n"
        "\n<code>/help</code> - <b>Показать список команд</b>\n"
        "\n<code>.crc A</code> - <b>Создать группу, где \nA - название</b>\n"
        "\n<code>.Ncrc A #N</code> - <b>Создать несколько групп, где \nN кол-во групп, \nA - название, \n#N - начальный номер</b>\n"
        "\n<code>.stopcrc</code> - <b>⛔ Остановить создание групп</b>"
    )
    # Отправляем без форматирования, чтобы текст можно было скопировать
    await client.send_message(event.chat_id, text, parse_mode='html')


# ==== Запуск юзербота ====
async def main():
    me = await client.get_me()
    logger.info(f'Юзербот запущен под: {me.first_name}')
    await send_startup_message()

with client:
    client.loop.run_until_complete(main())
    client.run_until_disconnected()
