# Release build: run the tests, check the version, make one .exe, check it, pack the release.
$Root = $PSScriptRoot
Set-Location -LiteralPath $Root
$Data = Join-Path $env:LOCALAPPDATA 'DownloadsCleaner'
$Python = Join-Path $Data 'venv\Scripts\python.exe'
# two levels up may hold the shared logo and the folder for finished programs; without them dist\release is used
$Home2 = Split-Path -Parent (Split-Path -Parent $Root)
$Logo = Join-Path $Home2 '_Shared\logo.ico'
$Release = Join-Path $Home2 'Finished tools\DownloadsCleaner'
if (-not (Test-Path -LiteralPath (Join-Path $Home2 'Finished tools'))) { $Release = Join-Path $Root 'dist\release' }

function Stop-Build($Message) {
    Write-Host ''
    Write-Host $Message -ForegroundColor Red
    exit 1
}
function Step($Message) { Write-Host ''; Write-Host "== $Message" }

Step 'Python environment and libraries'
& cmd.exe /c '.\DownloadsCleaner.bat --setup-only'
if ($LASTEXITCODE -ne 0) { Stop-Build 'Could not prepare Python.' }
& $Python -m pip install -r requirements.txt pyinstaller
if ($LASTEXITCODE -ne 0) { Stop-Build 'Could not install the build tools.' }

Step 'Version'
$Match = Select-String -LiteralPath 'core\version.py' -Pattern 'VERSION = "([0-9.]+)"'
if (-not $Match) { Stop-Build 'No version in core\version.py.' }
$Version = $Match.Matches[0].Groups[1].Value
if (-not (Select-String -LiteralPath 'README.txt' -SimpleMatch "Version $Version" -Quiet)) {
    Stop-Build "README.txt does not say 'Version $Version'."
}
Write-Host "Version $Version"

Step 'Logo'
if (Test-Path -LiteralPath $Logo) { Copy-Item -LiteralPath $Logo -Destination 'assets\logo.ico' -Force -ErrorAction Stop }
if (-not (Test-Path -LiteralPath 'assets\logo.ico')) { Stop-Build "Logo not found: $Logo" }

Step 'Tests'
& $Python -m unittest discover -s tests -t .
if ($LASTEXITCODE -ne 0) { Stop-Build 'Tests failed.' }

Step 'Building DownloadsCleaner.exe (a few minutes)'
& $Python -m PyInstaller --noconfirm --clean --onefile --windowed --name DownloadsCleaner `
    --icon 'assets\app.ico' --add-data 'assets\logo.ico;assets' --add-data 'assets\app.ico;assets' `
    --add-data 'LICENSE;.' --add-data 'THIRD-PARTY-NOTICES.txt;.' --add-data 'licenses;licenses' --collect-all av `
    --collect-all pypdfium2 --collect-all pypdfium2_raw --collect-binaries tesserocr --collect-binaries ctranslate2 --collect-data faster_whisper --exclude-module onnxruntime `
    --add-data "$(& $Python -c 'import wordfreq,os;print(os.path.dirname(wordfreq.__file__))')\data\large_ru.msgpack.gz;wordfreq/data" main.py
if ($LASTEXITCODE -ne 0) { Stop-Build 'PyInstaller failed.' }

Step 'Checking the new program'
$Run = Start-Process -FilePath (Join-Path $Root 'dist\DownloadsCleaner.exe') -ArgumentList '--selftest' -Wait -PassThru
if ($Run.ExitCode -ne 0) { Stop-Build "Self check failed, see $Data\selftest.txt" }

Step 'Release: the zip and the Setup file only'
New-Item -ItemType Directory -Force -Path $Release | Out-Null
$Exe = Join-Path $Root 'dist\DownloadsCleaner.exe'
# the version is part of every file name, so that it can be told which one is there
$Named = Join-Path $Root "dist\DownloadsCleaner-$Version.exe"
Copy-Item -LiteralPath $Exe -Destination $Named -Force -ErrorAction Stop
$Zip = Join-Path $Release "DownloadsCleaner-$Version.zip"
$Setup = Join-Path $Release "DownloadsCleaner-$Version-Setup.exe"
# a virus scanner may still hold the new .exe: try again, and never call a half-made release done
$Packed = $false
foreach ($Attempt in 1..20) {
    try {
        $Files = @($Named) + (@('README.txt', 'LICENSE', 'THIRD-PARTY-NOTICES.txt', 'licenses') | ForEach-Object { Join-Path $Root $_ })
        Compress-Archive -LiteralPath $Files -DestinationPath $Zip -Force -ErrorAction Stop
        # the Setup file is the same program: its name makes it install itself
        Copy-Item -LiteralPath $Exe -Destination $Setup -Force -ErrorAction Stop
        $Packed = $true
        break
    } catch { Write-Host "Could not pack yet, trying again: $_"; Start-Sleep -Seconds 3 }
}
if (-not $Packed) { Stop-Build "Could not pack the release: $Exe stayed busy." }
Add-Type -AssemblyName System.IO.Compression.FileSystem
$Archive = [IO.Compression.ZipFile]::OpenRead($Zip)
$Names = @($Archive.Entries | ForEach-Object { $_.Name })
$Archive.Dispose()
if (($Names -notcontains "DownloadsCleaner-$Version.exe") -or ($Names -notcontains 'README.txt')) { Stop-Build "The zip is incomplete: $Zip" }

Remove-Item -LiteralPath $Named -Force -ErrorAction SilentlyContinue

Step 'Older versions go to the Recycle Bin'
$Keep = @((Split-Path -Leaf $Zip), (Split-Path -Leaf $Setup))
$Older = @(Get-ChildItem -LiteralPath $Release -File | Where-Object {
    $_.Name -match '^DownloadsCleaner(-\d+(\.\d+)+)?(-Setup)?\.(exe|zip)$' -and $Keep -notcontains $_.Name })
foreach ($File in $Older) {
    & $Python -c 'import sys; from core.recycle import to_recycle_bin; to_recycle_bin(sys.argv[1])' $File.FullName
    if ($LASTEXITCODE -eq 0) { Write-Host "To the Recycle Bin: $($File.Name)" }
    else { Write-Host "Could not move to the Recycle Bin, left in place: $($File.Name)" -ForegroundColor Yellow }
}

Step "Linux package (dist\DownloadsCleaner-$Version-Linux.tar.gz)"
& $Python tools\make_linux_package.py
if ($LASTEXITCODE -ne 0) { Stop-Build 'Could not make the Linux package.' }

Write-Host ''
Write-Host "Done. Version $Version is in $Release" -ForegroundColor Green
