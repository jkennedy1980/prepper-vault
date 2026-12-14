# Windows: opens the encrypted Google Drive backup in a web browser. Started by gdrive\open-documents.bat.
$ErrorActionPreference = 'Stop'
$gdrive = Split-Path -Parent $PSScriptRoot
$vault  = Split-Path -Parent $gdrive
$rclone = Join-Path $vault 'tools\apps\windows-x64\rclone.exe'
$store  = Join-Path $gdrive 'encrypted'
if (-not (Test-Path $rclone)) { Write-Host "Missing $rclone. Run tools/download-apps.sh while online."; Read-Host; exit 1 }
if (-not (Test-Path $store))  { Write-Host "No backup found at $store"; Read-Host; exit 1 }

$sec = Read-Host 'Backup password' -AsSecureString
$bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec)
$pw = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr)
[Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr)
$env:RCLONE_CRYPT_REMOTE = $store
$env:RCLONE_CRYPT_PASSWORD = ($pw | & $rclone obscure -).Trim()
Remove-Variable pw

$top = & $rclone lsf ':crypt:' --max-depth 1 2>$null
if (-not $top) { Write-Host 'Wrong password (nothing could be decrypted).'; Read-Host; exit 1 }

$ans = Read-Host 'Press Enter to browse, or type c to copy everything out decrypted'
if ($ans -eq 'c') {
  $out = Read-Host 'Copy to which folder?'
  if ($out) { & $rclone copy ':crypt:' $out --exclude '/.old/**' -P; Write-Host "Copied to $out (old versions in .old\ left out)." }
  Read-Host 'Press Enter to close'; exit 0
}

$p = Start-Process -FilePath $rclone -ArgumentList 'serve','http',':crypt:','--addr','127.0.0.1:47082','--read-only' -NoNewWindow -PassThru
Start-Sleep -Seconds 2
Start-Process 'http://127.0.0.1:47082/'
Write-Host ''
Write-Host 'Documents: http://127.0.0.1:47082/   (older versions are under .old\)'
Write-Host 'Leave this window open. Close it to stop.'
try { Wait-Process -Id $p.Id } finally { Stop-Process -Id $p.Id -ErrorAction SilentlyContinue }
