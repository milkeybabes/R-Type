@echo off
cd /d "%~dp0"
python run.py --service %*
if errorlevel 1 pause
