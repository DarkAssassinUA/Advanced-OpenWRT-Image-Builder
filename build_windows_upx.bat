@echo off
chcp 65001 >nul

:: --- НАСТРОЙКИ ---
set "PROJECT_DIR=G:\work\owrt_downloader\code"
:: Если 'where python' выдал путь, вставь его сюда вместо 'python'
set "PYTHON_PATH=python"
:: Путь, где будет создано виртуальное окружение
set "VENV_DIR=%USERPROFILE%\.virtualenvs\owrt_downloader_venv"
:: Главный файл твоего скрипта
set "MAIN_FILE=main.py"

:: --- НОВЫЕ ПУТИ ---
:: Путь к папке, где лежит этот батник
set "SCRIPT_DIR=%~dp0"
:: Путь к UPX (лежит рядом с батником)
set "UPX_DIR=%~dp0"
:: Папка для готового экзешника (рядом с батником)
set "RELEASE_DIR=%SCRIPT_DIR%releases"
:: -----------------

cd /d "%PROJECT_DIR%"

echo [*] Проверка пути проекта: %PROJECT_DIR%
if not exist "%PROJECT_DIR%" (
    echo [ОШИБКА] Папка проекта не найдена!
    pause
    exit /b
)

:: Создаем папку releases, если её нет
if not exist "%RELEASE_DIR%" (
    echo [*] Создание папки для релизов: %RELEASE_DIR%
    mkdir "%RELEASE_DIR%"
)

echo [*] Проверка Python...
"%PYTHON_PATH%" --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ОШИБКА] Python не найден! Укажите путь в PYTHON_PATH.
    pause
    exit /b
)

if not exist "%UPX_DIR%upx.exe" (
    echo [ОШИБКА] upx.exe не найден в %UPX_DIR%
    pause
    exit /b
)

:: Работа с виртуальным окружением
if exist "%VENV_DIR%" if not exist "%VENV_DIR%\Scripts\activate.bat" (
    rd /s /q "%VENV_DIR%"
)

if not exist "%VENV_DIR%" (
    echo [*] Создание окружения...
    if not exist "%USERPROFILE%\.virtualenvs" mkdir "%USERPROFILE%\.virtualenvs"
    "%PYTHON_PATH%" -m venv "%VENV_DIR%"
    call "%VENV_DIR%\Scripts\activate.bat"
    python -m pip install --upgrade pip
    pip install requests customtkinter pyinstaller
) else (
    call "%VENV_DIR%\Scripts\activate.bat"
)

echo.
echo [*] Запуск сборки PyInstaller...
:: Используем --distpath, чтобы файл сразу попал в папку releases
pyinstaller --noconfirm --onefile --windowed ^
    --distpath "%RELEASE_DIR%" ^
    "%MAIN_FILE%"

if %errorlevel% neq 0 (
    echo [ОШИБКА] Сборка провалена!
    pause
    exit /b
)

:: Автоматически получаем имя exe файла
for %%I in ("%MAIN_FILE%") do set "EXE_NAME=%%~nI.exe"
set "TARGET_FILE=%RELEASE_DIR%\%EXE_NAME%"

if not exist "%TARGET_FILE%" (
    echo [ОШИБКА] Файл %TARGET_FILE% не найден.
    goto end_script
)

:: Считаем размер ДО
for %%I in ("%TARGET_FILE%") do set "size_old=%%~zI"
set /a size_old_kb=size_old / 1024

echo [*] Запуск сжатия UPX...
"%UPX_DIR%upx.exe" --best --lzma --force "%TARGET_FILE%"

:: Считаем размер ПОСЛЕ
for %%I in ("%TARGET_FILE%") do set "size_new=%%~zI"
set /a size_new_kb=size_new / 1024

:: Магия статистики
set /a saved_kb=size_old_kb - size_new_kb
set /a percent=100 - (size_new_kb * 100 / size_old_kb)

echo.
echo [!] Статистика диеты:
echo ---------------------------------------
echo 📦 До сжатия:    %size_old_kb% KB
echo 🎈 После UPX:     %size_new_kb% KB
echo ✨ Сэкономлено:  %saved_kb% KB (%percent%%%)
echo ---------------------------------------

:end_script
echo.
echo ======================================================
echo    СБОРКА ЗАВЕРШЕНА!
echo    Файл сохранен в: %TARGET_FILE%
echo ======================================================
echo.

cmd /k "echo Работа скрипта окончена."