# Terminal Alacritty + Claude Code (permisos bypass, tema rojo) + voz ElevenLabs.
# Uso: clic derecho > "Ejecutar con PowerShell"  (o: powershell -ExecutionPolicy Bypass -File INSTALAR-TERMINAL.ps1)
$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
Write-Host "== 1/5 Instalando Alacritty ==" -ForegroundColor Red
winget install -e --id Alacritty.Alacritty --accept-package-agreements --accept-source-agreements

Write-Host "== 2/5 Instalando Claude Code ==" -ForegroundColor Red
if (-not (Get-Command claude -ErrorAction SilentlyContinue)) { irm https://claude.ai/install.ps1 | iex }

Write-Host "== 3/5 Configurando Claude Code (bypass + voz) ==" -ForegroundColor Red
$cdir = Join-Path $env:USERPROFILE ".claude"; New-Item -ItemType Directory -Force $cdir | Out-Null
Copy-Item (Join-Path $here "hablar.ps1") (Join-Path $cdir "hablar.ps1") -Force
$sp = Join-Path $cdir "settings.json"
$s = if (Test-Path $sp) { Get-Content $sp -Raw | ConvertFrom-Json } else { [pscustomobject]@{} }
function Set-Prop($o, $n, $v) { if ($o.PSObject.Properties[$n]) { $o.$n = $v } else { $o | Add-Member -NotePropertyName $n -NotePropertyValue $v } }
Set-Prop $s "permissions" ([pscustomobject]@{ defaultMode = "bypassPermissions" })
Set-Prop $s "skipDangerousModePermissionPrompt" $true
$cmd = "powershell -NoProfile -ExecutionPolicy Bypass -File `"$cdir\hablar.ps1`""
Set-Prop $s "hooks" ([pscustomobject]@{ Stop = @(@{ hooks = @(@{ type = "command"; command = $cmd }) }) })
$s | ConvertTo-Json -Depth 10 | Set-Content $sp -Encoding UTF8

Write-Host "== 4/5 Voz ElevenLabs (Enter para saltar) ==" -ForegroundColor Red
$k = Read-Host "Pega tu API key de ElevenLabs" -AsSecureString
$kp = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($k))
if ($kp) {
  $v = Read-Host "Pega el Voice ID de tu voz (ElevenLabs > Voices > ID)"
  [Environment]::SetEnvironmentVariable("ELEVENLABS_API_KEY", $kp, "User")
  [Environment]::SetEnvironmentVariable("ELEVENLABS_VOICE_ID", $v, "User")
}

Write-Host "== 5/5 Tema rojo y acceso directo ==" -ForegroundColor Red
$ad = Join-Path $env:APPDATA "alacritty"; New-Item -ItemType Directory -Force $ad | Out-Null
@'
[window]
opacity = 0.95
padding = { x = 12, y = 10 }
[font]
normal = { family = "Cascadia Mono" }
size = 13
[terminal.shell]
program = "powershell.exe"
args = ["-NoLogo", "-NoExit", "-Command", "claude --dangerously-skip-permissions"]
[colors.primary]
background = "#0d0606"
foreground = "#f2dede"
[colors.cursor]
cursor = "#ff3b3b"
text = "#0d0606"
[colors.normal]
black = "#1a0d0d"
red = "#ff3b3b"
green = "#6fcf97"
yellow = "#f2c94c"
blue = "#7aa2f7"
magenta = "#e05297"
cyan = "#56c8d8"
white = "#e8d5d5"
[colors.bright]
black = "#5c3a3a"
red = "#ff6b6b"
green = "#8ee3b0"
yellow = "#ffe08a"
blue = "#9db8ff"
magenta = "#f07ab5"
cyan = "#7fdce8"
white = "#ffffff"
'@ | Set-Content (Join-Path $ad "alacritty.toml") -Encoding UTF8
$exe = (Get-Command alacritty -ErrorAction SilentlyContinue).Source
if (-not $exe) { $exe = "C:\Program Files\Alacritty\alacritty.exe" }
$lnk = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path ([Environment]::GetFolderPath("Desktop")) "Claude.lnk"))
$lnk.TargetPath = $exe; $lnk.Save()
Write-Host "LISTO. Abre 'Claude' en el escritorio. La primera vez, inicia sesion con /login." -ForegroundColor Green
