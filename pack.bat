@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion

cd /d "%~dp0"

echo ============================================
echo  Сборка MCMT.exe
echo ============================================
echo.

REM --- Проверка файлов ---
for %%F in (core.py gui.py updater.py launcher.pyw launcher_ui\common.py launcher_ui\netssl.py launcher_ui\nick_styles.py bump_version.py) do (
    if not exist "%%F" (
        echo [ОШИБКА] Не найден файл %%F рядом с pack.bat
        echo Положи pack.bat в одну папку с core.py, gui.py, updater.py,
        echo launcher.pyw, bump_version.py и папкой launcher_ui
        pause
        exit /b 1
    )
)

REM --- Проверка Python ---
where python >nul 2>nul
if errorlevel 1 (
    echo [ОШИБКА] Python не найден в PATH.
    echo Установи Python с python.org и отметь "Add Python to PATH".
    pause
    exit /b 1
)

REM --- Выбор версии: смотрит релиз на GitHub, спрашивает, какую цифру
REM     увеличить, и сам правит APP_VERSION в updater.py ---
echo Определяю версию сборки...
echo.
python bump_version.py
if errorlevel 1 (
    echo.
    echo Сборка отменена, MCMT.exe не создан.
    pause
    exit /b 1
)
echo.

REM --- Версия из updater.py ---
set "APPVER="
for /f "tokens=2 delims==" %%V in ('findstr /b /c:"APP_VERSION" updater.py') do set "APPVER=%%V"
set "APPVER=%APPVER: =%"
set "APPVER=%APPVER:"=%"
if "%APPVER%"=="" (
    echo [ОШИБКА] Не удалось прочитать APP_VERSION из updater.py
    pause
    exit /b 1
)
echo Версия сборки: %APPVER%  ^(тег релиза должен быть v%APPVER%^)
echo.

echo [1/4] Проверяю/устанавливаю зависимости...
python -m pip install --upgrade pip >nul 2>nul
python -m pip install --upgrade pyinstaller minecraft-launcher-lib certifi
if errorlevel 1 (
    echo [ОШИБКА] Не удалось установить зависимости.
    pause
    exit /b 1
)

echo.
echo [2/4] Чищу старые артефакты сборки...
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist
if exist MCMT.spec del /q MCMT.spec
for /d /r "%~dp0launcher_ui" %%D in (__pycache__) do @if exist "%%D" rmdir /s /q "%%D"

echo.
echo [3/4] Собираю MCMT.exe (это может занять пару минут)...
python -m PyInstaller ^
    --noconfirm ^
    --clean ^
    --onefile ^
    --windowed ^
    --name MCMT ^
    --collect-all minecraft_launcher_lib ^
    --hidden-import minecraft_launcher_lib ^
    --hidden-import minecraft_launcher_lib.install ^
    --hidden-import minecraft_launcher_lib.command ^
    --hidden-import minecraft_launcher_lib.utils ^
    --hidden-import certifi ^
    --collect-data certifi ^
    --paths "%~dp0." ^
    --hidden-import core ^
    --hidden-import gui ^
    --hidden-import updater ^
    --collect-submodules launcher_ui ^
    --hidden-import launcher_ui.nick_styles ^
    launcher.pyw

if errorlevel 1 (
    echo.
    echo [ОШИБКА] Сборка не удалась. Смотри лог выше.
    pause
    exit /b 1
)

echo.
echo [4/4] Проверяю результат...
if not exist "dist\MCMT.exe" (
    echo [ОШИБКА] dist\MCMT.exe не создан.
    pause
    exit /b 1
)

REM --- Копируем exe в папку с батником ---
copy /y "dist\MCMT.exe" "MCMT.exe" >nul
if errorlevel 1 (
    echo [ОШИБКА] Не удалось скопировать dist\MCMT.exe в MCMT.exe
    pause
    exit /b 1
)

REM --- Чистим артефакты сборки ---
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist
if exist MCMT.spec del /q MCMT.spec

echo.
echo ============================================
echo  Готово: %~dp0MCMT.exe
echo  Версия: %APPVER%
echo ============================================
echo.
echo Для релиза на GitHub:
echo   тег:   v%APPVER%
echo   файл:  MCMT.exe  ^(имя должно совпадать с ASSET_NAME в updater.py^)
echo.
echo Папка MCMT_data появится рядом с MCMT.exe
echo при первом запуске (settings, minecraft_files, jre, логи).
echo.

REM --- Необязательно: сразу запустить ---
choice /c YN /n /m "Запустить MCMT.exe сейчас? [Y/N]: "
if errorlevel 2 goto :end
start "" "MCMT.exe"

:end
endlocal
pause