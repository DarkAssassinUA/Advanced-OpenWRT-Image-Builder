# -*- coding: utf-8 -*-
import time
import json
import os
import sys

class AppLogger:
    # Путь к log.txt: рядом с .exe (при PyInstaller frozen) или рядом со скриптом
    if getattr(sys, 'frozen', False):
        _DEFAULT_LOG = os.path.join(os.path.dirname(sys.executable), "log.txt")
    else:
        _DEFAULT_LOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "log.txt")

    def __init__(self, log_file=None):
        self.log_file = log_file or self._DEFAULT_LOG
        self.console = None

    def set_console(self, console_widget):
        """Привязывает текстовый виджет интерфейса для вывода логов"""
        self.console = console_widget

    def log(self, text, raw_data=None):
        """
        Пишет текст в интерфейс программы.
        Пишет текст + полные сырые данные (JSON) в файл log.txt.
        """
        msg = f"[{time.strftime('%H:%M:%S')}] {text}"
        
        # 1. Вывод в интерфейс (UI)
        if self.console:
            self.console.after(0, self._insert_console, msg)
            
        # 2. Вывод в файл (с деталями от сервера)
        try:
            with open(self.log_file, "a", encoding="utf-8") as f:
                f.write(msg + "\n")
                if raw_data:
                    # Если это словарь/JSON, красиво форматируем
                    if isinstance(raw_data, (dict, list)):
                        raw_str = json.dumps(raw_data, indent=2, ensure_ascii=False)
                    else:
                        raw_str = str(raw_data)
                    f.write(f"--- ОТВЕТ СЕРВЕРА ---\n{raw_str}\n---------------------\n\n")
        except Exception as e:
            print(f"Ошибка записи лога: {e}")

    def _insert_console(self, msg):
        self.console.configure(state="normal")
        self.console.insert("end", msg + "\n")
        self.console.see("end")
        self.console.configure(state="disabled")

# Создаем глобальный экземпляр логгера для всего приложения
logger = AppLogger()