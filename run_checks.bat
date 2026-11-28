@echo off
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
set PYTHONUTF8=1
cd /d "%~dp0"
if not exist reports mkdir reports
echo [Ticklist] Running tests...
python -m pytest -q -p no:cacheprovider > reports\tests.txt 2>&1
echo [Ticklist] AAPL...
python -m ticklist AAPL --halal compliant --peers MSFT,GOOGL,META,AMZN,NVDA --no-color > reports\AAPL.txt 2>&1
echo [Ticklist] MSFT...
python -m ticklist MSFT --halal compliant --peers AAPL,GOOGL,ORCL,ADBE,CRM --no-color > reports\MSFT.txt 2>&1
echo [Ticklist] NVDA...
python -m ticklist NVDA --halal compliant --peers AMD,AVGO,INTC,QCOM,MRVL --no-color > reports\NVDA.txt 2>&1
echo [Ticklist] AAPL JSON...
python -m ticklist AAPL --halal compliant --peers MSFT,GOOGL,META,AMZN,NVDA --json > reports\AAPL.json 2>&1
echo %date% %time% > reports\done.txt
echo.
echo [Ticklist] Done. Results are in the reports folder. You can close this window.
pause
