@echo off
cd /d "%~dp0"
if exist "C:\Users\kanak\AppData\Local\Programs\Python\Python312\pythonw.exe" (
    start "" "C:\Users\kanak\AppData\Local\Programs\Python\Python312\pythonw.exe" autotap.py
) else (
    start "" py -3.12 autotap.py
)
