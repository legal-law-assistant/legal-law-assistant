@echo off
chcp 65001 >nul
echo =====================================================================
echo   LEGAL AI WORLD - TU DONG LUU PHIEN BAN MOI (UI_XX) & DONG GOI
echo   (Giu nguyen 100%% UI_01 va tat ca phien ban cu, chi push feature/frontend)
echo =====================================================================
set /p NOTE="Nhap mo ta thay doi giao dien: "
if "%NOTE%"=="" set NOTE=Cap nhat giao dien moi
python "%~dp0scripts\ui_version_manager.py" --bump --note "%NOTE%" --push
pause
