# -*- coding: utf-8 -*-
import customtkinter as ctk
import tkinter as tk
import threading
import time
import os
import re
import openwrt_api as api
from script_generator import ScriptGeneratorWindow
from app_logger import logger
from build_manager import start_build_process
import autoupdater

ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")

class ProperOpenWrtBuilder(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Advanced OpenWRT Image Builder v0.5")
        self.geometry("1200x900")
        self.minsize(900, 700)
        
        self.overview_data, self.selected_device = {}, None
        self.is_building = False
        self.current_request_id = None
        self._local_profiles = {}  # target -> profiles_data (локальные profiles.json)
        
        self.remote_servers = {
            "Официальный (sysupgrade.openwrt.org)": "https://sysupgrade.openwrt.org",
            "Альтернативный (sysupgrade.antennine.org)": "https://sysupgrade.antennine.org"
        }
        self.active_asu_url = self.remote_servers["Официальный (sysupgrade.openwrt.org)"]
        self.out_dir = "downloads"
        os.makedirs(self.out_dir, exist_ok=True)

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(3, weight=1)  # files panel row (shifted +1)
        self._build_header_panel()
        self._build_config_panel()
        self._build_files_panel()
        self._build_footer_panel()
        
        # Подключаем логгер к текстовому полю интерфейса
        logger.set_console(self.console_log)
        
        self.show_custom_panel(False)
        logger.log("Интерфейс загружен.")
        self.fetch_versions()
        
        autoupdater.check_for_updates(self._on_update_checked)

    def _on_update_checked(self, has_update, latest_version, download_url, release_notes):
        if has_update:
            self.after(0, lambda: [
                self._show_update_button(latest_version, download_url, release_notes),
                self._prompt_update(latest_version, download_url, release_notes)
            ])

    def _show_update_button(self, latest_version, download_url, release_notes):
        btn = ctk.CTkButton(
            self, text=f"✨ Доступно обновление (v{latest_version})", 
            fg_color="#d35400", hover_color="#e67e22", text_color="white",
            font=("Arial", 12, "bold"), height=28,
            command=lambda: self._prompt_update(latest_version, download_url, release_notes)
        )
        # Кнопка появится по центру сверху над всем интерфейсом
        btn.place(relx=0.5, rely=0.01, anchor="n")

    def _prompt_update(self, latest_version, download_url, release_notes):
        dlg = ctk.CTkToplevel(self)
        dlg.title("Обновление программы")
        dlg.geometry("450x300")
        dlg.grab_set()
        dlg.focus_force()
        
        ctk.CTkLabel(dlg, text=f"Доступна новая версия: v{latest_version}", font=("Arial", 16, "bold"), text_color="#f1c40f").pack(pady=10)
        
        text = ctk.CTkTextbox(dlg, font=("Arial", 12), width=400, height=150)
        text.pack(pady=5)
        text.insert("0.0", release_notes or "Описание отсутствует.")
        text.configure(state="disabled")
        
        btn_f = ctk.CTkFrame(dlg, fg_color="transparent")
        btn_f.pack(pady=10)
        
        def start_update():
            dlg.destroy()
            self._start_update_process(download_url)
            
        ctk.CTkButton(btn_f, text="Обновить сейчас", fg_color="#27ae60", hover_color="#2ecc71", command=start_update).pack(side="left", padx=10)
        ctk.CTkButton(btn_f, text="Отложить", fg_color="#555", hover_color="#333", command=dlg.destroy).pack(side="left", padx=10)

    def _start_update_process(self, download_url):
        self.status_var.set("Загрузка обновления...")
        self.toggle_progress(True)
        
        def on_progress(status, data):
            if status == "progress":
                self.after(0, lambda: self.status_var.set(f"Скачивание OTA: {data}%"))
            elif status == "installing":
                self.after(0, lambda: self.status_var.set("Перезапуск для установки..."))
            elif status == "error":
                self.after(0, lambda: [
                    self.status_var.set("Ошибка обновления!"),
                    self.toggle_progress(False),
                    logger.log(f"⚠️ Ошибка OTA: {data}")
                ])

        autoupdater.perform_update(download_url, on_progress)

    def _build_header_panel(self):
        panel = ctk.CTkFrame(self, fg_color="#151824", corner_radius=8, border_width=1, border_color="#2b3040")
        panel.grid(row=1, column=0, padx=15, pady=(15, 10), sticky="ew")
        
        # --- Верхний ряд (Версия и Сервер) ---
        top_row = ctk.CTkFrame(panel, fg_color="transparent")
        top_row.pack(fill="x", padx=15, pady=(15, 10))
        
        ctk.CTkLabel(top_row, text="Версия OS:", font=("Inter", 13, "bold"), text_color="#aab7c4").pack(side="left", padx=(0, 10))
        self.version_combo = ctk.CTkComboBox(top_row, values=["Загрузка..."], command=self.on_version_select, width=150, font=("Inter", 13))
        self.version_combo.pack(side="left", padx=(0, 25))
        
        ctk.CTkLabel(top_row, text="Сервер сборки:", font=("Inter", 13, "bold"), text_color="#aab7c4").pack(side="left", padx=(0, 10))
        self.remote_asu_combo = ctk.CTkComboBox(top_row, values=list(self.remote_servers.keys()), command=self.on_remote_asu_select, width=350, font=("Inter", 13))
        self.remote_asu_combo.pack(side="left")
        
        self.use_custom_asu_var = ctk.BooleanVar(value=False)
        
        btn_frame_asu = ctk.CTkFrame(top_row, fg_color="transparent")
        btn_frame_asu.pack(side="left", padx=(15, 0))
        ctk.CTkButton(btn_frame_asu, text="＋", width=32, height=28, font=("Arial", 14, "bold"),
                      fg_color="#1e8449", hover_color="#145a32",
                      command=self.add_custom_asu_server).pack(side="left", padx=3)
        ctk.CTkButton(btn_frame_asu, text="🔍", width=32, height=28,
                      fg_color="#2980b9", hover_color="#1f618d",
                      command=self.scan_local_asu).pack(side="left", padx=3)
        ctk.CTkButton(btn_frame_asu, text="📂", width=32, height=28,
                      fg_color="#8e44ad", hover_color="#732d91",
                      command=self._load_local_profiles_json).pack(side="left", padx=3)
        ctk.CTkButton(btn_frame_asu, text="ℹ️", width=32, height=28,
                      fg_color="#d35400", hover_color="#a84300",
                      command=self.show_about_dialog).pack(side="left", padx=3)

        self.local_profiles_label = ctk.CTkLabel(top_row, text="", font=("Inter", 11), text_color="#b07aff")
        self.local_profiles_label.pack(side="left", padx=(10, 0))

        # --- Нижний ряд (Поиск и Выбор устройства) ---
        bot_row = ctk.CTkFrame(panel, fg_color="transparent")
        bot_row.pack(fill="x", padx=15, pady=(0, 15))
        
        ctk.CTkLabel(bot_row, text="Поиск модели:", font=("Inter", 13, "bold"), text_color="#aab7c4").pack(side="left", padx=(0, 10))
        self.search_entry = ctk.CTkEntry(bot_row, placeholder_text="Напр: mt300n...", width=200, font=("Inter", 13))
        self.search_entry.pack(side="left", padx=(0, 20))
        self.search_entry.bind("<KeyRelease>", self.update_search)
        
        self.device_combo = ctk.CTkComboBox(bot_row, values=["..."], command=self.on_device_select, font=("Inter", 13))
        self.device_combo.pack(side="left", fill="x", expand=True)
        
        self.info_label = ctk.CTkLabel(panel, text="Устройство не выбрано", text_color="#3498db", font=("Inter", 12, "bold"))
        self.info_label.pack(anchor="w", padx=15, pady=(0, 15))

    def show_about_dialog(self):
        dlg = ctk.CTkToplevel(self)
        dlg.title("О программе")
        dlg.geometry("450x250")
        dlg.grab_set()
        dlg.focus_force()
        
        ctk.CTkLabel(dlg, text="🌌 Advanced OpenWRT Image Builder", font=("Outfit", 18, "bold")).pack(pady=(20, 5))
        ctk.CTkLabel(dlg, text="Версия: 0.5", font=("Arial", 13)).pack(pady=2)
        ctk.CTkLabel(dlg, text="Автор: Le Maxime", font=("Arial", 13)).pack(pady=2)
        
        link = ctk.CTkLabel(dlg, text="💻 GitHub Repository", font=("Arial", 12, "bold", "underline"), text_color="#3498db", cursor="hand2")
        link.pack(pady=(10, 5))
        link.bind("<Button-1>", lambda e: __import__('webbrowser').open("https://github.com/DarkAssassinUA/Advanced-OpenWRT-Image-Builder"))
        
        chat = ctk.CTkLabel(dlg, text="✈️ Чат поддержки (Telegram)", font=("Arial", 12, "bold", "underline"), text_color="#3498db", cursor="hand2")
        chat.pack(pady=5)
        chat.bind("<Button-1>", lambda e: __import__('webbrowser').open("https://t.me/openwrt_ua"))
        
        ctk.CTkButton(dlg, text="Закрыть", command=dlg.destroy, width=100, fg_color="#555", hover_color="#333").pack(pady=(15, 10))

    def _build_config_panel(self):
        panel = ctk.CTkFrame(self, fg_color="#151824", corner_radius=8, border_width=1, border_color="#2b3040")
        panel.grid(row=2, column=0, padx=15, pady=(5, 10), sticky="ew")
        panel.grid_columnconfigure(1, weight=1)

        # --- Базовые пакеты (редактируемые) ---
        self.base_pkgs_outer = ctk.CTkFrame(panel, fg_color="transparent")
        self.base_pkgs_outer.grid(row=0, column=0, columnspan=2, padx=15, pady=(15, 5), sticky="ew")
        self.base_pkgs_outer.grid_columnconfigure(0, weight=1)
        self.base_pkgs_outer.grid_remove()

        base_toolbar = ctk.CTkFrame(self.base_pkgs_outer, fg_color="transparent")
        base_toolbar.grid(row=0, column=0, sticky="ew", pady=(0, 5))
        ctk.CTkLabel(base_toolbar, text="⚙️ Базовые пакеты профиля:", font=("Inter", 13, "bold"), text_color="#aab7c4").pack(side="left")
        ctk.CTkButton(base_toolbar, text="📋", width=32, height=24, font=("Inter", 13), fg_color="#2980b9", hover_color="#1f618d",
                      command=self._copy_base_pkgs).pack(side="left", padx=(10, 3))
        ctk.CTkButton(base_toolbar, text="🔄 Сбросить", width=90, height=24, font=("Inter", 12), fg_color="#2980b9", hover_color="#1f618d",
                      command=self._reset_base_pkgs).pack(side="left", padx=3)

        self.base_pkgs_text = ctk.CTkTextbox(
            self.base_pkgs_outer, font=("Consolas", 12), height=60,
            fg_color="#0f111a", border_width=1, border_color="#2b3040", text_color="#aab7c4"
        )
        self.base_pkgs_text.grid(row=1, column=0, sticky="ew")
        self.base_pkgs_text.bind("<Control-a>", lambda e: self._select_all_base())
        self.base_pkgs_text.bind("<Control-c>", lambda e: self._copy_base_pkgs())

        # Правый клик на базовых пакетах
        self._base_menu = tk.Menu(self, tearoff=0, bg="#151824", fg="#ffffff",
                                  activebackground="#2980b9", borderwidth=0)
        self._base_menu.add_command(label="📋 Копировать", command=self._copy_base_pkgs)
        self._base_menu.add_command(label="📝 Вставить", command=lambda: self.base_pkgs_text.insert("insert", self.clipboard_get()))
        self._base_menu.add_separator()
        self._base_menu.add_command(label="🔍 Выделить всё", command=self._select_all_base)
        self._base_menu.add_separator()
        self._base_menu.add_command(label="🔄 Сбросить", command=self._reset_base_pkgs)
        self.base_pkgs_text.bind("<Button-3>", lambda e: self._base_menu.tk_popup(e.x_root, e.y_root))

        # --- Доп. пакеты ---
        self.use_custom_pkgs_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(panel, text="Доп. пакеты", variable=self.use_custom_pkgs_var, command=self.toggle_custom_pkgs, width=180, font=("Inter", 13, "bold"), text_color="#aab7c4").grid(row=1, column=0, padx=15, pady=10, sticky="w")

        self.pkgs_entry = ctk.CTkEntry(panel, placeholder_text="Напр: luci-app-ttyd nano -dnsmasq", font=("Inter", 13), fg_color="#0f111a", border_color="#2b3040")
        self.pkgs_entry.grid(row=1, column=1, padx=(0, 15), pady=10, sticky="ew")
        self.pkgs_entry.bind("<KeyRelease>", lambda e: self.check_build_conditions())
        self.pkgs_entry.grid_remove()

        self.use_script_var = ctk.BooleanVar(value=False)
        s_f = ctk.CTkFrame(panel, fg_color="transparent")
        s_f.grid(row=2, column=0, padx=15, pady=(5, 15), sticky="nw")
        
        ctk.CTkCheckBox(s_f, text="Скрипт первого запуска", variable=self.use_script_var, command=self.toggle_script, font=("Inter", 13, "bold"), text_color="#aab7c4").pack(anchor="w", pady=(0, 10))
        self.script_gen_btn = ctk.CTkButton(s_f, text="⚙️ Мастер конфигурации", width=160, font=("Inter", 12, "bold"), command=self.open_script_generator, fg_color="#8e44ad", hover_color="#732d91")
        self.script_gen_btn.pack(anchor="w", pady=(0, 10))

        self.show_config_var = ctk.BooleanVar(value=False)
        self.show_config_cb = ctk.CTkCheckBox(s_f, text="Показать код (UCI)", variable=self.show_config_var, command=self.toggle_script, text_color="#8fa1b3", font=("Inter", 12))

        self.script_content_frame = ctk.CTkFrame(panel, fg_color="transparent")
        self.script_content_frame.grid(row=2, column=1, padx=(0, 15), pady=(5, 15), sticky="nsew")
        self.script_content_frame.grid_columnconfigure(0, weight=1)
        self.script_content_frame.grid_rowconfigure(0, weight=1)

        self.script_summary_frame = ctk.CTkFrame(self.script_content_frame, fg_color="#0f111a", border_width=1, border_color="#2b3040", corner_radius=6)
        self.update_summary_ui("Конфигурация не задана.\nВоспользуйтесь Мастером.")

        self.script_text = ctk.CTkTextbox(self.script_content_frame, font=("Consolas", 12), height=90, border_width=1, border_color="#2b3040", fg_color="#0f111a", text_color="#58a6ff")
        self.script_text.bind("<KeyRelease>", self.on_script_edit)
        
        # --- ФИКС: Поддержка горячих клавиш Windows ---
        self.script_text.bind("<Control-v>", lambda e: self.script_text.insert("insert", self.clipboard_get()))
        self.script_text.bind("<Control-c>", lambda e: self._copy_text())
        self.script_text.bind("<Control-a>", lambda e: self._select_all())
        
        # --- ФИКС: Контекстное меню по ПКМ ---
        self.script_menu = tk.Menu(self, tearoff=0, bg="#2b2b2b", fg="white", activebackground="#1f538d", borderwidth=0)
        self.script_menu.add_command(label="✂ Вырезать", command=lambda: self._text_action("cut"))
        self.script_menu.add_command(label="📋 Копировать", command=lambda: self._text_action("copy"))
        self.script_menu.add_command(label="📝 Вставить", command=lambda: self._text_action("paste"))
        self.script_menu.add_separator()
        self.script_menu.add_command(label="🖍 Выделить всё", command=self._select_all)
        self.script_text.bind("<Button-3>", self._show_context_menu)

        self.script_content_frame.grid_remove()

    # Вспомогательные методы для работы с текстом
    def _show_context_menu(self, event):
        self.script_menu.tk_popup(event.x_root, event.y_root)

    def _text_action(self, action):
        try:
            if action == "cut":
                selected = self.script_text.get("sel.first", "sel.last")
                self.clipboard_clear()
                self.clipboard_append(selected)
                self.script_text.delete("sel.first", "sel.last")
            elif action == "copy":
                selected = self.script_text.get("sel.first", "sel.last")
                self.clipboard_clear()
                self.clipboard_append(selected)
            elif action == "paste":
                self.script_text.insert("insert", self.clipboard_get())
            self.on_script_edit(None)
        except Exception:
            pass  # Нормально при отсутствии выделения

    def _copy_text(self):
        try:
            self.clipboard_clear()
            self.clipboard_append(self.script_text.get("sel.first", "sel.last"))
        except Exception:
            pass  # Нормально при отсутствии выделения

    def _select_all(self, event=None):
        self.script_text.tag_add("sel", "1.0", "end")
        self.script_text.mark_set("insert", "1.0")
        return "break"

    def update_summary_ui(self, text):
        for widget in self.script_summary_frame.winfo_children(): 
            widget.destroy()
            
        if not text: 
            text = "Конфигурация не задана.\nВоспользуйтесь Мастером."
            
        for i, line in enumerate(text.strip().split("\n")):
            if not line.strip(): continue
            parts = line.split(" ", 1)
            emojis = ["🌍", "💻", "⚙️", "📶", "📡", "✍️", "🖹"]
            if len(parts) == 2 and any(line.startswith(e) for e in emojis):
                icon, desc = parts[0], parts[1]
                ctk.CTkLabel(self.script_summary_frame, text=icon, font=("Inter", 14)).grid(row=i, column=0, sticky="e", padx=(10, 10), pady=4)
                ctk.CTkLabel(self.script_summary_frame, text=desc, font=("Inter", 13), text_color="#aab7c4").grid(row=i, column=1, sticky="w", pady=4)
            else:
                ctk.CTkLabel(self.script_summary_frame, text=line, font=("Inter", 13), text_color="#aab7c4").grid(row=i, column=0, columnspan=2, sticky="w", padx=10, pady=4)

    def _build_files_panel(self):
        self.files_panel = ctk.CTkFrame(self, fg_color="transparent")
        self.files_panel.grid(row=3, column=0, padx=15, pady=5, sticky="nsew")
        self.files_panel.grid_columnconfigure(0, weight=1)
        self.files_panel.grid_rowconfigure(1, weight=1)
        
        self.lbl_stock = ctk.CTkLabel(self.files_panel, text="📦 ДОСТУПНЫЕ ФАЙЛЫ ПРОШИВКИ", font=("Inter", 13, "bold"), text_color="#8fa1b3")
        self.lbl_stock.grid(row=0, column=0, pady=(5, 10), sticky="w")
        
        self.stock_frame = ctk.CTkScrollableFrame(self.files_panel, fg_color="#151824", border_width=1, border_color="#2b3040", corner_radius=8)
        self.stock_frame.grid(row=1, column=0, padx=0, sticky="nsew")

    def _build_footer_panel(self):
        panel = ctk.CTkFrame(self, fg_color="transparent")
        panel.grid(row=4, column=0, padx=15, pady=(5, 15), sticky="ew")
        panel.grid_columnconfigure(0, weight=1)
        
        top_sub = ctk.CTkFrame(panel, fg_color="transparent")
        top_sub.pack(fill="x", pady=(0, 5))
        
        self.status_var = ctk.StringVar(value="Ожидание выбора...")
        ctk.CTkLabel(top_sub, textvariable=self.status_var, font=("Inter", 14, "bold"), text_color="#3498db").pack(side="left")
        
        self.progress_container = ctk.CTkFrame(panel, fg_color="transparent", height=10)
        self.progress_bar = ctk.CTkProgressBar(self.progress_container, mode="indeterminate", height=6, progress_color="#3498db")
        self.progress_bar.pack(fill="x", pady=(0, 10))
        
        btn_f = ctk.CTkFrame(panel, fg_color="transparent")
        btn_f.pack(fill="x", pady=(5, 15))
        
        self.build_button = ctk.CTkButton(btn_f, text="НАЧАТЬ СБОРКУ", command=self.start_custom_build, font=("Inter", 15, "bold"), fg_color="#1e8449", hover_color="#145a32", height=45, state="disabled")
        self.build_button.pack(side="left", fill="x", expand=True)
        
        self.stop_button = ctk.CTkButton(btn_f, text="СТОП", command=self.stop_build, font=("Inter", 15, "bold"), fg_color="#c0392b", hover_color="#8f2a1f", height=45)
        self.stop_button.pack_forget()
        
        # FIX #15: Сохраняем явную ссылку на фрейм кнопок, чтобы не полагаться на build_button.master
        self.btn_frame = btn_f
        
        self.console_log = ctk.CTkTextbox(panel, font=("Consolas", 12), fg_color="#0f111a", text_color="#2ecc71", height=120, border_width=1, border_color="#2b3040", corner_radius=8)
        self.console_log.pack(fill="x")

    def show_custom_panel(self, show=True):
        """Обновляет заголовок панели при наличии/отсутствии кастомной сборки."""
        if show:
            self.lbl_stock.configure(text="📦 ДОСТУПНЫЕ ФАЙЛЫ ПРОШИВКИ  ·  🛠️ КАСТОМНАЯ СБОРКА ГОТОВА", text_color="#4af626")
        else:
            self.lbl_stock.configure(text="📦 ДОСТУПНЫЕ ФАЙЛЫ ПРОШИВКИ", text_color="#a0a0a0")

    def toggle_progress(self, show=True):
        if show:
            # FIX #15: Используем явную ссылку self.btn_frame вместо хрупкого build_button.master
            self.progress_container.pack(fill="x", before=self.btn_frame)
            self.progress_bar.start()
        else:
            self.progress_bar.stop()
            self.progress_container.pack_forget()

    def clear_file_frames(self, side="both"):
        if side in ["both", "stock"]:
            for w in self.stock_frame.winfo_children(): w.destroy()
        if side == "custom":
            # Удаляем только кастомные карточки (помеченные тегом)
            for w in self.stock_frame.winfo_children():
                if hasattr(w, '_is_custom_card') and w._is_custom_card:
                    w.destroy()
        self.update_idletasks()

    def _get_device_folder_name(self):
        """Генерирует имя подпапки на основе модели роутера и наличия ubootmod."""
        if not self.selected_device:
            return "unknown_device"
        
        titles = self.selected_device.get('titles', [])
        if titles:
            t = titles[0]
            vendor = t.get('vendor', '')
            model = t.get('model', '')
            device_name = f"{vendor} {model}".strip()
        else:
            device_name = self.selected_device.get('id', 'unknown')

        dev_id = self.selected_device.get('id', '')
        target = self.selected_device.get('target', '')
        has_ubootmod = 'ubootmod' in dev_id.lower() or 'ubootmod' in target.lower()

        # Аппаратная версия из суффикса device ID (-v2, -v2b и т.п.)
        hw_match = re.search(r'-(v\d+[a-z]?)$', dev_id, re.IGNORECASE)
        hw_ver = hw_match.group(1).upper() if hw_match else None

        suffixes = []
        if hw_ver:
            suffixes.append(hw_ver)
        if has_ubootmod:
            suffixes.append('ubootmod')

        folder_name = f"{device_name} ({' '.join(suffixes)})" if suffixes else device_name

        # Очищаем имя от запрещённых символов файловой системы
        for ch in ['<', '>', ':', '"', '/', '\\', '|', '?', '*']:
            folder_name = folder_name.replace(ch, '_')

        return folder_name.strip()

    def _generate_info_file(self, save_dir, firmware_name, sha256_hash,
                            model_name, bootloader_type, base_pkgs, extra_pkgs, script_content):
        """Генерирует текстовый файл с метаданными сборки рядом с файлом прошивки.
        Все данные передаются как параметры (зафиксированы в UI-потоке)."""
        try:
            # Извлекаем build-хэш из имени файла прошивки
            # Формат: openwrt-25.12.2-c185495833c2-mediatek-filogic-...
            m = re.search(r'openwrt-[\d.]+-(\w+)-', firmware_name)
            if m:
                build_hash = m.group(1)
                info_filename = f"info_{build_hash}.json"
            else:
                base_name = os.path.splitext(firmware_name)[0]
                info_filename = f"info_{base_name}.txt"
            
            info_path = os.path.join(save_dir, info_filename)
            
            # Записываем файл
            with open(info_path, 'w', encoding='utf-8') as f:
                f.write(f"Модель роутера: {model_name}\n")
                f.write(f"Тип загрузчика: {bootloader_type}\n")
                f.write(f"Стандартные пакеты: {base_pkgs}\n")
                f.write(f"Дополнительные пакеты: {extra_pkgs}\n")
                f.write(f"Кастомный скрипт (UCI настройки): {script_content}\n")
            
            logger.log(f"📄 Создан info-файл: {info_path}")
        except Exception as e:
            logger.log(f"⚠️ Ошибка создания info-файла: {e}")

    def add_file_card(self, parent_frame, name, url, file_type, sha256_hash, is_custom=False):
        desc = "Другой тип образа."
        t_low = file_type.lower()
        if "sysupgrade" in t_low: desc = "Используйте образ Sysupgrade для обновления маршрутизатора под управлением OpenWrt. Образ можно использовать с веб-интерфейсом LuCI или в терминале."
        elif "factory" in t_low: desc = "Образ Factory. Используется для первой прошивки маршрутизатора со стоковой веб-панели производителя."
        elif "initramfs" in t_low or "kernel" in t_low: desc = "Ядро Linux с минималистичной файловой системой. Полезно для первичной установки или восстановления."
        elif "uboot" in t_low or "bl31" in t_low or "preloader" in t_low: desc = "Образ загрузчика. Низкоуровневое программное обеспечение, загружающее операционную систему на ранней стадии включения."

        # --- Снимок данных из UI-виджетов (вызывается в UI-потоке) ---
        # Фиксируем всё, чтобы фоновый поток dl() не обращался к виджетам.
        snap_folder = self._get_device_folder_name()
        if self.selected_device:
            _titles = self.selected_device.get('titles', [])
            if _titles:
                _t0 = _titles[0]
                snap_model = f"{_t0.get('vendor', '')} {_t0.get('model', '')}".strip()
            else:
                snap_model = self.selected_device.get('id', 'Неизвестно')
            _did = self.selected_device.get('id', '')
            _tgt = self.selected_device.get('target', '')
            snap_bootloader = "U-Boot Mod" if ('ubootmod' in _did.lower() or 'ubootmod' in _tgt.lower()) else "Стандартный"
        else:
            snap_model = "Неизвестно"
            snap_bootloader = "Неизвестно"
        snap_base = self.base_pkgs_text.get("0.0", "end").strip() or "Не определены"
        snap_extra = self.pkgs_entry.get().strip() if (self.use_custom_pkgs_var.get() and self.pkgs_entry.get().strip()) else "Не добавлялись"
        _scr = self.script_text.get("0.0", "end").strip()
        snap_script = _scr if (self.use_script_var.get() and _scr) else "Не применялись"

        if is_custom:
            # --- Специальная выделенная карточка для кастомной сборки ---
            card = ctk.CTkFrame(parent_frame, fg_color="#0d1f12", corner_radius=8, border_width=1, border_color="#28a745")
            card._is_custom_card = True  # Метка для очистки
            
            # Вставляем в самый верх списка
            existing_children = list(parent_frame.winfo_children())
            card.pack(fill="x", padx=10, pady=(10, 5))
            if existing_children:
                pass 
            
            # Бейдж «Кастомная сборка»
            badge_f = ctk.CTkFrame(card, fg_color="#1a5c30", corner_radius=4, height=26)
            badge_f.pack(fill="x", padx=10, pady=(10, 2))
            ctk.CTkLabel(badge_f, text="⭐ КАСТОМНАЯ СБОРКА — SYSUPGRADE", font=("Inter", 12, "bold"), text_color="#4af626").pack(side="left", padx=10, pady=4)
            
            header_f = ctk.CTkFrame(card, fg_color="transparent")
            header_f.pack(fill="x", padx=10, pady=(5, 5))
            
            ctk.CTkLabel(header_f, text=file_type.upper(), font=("Inter", 14, "bold"), text_color="#4af626").pack(side="left")
        else:
            # --- Стандартная карточка для стоковых файлов ---
            card = ctk.CTkFrame(parent_frame, fg_color="#0f111a", corner_radius=6, border_width=1, border_color="#2b3040")
            card._is_custom_card = False
            card.pack(fill="x", padx=10, pady=5)
            
            header_f = ctk.CTkFrame(card, fg_color="transparent")
            header_f.pack(fill="x", padx=10, pady=(10, 5))
            
            ctk.CTkLabel(header_f, text=file_type.upper(), font=("Inter", 14, "bold"), text_color="#28a745").pack(side="left")
        
        def dl():
            # Используем зафиксированные данные из snap_*
            save_dir = os.path.join(self.out_dir, snap_folder)
            os.makedirs(save_dir, exist_ok=True)
            save_path = os.path.join(save_dir, name)
            
            try:
                logger.log(f"Загрузка {file_type}...")
                api.download_file(url, save_path)
                logger.log(f"Успешно скачан: {save_path}")
                
                # Генерируем info-файл (все данные зафиксированы в UI-потоке)
                self._generate_info_file(save_dir, name, sha256_hash,
                                         snap_model, snap_bootloader,
                                         snap_base, snap_extra, snap_script)
            except Exception as e:
                logger.log(f"Ошибка загрузки: {e}")
                if os.path.exists(save_path):
                    try:
                        os.remove(save_path)
                    except Exception:
                        pass
            
        btn_color = "#1e8449" if is_custom else "#28a745"
        btn_text = "⬇ Скачать" if is_custom else "Скачать"
        btn_height = 30 if is_custom else 28
        ctk.CTkButton(header_f, text=btn_text, width=110 if is_custom else 90, height=btn_height, fg_color=btn_color, hover_color="#145a32" if is_custom else "#1e8449", font=("Inter", 13, "bold") if is_custom else ("Inter", 13), command=lambda: threading.Thread(target=dl, daemon=True).start()).pack(side="right")
        ctk.CTkLabel(card, text=name, font=("Consolas", 11), text_color="#8fa1b3" if is_custom else "#5c6d7e", anchor="w").pack(fill="x", padx=10, pady=(0, 5))
        ctk.CTkLabel(card, text=desc, font=("Inter", 12), text_color="#d4edda" if is_custom else "#aab7c4", wraplength=700, justify="left", anchor="w").pack(fill="x", padx=10, pady=(0, 5))
        if sha256_hash: 
            ctk.CTkLabel(card, text=f"sha256sum: {sha256_hash}", font=("Consolas", 11), text_color="#455468", anchor="w").pack(fill="x", padx=10, pady=(0, 10))

    # --- ЗАГРУЗКА ДАННЫХ И СТАНДАРТНЫЕ МЕТОДЫ ---
    def fetch_device_data(self, dev_id, target):
        req_id = time.time()
        self.current_request_id = req_id
        self.clear_file_frames("stock")
        v = self.version_combo.get()

        def f():
            try:
                # Проверяем локальный profiles.json для этого таргета
                if target in self._local_profiles:
                    data = self._local_profiles[target]
                    logger.log(f"📂 Используется локальный profiles.json для {target}")
                else:
                    data = api.fetch_profiles(v, target)
                if self.current_request_id != req_id: return

                prof = data.get('profiles', {}).get(dev_id, {})
                pkgs = sorted(list(set(data.get('default_packages', []) + prof.get('device_packages', []))))
                # Добавляем пакеты firmware-selector (luci + luci-app-attendedsysupgrade),
                # чтобы они были видны пользователю и участвовали в расчёте хеша сборки.
                ASU_EXTRA = ["luci", "luci-app-attendedsysupgrade"]
                pkgs_with_extra = sorted(list(set(pkgs + ASU_EXTRA)))
                # Заполняем бокс базовых пакетов (оставляем редактируемым)
                self.after(0, lambda ps=pkgs_with_extra: [
                    self.base_pkgs_text.delete("0.0", "end"),
                    self.base_pkgs_text.insert("0.0", " ".join(ps)),
                ])

                # BUGFIX: Сохраняем полный список пакетов и version_code на selected_device,
                # чтобы build_manager мог отправить точно такой же запрос, как firmware-selector,
                # и получить одинаковый хеш для попадания в кеш сервера.
                version_code = data.get('version_code', '')
                self.after(0, lambda vc=version_code, bp=pkgs_with_extra: self._store_device_build_info(vc, bp))

                for img in prof.get('images', []):
                    if self.current_request_id != req_id: return
                    dl_base = api._get_downloads_base(v)
                    u = f"{dl_base}/targets/{target}/{img['name']}"
                    n, typ, h = img['name'], img.get('type', 'BIN'), img.get('sha256', '')
                    self.after(0, lambda url=u, name=n, t=typ, sha=h: self.add_file_card(self.stock_frame, name, url, t, sha, False))
            except Exception as e:
                logger.log(f"⚠️ Ошибка загрузки данных устройства: {e}")

        threading.Thread(target=f, daemon=True).start()

    def _store_device_build_info(self, version_code: str, base_packages: list):
        """BUGFIX: Сохраняем version_code и полный список пакетов профиля.
        Фирмваре-селектор включает оба поля в запрос ASU, что влияет на хеш запроса."""
        if self.selected_device is not None:
            self.selected_device['version_code'] = version_code
            self.selected_device['base_packages'] = base_packages

    def start_custom_build(self):
        # Делегируем работу движку сборки в вынесенном файле
        start_build_process(self)

    def open_script_generator(self):
        def apply_wizard_data(new_script, new_pkgs, summary_text):
            if new_script or summary_text:
                self.use_script_var.set(True)
                self.update_summary_ui(summary_text if summary_text else "✍️ Пользовательский скрипт")
                self.script_text.delete("0.0", "end")
                self.script_text.insert("0.0", new_script)
                self.toggle_script()
            
            if new_pkgs:
                self.use_custom_pkgs_var.set(True)
                current_pkgs = self.pkgs_entry.get().strip().split()
                added_pkgs = new_pkgs.split()
                combined = current_pkgs + [p for p in added_pkgs if p not in current_pkgs]
                self.pkgs_entry.delete(0, "end")
                self.pkgs_entry.insert(0, " ".join(combined))
                self.toggle_custom_pkgs()
                
            self.check_build_conditions()
        ScriptGeneratorWindow(self, apply_wizard_data)

    def on_script_edit(self, event):
        if event and event.keysym not in ("Left", "Right", "Up", "Down", "Shift_L", "Shift_R", "Control_L", "Control_R", "Alt_L", "Alt_R", "Caps_Lock", "Tab"):
            self.update_summary_ui("✍️ Скрипт задан или отредактирован вручную\n(Переключите на 'Показать код', чтобы увидеть)")
        self.check_build_conditions()

    def toggle_script(self):
        if self.use_script_var.get():
            self.script_content_frame.grid()
            self.show_config_cb.pack(anchor="w", pady=(5, 0))
            
            if not self.script_text.get("0.0", "end").strip():
                self.script_text.insert("0.0", "#!/bin/sh\n\n# Ваш код здесь:\n\nexit 0\n")
                self.update_summary_ui("🖹 Пустой шаблон скрипта\n(Используйте Мастер или введите код вручную)")

            if self.show_config_var.get():
                self.script_summary_frame.pack_forget()
                self.script_text.pack(fill="x", expand=True)
            else:
                self.script_text.pack_forget()
                self.script_summary_frame.pack(anchor="w", fill="x", pady=5)
        else:
            self.script_content_frame.grid_remove()
            self.show_config_cb.pack_forget()
        self.check_build_conditions()

    def on_remote_asu_select(self, choice):
        url = self.remote_servers.get(choice)
        if url:
            self.active_asu_url = url
            self.use_custom_asu_var.set(choice.startswith("🔧"))
            logger.log(f"🌍 Выбран сервер: {self.active_asu_url}")
            # Перезагружаем версии и устройства с нового сервера
            self.fetch_versions()

    def on_device_select(self, choice):
        dev_id = choice.split("]")[0][1:]
        dev = self.overview_data.get(dev_id)
        if dev:
            self.selected_device = dev
            self.info_label.configure(text=f"ID: {dev_id} | Target: {dev['target']}")
            self.base_pkgs_outer.grid()  # Показываем блок базовых пакетов
            self.clear_file_frames("stock")
            self.show_custom_panel(False)
            self.fetch_device_data(dev_id, dev['target'])
            self.check_build_conditions()

    def add_custom_asu_server(self):
        """Диалог добавления пользовательского ASU-сервера в список."""
        result = [None]

        dlg = ctk.CTkToplevel(self)
        dlg.title("Добавить сервер сборки")
        dlg.geometry("480x160")
        dlg.resizable(False, False)
        dlg.grab_set()
        dlg.focus_force()

        ctk.CTkLabel(dlg, text="Введите URL сервера ASU:", font=("Arial", 13)).pack(pady=(18, 6))
        entry = ctk.CTkEntry(dlg, width=400, placeholder_text="https://my-asu.example.com")
        entry.pack(padx=20)
        entry.focus_set()

        # Явная вставка из буфера (CTkEntry не делает это автоматически на Windows)
        def _paste(event=None):
            try:
                text = dlg.clipboard_get()
                entry.delete(0, "end")
                entry.insert(0, text.strip())
            except Exception:
                pass
            return "break"

        def _select_all(event=None):
            entry._entry.select_range(0, "end")
            return "break"

        entry.bind("<Control-v>", _paste)
        entry.bind("<Control-V>", _paste)
        entry.bind("<Shift-Insert>", _paste)
        entry.bind("<Control-a>", _select_all)
        entry.bind("<Control-A>", _select_all)

        # Контекстное меню ПКМ
        ctx = tk.Menu(dlg, tearoff=0, bg="#2b2b2b", fg="white",
                      activebackground="#1f538d", borderwidth=0)
        ctx.add_command(label="📝 Вставить", command=_paste)
        ctx.add_command(label="📋 Копировать", command=lambda: (
            dlg.clipboard_clear(),
            dlg.clipboard_append(entry.get())
        ))
        ctx.add_command(label="✂ Вырезать", command=lambda: (
            dlg.clipboard_clear(),
            dlg.clipboard_append(entry.get()),
            entry.delete(0, "end")
        ))
        ctx.add_separator()
        ctx.add_command(label="🔍 Выделить всё", command=_select_all)
        entry.bind("<Button-3>", lambda e: ctx.tk_popup(e.x_root, e.y_root))

        def confirm(event=None):
            result[0] = entry.get()
            dlg.destroy()

        entry.bind("<Return>", confirm)
        entry.bind("<KP_Enter>", confirm)

        btn_f = ctk.CTkFrame(dlg, fg_color="transparent")
        btn_f.pack(pady=14)
        ctk.CTkButton(btn_f, text="Добавить", width=120, command=confirm,
                      fg_color="#1e8449", hover_color="#145a32").pack(side="left", padx=8)
        ctk.CTkButton(btn_f, text="Отмена", width=100, command=dlg.destroy,
                      fg_color="#555", hover_color="#333").pack(side="left", padx=8)

        self.wait_window(dlg)
        url = result[0]
        if not url or not url.strip():
            return
        url = url.strip().rstrip('/')
        
        # Проверяем, нет ли уже такого URL
        if url in self.remote_servers.values():
            logger.log(f"⚠️ Сервер {url} уже в списке.")
            return
        
        # Проверяем доступность в фоне
        self.toggle_progress(True)
        def check():
            ok, msg = api.check_server_availability(url)
            def apply():
                self.toggle_progress(False)
                if ok:
                    # Извлекаем домен для красивого имени
                    from urllib.parse import urlparse
                    host = urlparse(url).netloc or url
                    label = f"🔧 {host}"
                    self.remote_servers[label] = url
                    self.remote_asu_combo.configure(values=list(self.remote_servers.keys()))
                    self.remote_asu_combo.set(label)
                    self.active_asu_url = url
                    self.use_custom_asu_var.set(True)
                    logger.log(f"✅ Сервер добавлен: {label} → {url}")
                    self.fetch_versions()  # Загружаем версии с нового сервера
                else:
                    logger.log(f"❌ Сервер недоступен: {url} ({msg})")
            self.after(0, apply)
        threading.Thread(target=check, daemon=True).start()

    def scan_local_asu(self):
        logger.log("Сканирование локальных портов...")
        self.toggle_progress(True)
        def task():
            found = False
            for t in ["http://localhost:8000", "http://127.0.0.1:8000", "http://localhost:8080"]:
                ok, _ = api.check_server_availability(t)
                if ok:
                    from urllib.parse import urlparse
                    host = urlparse(t).netloc or t
                    label = f"🔧 {host}"
                    def apply(lbl=label, url=t):
                        if url not in self.remote_servers.values():
                            self.remote_servers[lbl] = url
                            self.remote_asu_combo.configure(values=list(self.remote_servers.keys()))
                        self.remote_asu_combo.set(lbl)
                        self.active_asu_url = url
                        self.use_custom_asu_var.set(True)
                        self.toggle_progress(False)
                    self.after(0, apply)
                    logger.log(f"✅ Локальный ASU найден: {t}")
                    found = True
                    break
            if not found:
                logger.log("⚠️ Локальный ASU не найден.")
                self.after(0, lambda: self.toggle_progress(False))
        threading.Thread(target=task, daemon=True).start()

    def _load_local_profiles_json(self):
        """Загружает локальный profiles.json и добавляет устройства в список поиска."""
        import json
        from tkinter import filedialog, messagebox

        paths = filedialog.askopenfilenames(
            title="Выберите profiles.json",
            filetypes=[("JSON файлы", "*.json"), ("Все файлы", "*.*")]
        )
        if not paths:
            return

        loaded_count = 0
        device_count = 0

        for path in paths:
            try:
                with open(path, encoding='utf-8') as f:
                    data = json.load(f)

                # Определяем target из данных файла
                target = data.get('target', '')
                if not target:
                    # Попробуем вывести из имён устройств
                    first_prof = next(iter(data.get('profiles', {}).values()), {})
                    target = first_prof.get('target', '')

                if not target:
                    logger.log(f"⚠️ Не удалось определить target в файле: {path}")
                    continue

                # Сохраняем данные профиля по таргету
                self._local_profiles[target] = data
                loaded_count += 1

                # Мерджим устройства в overview_data
                profiles = data.get('profiles', {})
                for dev_id, prof in profiles.items():
                    if dev_id not in self.overview_data:
                        self.overview_data[dev_id] = prof
                    else:
                        # Обновляем существующую запись данными из локального файла
                        self.overview_data[dev_id].update(prof)
                    # Убеждаемся что target прописан
                    self.overview_data[dev_id]['target'] = target
                    self.overview_data[dev_id]['id'] = dev_id
                    device_count += len(profiles)

                logger.log(f"📂 Загружен profiles.json: target={target}, устройств={len(profiles)}, файл: {os.path.basename(path)}")

            except Exception as e:
                logger.log(f"❌ Ошибка загрузки {path}: {e}")

        if loaded_count:
            n = len(self._local_profiles)
            label_text = f"📂 Локальных профилей: {n} (нажмите чтобы сбросить)"
            self.local_profiles_label.configure(text=label_text)
            # По клику — сброс всех локальных профилей
            self.local_profiles_label.bind("<Button-1>", self._clear_local_profiles)
            logger.log(f"✅ Загружено файлов: {loaded_count}, всего таргетов в кэше: {n}")

    def _clear_local_profiles(self, event=None):
        """Сбрасывает все загруженные локальные profiles.json."""
        self._local_profiles.clear()
        self.local_profiles_label.configure(text="")
        self.local_profiles_label.unbind("<Button-1>")
        logger.log("🗑️ Локальные profiles.json сброшены.")

    def stop_build(self):
        self.is_building = False
        self.status_var.set("Остановлено")

    def fetch_versions(self):
        asu_url = self.active_asu_url
        is_official = (asu_url == self.remote_servers.get("Официальный (sysupgrade.openwrt.org)"))
        def p():
            try:
                versions = []
                # Пробуем с ASU-сервера если он не официальный
                if not is_official:
                    logger.log(f"🔄 Загружаем версии с сервера: {asu_url}")
                    versions = api.fetch_versions_from_asu(asu_url)
                    if versions:
                        logger.log(f"✅ Получено {len(versions)} версий с ASU-сервера")
                # Фолбэк — официальный downloads.openwrt.org
                if not versions:
                    versions = api.fetch_versions()
                self.after(0, lambda v=versions: [
                    self.version_combo.configure(values=v),
                    self.version_combo.set(v[0]),
                    self.load_overview()
                ])
            except Exception as e:
                logger.log(f"⚠️ Ошибка загрузки версий: {e}")
        threading.Thread(target=p, daemon=True).start()

    def load_overview(self):
        v = self.version_combo.get()
        asu_url = self.active_asu_url
        is_official = (asu_url == self.remote_servers.get("Официальный (sysupgrade.openwrt.org)"))
        def f():
            try:
                if not is_official:
                    data = api.fetch_overview_from_asu(asu_url, v)
                else:
                    data = api.fetch_overview(v)
                self.overview_data = data
                count = len(data)
                self.after(0, lambda: self.device_combo.configure(values=["Ввод модели..."]))
                logger.log(f"📋 Загружено устройств: {count}")
            except Exception as e:
                logger.log(f"⚠️ Ошибка загрузки обзора версий: {e}")
        threading.Thread(target=f, daemon=True).start()

    def update_search(self, _):
        q = self.search_entry.get().lower()
        if len(q) < 2: return

        def _hw_version_suffix(dev_id):
            """Извлекает аппаратную версию из ID устройства.
            Например: gl.inet_gl-mt300n-v2 → 'HW v2', zyxel_nbg6817-v2b → 'HW v2b'."""
            import re
            m = re.search(r'-(v\d+[a-z]?)$', dev_id, re.IGNORECASE)
            return m.group(1).upper() if m else None

        res = []
        for d, i in self.overview_data.items():
            for t in i.get('titles', []):
                if q in t.get('model', '').lower() or q in d.lower():
                    vendor = t.get('vendor', '')
                    model = t.get('model', '')
                    hw_ver = _hw_version_suffix(d)
                    hw_label = f" [{hw_ver}]" if hw_ver else ""
                    res.append(f"[{d}] {vendor} {model}{hw_label}")
                    break  # один тайтл на устройство достаточно

        if res:
            self.device_combo.configure(values=res[:30])
            self.device_combo.set(res[0])
            self.on_device_select(res[0])

    def check_build_conditions(self):
        has_dev = self.selected_device is not None
        p_ok = not self.use_custom_pkgs_var.get() or (self.use_custom_pkgs_var.get() and len(self.pkgs_entry.get().strip()) > 0)
        s_ok = not self.use_script_var.get() or (self.use_script_var.get() and len(self.script_text.get("0.0", "end").strip()) > 0)
        can_build = has_dev and (p_ok and s_ok) and (self.use_custom_pkgs_var.get() or self.use_script_var.get())
        self.build_button.configure(state="normal" if can_build and not self.is_building else "disabled")

    def toggle_custom_pkgs(self): 
        self.pkgs_entry.grid() if self.use_custom_pkgs_var.get() else self.pkgs_entry.grid_remove()
        self.check_build_conditions()

    def on_version_select(self, _):
        # FIX: Сбрасываем выбранное устройство при смене версии,
        # иначе base_packages/version_code активного девайса останутся устаревшими и попадут в запрос
        self.selected_device = None
        self.info_label.configure(text="Устройство не выбрано")
        self.base_pkgs_outer.grid_remove()
        self.clear_file_frames("stock")
        self.check_build_conditions()
        self.load_overview()

    # --- Методы для редактирования базовых пакетов ---

    def _select_all_base(self, event=None):
        self.base_pkgs_text.tag_add("sel", "1.0", "end")
        return "break"

    def _copy_base_pkgs(self, event=None):
        """Copy selected text, or all content if nothing selected."""
        try:
            text = self.base_pkgs_text.get("sel.first", "sel.last")
        except Exception:
            text = self.base_pkgs_text.get("0.0", "end").strip()
        self.clipboard_clear()
        self.clipboard_append(text)
        return "break"

    def _reset_base_pkgs(self):
        """Restore base packages from the originally loaded profile data."""
        if self.selected_device and 'base_packages' in self.selected_device:
            original = self.selected_device['base_packages']
            self.base_pkgs_text.delete("0.0", "end")
            self.base_pkgs_text.insert("0.0", " ".join(original))
        else:
            logger.log("⚠️ Оригинальные пакеты не сохранены. Сначала выберите устройство.")


