@echo off
cd /d "%~dp0"
python run.py --bydo-demo %*
if errorlevel 1 pause
