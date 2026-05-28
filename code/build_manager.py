# -*- coding: utf-8 -*-
import threading
import time
import openwrt_api as api
from app_logger import logger

def start_build_process(app):
    """
    Фоновая задача для запуска и мониторинга сборки прошивки.
    Вынесена из main.py для чистоты кода.
    """
    req_target = app.selected_device['target']
    req_profile = app.selected_device['id']
    req_version = app.version_combo.get()

    req_use_pkgs = app.use_custom_pkgs_var.get()
    req_pkgs_str = app.pkgs_entry.get().split()

    # BUGFIX: Берём сохранённые ценные данные с устройства
    # Читаем базовые пакеты из редактируемого textbox — пользователь мог их изменить
    raw_base = app.base_pkgs_text.get("0.0", "end").strip()
    if raw_base:
        req_base_pkgs = [p.strip() for p in raw_base.replace(",", " ").split() if p.strip()]
    else:
        req_base_pkgs = app.selected_device.get('base_packages', [])
    req_version_code = app.selected_device.get('version_code', '')


    req_use_script = app.use_script_var.get()
    req_script_content = app.script_text.get("0.0", "end").strip()

    # BUGFIX: Объединяем базовые пакеты профиля + пользовательские добавки.
    # firmware-selector отправляет полный список вместе с version_code — от этого зависит хеш,
    # Дублируем логику firmware-selector: asu_extra_packages из config.js
    # https://github.com/openwrt/firmware-selector-openwrt-org/blob/master/www/config.js
    ASU_EXTRA_PACKAGES = ["luci", "luci-app-attendedsysupgrade"]

    # по которому сервер ищет кеш сборки. Без этого хеш разный — кеш не найдён,
    # сервер пытается собрать заново и падает с 'No space left on device'.
    custom_pkgs = req_pkgs_str if req_use_pkgs else []
    all_packages = sorted(set(req_base_pkgs + custom_pkgs + ASU_EXTRA_PACKAGES))
    logger.log(f"📦 Итоговый список пакетов ({len(all_packages)} шт.):", raw_data=all_packages)


    active_asu_url = app.active_asu_url
    use_local = app.use_custom_asu_var.get()

    def build_task():
        build_start_time = time.time()
        try:
            app.is_building = True
            app.after(0, lambda: [
                app.stop_button.pack(side="left", padx=10),
                app.toggle_progress(True),
                app.clear_file_frames("custom"),
                app.show_custom_panel(False),
                app.check_build_conditions()
            ])

            # BUGFIX: формируем запрос как firmware-selector — полный packages + version_code
            p = {
                "target": req_target,
                "profile": req_profile,
                "version": req_version,
                "diff_packages": True,
                "packages": all_packages,
                "client": "owrt-builder/1.0",
            }

            # version_code влияет на хеш — включаем как firmware-selector
            if req_version_code:
                p["version_code"] = req_version_code

            if req_use_script and req_script_content:
                p["defaults"] = req_script_content + "\n"


            logger.log("Отправка запроса на сборку...", raw_data=p)
            res_obj = api.request_build(p, active_asu_url)

            try:
                res = res_obj.json()
            except Exception:
                logger.log(f"❌ Ошибка API (Код {res_obj.status_code})", raw_data=res_obj.text)
                app.status_var.set("Ошибка API")
                return

            h = res.get('request_hash')
            if not h:
                logger.log(f"❌ ОТКАЗ СЕРВЕРА: {res.get('detail') or res.get('error') or 'Неизвестная ошибка'}", raw_data=res)
                app.status_var.set("Запрос отклонен")
                return

            logger.log(f"🚀 Сборка запущена! Хэш: {h[:12]}...", raw_data=res)

            last_logged_status = ""

            while app.is_building:
                time.sleep(5)
                # FIX #4: Убран мёртвый блок кода — `if not app.is_building` после sleep(5)
                # никогда не выполнялся, т.к. while уже проверяет флаг перед каждой итерацией.
                # Сообщение об остановке теперь корректно выводится в блоке finally.
                if not app.is_building:
                    break

                try:
                    r_obj = api.check_build_status(h, active_asu_url)
                    r = r_obj.json()
                except Exception as e:
                    logger.log(f"⚠️ Ошибка сети при опросе статуса: {e}")
                    continue

                status = r.get('status')
                detail = r.get('detail', '...')
                ib_status = r.get('imagebuilder_status', '')
                q_pos = r.get('queue_position')

                d_text = f"В ОЧЕРЕДИ ({q_pos})" if q_pos else f"СТАТУС: {detail.upper()} ({ib_status.upper()})"
                # FIX: status_var изменяется из фонового потока — только через after(0) безопасно
                app.after(0, lambda t=d_text: app.status_var.set(t))

                # Логируем в интерфейс только если статус поменялся, но в log.txt пишем каждый чих сервера
                if d_text != last_logged_status:
                    logger.log(f"Опрос: {d_text}", raw_data=r)
                    last_logged_status = d_text

                if status in [200, "success", "done"]:
                    elapsed = time.time() - build_start_time
                    m, s = divmod(int(elapsed), 60)

                    # FIX: UI из фонового потока — только через after(0)
                    app.after(0, lambda: app.status_var.set("ГОТОВО"))
                    logger.log(f"✅ УСПЕХ: Прошивка собрана за {m} мин {s} сек!", raw_data=r)
                    app.after(0, lambda: app.show_custom_panel(True))

                    # FIX: r.get('bin_dir', '') вместо r['bin_dir'] → нет KeyError
                    # FIX: всегда используем active_asu_url (не хардкоженный 127.0.0.1:8080)
                    bin_dir = r.get('bin_dir', '')
                    # Фильтруем — показываем только sysupgrade из кастомной сборки
                    sysupgrade_images = [img for img in r.get('images', []) if 'sysupgrade' in img.get('type', '').lower()]
                    for img_info in sysupgrade_images:
                        img_name = img_info['name']
                        img_type = img_info.get('type', 'BIN')
                        img_sha = img_info.get('sha256', '')
                        dl_url = f"{active_asu_url.rstrip('/')}/store/{bin_dir}/{img_name}"
                        # Вставляем в stock_frame (единый список) и перестраиваем порядок
                        def _insert_custom_card(u=dl_url, n=img_name, t=img_type, sha=img_sha):
                            # Запоминаем существующие стоковые карточки
                            existing = [w for w in app.stock_frame.winfo_children() if not (hasattr(w, '_is_custom_card') and w._is_custom_card)]
                            # Добавляем кастомную карточку
                            app.add_file_card(app.stock_frame, n, u, t, sha, True)
                            # Пересобираем порядок: сначала кастомные (новые), потом стоковые
                            for w in existing:
                                w.pack_forget()
                                w.pack(fill="x", padx=10, pady=5)
                        app.after(0, _insert_custom_card)
                    break
                elif status in ["fail", "failed", "error", 500]:
                    elapsed = time.time() - build_start_time
                    m, s = divmod(int(elapsed), 60)

                    err_detail = r.get('detail', 'Неизвестная ошибка')
                    stderr_text = r.get('stderr', '')

                    # Определяем понятную причину по содержимому stderr
                    if 'No space left on device' in stderr_text:
                        hint = "💾 На сервере сборки закончилось место на диске. Попробуйте позже или используйте другой сервер."
                    elif 'Image not found' in stderr_text or 'ImageNotFound' in stderr_text:
                        hint = "🐳 Образ контейнера не найден. Версия могла быть только что выпущена — подождите несколько часов."
                    elif 'out of space' in stderr_text or 'too big' in stderr_text:
                        hint = "📦 Выбранные пакеты не вмещаются в память устройства. Уменьшите список пакетов."
                    else:
                        hint = f"Детали: {err_detail}"

                    # FIX: UI из фонового потока — только через after(0)
                    app.after(0, lambda: app.status_var.set("ОШИБКА"))
                    logger.log(f"❌ ОШИБКА сборки ({m} мин {s} сек): {hint}", raw_data=r)
                    break

        except Exception as e:
            elapsed = time.time() - build_start_time
            m, s = divmod(int(elapsed), 60)
            logger.log(f"⚠️ Критическая ошибка программы (Время: {m} мин {s} сек): {e}", raw_data=str(e))
        finally:
            # FIX #4: Лог об остановке теперь здесь — is_building==False означает нажат СТОП,
            # а не нормальное завершение (которое выходит из while через break с is_building=True).
            if not app.is_building:
                elapsed = time.time() - build_start_time
                m, s = divmod(int(elapsed), 60)
                logger.log(f"🛑 Сборка прервана пользователем (Время: {m} мин {s} сек).")
            app.is_building = False
            app.after(0, lambda: [app.stop_button.pack_forget(), app.toggle_progress(False), app.check_build_conditions()])

    threading.Thread(target=build_task, daemon=True).start()