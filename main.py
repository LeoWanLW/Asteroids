from datetime import datetime, timezone
from typing import List, Union

from prettytable import PrettyTable
from telebot import TeleBot

from api import get_data_approach
from config import BOT_TOKEN  # (to use for local host, to comment for "replit.com")
from config import DIST, DIAM
from db_query import add_user_to_db, get_iau_numbers, select_dist_diam
from db_query import get_history, write_history, sbdb_update


# Количество символов в сообщении от телеграм-бота ограничено: <= 4096 !

# Пояснения к таблицам, выводимым пользователю:

info_dist_diam = "\nГде: 'Расст-е' - минимальное расстояние сближения с Землёй (LD); \
'Диаметр' - средний диаметр астероида (км); 'Период' - период обращения астероида \
вокруг Солнца (сутки)."

info_date = "\nГде: 'Дата' - дата потенциально опасного сближения астероида с Землёй; \
'Расст-е' - соответствующее расстояние сближения (LD); 'Диаметр' - средний диаметр \
астероида (км)."

cache_dict = {"dist": {}, "diam": {}, "custom": {}, "dates": {}}  # кэш

iau_numbers_list = get_iau_numbers()  # Получаем список 'IAU_Namber' из локальной БД


def get_date_time() -> str:
    """Форматируем дату в строку по заданному шаблону."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%d_%H:%M (UTC)")


def verify_input_data(data: str, limit: int) -> Union[int, str]:
    
    """Проверяем правильность введённых пользователем данных (должны быть целые числа,
    удовлетворяющие условиям команд). Возвращаем правильно введённое число, либо строку
    с ошибкой."""

    try:
        value = int(data)
        if 0 < value <= limit:
            return value
        else:
            return "Введённое число не удовлетворяет условию."
    except (TypeError, ValueError) as err:
        error = f"Введённые символы не распознаны как целое число. Error: {str(err)}."
        return error


def draw_table(rows: List[Union[tuple, list]], flag: int) -> str:
    
    """Рисуем таблицу с данными. Если флаг=0, то для выборки по расстоянию и/или
    диаметру. Если флаг=1, то для выборки по датам сближения. Если флаг=2, то для
    выборки истории запросов."""

    table = PrettyTable()
    if flag == 0:
        table.field_names = ["Номер","Расст-е", "Диаметр", "Период"]
        table.align["Номер"] = "l"
        table.align["Расст-е"] = "r"
        table.align["Диаметр"] = "r"
        table.align["Период"] = "r" 
    elif flag == 1:
        table.field_names = ["Номер", "Дата", "Расст-е", "Диаметр"]
        table.align["Номер"] = "l"
        table.align["Дата"] = "l"
        table.align["Расст-е"] = "r"
        table.align["Диаметр"] = "r"
    elif flag == 2:
        table.field_names = ["Дата", "Команда", "Параметры"]
        table.align = "l"
    table.add_rows(rows)

    return f"```\n{table}\n```"


def sel_iaunum_from_rowdata(data_list: List[Union[tuple, list]]) -> str:

    """Для записи в историю выбираем из результата, предоставленного юзеру, учётные
    номера астероидов."""
    
    iaunum_list = []
    for elem in data_list:
        iaunum_list.append(elem[0])
    return str(iaunum_list)


def sel_date_from_rowdata(data_list: List[Union[tuple, list]]) -> str:

    """Для записи в историю выбираем из результата, предоставленного юзеру, даты
    сближений астероида с Землёй."""

    dates_list = []
    for elem in data_list:
        dates_list.append(elem[1])
    return str(dates_list)


# Asteroids_Approach_bot@LW_draft_bot
bot = TeleBot(token=BOT_TOKEN)  # (to use for local host)
# bot = TeleBot(token=environ["BOT_TOKEN"])  # (to use for "replit.com")


@bot.message_handler(commands=["help", "start"])
def send_help(message):

    add_user_to_db(message.from_user.id, message.from_user.first_name,
                   message.from_user.last_name, message.from_user.username)

    bot.reply_to(message, """Привет! В нашей Солнечной системе существуют астероиды \
