$env:PYTHONIOENCODING="utf-8"; Set-Location C:\Users\dhruv\quant-study
Add-Type -Namespace W -Name P -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint f);'
[W.P]::SetThreadExecutionState(0x80000003) | Out-Null
$d = "speed-gpuclk"; $st = "$d\status.txt"; Remove-Item "$d\stop.flag" -ErrorAction SilentlyContinue
"START $(Get-Date -Format s) $(powercfg /getactivescheme)" | Out-File -Append $st
$tel = Start-Process .\.venv\Scripts\python.exe -ArgumentList "$d\telemetry.py","$d\telemetry_r6.csv","$d\stop.flag" -PassThru -WindowStyle Hidden
Start-Sleep 60
# same order as round 5 of the 25 Nov repeat (round 5 is odd, so not reversed)
$L = @("fp16","rtn-int8","rtn-int4","gptq-int4","awq-int4","gptq-int4-l1down-rtn-int4"); $r = 5
$order = @(); for ($k = 0; $k -lt 6; $k++) { $order += $L[($k + $r - 1) % 6] }
for ($p = 0; $p -lt 6; $p++) {
  $mm = $order[$p]
  & .\.venv\Scripts\python.exe $d\speed_round.py $mm 6 ($p+1) *> "$d\speed-$mm-r6.log"
  "$mm r6 pos$($p+1) exit=$LASTEXITCODE $(Get-Date -Format s)" | Out-File -Append $st
  Start-Sleep 30
}
Start-Sleep 30
"x" | Out-File "$d\stop.flag"; Start-Sleep 3
"ALLDONE $(Get-Date -Format s)" | Out-File -Append $st
"done $(Get-Date -Format o)" | Out-File "$d\R6-DONE.txt"
[W.P]::SetThreadExecutionState(0x80000000) | Out-Null
