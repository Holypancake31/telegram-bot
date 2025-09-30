import telebot
import sounddevice as sd
import numpy as np
import scipy.io.wavfile as wav
import speech_recognition as sr
import random
import os

TOKEN = '8179970464:AAG6I8bD99ZnbdyjH2AUdSl2bsoS3LQbm9s'
bot = telebot.TeleBot(TOKEN)

# Настройки записи
DURATION = 6
SAMPLE_RATE = 44100
FILENAME = "output.wav"

# Словарь слов по уровням сложности (расширенный)
WORDS_BY_LEVEL = {
    "easy": {
        "cat": "кот", "dog": "собака", "apple": "яблоко", "milk": "молоко", "sun": "солнце",
        "car": "машина", "water": "вода", "bird": "птица"
    
    },
    "medium": {
        "banana": "банан", "school": "школа", "friend": "друг", "window": "окно", "yellow": "жёлтый",
        "book": "книга", "music": "музыка", "city": "город", "computer": "компьютер", "table": "стол",
    },
    "hard": {
        "technology": "технология", "university": "университет", "information": "информация",
        "pronunciation": "произношение", "imagination": "воображение", "concept": "концепция",
        "abstraction": "абстракция", "architecture": "архитектура", "philosophy": "философия",
        "psychology": "психология", "epistemology": "эпистемология", "ontology": "онтология",
        "hermeneutics": "герменевтика", "semantics": "семантика"
    }
}

# Инициализация пользовательских данных
user_data = {}


# Функция для записи и распознавания речи
def record_and_recognize(chat_id, phrase=None, language="ru-RU"):
    bot.send_message(chat_id, 'Говорите...')
    if phrase:
        bot.send_message(chat_id, f"Скажите: '{phrase}'")

    try:
        recording = sd.rec(int(DURATION * SAMPLE_RATE), samplerate=SAMPLE_RATE, channels=1, dtype='int16')
        sd.wait()

        wav.write(FILENAME, SAMPLE_RATE, recording)
        bot.send_message(chat_id, "Запись завершена, распознаём...")

        recognizer = sr.Recognizer()
        with sr.AudioFile(FILENAME) as source:
            audio = recognizer.record(source)
        text = recognizer.recognize_google(audio, language=language)
        bot.send_message(chat_id, f"Вы сказали: {text}")
        return text.lower()

    except sr.UnknownValueError:
        bot.send_message(chat_id, "Не удалось распознать речь.")
        return None
    except sr.RequestError as e:
        bot.send_message(chat_id, f"Ошибка сервиса распознавания: {e}")
        return None
    except Exception as e:
        bot.send_message(chat_id, f"Произошла ошибка во время записи или распознавания речи: {e}")
        return None
    finally:
        try:
            os.remove(FILENAME)  # Безопасное удаление файла
        except OSError as e:
            print(f"Ошибка удаления файла {FILENAME}: {e}")


# Обработчик команды /start
@bot.message_handler(commands=['start'])
def start(message):
    chat_id = message.chat.id
    markup = telebot.types.ReplyKeyboardMarkup(one_time_keyboard=True, resize_keyboard=True)
    buttons = [telebot.types.KeyboardButton(level.capitalize()) for level in WORDS_BY_LEVEL.keys()]
    markup.add(*buttons)
    bot.send_message(chat_id, "Привет! Это игра на проверку произношения слов! Проговорите слова которые будет предлагать вам бот на английском и проверьте свой уровень знаний.  Выберите уровень сложности:", reply_markup=markup)
    user_data[chat_id] = {}  # Инициализация данных пользователя


# Обработчик выбора уровня сложности
@bot.message_handler(func=lambda message: message.text.lower() in WORDS_BY_LEVEL.keys())
def choose_level(message):
    chat_id = message.chat.id
    level = message.text.lower()
    user_data[chat_id]['level'] = level
    user_data[chat_id]['words'] = list(WORDS_BY_LEVEL[level].keys())
    random.shuffle(user_data[chat_id]['words'])
    user_data[chat_id]['score'] = 0
    user_data[chat_id]['errors'] = 0
    user_data[chat_id]['correct_answers'] = []
    user_data[chat_id]['incorrect_answers'] = []
    user_data[chat_id]['round'] = 0

    bot.send_message(chat_id, f"Вы выбрали уровень: {level.capitalize()}. Начинаем! У вас будет шесть секунд на произношение каждого слова.")
    next_round(chat_id)


# Функция для проведения следующего раунда
def next_round(chat_id):
    user = user_data.get(chat_id)
    if not user:
        bot.send_message(chat_id, "Пожалуйста, начните игру с команды /start")
        return  # Прекратить, если нет данных пользователя
    round_num = user['round']
    words = user['words']
    level = user['level']

    if round_num < len(words):
        word_en = words[round_num]
        word_ru = WORDS_BY_LEVEL[level][word_en]
        bot.send_message(chat_id, f"Раунд {round_num + 1}/{len(words)}. Произнесите: {word_en} ({word_ru})")

        recognized_text = record_and_recognize(chat_id, phrase=word_en, language="en-EN")  # Передаем слово для подсказки
        if recognized_text:
            check_answer(chat_id, word_en, recognized_text)
        else:
            user['errors'] += 1
            user['incorrect_answers'].append(f"{word_ru}: {word_en} (Не распознано)")
            bot.send_message(chat_id, f"Время вышло или не удалось распознать. Правильный ответ: {word_en}.")

        user['round'] += 1
        next_round(chat_id)
    else:
        end_game(chat_id)


# Функция для проверки ответа пользователя
def check_answer(chat_id, word, recognized_text):
    user = user_data[chat_id]
    level = user['level']
    word_ru = WORDS_BY_LEVEL[level][word]

    if recognized_text == word.lower():
        user['score'] += 1
        user['correct_answers'].append(f"{word_ru}: {word}")
        bot.send_message(chat_id, "Правильно!")
    else:
        user['errors'] += 1
        user['incorrect_answers'].append(f"{word_ru}: {recognized_text} - {word}")
        bot.send_message(chat_id, f"Неправильно.  Вы сказали: {recognized_text}, на самом деле: {word}")


# Функция для завершения игры и вывода статистики
def end_game(chat_id):
    user = user_data.get(chat_id)
    if not user:
        bot.send_message(chat_id, "Пожалуйста, начните игру с команды /start")
        return

    score = user['score']
    errors = user['errors']
    correct = "\n".join(user['correct_answers']) or "Нет правильных ответов."
    incorrect = "\n".join(user['incorrect_answers']) or "Нет неправильных ответов."

    message = (
        "--- Статистика ---\n"
        f"Правильно: {score}\n"
        f"Ошибки: {errors}\n\n"
        "--- Правильные ответы ---\n"
        f"{correct}\n\n"
        "--- Неправильные ответы ---\n"
        f"{incorrect}"
    )
    bot.send_message(chat_id, message)
    del user_data[chat_id]  # Удаление данных пользователя


# Обработчик любого текста (если уровень не выбран)
@bot.message_handler(func=lambda message: True)
def echo_all(message):
    bot.reply_to(message, "Пожалуйста, выберите уровень сложности или используйте команду /start, чтобы начать игру и выбрать уровень.")


if __name__ == "__main__":
     try:
        bot.infinity_polling()
     except Exception as e:
        print(f"Произошла ошибка: {e}")
