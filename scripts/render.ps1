<#
.SYNOPSIS
Render a Blender scene script in the background, wait for it to finish, and validate the MP4.

.DESCRIPTION
Starts Blender (default: the Microsoft Store "blender-launcher.exe" alias) with
-b --factory-startup --python <Script>. The Store launcher drops console output, so
completion is detected by the report the script writes:
    renders/<Name>_result.txt   success (frames=, fps=, render time)
    renders/<Name>_error.txt    Python traceback
Then the MP4 is checked with ffprobe (frame count, duration) and fully decoded with ffmpeg.

.PARAMETER Script
Scene or test script, relative to the current folder or the repository root.

.PARAMETER SceneArgs
Options passed to the script after "--", e.g. -SceneArgs --quality,draft,--seconds,4

.PARAMETER Name
Output name. Default: the --name value in SceneArgs, else the script file name.

.PARAMETER Blender
Blender executable. Default: $env:BLENDER_EXE, else the Store launcher alias.

.EXAMPLE
.\scripts\render.ps1 tests\spin_cube.py
.\scripts\render.ps1 scenes\tech_explainer.py -SceneArgs --quality,draft
#>
param(
    [Parameter(Mandatory = $true)][string]$Script,
    [string[]]$SceneArgs = @(),
    [string]$Name,
    [int]$TimeoutMinutes = 30,
    [string]$Blender = $env:BLENDER_EXE
)
$ErrorActionPreference = 'Continue'

function Stop-WithFailure([string]$Message) {
    Write-Host "FAIL: $Message" -ForegroundColor Red
    exit 1
}

$repo = Split-Path -Parent $PSScriptRoot
$renders = Join-Path $repo 'renders'

# Resolve the script path (current folder first, then repository root)
if (Test-Path $Script) { $scriptPath = (Resolve-Path $Script).Path }
elseif (Test-Path (Join-Path $repo $Script)) { $scriptPath = (Resolve-Path (Join-Path $repo $Script)).Path }
else { Stop-WithFailure "Script not found: $Script" }

if (-not $Name) {
    $i = [array]::IndexOf($SceneArgs, '--name')
    if ($i -ge 0 -and $i + 1 -lt $SceneArgs.Count) { $Name = $SceneArgs[$i + 1] }
    else { $Name = [IO.Path]::GetFileNameWithoutExtension($scriptPath) }
}

if (-not $Blender) { $Blender = Join-Path $env:LOCALAPPDATA 'Microsoft\WindowsApps\blender-launcher.exe' }
if (-not (Test-Path $Blender)) {
    Stop-WithFailure "Blender not found at $Blender. Install Blender 4.5 LTS from the Microsoft Store (see docs/windows-setup.md) or set BLENDER_EXE."
}

$resultFile = Join-Path $renders "${Name}_result.txt"
$errorFile = Join-Path $renders "${Name}_error.txt"
$mp4 = Join-Path $renders "$Name.mp4"
# Stale reports would make the wait below finish immediately
foreach ($f in $resultFile, $errorFile) { if (Test-Path $f) { Remove-Item $f } }

$argList = @('-b', '--factory-startup', '--python', "`"$scriptPath`"")
if ($SceneArgs.Count) { $argList += @('--') + $SceneArgs }

Write-Host "Rendering $Name with $Blender"
$start = Get-Date
Start-Process -FilePath $Blender -ArgumentList $argList | Out-Null

# Wait for the report. Only this script's Blender process is watched, never other open Blender windows.
$leaf = Split-Path $scriptPath -Leaf
$deadline = $start.AddMinutes($TimeoutMinutes)
$seen = $false
while (-not ((Test-Path $resultFile) -or (Test-Path $errorFile))) {
    if ((Get-Date) -gt $deadline) { Stop-WithFailure "Timed out after $TimeoutMinutes min. Blender may still be running." }
    $running = @(Get-CimInstance Win32_Process -Filter "Name='blender.exe'" | Where-Object { $_.CommandLine -like "*$leaf*" })
    if ($running.Count) { $seen = $true }
    elseif ($seen) {
        Start-Sleep 2
        if (-not ((Test-Path $resultFile) -or (Test-Path $errorFile))) {
            Stop-WithFailure "Blender exited without writing a report (crash, or blocked by Smart App Control). Check Event Viewer: Application and Microsoft-Windows-CodeIntegrity/Operational."
        }
    }
    Start-Sleep 3
}
$wall = [math]::Round(((Get-Date) - $start).TotalSeconds, 1)

if (Test-Path $errorFile) {
    Get-Content $errorFile | Write-Host
    Stop-WithFailure "Scene script raised an error (see above, also in $errorFile)."
}

Write-Host "Blender finished in ${wall}s"
$report = Get-Content $resultFile -Raw
Write-Host $report.TrimEnd()

# Validate the export
if (-not (Test-Path $mp4)) { Stop-WithFailure "Report written but $mp4 is missing." }
$frames = [int][regex]::Match($report, 'frames=(\d+)').Groups[1].Value
$fps = [int][regex]::Match($report, 'fps=(\d+)').Groups[1].Value

if (-not (Get-Command ffprobe -ErrorAction SilentlyContinue)) {
    Write-Host "WARN: ffprobe not on PATH; video validation skipped." -ForegroundColor Yellow
    exit 0
}
$probe = & ffprobe -v error -select_streams v:0 -show_entries stream=codec_name,nb_frames:format=duration -of default=nw=1 $mp4 | Out-String
$gotFrames = [int][regex]::Match($probe, 'nb_frames=(\d+)').Groups[1].Value
$gotDuration = [double][regex]::Match($probe, 'duration=([\d.]+)').Groups[1].Value
$codec = [regex]::Match($probe, 'codec_name=(\w+)').Groups[1].Value
$expectedDuration = $frames / $fps

if ($gotFrames -ne $frames) { Stop-WithFailure "Frame count $gotFrames, expected $frames." }
if ([math]::Abs($gotDuration - $expectedDuration) -gt 0.05) { Stop-WithFailure "Duration ${gotDuration}s, expected ${expectedDuration}s." }

$decodeErrors = (& ffmpeg -v error -i $mp4 -f null - 2>&1 | Out-String).Trim()
if ($LASTEXITCODE -ne 0 -or $decodeErrors) { Stop-WithFailure "Decode errors: $decodeErrors" }

Write-Host "PASS: $mp4 ($codec, $gotFrames frames, ${gotDuration}s, decodes cleanly)" -ForegroundColor Green
exit 0
