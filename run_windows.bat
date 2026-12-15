@echo off
title International Collections Analysis & Budget Tool (ICABT)
echo ==================================================================
echo   Starting International Collections Analysis ^& Budget Tool (ICABT)
echo ==================================================================
cd /d "%~dp0"

where python >nul 2>nul
if %errorlevel%==0 (
    python server.py
    goto :done
)

where py >nul 2>nul
if %errorlevel%==0 (
    py -3 server.py
    goto :done
)

echo.
echo [!] Python 3 was not found on this Windows PC.
echo     Please install Python 3 from Microsoft Store or python.org
echo     (check "Add Python to PATH"), then double-click run_windows.bat again.
echo.

:done
pause
