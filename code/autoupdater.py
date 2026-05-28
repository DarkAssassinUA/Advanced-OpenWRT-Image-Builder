import os
import sys
import time
import requests
import threading
import subprocess

# Укажите здесь ваш репозиторий на GitHub в формате "Имя_пользователя/Название_репозитория"
GITHUB_REPO = "DarkAssassinUA/Advanced-OpenWRT-Image-Builder"
CURRENT_VERSION = "0.5"

def check_for_updates(callback):
    """
    Проверяет наличие новых релизов на GitHub.
    callback(has_update, latest_version, download_url, release_notes)
    """
    def task():
        try:
            url = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
            resp = requests.get(url, timeout=5)
            if resp.status_code == 200:
                data = resp.json()
                latest_version = data.get("tag_name", "").lstrip("v")
                
                # Простейшее сравнение версий (строковое, но для 0.5 < 0.6 работает)
                if latest_version and latest_version != CURRENT_VERSION:
                    # Ищем .exe файл в ассетах
                    assets = data.get("assets", [])
                    download_url = None
                    for asset in assets:
                        if asset["name"].endswith(".exe"):
                            download_url = asset["browser_download_url"]
                            break
                    
                    if download_url:
                        release_notes = data.get("body", "Нет описания.")
                        callback(True, latest_version, download_url, release_notes)
                        return
            callback(False, None, None, None)
        except Exception as e:
            print(f"Ошибка проверки обновлений: {e}")
            callback(False, None, None, None)

    threading.Thread(target=task, daemon=True).start()

def perform_update(download_url, progress_callback=None):
    """
    Скачивает новый exe, создает bat-файл для замены и запускает его.
    """
    def task():
        try:
            new_exe_name = "update_new.exe"
            current_exe_name = os.path.basename(sys.argv[0])
            
            # Если мы запущены из исходников (main.py), а не из exe - блокируем
            if not current_exe_name.endswith(".exe"):
                if progress_callback:
                    progress_callback("error", "Запуск не из .exe файла! Обновление отменено.")
                return

            if progress_callback:
                progress_callback("downloading", "Скачивание обновления...")

            # Скачивание файла
            resp = requests.get(download_url, stream=True, timeout=15)
            resp.raise_for_status()
            
            total_length = resp.headers.get('content-length')
            with open(new_exe_name, 'wb') as f:
                if total_length is None:
                    f.write(resp.content)
                else:
                    dl = 0
                    total_length = int(total_length)
                    for data in resp.iter_content(chunk_size=4096):
                        dl += len(data)
                        f.write(data)
                        if progress_callback:
                            percent = int(100 * dl / total_length)
                            progress_callback("progress", percent)
            
            if progress_callback:
                progress_callback("installing", "Установка обновления...")

            # Создаем BAT скрипт для подмены файла
            bat_path = "updater.bat"
            bat_content = f"""@echo off
echo Установка обновления... Подождите пару секунд.
timeout /t 2 /nobreak > NUL
del "{current_exe_name}"
ren "{new_exe_name}" "{current_exe_name}"
start "" "{current_exe_name}"
del "%~f0"
"""
            with open(bat_path, "w", encoding="utf-8") as f:
                f.write(bat_content)

            # Запускаем BAT-файл и завершаем текущий процесс
            subprocess.Popen([bat_path], shell=True, creationflags=subprocess.CREATE_NO_WINDOW)
            sys.exit(0)

        except Exception as e:
            if progress_callback:
                progress_callback("error", f"Ошибка обновления: {e}")

    threading.Thread(target=task, daemon=True).start()
