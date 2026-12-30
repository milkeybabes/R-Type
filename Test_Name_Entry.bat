@echo off
cd /d "%~dp0"
python run.py --score-demo %*
if errorlevel 1 pause
