# Capture the installed, single-model RouteForge track. Run from the repository root.
param([Parameter(Mandatory)][string]$Game, [string]$Track='routeforge_carroz_pr13',
      [ValidateRange(5,3600)][int]$Seconds=20, [string]$PresentMon, [switch]$AppFrames,
      [string]$Python='.\.venv\Scripts\python.exe')
$ErrorActionPreference='Stop'
if ($Track -notmatch '^[a-zA-Z0-9_-]+$') { throw 'Identifiant circuit invalide' }
if (Get-Process acs -ErrorAction SilentlyContinue) { throw 'Session AC déjà active' }
if (!(Test-Path "$Game\content\tracks\$Track\$Track.kn5")) { throw 'KN5 absent' }
$dir=New-Item -ItemType Directory -Path ("outputs/practice_"+[guid]::NewGuid().ToString('N'))
$cfg=Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'Assetto Corsa\cfg\race.ini'
$copy=Join-Path $dir.FullName 'race-original.ini'
$template=Get-Content -Raw -LiteralPath "$Game\cfg\race.ini"
if ($template -notmatch '(?m)^TRACK=magione\s*$' -or $template -match '\[SESSION_0\]') {throw 'Configuration Steam inattendue'}
$race=[regex]::Replace($template,'(?m)^TRACK=magione\r?$',"TRACK=$Track")
$race+="`r`n[SESSION_0]`r`nNAME=Practice`r`nTYPE=1`r`nDURATION_MINUTES=60`r`nSPAWN_SET=PIT`r`n"
Copy-Item -LiteralPath $cfg -Destination $copy
$oldApp=$env:SteamAppId
$oldGame=$env:SteamGameId
$pythonCfg=Join-Path (Split-Path $cfg) 'python.ini'
$appName='RouteForgeFrameProbe'
$appDir=Join-Path $Game "apps/python/$appName"
$oldFrameLog=$env:ROUTEFORGE_FRAME_LOG
$ownedApp=$false
$pythonBackup=$null
$player=$null
$reader=$null
$monitor=$null
try {
    if ($AppFrames) {
        if ((Test-Path $appDir) -or ((Get-Content -Raw $pythonCfg) -match '(?im)^\[ROUTEFORGEFRAMEPROBE\]')) {throw 'App de mesure déjà présente'}
        $null=New-Item -ItemType Directory -Path $appDir
        $ownedApp=$true
        Copy-Item dev/ac_frame_probe.py "$appDir/$appName.py"
        Copy-Item $pythonCfg "$dir/python-original.ini"
        $pythonBackup="$dir/python-original.ini"
        [IO.File]::AppendAllText($pythonCfg,"`r`n[ROUTEFORGEFRAMEPROBE]`r`nACTIVE=1`r`n")
        $env:ROUTEFORGE_FRAME_LOG="$dir/app-frames.csv"
    }
    [IO.File]::WriteAllText($cfg,$race)
    $env:SteamAppId='244210'
    $env:SteamGameId='244210'
    $clock=[Diagnostics.Stopwatch]::StartNew()
    $player=Start-Process "$Game\acs.exe" -WorkingDirectory $Game -PassThru
    $samples=Join-Path $dir.FullName 'telemetry.jsonl'
    $reader=Start-Process $Python -ArgumentList @('dev/practice_metrics.py',$Track,('"{0}"' -f $samples),'--seconds',($Seconds+90)) -WindowStyle Hidden -PassThru
    while (!(Test-Path $samples) -or (Get-Item $samples).Length -eq 0) {
        if ($player.HasExited -or $reader.HasExited -or $clock.Elapsed.TotalSeconds -gt 90) {throw 'Practice LIVE non observée'}
        Start-Sleep -Milliseconds 200
    }
    $load=$clock.Elapsed.TotalSeconds
    $liveUnix=[DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds()/1000
    if ($PresentMon) {
        $csv=Join-Path $dir.FullName 'frames.csv'
        $monitor=Start-Process $PresentMon -ArgumentList @('--process_id',$player.Id,'--output_file',('"{0}"' -f $csv),'--v1_metrics','--timed',$Seconds,'--terminate_after_timed','--session_name',("RouteForge"+$player.Id)) -WindowStyle Hidden -PassThru -RedirectStandardError "$dir/present-errors.txt" -RedirectStandardOutput "$dir/present-log.txt"
    }
    $memory=@()
    do {
        $player.Refresh()
        if ($player.HasExited) {throw 'Fermeture de la session pendant la capture'}
        $gpu=Get-CimInstance Win32_PerfFormattedData_GPUPerformanceCounters_GPUProcessMemory -Filter "Name LIKE 'pid_$($player.Id)_%'" -ErrorAction SilentlyContinue |
             Where-Object Name -Like "pid_$($player.Id)_*"
        $memory+=[pscustomobject]@{s=$clock.Elapsed.TotalSeconds;working_set_bytes=$player.WorkingSet64;dedicated_gpu_bytes=if ($gpu){($gpu|Measure-Object DedicatedUsage -Sum).Sum}else{$null}}
        Start-Sleep -Seconds 1
    } while ($clock.Elapsed.TotalSeconds -lt $load+$Seconds)
    if ($monitor) {$null=$monitor.WaitForExit(5000)}
    $memory|ConvertTo-Json|Set-Content "$dir/memory.json"
    [pscustomobject]@{pid=$player.Id;track=$Track;first_live_unix=$liveUnix;started_to_first_live_s=$load;seconds=$Seconds}|ConvertTo-Json|Set-Content "$dir/session.json"
} finally {
    foreach ($owned in @($monitor,$reader,$player)) {if ($owned -and !$owned.HasExited) {$owned.Kill();$owned.WaitForExit()}}
    Copy-Item -LiteralPath $copy -Destination $cfg -Force
    if ((Get-FileHash $cfg).Hash -ne (Get-FileHash $copy).Hash) {throw "Restauration à vérifier : $copy"}
    if ($pythonBackup) {Copy-Item -LiteralPath $pythonBackup -Destination $pythonCfg -Force}
    if ($ownedApp) {
        $resolved=(Resolve-Path $appDir).Path
        $expected=Join-Path (Resolve-Path "$Game/apps/python").Path $appName
        if ($resolved -eq $expected) {Remove-Item -LiteralPath $resolved -Recurse -Force}
    }
    $env:ROUTEFORGE_FRAME_LOG=$oldFrameLog
    $env:SteamAppId=$oldApp
    $env:SteamGameId=$oldGame
    Write-Output $dir.FullName
}

& $Python dev/practice_metrics.py --report $dir.FullName | Tee-Object "$dir/summary.json"
if ($LASTEXITCODE -ne 0) {throw 'Rapport de capture incomplet'}
