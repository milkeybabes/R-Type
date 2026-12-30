@echo off
cd /d "%~dp0"
python run.py --native-arcade --dip 0204 %*
if errorlevel 1 pause
