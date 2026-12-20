@echo off
setlocal
cd /d "%~dp0"
title FabricFit
echo FabricFit - http://127.0.0.1:8501
".venv\Scripts\python.exe" -c "import http.client; c=http.client.HTTPConnection('127.0.0.1',8501,timeout=2); c.request('GET','/_stcore/health'); raise SystemExit(c.getresponse().read().strip()!=b'ok')" 2>nul
if not errorlevel 1 (
    echo Streamlit is already running. Opening the existing session.
    start "" "http://127.0.0.1:8501"
    exit /b 0
)
echo Keep this window open while using FabricFit.
".venv\Scripts\python.exe" -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501 --browser.serverAddress 127.0.0.1 --server.headless false
if errorlevel 1 pause
