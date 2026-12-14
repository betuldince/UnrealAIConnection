@echo off
REM Starts the LLM agent server in its own window (independent of Cursor / VS Code).
REM Close this window or press Ctrl+C to stop the server.
title Agent Server - http://127.0.0.1:8010
cd /d "%~dp0"
python -m uvicorn server:app --host 127.0.0.1 --port 8010 --reload
pause
