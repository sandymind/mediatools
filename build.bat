@echo off
REM Build MediaTools.exe (butuh Python 3.10+). Hasil: dist\MediaTools.exe
cd /d "%~dp0"
set VENV=%TEMP%\mtvenv
if not exist "%VENV%\Scripts\python.exe" (
  python -m venv "%VENV%" || goto :err
)
"%VENV%\Scripts\python" -m pip install -q pyinstaller mutagen pillow segno || goto :err
"%VENV%\Scripts\python" -m PyInstaller --noconfirm --clean --onefile --windowed ^
  --name MediaTools --collect-all mutagen ^
  --add-data "%~dp0sandymind-logo.png;." ^
  --add-data "%~dp0sandymind-qris.png;." ^
  --workpath "%TEMP%\mtbuild" --specpath "%TEMP%\mtbuild" ^
  mediatools.py || goto :err
echo.
echo Selesai: %~dp0dist\MediaTools.exe
exit /b 0
:err
echo Build gagal.
exit /b 1
