import os
from dotenv import load_dotenv
import hashlib
import linecache
import random
import time
import json
import requests
from datetime import datetime, timezone, timedelta
import ntplib
import pytz
import urllib3
from icmplib import ping
from colorama import init, Fore, Style

# Отключаем urllib3 warnings
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Задание цвета
init(autoreset=True)
col_g = Fore.GREEN
col_gb = Style.BRIGHT + Fore.GREEN
col_b = Fore.BLUE
col_bb = Style.BRIGHT + Fore.BLUE
col_y = Fore.YELLOW
col_yb = Style.BRIGHT + Fore.YELLOW
col_r = Fore.RED
col_rb = Style.BRIGHT + Fore.RED

# Массивы с серверами
ntp_servers = [
    "ntp0.ntp-servers.net", "ntp1.ntp-servers.net", "ntp2.ntp-servers.net",
    "ntp3.ntp-servers.net", "ntp4.ntp-servers.net", "ntp5.ntp-servers.net",
    "ntp6.ntp-servers.net"
]

MI_SERVERS = ['161.117.96.161', '20.157.18.26']

# Версия и номер токена
token_number = 1
scriptversion = "ARU_FHL_v070425_TG"

# Получение переменных окружения для Telegram
load_dotenv()
TELEGRAM_BOT_TOKEN = os.environ.get('TELEGRAM_BOT_TOKEN')
TELEGRAM_CHAT_ID = os.environ.get('TELEGRAM_CHAT_ID')

def send_telegram_message(message):
    """Отправляет сообщение в Telegram"""
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        print(col_y + f"[Telegram]: Токен бота или Chat ID не настроены" + Fore.RESET)
        return False
    
    try:
        url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
        params = {
            "chat_id": TELEGRAM_CHAT_ID,
            "text": message,
            "parse_mode": "HTML"
        }
        
        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
        
        print(col_g + f"[Telegram]: Сообщение отправлено" + Fore.RESET)
        return True
        
    except requests.exceptions.RequestException as e:
        print(col_r + f"[Telegram Error]: {e}" + Fore.RESET)
        return False

# Глобальные переменные
print(col_yb + f"{scriptversion}_токен_#{token_number}:")
print(col_y + f"Проверка статуса аккаунта" + Fore.RESET)

# Безопасное чтение файлов
try:
    token = linecache.getline("token.txt", token_number).strip()
    cookie_value = token
    feedtime = float(linecache.getline("timeshift.txt", token_number).strip())
    feed_time_shift = feedtime
    feed_time_shift_1 = feed_time_shift / 1000
except (FileNotFoundError, ValueError) as e:
    error_msg = f"❌ <b>MI Unlock Bot</b>\n\n💥 Ошибка чтения конфигурации:\n<code>{str(e)}</code>\n📅 Токен #{token_number}"
    send_telegram_message(error_msg)
    print(f"Ошибка чтения конфигурации: {e}")
    exit(1)

def generate_device_id():
    """Генерирует уникальный идентификатор устройства"""
    random_data = f"{random.random()}-{time.time()}"
    device_id = hashlib.sha1(random_data.encode('utf-8')).hexdigest().upper()
    return device_id

def get_initial_beijing_time():
    """Получает текущее пекинское время NTP"""
    client = ntplib.NTPClient()
    beijing_tz = pytz.timezone("Asia/Shanghai")
    for server in ntp_servers:
        try:
            print(col_y + f"\nОпределение текущего времени в Пекине" + Fore.RESET)
            response = client.request(server, version=3)
            ntp_time = datetime.fromtimestamp(response.tx_time, timezone.utc)
            beijing_time = ntp_time.astimezone(beijing_tz)
            print(col_g + f"[Пекинское время]: " + Fore.RESET + f"{beijing_time.strftime('%Y-%m-%d %H:%M:%S.%f')}")
            return beijing_time
        except Exception as e:
            print(f"Ошибка подключения к {server}: {e}")
    
    error_msg = f"❌ <b>MI Unlock Bot</b>\n\nНе удалось подключиться к NTP серверам\nТокен #{token_number}"
    send_telegram_message(error_msg)
    print(f"Не удалось подключиться ни к одному из NTP серверов.")
    return None

def get_synchronized_beijing_time(start_beijing_time, start_timestamp):
    """Синхронизирует пекинское время"""
    elapsed = time.time() - start_timestamp
    current_time = start_beijing_time + timedelta(seconds=elapsed)
    return current_time

