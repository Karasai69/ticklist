@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo [Ticklist] Checking Python packages...
python -c "import django, yfinance" 2>nul || python -m pip install -r requirements.txt
where npm >nul 2>nul || (
  echo [Ticklist] Node.js not found. Install it from https://nodejs.org and run this file again.
  pause
  exit /b 1
)
if not exist frontend\node_modules (
  echo [Ticklist] Installing frontend packages, first time only...
  pushd frontend
  call npm install
  popd
)
echo [Ticklist] Starting API on http://127.0.0.1:8000 and UI on http://localhost:5173
start "Ticklist API" cmd /k "cd /d %~dp0backend && python manage.py runserver 8000"
start "Ticklist UI" cmd /k "cd /d %~dp0frontend && npm run dev"
timeout /t 6 >nul
start "" http://localhost:5173
echo [Ticklist] Done. To stop, close the two server windows.