(малые небесные тела), приближающиеся к Земле на потенциально опасное расстояние, эти \
астероиды астрономы обозначают - 'PHAs' \
(https://cneos.jpl.nasa.gov/about/neo_groups.html). Для ознакомления с указанного \
сайта выбраны те, которые имеют диаметр более 1 км (их 78 шт.). Для получения \
детальной информации воспользуйтесь командами:
    /dist - наименьшие расстояния сближения астероидов (PHAs) с Землёй;
    /diam - наибольшие по диаметру астероиды (PHAs);
    /custom - сочетание команд 'diam' и 'dist';
    /dates - даты сближений конкретного астероида (PHAs) с Землёй;
    /history - история запросов.
Команду '/dates' следует вводить после просмотра списков астероидов предшествующими \
командами (когда уже есть сохранённые номера заинтересовавших астероидов).""")


@bot.message_handler(commands=["dist"])
def reply_to_dist(message):

    bot.reply_to(message, "Введите расстояние: целое число от 1 до 20. Бот выберет \
PHAs, которые приближаются к Земле на расстояние меньшее или равное указанному. \
Единица измерения: LD - расстояние от Земли до Луны (лунное расстояние). Сохраните \
номера заинтересовавших PHAs для использования в дальнейшем (в команде /dates).")

    bot.register_next_step_handler(message, dist_or_diam, cmd="dist", lim=DIST)


@bot.message_handler(commands=["diam"])
def reply_to_diam(message):

    bot.reply_to(message, "Введите диаметр: целое число от 1 до 5. Бот выберет PHAs \
диаметром более или равным указанному. Единица измерения: км. Сохраните номера \
заинтересовавших PHAs для использования в дальнейшем (в команде /dates).")

    bot.register_next_step_handler(message, dist_or_diam, cmd="diam", lim=DIAM)


def dist_or_diam(message, cmd: str, lim: int) -> None:

    """Выполнение команд /dist, /diam после ввода пользователем запрашиваемых данных.
    Проверяем данные, при неправильном вводе вызываем заново команду. Если данные
    корректны, пробуем взять необходимую инф. из кэша. Если в кэше отсутствует, делаем
    запрос к локальной БД, в случае успеха записываем инф. в кэш. Выдаём пользователю.
    Возможные ошибки обрабатываем."""

    result = verify_input_data(message.text, lim)

    if isinstance(result, int):

        date_time = get_date_time()

        if result in cache_dict[cmd]:
            data_list = cache_dict[cmd][result]
            data = draw_table(data_list, 0) + info_dist_diam
            bot.reply_to(message, data, parse_mode="Markdown")
            iau_num_str = sel_iaunum_from_rowdata(data_list)
            write_history((date_time, cmd, str(result), iau_num_str, "",
                           message.from_user.id))
        else:
            data_list = select_dist_diam((result,), lim)

            if isinstance(data_list, list):
                cache_dict[cmd][result] = data_list
                data = draw_table(data_list, 0) + info_dist_diam
                bot.reply_to(message, data, parse_mode="Markdown")
                iau_num_str = sel_iaunum_from_rowdata(data_list)
                write_history((date_time, cmd, str(result), iau_num_str, "",
                               message.from_user.id))
            else:
                err = f"Извините, попробуйте позже. Ошибка базы данных: {data_list}"
                bot.reply_to(message, err)
                write_history((date_time, cmd, str(result), "", data_list,
                               message.from_user.id))
    else:
        if cmd == "dist":
            bot.reply_to(message, f"Distance: {result}")
            reply_to_dist(message)
        elif cmd == "diam":
            bot.reply_to(message, f"Diameter: {result}")
            reply_to_diam(message)


@bot.message_handler(commands=["custom"])
def reply_to_custom(message):

    bot.reply_to(message, "Введите расстояние: целое число от 1 до 20 и через пробел \
диаметр: целое число от 1 до 5. Бот выберет PHAs, которые приближаются к Земле на \
расстояние меньшее или равное, и диаметр которых более или равен, указанным \
параметрам. Единицы измерения: расстояние - LD (лунное расстояние); диаметр - км. \
Сохраните номера заинтересовавших PHAs для использования в дальнейшем (в команде \
/dates).")

    bot.register_next_step_handler(message, dist_and_diam)


def dist_and_diam(message) -> None:

    """Выполнение команды /custom (сочетание команд /dist и /diam). Алгоритм аналогичен
    функции 'dist_or_diam' выше. Отличие только в том, что делаем доп. проверку
    полученного из локальной БД списка на наличие содержимого: список может быть пуст,
    если не найдутся объекты, удовлетворяющие обоим условиям."""

    if " " in message.text.strip():
        dist, diam = message.text.split(maxsplit=1)
        rslt_1 = verify_input_data(dist, DIST)
        rslt_2 = verify_input_data(diam, DIAM)

        if isinstance(rslt_1, int) and isinstance(rslt_2, int):

            result = (rslt_1, rslt_2)
            date_time = get_date_time()

            if result in cache_dict["custom"]:
                data_list = cache_dict["custom"][result]
                data = draw_table(data_list, 0) + info_dist_diam
                bot.reply_to(message, data, parse_mode="Markdown")
                iau_num_str = sel_iaunum_from_rowdata(data_list)
                write_history((date_time, "custom", str(result), iau_num_str, "",
                               message.from_user.id))
            else:
                data_list = select_dist_diam(result, DIST + DIAM)

                if isinstance(data_list, list):
                    if data_list:
                        cache_dict["custom"][result] = data_list
                        data = draw_table(data_list, 0) + info_dist_diam
                        bot.reply_to(message, data, parse_mode="Markdown")
                        iau_num_str = sel_iaunum_from_rowdata(data_list)
                        write_history((date_time, "custom", str(result), iau_num_str,
                                       "", message.from_user.id))
                    else:
                        mess = "Отсутствуют объекты, удовлетворяющие обоим условиям."
                        bot.reply_to(message, mess)
                        write_history((date_time, "custom", str(result), mess, "",
                                       message.from_user.id))
                        reply_to_custom(message)
                else:
                    err = \
                        f"Извините, попробуйте позже. Ошибка базы данных: {data_list}"
                    bot.reply_to(message, err)
                    write_history((date_time, "custom", str(result), "", data_list,
                                   message.from_user.id))
        else:
            err = ""
            if isinstance(rslt_1, str):
                err = f"Distance: {rslt_1}"
            if isinstance(rslt_2, str):
                err = err + f" Diameter: {rslt_2}"
            bot.reply_to(message, err)
            reply_to_custom(message)
    else:
        bot.reply_to(message, "Ошибка: значения должны быть разделены пробелом.")
        reply_to_custom(message)


@bot.message_handler(commands=["dates"])
def reply_to_dates(message):

    bot.reply_to(message, "Введите, сохранённый ранее номер интересующего PHAs. Бот \
выберет даты потенциально опасных сближений астероида с Землёй в двадцатом, двадцать \
первом и втором столетиях.")

    bot.register_next_step_handler(message, dates_approach)


def dates_approach(message) -> None:

    """Выполнение команды /dates. При старте бота запрашивается из локальной БД список
    учётных номеров имеющихся астероидов и сохраняется в 'iau_numbers_list'. Проверяем
    есть ли в нём номер полученный от пользователя. Если нет - вызываем заново команду,
    при наличии - делаем запрос целевому сайту о сближениях данного астероида с Землёй
    в 20-м - 22-м веках. Возможные ошибки обрабатываем."""

    date_time = get_date_time()
    iau_num = message.text

    if isinstance(iau_numbers_list, list):
        if iau_num in iau_numbers_list:

            data_list = get_data_approach(iau_num)

            if data_list:
                data = draw_table(data_list, 1) + info_date
                bot.reply_to(message, data, parse_mode="Markdown")
                date_fetch = sel_date_from_rowdata(data_list)
                write_history((date_time, "dates", iau_num, date_fetch, "",
                               message.from_user.id))
            else:
                mess = "Опасные сближения с Землёй для указанного астероида в 20 - 22 \
веках отсутствуют."
                bot.reply_to(message, mess)
                write_history((date_time, "dates", iau_num, mess, "",
                               message.from_user.id))
        else:
            bot.reply_to(message, f"Введённый номер астероида '{iau_num}' \
отсутствует в базе данных. Попробуйте ещё, например для астероида 'Икарус', введите \
его номер: 1566.")
            reply_to_dates(message)

    else:
        bot.reply_to(message,
                     f"Ошибка базы данных: {iau_numbers_list}. Попробуйте позже.")
        write_history((date_time, "dates", iau_num, "", iau_numbers_list,
                       message.from_user.id))


@bot.message_handler(commands=["history"])
def reply_to_history(message):

    history_list = get_history(message.from_user.id)

    if isinstance(history_list, list):
        bot.reply_to(message, draw_table(history_list, 2), parse_mode="Markdown")
    else:
        bot.reply_to(message, history_list)


# service command, not for user
@bot.message_handler(commands=["sbdb_update"])
def update_quiet(message):
    sbdb_update()
    for key in cache_dict:
        cache_dict[key] = {}
    bot.reply_to(message, "See file 'SBDB.log'")


@bot.message_handler()
def reply_if_unknown(message):
    bot.reply_to(message, "Команда не распознана. Попробуйте ввести /help.")


if __name__ == "__main__":
    bot.infinity_polling()