def wait_until_target_time(start_beijing_time, start_timestamp):
    """Ожидает наступления указанного времени с учётом пинга"""
    next_day = start_beijing_time + timedelta(days=1)
    print(col_y + f"\nПодача заявки на разблокировку загрузчика" + Fore.RESET)
    print(col_g + f"[Заданное смещение]: " + Fore.RESET + f"{feed_time_shift:.2f} мс.")
    target_time = next_day.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(seconds=feed_time_shift_1)
    print(col_g + f"[Ожидание до]: " + Fore.RESET + f"{target_time.strftime('%Y-%m-%d %H:%M:%S.%f')}")
    print(f"Не закрывайте окно...")
    
    # Уведомление о старте ожидания
    wait_msg = f"⏱️ <b>MI Unlock Bot</b>\n\n🔄 Ожидание до {target_time.strftime('%H:%M:%S')}\n📅 Токен #{token_number}\n⚡ Смещение: {feed_time_shift:.2f}мс"
    send_telegram_message(wait_msg)
    
    while True:
        current_time = get_synchronized_beijing_time(start_beijing_time, start_timestamp)
        time_diff = target_time - current_time
        
        if time_diff.total_seconds() > 1:
            time.sleep(min(1.0, time_diff.total_seconds() - 1))
        elif current_time >= target_time:
            print(f"Время достигнуто: {current_time.strftime('%Y-%m-%d %H:%M:%S.%f')}. Начинаем отправку запросов...")
            break
        else:
            time.sleep(0.0001)

def check_unlock_status(session, cookie_value, device_id):
    """Проверяет возможность разблокировки на аккаунте через API"""
    try:
        url = "https://sgp-api.buy.mi.com/bbs/api/global/user/bl-switch/state"
        headers = {
            "Cookie": f"new_bbs_serviceToken={cookie_value};versionCode=500411;versionName=5.4.11;deviceId={device_id};"
        }
        
        response = session.make_request('GET', url, headers=headers)
        if response is None:
            print(f"[Ошибка] Не удалось получить статус разблокировки.")
            return False

        response_data = json.loads(response.data.decode('utf-8'))
        response.release_conn()

        if response_data.get("code") == 100004:
            error_msg = f"❌ <b>MI Unlock Bot</b>\n\n🔑 Cookie устарел!\nТребуется обновление токена\n📅 Токен #{token_number}"
            send_telegram_message(error_msg)
            print(f"[Ошибка] Cookie устарел, требуется обновить!")
            return False

        data = response_data.get("data", {})
        is_pass = data.get("is_pass")
        button_state = data.get("button_state")
        deadline_format = data.get("deadline_format", "")

        if is_pass == 4:
            if button_state == 1:
                print(col_g + f"[Статус аккаунта]: " + Fore.RESET + f"подача заявки возможна.")
                return True
            elif button_state == 2:
                block_msg = f"⚠️ <b>MI Unlock Bot</b>\n\n🚫 Блокировка до {deadline_format}\n📅 Токен #{token_number}"
                send_telegram_message(block_msg)
                print(col_g + f"[Статус аккаунта]: " + Fore.RESET + f"блокировка на подачу до {deadline_format}")
                return False
            elif button_state == 3:
                young_msg = f"⚠️ <b>MI Unlock Bot</b>\n\n👶 Аккаунт создан менее 30 дней назад\n📅 Токен #{token_number}"
                send_telegram_message(young_msg)
                print(col_g + f"[Статус аккаунта]: " + Fore.RESET + f"аккаунт создан менее 30 дней назад.")
                return False
        elif is_pass == 1:
            success_msg = f"✅ <b>MI Unlock Bot</b>\n\n🎉 Заявка УЖЕ одобрена!\n⏰ Разблокировка до {deadline_format}\n📅 Токен #{token_number}"
            send_telegram_message(success_msg)
            print(col_g + f"[Статус аккаунта]: " + Fore.RESET + f"заявка одобрена, разблокировка возможна до {deadline_format}.")
            return False
        else:
            unknown_msg = f"❓ <b>MI Unlock Bot</b>\n\n🤔 Неизвестный статус аккаунта\n📅 Токен #{token_number}"
            send_telegram_message(unknown_msg)
            print(col_g + f"[Статус аккаунта]: " + Fore.RESET + f"неизвестный статус.")
            return False
    except Exception as e:
        error_msg = f"❌ <b>MI Unlock Bot</b>\n\n💥 Ошибка проверки статуса:\n<code>{str(e)}</code>\n📅 Токен #{token_number}"
        send_telegram_message(error_msg)
        print(f"[Ошибка проверки статуса] {e}")
        return False

class HTTP11Session:
    """wrapper для работы с HTTP-запросами"""
    def __init__(self):
        self.http = urllib3.PoolManager(
            maxsize=10,
            retries=urllib3.util.Retry(total=3, backoff_factor=0.1),
            timeout=urllib3.Timeout(connect=2.0, read=15.0),
            headers={}
        )

    def make_request(self, method, url, headers=None, body=None):
        try:
            request_headers = {}
            if headers:
                request_headers.update(headers)
                request_headers['Content-Type'] = 'application/json; charset=utf-8'
            
            if method == 'POST':
                if body is None:
                    body = '{"is_retry":true}'.encode('utf-8')
                request_headers['Content-Length'] = str(len(body))
                request_headers['Accept-Encoding'] = 'gzip, deflate, br'
                request_headers['User-Agent'] = 'okhttp/4.12.0'
                request_headers['Connection'] = 'keep-alive'
            
            response = self.http.request(
                method,
                url,
                headers=request_headers,
                body=body,
                preload_content=False
            )
            
            return response
        except Exception as e:
            print(f"[Ошибка сети] {e}")
            return None

