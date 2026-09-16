
from typing import List, Union

from requests import codes, get

# RR - remote resource
RR_API_BASE_URL = "https://ssd-api.jpl.nasa.gov/"

# SBDB - Small-Body DataBase
ADD_URL_SBDB = "sbdb.api"
ADD_URL_SBDB_Query = "sbdb_query.api"

# Small-Body Close-Approach Data
ADD_URL_CAD = "cad.api"

# Коэф. перевода астрономической единицы (au) в лунное расстояние (LD)
coef = 389.17


def get_data_sbdb() -> Union[dict, str]:
    
    """Запрашиваем посредством API сведения о малых небесных телах в соответствии с
    форматом локальной базы данных. Критерии: тип - астероид; наличие признака PHAs;
    диаметр >= 1 км. Эта функция используется в процедуре обновления локальной БД."""

    query_url = RR_API_BASE_URL + ADD_URL_SBDB_Query

    # дополнительные параметры запроса, согласно API сайта
    adds = {
        "fields":
            "spkid,pdes,name,kind,class,diameter,moid_ld,moid,H,albedo,e,q,ad,per,pha",
        "sort": "spkid",
        "sb-kind": "a",
        "sb-group": "pha",
        'sb-cdata': '{"AND":["diameter|GE|1"]}'
    }
    result = get(query_url, params=adds)

    if result.status_code == codes.ok:
        return result.json()
    else:
        result.raise_for_status()
        return "Error: Failed to retrieve data from the remote resource."


def get_data_approach(iau_number: str) -> Union[List[list], str]:

    """Получаем с целевого сайта информацию о сближениях с Землёй астероида,
    выбранного пользователем."""

    query_url = RR_API_BASE_URL + ADD_URL_CAD

    # дополнительные параметры запроса, согласно API сайта
    adds = {
        "des": iau_number,
        "date-min": "1901-01-01",
        "date-max": "2200-01-01",
        "diameter": "true"
        }
    result = get(query_url, params=adds)

    data_list = []

    if result.status_code == codes.ok:

        data_dict_rr = result.json()

        if "data" in data_dict_rr:                       

            data_list_rr = data_dict_rr["data"]

            for j in range(len(data_list_rr)):

                # преобразуем расстояние сближения из (au) в (LD)
                dist = str ( round ( float (data_list_rr[j][4]) * coef, 4 ) )

                # укорачиваем дату (обрезаем время)
                date_shot = data_list_rr[j][3][:11]

                data_list.append([data_list_rr[j][0], date_shot, dist,
                                  data_list_rr[j][11]])
        return data_list

    else:
        result.raise_for_status()
        return "Error: Failed to retrieve data from the remote resource."

