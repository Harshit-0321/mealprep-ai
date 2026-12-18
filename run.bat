@echo off
cd /d "%~dp0"
rem Lets an Anaconda-based environment find its SSL files
set "PATH=%PATH%;%USERPROFILE%\anaconda3\Library\bin"
if exist .venv\Scripts\python.exe goto install

set "PY="
for %%P in ("py -3" "python" "%USERPROFILE%\anaconda3\python.exe" "%USERPROFILE%\anaconda4\python.exe") do call :try %%P
if not defined PY (
  echo Could not find Python 3.10 or newer. Install it from python.org, then run this again.
  pause
  exit /b 1
)
echo Creating the virtual environment...
%PY% -m venv .venv || goto failed

:install
echo Installing packages. The first time takes a few minutes...
.venv\Scripts\python.exe -m pip install -q -r requirements.txt || goto failed
.venv\Scripts\python.exe server.py || goto failed
exit /b

:try
if defined PY exit /b
set "CANDIDATE=%~1"
if /i "%CANDIDATE%"=="py -3" (set "CMD=py -3") else if /i "%CANDIDATE%"=="python" (set "CMD=python") else (set CMD="%CANDIDATE%")
%CMD% -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>&1 && set "PY=%CMD%"
exit /b

:failed
echo Something went wrong. Copy the message above and send it to Claude.
pause
exit /b 1
