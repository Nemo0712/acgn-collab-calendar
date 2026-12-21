@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo 正在启动 二次元联名日历...

set "PYEXE=python"
if exist "%USERPROFILE%\.workbuddy\binaries\python\versions\3.13.12\python.exe" set "PYEXE=%USERPROFILE%\.workbuddy\binaries\python\versions\3.13.12\python.exe"

"%PYEXE%" -c "import PySide6" >nul 2>nul
if errorlevel 1 (
  echo 当前 Python 缺少依赖，请运行：
  echo   "%PYEXE%" -m pip install -r requirements.txt
  pause
  exit /b 1
)
echo 使用 Python：%PYEXE%
"%PYEXE%" app\main.py
if errorlevel 1 (
  echo.
  echo 启动失败，请检查依赖："%PYEXE%" -m pip install -r requirements.txt
  pause
)
