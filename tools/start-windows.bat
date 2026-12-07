@echo off
rem Starts the offline servers from the drive. Double-click to run.
rem   http://localhost:8080/maps/viewer/   offline map
rem   http://localhost:8080/               browse every file on the drive
rem   http://localhost:8081/               Wikipedia and other .zim files
rem If Windows Firewall asks, allow on Private networks so phones can connect.
setlocal enabledelayedexpansion
cd /d "%~dp0.."
set "VAULT=%CD%"
set "BIN=%VAULT%\tools\apps\windows-x64"

if not exist "%BIN%\caddy.exe" (
  echo Missing %BIN%\caddy.exe. Run tools/download-apps.sh while online.
  pause
  exit /b 1
)

start "Offline map + files (caddy)" "%BIN%\caddy.exe" file-server --root "%VAULT%" --listen :8080 --browse

set "ZIMS="
for %%f in ("%VAULT%\wikipedia\*.zim" "%VAULT%\kiwix\*.zim") do set ZIMS=!ZIMS! "%%~f"
if defined ZIMS start "Wikipedia (kiwix-serve)" "%BIN%\kiwix-serve.exe" --port 8081 !ZIMS!

echo.
echo Map:        http://localhost:8080/maps/viewer/
echo Files:      http://localhost:8080/
if defined ZIMS echo Wikipedia:  http://localhost:8081/
echo Other devices: use this computer's IPv4 address instead of localhost:
ipconfig | findstr /c:"IPv4"
echo.
start "" "http://localhost:8080/maps/viewer/"
echo Close the two server windows to stop.
pause
