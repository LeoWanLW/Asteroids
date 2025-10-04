
from os import getenv
from sys import exit

from dotenv import find_dotenv, load_dotenv

if find_dotenv():
    load_dotenv()
else:
    exit("Переменные окружения не загружены, так как отсутствует файл .env")

BOT_TOKEN = getenv("BOT_TOKEN")
# API_KEY = getenv("API_KEY")  # API целевого сайта предоставляется без ключа

# used as "limit" into "main.py" (func. verify_input_data);
# used as "flag" into "db_query.py" (func. select_dist_diam):
DIST = 20
DIAM = 5

