
from datetime import datetime, timezone
from os import sep
from sqlite3 import connect, DatabaseError, Error
from typing import List, Tuple, Union

from api import get_data_sbdb
from config import DIST, DIAM

# Path to DataBase
DB_PATH = f"database{sep}SBDB.sqlite3"
DB_LOG = f"database{sep}SBDB.log"

# DataBase columns, rows:
DB_COLS_NAME = ("SPK_ID", "IAU_Number", "IAU_Name", "Kind", "Orbit_Class",
                "Diameter_km", "MOID_LD", "MOID_au", "Absolute_Magnitude_H",
                "Geometric_Albedo", "Eccentricity_e", "Perihelion_Distance_q_au",
                "Aphelion_Distance_Q_au", "Orbital_Period_d", "PHA")

DB_COLS_COUNT = 15
DB_ROWS_COUNT = 78

# SPK-ID: Spacecraft and Planet Kernel Identifier (relation SPK file)
# IAU: International Astronomical Union
# MOID: Minimum Orbit Intersection Distance


def add_user_to_db(id_num: int, firstname: str, lastname: str, nickname: str) -> None:
    
    """При получении команд /start или /help проверяем наличие в БД пользователя,
    при отсутствии - добавляем, если возникла ошибка - записываем в лог-файл."""
    
    db_local_con = connect(DB_PATH)
    db_pen = db_local_con.cursor()

    with open(DB_LOG, mode="a", encoding="utf8") as log:
        try:
            query = "SELECT User_ID FROM Users WHERE User_ID = ?;"
            db_pen.execute(query, (id_num,))

            if db_pen.fetchone() is None:
                data = (id_num, firstname, lastname, nickname)
                query = "INSERT INTO Users (User_ID, User_Fname, User_Lname,\
                                            User_Nname) VALUES (?, ?, ?, ?);"
                db_pen.execute(query, data)
                db_local_con.commit()

        except DatabaseError as err:

            error = f"\nОшибка при добавлении в БД нового пользователя: \
({id_num}: {firstname})\nSQLite Database Error: {str(err)}\n"
            log.write(error)

        except Error as err:

            error = f"\nОшибка при добавлении в БД нового пользователя: \
({id_num}: {firstname})\nSQLite Other Error: {str(err)}\n"
            log.write(error)

    db_pen.close()
    db_local_con.close()


def get_iau_numbers() -> Union[List[str], str]:
    
    """При старте бота получаем из локальной БД список учётных номеров астероидов -
    'IAU_Namber'. Данный список используем для проверки введённых пользователем
    данных в команде /dates."""
    
    db_local_con = connect(DB_PATH)
    db_pen = db_local_con.cursor()
    
    try:
        query = "SELECT IAU_Number FROM SBDB_main;"
        db_pen.execute(query)
        result = [elem[0] for elem in db_pen]
    
    except DatabaseError as err:
        result = f"SQLite Database Error: {str(err)}"
    
    except Error as err:
        result = f"SQLite Other Error: {str(err)}"
    
    finally:
        db_pen.close()
        db_local_con.close()

    return result


def select_dist_diam(limit: Tuple[int, ...], flag: int) -> Union[List[tuple], str]:
    
    """Выбираем из БД астероиды соответствующие заданным пользователем параметрам:
    (расстояние сближения, диаметр астероида, либо их сочетание). Выдаём результат -
    кортеж данных, либо строку с ошибкой."""

    db_local_con = connect(DB_PATH)
    db_pen = db_local_con.cursor()

    try:
        query_com = "SELECT IAU_Number, MOID_LD, Diameter_km, Orbital_Period_d FROM\
            SBDB_main WHERE "
        query_dist = "MOID_LD <= ?"
        query_diam = "Diameter_km >= ?"

        if flag == DIST:
            query = query_com + query_dist + ";"
        elif flag == DIAM:
            query = query_com + query_diam + ";"
        elif flag == DIST + DIAM:
            query = query_com + query_dist + " AND " + query_diam + ";"
        else:
            query = ""

        data = limit
        db_pen.execute(query, data)
        result = db_pen.fetchall()

    except DatabaseError as err:
        result = f"SQLite Database Error: {str(err)}"

    except Error as err:
        result = f"SQLite Other Error: {str(err)}"

    finally:
        db_pen.close()
        db_local_con.close()

    return result


def write_history(data_tuple: tuple) -> None:

    """Запись истории запросов в базу данных (отдельная таблица). Либо в лог-файл
    при неудаче."""

    db_local_con = connect(DB_PATH)
    db_pen = db_local_con.cursor()

    with open(DB_LOG, mode="a", encoding="utf8") as log:
        try:
            query = "INSERT INTO Query_History (Date, Command, Parameter, Result,\
                Error, User_ID) VALUES (?, ?, ?, ?, ?, ?)"

            db_pen.execute(query, data_tuple)
            db_local_con.commit()

        except DatabaseError as err:

            error = "".join(["\nОшибка при вставке в БД строки с истортей:\n",
                str(data_tuple), "\nSQLite Database Error: ", str(err), "\n"])
            log.write(error)

        except Error as err:

            error = "".join(["\nОшибка при вставке в БД строки с истортей:\n",
                str(data_tuple), "\nSQLite Other Error: ", str(err), "\n"])
            log.write(error)

    db_pen.close()
    db_local_con.close()


