# Lee en voz alta (ElevenLabs) la ultima respuesta de Claude. Lo llama el hook "Stop" de Claude Code.
$ErrorActionPreference = "SilentlyContinue"
$key = $env:ELEVENLABS_API_KEY; $voice = $env:ELEVENLABS_VOICE_ID
if (-not $key -or -not $voice) { exit 0 }
$inp = [Console]::In.ReadToEnd() | ConvertFrom-Json
$tp = $inp.transcript_path
if (-not $tp -or -not (Test-Path $tp)) { exit 0 }
$text = ""
Get-Content $tp -Encoding UTF8 | ForEach-Object {
  $o = $_ | ConvertFrom-Json
  if ($o.type -eq "assistant") {
    $t = ($o.message.content | Where-Object { $_.type -eq "text" } | ForEach-Object { $_.text }) -join " "
    if ($t) { $text = $t }
  }
}
$text = $text -replace '```[\s\S]*?```', ' ' -replace '[`*#>|_]', '' -replace 'https?://\S+', ''
$text = $text.Trim()
if ($text.Length -gt 700) { $text = $text.Substring(0, 700) }
if (-not $text) { exit 0 }
$body = @{ text = $text; model_id = "eleven_flash_v2_5" } | ConvertTo-Json
$mp3 = Join-Path $env:TEMP "claude-voz.mp3"
Invoke-WebRequest -Method Post -Uri "https://api.elevenlabs.io/v1/text-to-speech/$voice" `
  -Headers @{ "xi-api-key" = $key } -ContentType "application/json; charset=utf-8" `
  -Body ([Text.Encoding]::UTF8.GetBytes($body)) -OutFile $mp3
if (Test-Path $mp3) {
  Add-Type -AssemblyName PresentationCore
  $p = New-Object System.Windows.Media.MediaPlayer
  $p.Open([Uri]$mp3); $p.Play()
  Start-Sleep -Milliseconds 800
  while ($p.NaturalDuration.HasTimeSpan -and $p.Position -lt $p.NaturalDuration.TimeSpan) { Start-Sleep -Milliseconds 200 }
}
