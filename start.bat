@echo off
setlocal
cd /d "%~dp0"
title Civic Intelligence Platform

if not exist "backend\.venv\.ready" (
  echo First run: installing the Python packages. This needs internet and takes a few minutes.
  where python >nul 2>nul || (echo Install Python 3.12 from python.org first. & goto :fail)
  where git >nul 2>nul || (echo Install Git from git-scm.com first. & goto :fail)
  if not exist "backend\.venv\Scripts\python.exe" python -m venv backend\.venv || goto :fail
  backend\.venv\Scripts\python -m pip install -r backend\requirements.txt || goto :fail
  echo ok> backend\.venv\.ready
)

if not exist "frontend\dist\index.html" (
  echo First run: building the website.
  where npm >nul 2>nul || (echo Install Node.js from nodejs.org first. & goto :fail)
  pushd frontend
  call npm install || goto :fail
  call npm run build || goto :fail
  popd
)

cd backend
.venv\Scripts\python run.py
goto :eof

:fail
echo.
echo Setup did not finish. Read the message above.
pause
exit /b 1