def get_history(user_id: int) -> Union[List[list], str]:

    """Выгрузка из локальной БД истории запросов пользователя. Принимаемый параметр -
    ID пользователя, возвращаем список истории запросов(дата, команда, параметры),
    либо строку с ошибкой."""

    db_local_con = connect(DB_PATH)
    db_pen = db_local_con.cursor()

    try:
        query = "SELECT Date, Command, Parameter FROM Query_History WHERE User_ID = ?\
            ORDER BY ID DESC LIMIT 80;"
        db_pen.execute(query, (user_id,))

        result = [[elem[0][:10], elem[1], elem[2]] for elem in db_pen]

    except DatabaseError as err:
        result = f"Ошибка при извлечении данных. SQLite Database Error: {str(err)}"

    except Error as err:
        result = f"Ошибка при извлечении данных. SQLite Other Error: {str(err)}"

    finally:
        db_pen.close()
        db_local_con.close()

    return result


def sbdb_update() -> None:  # service function, not for user
    
    """Обновление базы данных астероидов PHAs: основная таблица БД - 'SBDB_main'."""

    def convert_str_to_float(data_list: list) -> list:
        
        """В списке, полученных с удалённого ресурса данных, конвертируем тип элементов
        из текста в число (элементы, которые в локальной базе данных имеют тип REAL).
        Тип 'SPK_ID' и на удалённом ресурсе, и в БД - INT."""

        start = 5  # convert begin
        stop = 14  # convert end

        result = data_list[:start]

        for j in range(start, stop):

            if data_list[j] is not None:
                try:
                    value = float(data_list[j])
                    result.append(value)
                except (TypeError, ValueError) as err:
                    result.append(data_list[j])
                    print("ConvertError:", str(err))
            else:
                result.append(data_list[j])

        result.extend(data_list[stop:])

        return result

    def compare_row_and_set(row_remote: list, row_local: tuple) -> None:
        
        """Сравниваем значения строки (списка) данных удалённого ресурса и локальной
        базы данных. При несовпадении обновляем БД и записываем в логфайл."""

        for j in range(1, DB_COLS_COUNT):
            if (row_remote[j] is not None) and (row_remote[j] != row_local[j]):

                data = (row_remote[j], row_remote[0])
                query = f"UPDATE SBDB_main SET {DB_COLS_NAME[j]} = ? WHERE SPK_ID = ?;"
                db_pen.execute(query, data)
                db_local_con.commit()

                log_rec = f"For SPK_ID '{row_local[0]}' parameter '{DB_COLS_NAME[j]}' \
set '{row_remote[j]}'\n"
                log.write(log_rec)

    def compare_col_id_and_ins_del(source: list, target: list,
                                   source_full: List[list]) -> None:
        """Сравниваем удалённую и локальную БД по первичному ключу 'SPK_ID': появились
        ли новые строки (астероиды), удовлетворяющие заданным условиям, или (что мало
        вероятно) какие-либо пропали. При необходимости добавляем/удаляем строки.
        Записываем в логфайл. 'source' и 'target' это списки 'SPK_ID' с целевого сайта
        и из локальной БД."""

        new_ids = list(set(source) - set(target))
        lost_ids = list(set(target) - set(source))

        if new_ids:
            for elem in new_ids:
                for lst in source_full:
                    if lst[0] == elem:

                        conv_lst = convert_str_to_float(lst)
                        data = tuple(conv_lst)
                        query = "INSERT INTO SBDB_main VALUES\
                            (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?);"
                        db_pen.execute(query, data)
                        db_local_con.commit()

                        query = "SELECT * FROM SBDB_main ORDER BY SPK_ID ASC;"
                        db_pen.execute(query)
                        db_local_con.commit()

                        log.write(f"Inserted row: {lst}\n")

        if lost_ids:
            for elem in lost_ids:
                data = (elem,)

                query = "SELECT * FROM SBDB_main WHERE SPK_ID = ?;"
                db_pen.execute(query, data)
                deleted = db_pen.fetchone()

                query = "DELETE FROM SBDB_main WHERE SPK_ID = ?;"
                db_pen.execute(query, data)
                db_local_con.commit()

                log.write(f"Deleted row: {deleted}\n")

    data_dict = get_data_sbdb()
    # get JSON data from remote resource by means of function from 'api,py'

    if isinstance(data_dict, dict):

        data_list_nest = data_dict["data"]  # the data itself (list of lists)
        data_list_id = [elem[0] for elem in data_list_nest]  # list of 'SPK_ID'

        db_local_con = connect(DB_PATH)
        db_pen = db_local_con.cursor()

        with open(DB_LOG, mode="a", encoding="utf8") as log:

            log_rec = "".join(
                ["\n", datetime.now(timezone.utc).strftime("%Y-%m-%d_%H:%M (UTC)\n"),
                 "Update SBDB ", str(data_dict["signature"]), "\nReceived rows: ",
                 str(data_dict["count"]), "\nUpdates:\n"]
            )
            log.write(log_rec)

            try:
                # from local DB:
                query = "SELECT SPK_ID FROM SBDB_main;"
                db_pen.execute(query)
                record_id = [elem[0] for elem in db_pen]

                # compare 'SPK_ID' from remote resource and local BD:
                if data_list_id == record_id:

                    for row in data_list_nest:

                        conv_list = convert_str_to_float(row)

                        # from local DB:
                        data = (row[0],)
                        query = "SELECT * FROM SBDB_main WHERE SPK_ID = ?;"
                        db_pen.execute(query, data)
                        record_row = db_pen.fetchone()

                        compare_row_and_set(conv_list, record_row)
                else:
                    compare_col_id_and_ins_del(data_list_id, record_id, data_list_nest)

            except DatabaseError as err:
                log.write(f"SQLite Database Error: {str(err)}\n")

            except Error as err:
                log.write(f"SQLite Other Error: {str(err)}\n")

        db_pen.close()
        db_local_con.close()

