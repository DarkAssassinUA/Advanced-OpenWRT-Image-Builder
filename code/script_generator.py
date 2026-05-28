# -*- coding: utf-8 -*-
import re
import customtkinter as ctk


def uci_escape(value: str) -> str:
    """Экранирует одинарные кавычки для использования в UCI-командах внутри sh.
    Превращает: O'Brien → O'\''Brien
    Результат: uci set ...='O'\''Brien'
    """
    return value.replace("'", "'\\''")


class ScriptGeneratorWindow(ctk.CTkToplevel):
    def __init__(self, parent, callback):
        super().__init__(parent)
        self.title("Мастер настройки прошивки")
        self.geometry("650x750")
        self.attributes("-topmost", True)
        self.callback = callback

        self.scroll = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.scroll.pack(fill="both", expand=True, padx=10, pady=10)

        # 1. Локализация
        ctk.CTkLabel(self.scroll, text="🌍 Локализация (LuCI):", font=("Arial", 14, "bold"), text_color="#17a2b8").pack(pady=(10, 0), anchor="w")
        ctk.CTkLabel(self.scroll, text="Устанавливает язык веб-интерфейса роутера по умолчанию.", font=("Arial", 11), text_color="#6c757d").pack(pady=(0, 5), anchor="w")
        self.lang_var = ctk.StringVar(value="English")
        self.lang_combo = ctk.CTkComboBox(self.scroll, values=["English", "Русский", "Українська"], variable=self.lang_var, command=self.sync_lang)
        self.lang_combo.pack(fill="x", padx=10)

        # 2. Терминал
        ctk.CTkLabel(self.scroll, text="💻 Терминал в браузере:", font=("Arial", 14, "bold"), text_color="#17a2b8").pack(pady=(20, 0), anchor="w")
        ctk.CTkLabel(self.scroll, text="Позволяет выполнять команды в консоли прямо из браузера (вкладка Терминал).", font=("Arial", 11), text_color="#6c757d").pack(pady=(0, 5), anchor="w")
        self.ttyd_var = ctk.BooleanVar(value=False)
        self.ttyd_cb = ctk.CTkCheckBox(self.scroll, text="Встроить веб-терминал (ttyd)", variable=self.ttyd_var, command=self.toggle_ttyd)
        self.ttyd_cb.pack(pady=5, padx=10, anchor="w")

        self.ttyd_frame = ctk.CTkFrame(self.scroll, fg_color="transparent")
        ctk.CTkLabel(self.ttyd_frame, text="Язык терминала:").pack(anchor="w")
        self.ttyd_lang_var = ctk.StringVar(value="English")
        self.ttyd_lang_combo = ctk.CTkComboBox(self.ttyd_frame, values=["English", "Русский", "Українська"], variable=self.ttyd_lang_var)
        self.ttyd_lang_combo.pack(fill="x")

        # 3. LAN
        ctk.CTkLabel(self.scroll, text="⚙️ Локальная сеть (LAN):", font=("Arial", 14, "bold"), text_color="#17a2b8").pack(pady=(20, 0), anchor="w")
        ctk.CTkLabel(self.scroll, text="Изменение стандартного IP-адреса роутера (полезно чтобы избежать конфликтов при подключении к модемам).", font=("Arial", 11), text_color="#6c757d").pack(pady=(0, 5), anchor="w")
        self.subnet_var = ctk.BooleanVar(value=False)
        self.subnet_cb = ctk.CTkCheckBox(self.scroll, text="Изменить IP-адрес роутера", variable=self.subnet_var, command=self.toggle_subnet)
        self.subnet_cb.pack(pady=5, padx=10, anchor="w")

        self.subnet_frame = ctk.CTkFrame(self.scroll, fg_color="transparent")
        ctk.CTkLabel(self.subnet_frame, text="Новый IP-адрес:").pack(anchor="w")
        self.subnet_entry = ctk.CTkEntry(self.subnet_frame, placeholder_text="Напр: 192.168.2.1")
        self.subnet_entry.pack(fill="x")
        self.subnet_entry.bind("<KeyRelease>", self.validate_form)
        self.subnet_error = ctk.CTkLabel(self.subnet_frame, text="", font=("Arial", 11), text_color="#dc3545")
        self.subnet_error.pack(anchor="w")

        # 4. Wi-Fi AP
        ctk.CTkLabel(self.scroll, text="📶 Точка доступа (Раздача Wi-Fi):", font=("Arial", 14, "bold"), text_color="#17a2b8").pack(pady=(20, 0), anchor="w")
        ctk.CTkLabel(self.scroll, text="Автоматически включает Wi-Fi с заданным именем и паролем (по умолчанию в OpenWrt Wi-Fi отключен).", font=("Arial", 11), text_color="#6c757d").pack(pady=(0, 5), anchor="w")
        self.wifi_var = ctk.BooleanVar(value=False)
        self.wifi_cb = ctk.CTkCheckBox(self.scroll, text="Включить и настроить Wi-Fi", variable=self.wifi_var, command=self.toggle_wifi)
        self.wifi_cb.pack(pady=5, padx=10, anchor="w")

        self.wifi_frame = ctk.CTkFrame(self.scroll, fg_color="transparent")
        ctk.CTkLabel(self.wifi_frame, text="Имя сети (SSID):").pack(anchor="w")
        self.wifi_ssid = ctk.CTkEntry(self.wifi_frame, placeholder_text="Название вашей Wi-Fi сети")
        self.wifi_ssid.pack(fill="x", pady=(0, 5))
        self.wifi_ssid.bind("<KeyRelease>", self.validate_form)
        self.wifi_ssid_error = ctk.CTkLabel(self.wifi_frame, text="", font=("Arial", 11), text_color="#dc3545")
        self.wifi_ssid_error.pack(anchor="w")
        
        ctk.CTkLabel(self.wifi_frame, text="Пароль (оставьте пустым для открытой сети):").pack(anchor="w")
        self.wifi_pass = ctk.CTkEntry(self.wifi_frame, placeholder_text="Минимум 8 символов")
        self.wifi_pass.pack(fill="x")
        self.wifi_pass.bind("<KeyRelease>", self.validate_form)
        self.wifi_pass_error = ctk.CTkLabel(self.wifi_frame, text="", font=("Arial", 11), text_color="#dc3545")
        self.wifi_pass_error.pack(anchor="w")

        # 5. WWAN
        ctk.CTkLabel(self.scroll, text="📡 WWAN (Клиент Wi-Fi):", font=("Arial", 14, "bold"), text_color="#17a2b8").pack(pady=(20, 0), anchor="w")
        ctk.CTkLabel(self.scroll, text="Настраивает роутер как клиент для подключения к другой Wi-Fi сети (режим репитера/клиента).", font=("Arial", 11), text_color="#6c757d").pack(pady=(0, 5), anchor="w")
        self.wwan_var = ctk.BooleanVar(value=False)
        self.wwan_cb = ctk.CTkCheckBox(self.scroll, text="Настроить подключение к существующему Wi-Fi", variable=self.wwan_var, command=self.toggle_wwan)
        self.wwan_cb.pack(pady=5, padx=10, anchor="w")

        self.wwan_frame = ctk.CTkFrame(self.scroll, fg_color="transparent")
        ctk.CTkLabel(self.wwan_frame, text="Имя сети (SSID) для подключения:").pack(anchor="w")
        self.wwan_ssid = ctk.CTkEntry(self.wwan_frame, placeholder_text="Название сети к которой нужно подключиться")
        self.wwan_ssid.pack(fill="x", pady=(0, 5))
        self.wwan_ssid.bind("<KeyRelease>", self.validate_form)
        self.wwan_ssid_error = ctk.CTkLabel(self.wwan_frame, text="", font=("Arial", 11), text_color="#dc3545")
        self.wwan_ssid_error.pack(anchor="w")

        ctk.CTkLabel(self.wwan_frame, text="Пароль:").pack(anchor="w")
        self.wwan_pass = ctk.CTkEntry(self.wwan_frame, placeholder_text="Пароль от этой сети")
        self.wwan_pass.pack(fill="x")

        self.apply_btn = ctk.CTkButton(self, text="ПРИМЕНИТЬ НАСТРОЙКИ", command=self.generate, fg_color="#1e8449", hover_color="#145a32", height=45, font=("Arial", 14, "bold"))
        self.apply_btn.pack(side="bottom", fill="x", padx=20, pady=15)

    def sync_lang(self, choice): self.ttyd_lang_var.set(choice)
    
    def toggle_ttyd(self): 
        self.ttyd_frame.pack(fill="x", padx=35, pady=(0, 5), after=self.ttyd_cb) if self.ttyd_var.get() else self.ttyd_frame.pack_forget()
        self.validate_form()
        
    def toggle_subnet(self): 
        self.subnet_frame.pack(fill="x", padx=35, pady=(0, 5), after=self.subnet_cb) if self.subnet_var.get() else self.subnet_frame.pack_forget()
        self.validate_form()
        
    def toggle_wifi(self): 
        self.wifi_frame.pack(fill="x", padx=35, pady=(0, 5), after=self.wifi_cb) if self.wifi_var.get() else self.wifi_frame.pack_forget()
        self.validate_form()
        
    def toggle_wwan(self): 
        self.wwan_frame.pack(fill="x", padx=35, pady=(0, 5), after=self.wwan_cb) if self.wwan_var.get() else self.wwan_frame.pack_forget()
        self.validate_form()

    def validate_form(self, event=None):
        is_valid = True

        # Валидация LAN
        if self.subnet_var.get():
            ip = self.subnet_entry.get().strip()
            if not ip:
                self.subnet_error.configure(text="Введите IP-адрес")
                self.subnet_entry.configure(border_color="#dc3545")
                is_valid = False
            else:
                # Убираем CIDR маску для проверки формата IP (если пользователь ввел /24)
                ip_clean = ip.split('/')[0] if '/' in ip else ip
                octet_pattern = r'^(25[0-5]|2[0-4]\d|[01]?\d\d?)\.(25[0-5]|2[0-4]\d|[01]?\d\d?)\.(25[0-5]|2[0-4]\d|[01]?\d\d?)\.(25[0-5]|2[0-4]\d|[01]?\d\d?)$'
                if not re.match(octet_pattern, ip_clean):
                    self.subnet_error.configure(text="Неверный формат IP. Пример: 192.168.2.1")
                    self.subnet_entry.configure(border_color="#dc3545")
                    is_valid = False
                else:
                    self.subnet_error.configure(text="")
                    self.subnet_entry.configure(border_color="#565b5e") # Default border color
        else:
            self.subnet_error.configure(text="")
            self.subnet_entry.configure(border_color="#565b5e")

        # Валидация Wi-Fi AP
        if self.wifi_var.get():
            ssid = self.wifi_ssid.get().strip()
            pwd = self.wifi_pass.get().strip()
            
            if not ssid:
                self.wifi_ssid_error.configure(text="Имя сети не может быть пустым")
                self.wifi_ssid.configure(border_color="#dc3545")
                is_valid = False
            else:
                self.wifi_ssid_error.configure(text="")
                self.wifi_ssid.configure(border_color="#565b5e")

            if pwd and len(pwd) < 8:
                self.wifi_pass_error.configure(text="Пароль должен быть не менее 8 символов (или пустой для открытой сети)")
                self.wifi_pass.configure(border_color="#dc3545")
                is_valid = False
            else:
                self.wifi_pass_error.configure(text="")
                self.wifi_pass.configure(border_color="#565b5e")
        else:
            self.wifi_ssid_error.configure(text="")
            self.wifi_ssid.configure(border_color="#565b5e")
            self.wifi_pass_error.configure(text="")
            self.wifi_pass.configure(border_color="#565b5e")

        # Валидация WWAN
        if self.wwan_var.get():
            ssid = self.wwan_ssid.get().strip()
            if not ssid:
                self.wwan_ssid_error.configure(text="Укажите имя сети для подключения")
                self.wwan_ssid.configure(border_color="#dc3545")
                is_valid = False
            else:
                self.wwan_ssid_error.configure(text="")
                self.wwan_ssid.configure(border_color="#565b5e")
        else:
            self.wwan_ssid_error.configure(text="")
            self.wwan_ssid.configure(border_color="#565b5e")

        # Блокируем/разблокируем кнопку
        if is_valid:
            self.apply_btn.configure(state="normal", fg_color="#1e8449")
        else:
            self.apply_btn.configure(state="disabled", fg_color="#6c757d")

    def generate(self):
        # Принудительная финальная валидация перед генерацией
        self.validate_form()
        if self.apply_btn.cget("state") == "disabled":
            return

        pkgs, script_lines, summary = [], [], []
        commits = set()

        # Шебанг + логирование ошибок (как в официальном firmware-selector)
        script_lines.append("#!/bin/sh")
        script_lines.append("")
        script_lines.append("# Логируем вывод в /tmp/setup.log для диагностики (как firmware-selector)")
        script_lines.append("exec >/tmp/setup.log 2>&1")
        script_lines.append("")

        # Язык
        sys_lang = self.lang_var.get()
        summary.append(f"🌍 Язык системы: {sys_lang}")
        if sys_lang == "Русский": 
            pkgs.append("luci-i18n-base-ru")
            script_lines.append("uci set luci.main.lang='ru'")
            commits.add("luci")
        elif sys_lang == "Українська": 
            pkgs.append("luci-i18n-base-uk")
            script_lines.append("uci set luci.main.lang='uk'")
            commits.add("luci")

        # TTYD
        if self.ttyd_var.get():
            pkgs.extend(["luci-app-ttyd"])
            t_lang = self.ttyd_lang_var.get()
            summary.append(f"💻 Терминал: Включен ({t_lang})")
            if t_lang == "Русский": pkgs.append("luci-i18n-ttyd-ru")
            elif t_lang == "Українська": pkgs.append("luci-i18n-ttyd-uk")

        # Подсеть
        if self.subnet_var.get() and self.subnet_entry.get().strip():
            ip = self.subnet_entry.get().strip()
            summary.append(f"⚙️ LAN Подсеть: {ip}")
            # FIX: Обязательная нотация CIDR для OpenWrt 25.12+
            # Формат без маски ('192.168.x.x') не работает в 25.12 — роутер не запускается!
            # Формат '192.168.x.x/24' работает во всех версиях.
            ip_cidr = ip if '/' in ip else f"{ip}/24"
            script_lines.append(f"uci set network.lan.ipaddr='{uci_escape(ip_cidr)}'")
            commits.add("network")

        # Wi-Fi AP
        if self.wifi_var.get() and self.wifi_ssid.get().strip():
            ssid, pwd = self.wifi_ssid.get().strip(), self.wifi_pass.get().strip()
            summary.append(f"📶 Wi-Fi (Раздача): {ssid}")
            script_lines.extend([
                "uci set wireless.@wifi-device[0].disabled='0'",
                "uci set wireless.@wifi-iface[0].disabled='0'",  # FIX: firmware-selector явно ставит статус iface
                f"uci set wireless.@wifi-iface[0].ssid='{uci_escape(ssid)}'",
            ])
            # Минимум 8 символов для WPA2
            if pwd and len(pwd) >= 8:
                script_lines.extend([
                    "uci set wireless.@wifi-iface[0].encryption='psk2'",
                    f"uci set wireless.@wifi-iface[0].key='{uci_escape(pwd)}'",
                ])
            else:
                script_lines.append("uci set wireless.@wifi-iface[0].encryption='none'")
            commits.add("wireless")

        # WWAN
        if self.wwan_var.get() and self.wwan_ssid.get().strip():
            w_ssid, w_pwd = self.wwan_ssid.get().strip(), self.wwan_pass.get().strip()
            summary.append(f"📡 WWAN (Клиент): {w_ssid}")
            script_lines.extend([
                "uci set network.wwan='interface'",
                "uci set network.wwan.proto='dhcp'",
                "uci add wireless wifi-iface",
                "uci set wireless.@wifi-iface[-1].device='radio0'",
                "uci set wireless.@wifi-iface[-1].network='wwan'",
                "uci set wireless.@wifi-iface[-1].mode='sta'",
                f"uci set wireless.@wifi-iface[-1].ssid='{uci_escape(w_ssid)}'",
            ])
            # Пароль WWAN
            if w_pwd and len(w_pwd) >= 8:
                script_lines.extend([
                    "uci set wireless.@wifi-iface[-1].encryption='psk2'",
                    f"uci set wireless.@wifi-iface[-1].key='{uci_escape(w_pwd)}'",
                ])
            else:
                script_lines.append("uci set wireless.@wifi-iface[-1].encryption='none'")
            script_lines.append("uci add_list firewall.@zone[1].network='wwan'")
            commits.update(["network", "wireless", "firewall"])

        # Финализация скрипта
        if commits:
            script_lines.append("") 
            for c in sorted(commits):
                script_lines.append(f"uci commit {c}")
        
        script_lines.append("")
        script_lines.append("exit 0")

        script = "\n".join(script_lines)
        summary_text = "\n".join(summary)

        # Если ничего не выбрано — не передаём пустой скрипт (только шебанг + exit 0)
        effective_script = script if commits else ""
        self.callback(effective_script, " ".join(pkgs), summary_text)
        self.destroy()