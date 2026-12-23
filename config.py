import os
from dotenv import load_dotenv

# Загружаем переменные из файла .env
load_dotenv()

# Токен бота из файла .env
BOT_TOKEN = os.getenv("BOT_TOKEN")

if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN не найден! Проверь файл .env")

# Настройки группы
GROUP_NAME = "Группа А"          # название группы
TRAINING_TIME = "18:00"          # время тренировки

# Дни недели тренировок (0 = понедельник, 1 = вторник, ...)
# Понедельник=0, Среда=2, Пятница=4
TRAINING_WEEKDAYS = [0, 2, 4]

# Максимум человек на один день
MAX_PER_DAY = 6

# Максимум абонементов у одного участника
MAX_PER_USER = 3
