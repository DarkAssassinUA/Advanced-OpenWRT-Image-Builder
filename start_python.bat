@echo off
chcp 65001 >nul

:: --- НАСТРОЙКИ ---
set PROJECT_DIR=G:\work\owrt_downloader\code
:: Если 'where python' выдал путь, вставь его сюда вместо 'python'
set PYTHON_PATH=python
:: Путь, где будет создано виртуальное окружение (вне папки проекта)
set VENV_DIR=%USERPROFILE%\.virtualenvs\owrt_downloader_venv
:: -----------------

cd /d "%PROJECT_DIR%"

echo [*] Проверка пути: %PROJECT_DIR%
if not exist "%PROJECT_DIR%" (
    echo [ОШИБКА] Папка проекта не найдена! Проверь букву диска G:
    pause
    exit /b
)

echo [*] Проверка Python по пути: %PYTHON_PATH%
"%PYTHON_PATH%" --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ОШИБКА] Python не найден! 
    echo Укажите полный путь к python.exe в переменной PYTHON_PATH внутри батника.
    echo Чтобы узнать путь, введи в обычном CMD команду: where python
    pause
    exit /b
)

:: Чистка битого venv
if exist "%VENV_DIR%" if not exist "%VENV_DIR%\Scripts\activate.bat" (
    echo [!] Обнаружено поврежденное окружение. Удаляю...
    rd /s /q "%VENV_DIR%"
)

:: Создание и настройка
if not exist "%VENV_DIR%" (
    echo [*] Создание виртуального окружения в: %VENV_DIR%
    
    :: Создаем общую папку для окружений, если её еще нет
    if not exist "%USERPROFILE%\.virtualenvs" mkdir "%USERPROFILE%\.virtualenvs"

    "%PYTHON_PATH%" -m venv "%VENV_DIR%"
    if %errorlevel% neq 0 (
        echo [ОШИБКА] Не удалось создать venv. Попробуй запустить CMD от имени Администратора.
        pause
        exit /b
    )
    
    echo [*] Установка библиотек...
    call "%VENV_DIR%\Scripts\activate.bat"
    python -m pip install --upgrade pip
    pip install requests customtkinter pyinstaller
) else (
    echo [*] Активация окружения из: %VENV_DIR%
    call "%VENV_DIR%\Scripts\activate.bat"
)

echo.
echo ======================================================
echo    ВСЁ ГОТОВО!
echo ======================================================
echo.

:: Теперь используем cmd /k, чтобы окно ОСТАЛОСЬ после любой ошибки
cmd /k "echo Введите 'python main.py' для запуска"