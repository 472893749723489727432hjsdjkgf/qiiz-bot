import logging
import asyncio
from aiogram import Bot, Dispatcher, types
from aiogram.filters.command import Command
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.memory import MemoryStorage
from test_py import TestGenerator

class TestStates(StatesGroup):
    choosing_level = State()
    choosing_language = State()
    taking_test = State()

test_gen = TestGenerator()

option = [
    [KeyboardButton(text="Да✅")],
    [KeyboardButton(text="Нет❌")]
]
keyboard_option = ReplyKeyboardMarkup(keyboard=option, resize_keyboard=True)

logging.basicConfig(level=logging.INFO)

variable_start = [
    [KeyboardButton(text="Пройти тест")],
    [KeyboardButton(text="Профиль")],
    [KeyboardButton(text="help")]
]

variable_languages = [
    [KeyboardButton(text="Python🐍")],
    [KeyboardButton(text="C++")],
    [KeyboardButton(text="Java☕️")]
]

variable_level_difficulty = [
    [KeyboardButton(text="Easy")],
    [KeyboardButton(text="Medium")],
    [KeyboardButton(text="Hard")]
]

keyboard_languages = ReplyKeyboardMarkup(keyboard=variable_languages, resize_keyboard=True)
keyboard_level = ReplyKeyboardMarkup(keyboard=variable_level_difficulty, resize_keyboard=True)
keyboard_start = ReplyKeyboardMarkup(keyboard=variable_start, resize_keyboard=True)

TOKEN = "API-KEY"

bot = Bot(token=TOKEN)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)

@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    await message.answer("Привет, я провожу опросы, выбери нужный пункт", reply_markup=keyboard_start)

@dp.message(lambda message: message.text == "Пройти тест")
async def cmd_take_the_test(message: types.Message, state: FSMContext):
    await message.answer("Отлично, выбери сложность теста", reply_markup=keyboard_level)
    await state.set_state(TestStates.choosing_level)

@dp.message(TestStates.choosing_level)
async def cmd_level(message: types.Message, state: FSMContext):
    if message.text in ["Easy", "Medium", "Hard"]:
        await state.update_data(level=message.text)
        await message.answer("Отлично, выберите язык программирования", reply_markup=keyboard_languages)
        await state.set_state(TestStates.choosing_language)
    else:
        await message.answer("Пожалуйста, выберите корректное значение из предложенных")

@dp.message(TestStates.choosing_language)
async def cmd_language(message: types.Message, state: FSMContext):
    language_map = {
        "Python🐍": "Python",
        "C++": "C++", 
        "Java☕️": "Java"
    }
    
    if message.text in language_map:
        data = await state.get_data()
        level = data.get("level")
        language = language_map[message.text]
        

        try:
            questions = test_gen.generate_test(language, level, 10)
            await state.update_data(
                questions=questions,
                language=language,
                level=level,
                current_question=0,
                user_answers=[]
            )
            await message.answer("Отлично, составляю тест...")
            await send_question(message, state)
            await state.set_state(TestStates.taking_test)
        except ValueError as e:
            await message.answer(f"Ошибка: {e}")
    else:
        await message.answer("Пожалуйста, выберите язык из предложенных")

async def send_question(message: types.Message, state: FSMContext):
    data = await state.get_data()
    questions = data.get("questions", [])
    current = data.get("current_question", 0)
    
    if current < len(questions):
        question = questions[current]
        

        options_keyboard = []
        for i, option_text in enumerate(question["options"]):
            options_keyboard.append([KeyboardButton(text=f"{i+1}. {option_text}")])
        
        keyboard = ReplyKeyboardMarkup(keyboard=options_keyboard, resize_keyboard=True)
        
        await message.answer(
            f"Вопрос {current + 1}/{len(questions)}:\n\n"
            f"{question['question']}",
            reply_markup=keyboard
        )
    else:

        await finish_test(message, state)

@dp.message(TestStates.taking_test)
async def process_test_answer(message: types.Message, state: FSMContext):
    data = await state.get_data()
    current = data.get("current_question", 0)
    questions = data.get("questions", [])
    user_answers = data.get("user_answers", [])
    
  
    try:
        # Ищем цифру в начале сообщения
        answer_text = message.text.strip()
        if answer_text and answer_text[0].isdigit():
            answer_num = int(answer_text[0])
            if 1 <= answer_num <= 4:  
                user_answers.append(answer_num - 1)  
                
                await state.update_data(
                    current_question=current + 1,
                    user_answers=user_answers
                )
                
                await send_question(message, state)
                return
    except (ValueError, IndexError):
        pass
    

    await message.answer("Пожалуйста, выберите ответ из предложенных вариантов (нажмите на кнопку)")

async def finish_test(message: types.Message, state: FSMContext):
    data = await state.get_data()
    questions = data.get("questions", [])
    user_answers = data.get("user_answers", [])
    language = data.get("language", "Unknown")
    level = data.get("level", "Unknown")
    
    if len(user_answers) == len(questions):

        correct, total, results = test_gen.calculate_score(questions, user_answers)
        percentage = (correct / total * 100) if total > 0 else 0
        

        result_message = (
            f"📊 Тест завершен!\n\n"
            f"Язык: {language}\n"
            f"Сложность: {level}\n"
            f"Результат: {correct}/{total}\n"
            f"Процент: {percentage:.1f}%\n\n"
        )
        

        for i in range(min(3, len(questions))):
            q = questions[i]
            user_ans = user_answers[i]
            is_correct = results[i]
            correct_answer = q["correct_answer"]
            
            if is_correct:
                result_message += f"Вопрос {i+1}: {q['question']}\n"
                result_message += f"Ваш ответ: {q['options'][user_ans]}\n"
                result_message += "✅ Правильно\n\n"
            else:
                result_message += f"Вопрос {i+1}: {q['question']}\n"
                result_message += f"Ваш ответ: {q['options'][user_ans]}\n"
                result_message += f"❌ Ошибка. Правильный ответ: {correct_answer}\n\n"
        
        if len(questions) > 3:
            result_message += f"... и еще {len(questions)-3} вопросов\n\n"
        
        result_message += "Хотите пройти еще один тест?"
        
        await message.answer(result_message, reply_markup=keyboard_option)
        await state.clear()
    else:
        await message.answer("Что-то пошло не так. Попробуйте начать тест заново.", reply_markup=keyboard_start)
        await state.clear()

@dp.message(lambda message: message.text in ["Да✅", "Нет❌"])
async def handle_retest(message: types.Message, state: FSMContext):
    if message.text == "Да✅":
        await cmd_take_the_test(message, state)
    else:
        await message.answer("Хорошо, возвращаюсь в главное меню", reply_markup=keyboard_start)

@dp.message(lambda message: message.text == "Профиль")
async def cmd_profile(message: types.Message):
    await message.answer("Функция профиля в разработке...", reply_markup=keyboard_start)

@dp.message(lambda message: message.text == "help")
async def cmd_help(message: types.Message):
    await message.answer(
        "Помощь по боту:\n"
        "1. 'Пройти тест' - начать тестирование\n"
        "2. 'Профиль' - информация о вашем профиле\n"
        "3. 'help' - это сообщение\n\n"
        "Выберите сложность и язык программирования, чтобы начать тест.",
        reply_markup=keyboard_start
    )

@dp.message()
async def handle_unknown(message: types.Message):
    await message.answer("Используйте кнопки для навигации", reply_markup=keyboard_start)

async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())