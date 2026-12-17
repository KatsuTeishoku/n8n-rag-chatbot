@echo off
setlocal
cd /d "%~dp0"

where docker >nul 2>&1
if errorlevel 1 (
  echo Docker was not found. Install Docker Desktop and start it, then run this again.
  goto done
)

docker info >nul 2>&1
if errorlevel 1 (
  echo Docker Desktop is not running. Start it, wait until it says Running, then run this again.
  goto done
)

echo Stopping the RAG chatbot. The index and the models stay.
powershell -NoProfile -ExecutionPolicy Bypass -File "scripts\windows\stop.ps1"
if errorlevel 1 (
  echo Stop failed. Read the messages above.
  goto done
)

echo Stopped.
echo To start again, run startRagChatbot.cmd

:done
echo.
pause
endlocal
