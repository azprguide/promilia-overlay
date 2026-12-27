@echo off
rem Promilia Map Overlay - portable exe build (pip install pyinstaller pywebview)
rem  - WebView2 DLLs: wv2\ (from the pywebview package, Microsoft WebView2 SDK - redistributable)
rem  - Tracker engines are bundled from ..\promilia-tracker (memory) and ..\promilia-tracker2 (image); shared files from ..\promilia-tracker-common
rem  - No --uac-admin: only the memory engine asks for admin rights (when the user picks it)
cd /d "%~dp0"
if exist "..\promilia-tracker-sync.py" (python "..\promilia-tracker-sync.py" --check || (echo Shared tracker files differ - run promilia-tracker-sync.py first. & pause & exit /b 1))
rem Item icons for the chest auto-check (from the site data; keeps the old file when it fails)
python "..\promilia-tracker2\make_chest_items.py"
rem Output: dist\v<VER>\ (a running exe cannot be overwritten - same as the trackers)
for /f "tokens=2 delims='" %%v in ('findstr /b /c:"VER = " overlay.py') do set VER=%%v
python -m PyInstaller --noconfirm --clean --onefile --windowed --distpath dist\v%VER% ^
  --name PromiliaOverlay --icon assets\overlay.ico ^
  --add-data "assets\overlay.ico;assets" ^
  --add-binary "wv2\Microsoft.Web.WebView2.Core.dll;wv2" --add-binary "wv2\Microsoft.Web.WebView2.WinForms.dll;wv2" --add-binary "wv2\WebView2Loader.dll;wv2" ^
  --paths ..\promilia-tracker-common --paths ..\promilia-tracker --paths ..\promilia-tracker2 ^
  --hidden-import tracker --hidden-import gacha_history --hidden-import tracker2 --hidden-import capture --hidden-import locator ^
  --hidden-import gacha_ocr --hidden-import pagenum --hidden-import toast --hidden-import special --hidden-import chest --hidden-import chest_items --hidden-import winsound --hidden-import diag --hidden-import relay --hidden-import tls --hidden-import updater ^
  --hidden-import clr --collect-all pythonnet --collect-all clr_loader ^
  --hidden-import windows_capture --exclude-module cv2 --exclude-module gui --exclude-module tkinter --exclude-module matplotlib --exclude-module pandas --exclude-module webview ^
  overlay.py
if errorlevel 1 goto :end
rem Clear PSModulePath: when started from PowerShell 7 the old powershell cannot find Get-FileHash and writes an empty .sha256
set "PSModulePath="
powershell -NoProfile -Command "$h=(Get-FileHash 'dist\v%VER%\PromiliaOverlay.exe' -Algorithm SHA256).Hash.ToLower(); Set-Content -Path 'dist\v%VER%\PromiliaOverlay.exe.sha256' -Value ($h+'  PromiliaOverlay.exe') -NoNewline -Encoding ascii; Write-Host ('SHA-256: '+$h)"
echo.
echo Done: dist\v%VER%\PromiliaOverlay.exe  +  .sha256
:end
if "%1"=="" pause
