@echo off
rem Starts the offline servers from the drive. Double-click to run.
rem   http://localhost:47080/maps/viewer/   offline map
rem   http://localhost:47080/               browse every file on the drive
rem   http://localhost:47081/               Wikipedia and other .zim files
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

rem Stop if another program already listens on a port, so it can't answer in place of ours.
for %%p in (47080 47081) do (
  netstat -ano -p tcp | findstr /r /c:":%%p .*LISTENING" >nul && (
    echo Port %%p is already in use by another program, or by an earlier copy of this window.
    echo Close it, then run this again.
    pause
    exit /b 1
  )
)
netstat -ano -p tcpv6 | findstr /r /c:":47080 .*LISTENING" /c:":47081 .*LISTENING" >nul && (
  echo Port 47080 or 47081 is already in use by another program. Close it, then run this again.
  pause
  exit /b 1
)

start "Offline map + files (caddy)" "%BIN%\caddy.exe" file-server --root "%VAULT%" --listen :47080 --browse

set "ZIMS="
for %%f in ("%VAULT%\wikipedia\*.zim" "%VAULT%\kiwix\*.zim") do set ZIMS=!ZIMS! "%%~f"
if defined ZIMS start "Wikipedia (kiwix-serve)" "%BIN%\kiwix-serve.exe" --port 47081 !ZIMS!

echo.
echo Map:        http://localhost:47080/maps/viewer/
echo Files:      http://localhost:47080/
if defined ZIMS echo Wikipedia:  http://localhost:47081/
echo.
echo On a phone or another computer on the same Wi-Fi or hotspot, open one of these:
for /f "tokens=2 delims=:" %%a in ('ipconfig ^| findstr /c:"IPv4"') do (
  set "IP=%%a"
  set "IP=!IP: =!"
  echo   Map:        http://!IP!:47080/maps/viewer/
  echo   Files:      http://!IP!:47080/
  if defined ZIMS echo   Wikipedia:  http://!IP!:47081/
  echo.
)
start "" "http://localhost:47080/maps/viewer/"
echo Close the two server windows to stop.
pause
