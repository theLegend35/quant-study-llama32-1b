$env:PYTHONIOENCODING="utf-8"; Set-Location C:\Users\dhruv\quant-study
Add-Type -Namespace W -Name P -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint f);'
[W.P]::SetThreadExecutionState(0x80000003) | Out-Null
$d = "speed-gpuclk"; $st = "$d\status_aff.txt"; Remove-Item "$d\stop3.flag" -ErrorAction SilentlyContinue
"START $(Get-Date -Format s)" | Out-File -Append $st
$tel = Start-Process .\.venv\Scripts\python.exe -ArgumentList "$d\telemetry.py","$d\telemetry_aff.csv","$d\stop3.flag" -PassThru -WindowStyle Hidden
Start-Sleep 30
foreach ($c in @(@(12,"P"),@(13,"E"),@(14,"LPE"),@(15,"none"))) {
  $r=$c[0]; $k=$c[1]
  "AFF r$r $k start $(Get-Date -Format s)" | Out-File -Append $st
  & .\.venv\Scripts\python.exe $d\affinity_run.py $k rtn-int4 $r 1 *> "$d\speed-rtn-int4-r$r.log"
  "rtn-int4 r$r aff=$k exit=$LASTEXITCODE $(Get-Date -Format s)" | Out-File -Append $st
  Start-Sleep 30
}
"x" | Out-File "$d\stop3.flag"; Start-Sleep 3
"done $(Get-Date -Format o)" | Out-File "$d\AFF-DONE.txt"
[W.P]::SetThreadExecutionState(0x80000000) | Out-Null
