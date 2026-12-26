@echo off
chcp 65001 >nul
echo =====================================================================
echo   LEGAL AI WORLD 3D - BAN DONG GOI GIAO DIEN DOC LAP
echo   Dang mo may chu cuc bo tai http://127.0.0.1:4173 ...
echo =====================================================================
start "" http://127.0.0.1:4173
python -m http.server 4173 --directory "%~dp0"
pause
