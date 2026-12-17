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

if not exist ".env" (
  echo First start: .env is missing, so setup will create it.
  powershell -NoProfile -ExecutionPolicy Bypass -File "scripts\windows\setup.ps1"
  if errorlevel 1 (
    echo Setup failed. Read the messages above.
    goto done
  )
  if not exist ".env" (
    echo Setup finished, but .env is still missing.
    goto done
  )
)

echo Starting the RAG chatbot. The first run builds the app and pulls the models.
powershell -NoProfile -ExecutionPolicy Bypass -File "scripts\windows\start.ps1"
if errorlevel 1 (
  echo Start failed. Read the messages above.
  goto done
)

echo.
echo The chat page is http://localhost:8095/
echo The index and the models stay when you stop.
echo To stop it, run stopRagChatbot.cmd

:done
echo.
pause
endlocal
