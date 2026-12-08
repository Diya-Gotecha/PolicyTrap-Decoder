@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if not exist ".venv-review\Scripts\python.exe" (
    echo Setting up the free local PDF reader for the first time.
    py -3 -m venv .venv-review || goto failed
)
".venv-review\Scripts\python.exe" -c "import pypdf; assert pypdf.__version__ == '6.21.4'" 2>nul
if errorlevel 1 (
    ".venv-review\Scripts\python.exe" -m pip install pypdf==6.21.4 || goto failed
)
".venv-review\Scripts\python.exe" -B scripts\review_icici.py || goto failed
pause
exit /b 0
:failed
echo Review stopped. See the message above before continuing.
pause
exit /b 1
