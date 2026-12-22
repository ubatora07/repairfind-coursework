@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0" || goto failed
set "PY=.venv\Scripts\python.exe"
echo Подготовка демоверсии RepairFind. При первом запуске дождитесь установки библиотек.
if not exist "%PY%" (
    where py >nul 2>&1
    if errorlevel 1 (
        python -m venv .venv || goto failed
    ) else (
        py -3.11 -m venv .venv 2>nul || py -3 -m venv .venv || goto failed
    )
)
"%PY%" -m pip install --disable-pip-version-check -q -r requirements.txt || goto failed
echo Подготавливаем каталог услуг и тестовые аккаунты...
"%PY%" -m app.demo --open || goto failed
exit /b 0

:failed
echo Не удалось запустить демоверсию. Проверьте установку Python 3.10+ и доступ к интернету.
pause
exit /b 1
