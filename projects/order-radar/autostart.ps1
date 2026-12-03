# Starts the radar hidden at Windows logon (Task Scheduler task "LastixParser Radar").
# Does nothing if the radar is already running: one bot token allows only one instance.
Set-Location -LiteralPath $PSScriptRoot
$running = Get-CimInstance Win32_Process -Filter "Name like 'python%'" | Where-Object { $_.CommandLine -like '*main.py*' -and $_.CommandLine -like '*venv*' }
if ($running) { exit 0 }
$env:PYTHONIOENCODING = 'utf-8'
while ($true) {   # restart after a crash
    cmd.exe /c "venv\Scripts\python.exe main.py >> radar.log 2>&1"
    Start-Sleep -Seconds 60
}
