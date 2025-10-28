New-Item -ItemType Directory -Path .\logs -Force | Out-Null
$uvpids = Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'uvicorn' } | Select-Object -ExpandProperty ProcessId -ErrorAction SilentlyContinue
if ($uvpids -ne $null) {
    foreach ($pid in $uvpids) {
        Stop-Process -Id $pid -Force -ErrorAction SilentlyContinue
    }
}
Start-Process -FilePath 'c:\Users\vsa12\OneDrive\Desktop\Final year project - Copy\venv\Scripts\python.exe' -ArgumentList '-m','uvicorn','main:app','--reload','--host','0.0.0.0','--port','8000' -RedirectStandardOutput '.\logs\uvicorn.log' -RedirectStandardError '.\logs\uvicorn.err' -WindowStyle Hidden
Start-Sleep -Seconds 1
Start-Job -ScriptBlock { Get-Content -Path '.\\logs\\uvicorn.log' -Wait -Tail 0 | ForEach-Object { $_ | Out-File -FilePath '.\\logs\\uvicorn_tail.log' -Append } } | Out-Null
Write-Output 'started'