def main():
    device_id = generate_device_id()
    session = HTTP11Session()

    if not check_unlock_status(session, cookie_value, device_id):
        print("Выход из программы...")
        return

    start_beijing_time = get_initial_beijing_time()
    if start_beijing_time is None:
        print("Не удалось установить начальное время.")
        return

    start_timestamp = time.time()
    wait_until_target_time(start_beijing_time, start_timestamp)

    url = "https://sgp-api.buy.mi.com/bbs/api/global/apply/bl-auth"
    headers = {
        "Cookie": f"new_bbs_serviceToken={cookie_value};versionCode=500411;versionName=5.4.11;deviceId={device_id};"
    }

    try:
        while True:
            request_time = get_synchronized_beijing_time(start_beijing_time, start_timestamp)
            print(col_g + f"[Запрос]: " + Fore.RESET + f"Отправка запроса в {request_time.strftime('%Y-%m-%d %H:%M:%S.%f')} (UTC+8)")
            
            response = session.make_request('POST', url, headers=headers)
            if response is None:
                continue

            response_time = get_synchronized_beijing_time(start_beijing_time, start_timestamp)
            print(col_g + f"[Ответ]: " + Fore.RESET + f"Ответ получен в {response_time.strftime('%Y-%m-%d %H:%M:%S.%f')} (UTC+8)")

            try:
                response_data = response.data
                response.release_conn()
                json_response = json.loads(response_data.decode('utf-8'))
                code = json_response.get("code")
                data = json_response.get("data", {})

                if code == 0:
                    apply_result = data.get("apply_result")
                    if apply_result == 1:
                        success_msg = f"🎉 <b>MI UNLOCK SUCCESS!</b>\n\n✅ Заявка ОДОБРЕНА!\n⏰ Время: {response_time.strftime('%H:%M:%S.%f')}\n📅 Токен #{token_number}"
                        send_telegram_message(success_msg)
                        print(col_g + f"[Статус]: " + Fore.RESET + f"Заявка одобрена!")
                        return
                    elif apply_result == 3:
                        deadline_format = data.get("deadline_format", "Не указано")
                        limit_msg = f"⚠️ <b>MI Unlock Bot</b>\n\n🚫 Исчерпан лимит заявок\n⏰ Попробуйте в {deadline_format}\n📅 Токен #{token_number}"
                        send_telegram_message(limit_msg)
                        print(col_g + f"[Статус]: " + Fore.RESET + f"Исчерпан лимит заявок")
                        return
                    elif apply_result == 4:
                        deadline_format = data.get("deadline_format", "Не указано")
                        block_msg = f"🚫 <b>MI Unlock Bot</b>\n\n⛔ Блокировка на подачу заявки\n⏰ До {deadline_format}\n📅 Токен #{token_number}"
                        send_telegram_message(block_msg)
                        print(col_g + f"[Статус]: " + Fore.RESET + f"Блокировка на подачу заявки")
                        return
                elif code == 100001:
                    error_msg = f"❌ <b>MI Unlock Bot</b>\n\n💥 Заявка отклонена\n📅 Токен #{token_number}"
                    send_telegram_message(error_msg)
                    print(col_g + f"[Статус]: " + Fore.RESET + f"Заявка отклонена")
                elif code == 100003:
                    maybe_msg = f"🤔 <b>MI Unlock Bot</b>\n\n❓ Возможно заявка одобрена\n📅 Токен #{token_number}"
                    send_telegram_message(maybe_msg)
                    print(col_g + f"[Статус]: " + Fore.RESET + f"Возможно заявка одобрена")
                    if not check_unlock_status(session, cookie_value, device_id):
                        return
                else:
                    unknown_msg = f"❓ <b>MI Unlock Bot</b>\n\n🤷 Неизвестный статус: {code}\n📅 Токен #{token_number}"
                    send_telegram_message(unknown_msg)

            except json.JSONDecodeError:
                decode_msg = f"❌ <b>MI Unlock Bot</b>\n\n💥 Ошибка декодирования JSON\n📅 Токен #{token_number}"
                send_telegram_message(decode_msg)
            except Exception as e:
                process_msg = f"❌ <b>MI Unlock Bot</b>\n\n💥 Ошибка обработки:\n<code>{str(e)}</code>\n📅 Токен #{token_number}"
                send_telegram_message(process_msg)
                continue

    except Exception as e:
        request_msg = f"❌ <b>MI Unlock Bot</b>\n\n💥 Ошибка запроса:\n<code>{str(e)}</code>\n📅 Токен #{token_number}"
        send_telegram_message(request_msg)
        print(col_g + f"[Ошибка запроса]: " + Fore.RESET + f"{e}")

if __name__ == "__main__":
    main()
