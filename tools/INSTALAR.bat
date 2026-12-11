@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo === Instalando voz para Claude (solo una vez) ===
where py >nul 2>nul || (
  echo Instalando Python...
  winget install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements
  echo Cierra esta ventana y vuelve a hacer doble clic en INSTALAR.bat
  pause & exit /b
)
py -m pip install --upgrade faster-whisper sounddevice numpy keyboard pyperclip requests || (echo ERROR instalando & pause & exit /b 1)
echo Descargando el modelo de voz...
py -c "from faster_whisper import WhisperModel; WhisperModel('small', device='cpu', compute_type='int8')" || (echo ERROR descargando modelo & pause & exit /b 1)
rem Arranque automatico y silencioso con Windows
set "LNK=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\VozClaude.lnk"
powershell -NoProfile -Command "$w=New-Object -ComObject WScript.Shell;$s=$w.CreateShortcut('%LNK%');$s.TargetPath=(Get-Command pyw).Source;$s.Arguments='\"%~dp0voz-claude.py\"';$s.WorkingDirectory='%~dp0';$s.Save()"
start "" pyw "%~dp0voz-claude.py"
echo.
echo LISTO. Ya funciona: Ctrl+Win+X = grabar / parar y enviar.
echo Arranca solo cada vez que enciendes el PC.
pause
