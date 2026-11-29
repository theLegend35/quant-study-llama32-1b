$env:PYTHONIOENCODING="utf-8"; Set-Location C:\Users\dhruv\quant-study
Add-Type -Namespace W -Name P -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint f);'
[W.P]::SetThreadExecutionState(0x80000003) | Out-Null
$d = "speed-gpuclk"; $st = "$d\status_repro.txt"; Remove-Item "$d\stop2.flag","$d\bgstop*" -ErrorAction SilentlyContinue
"START $(Get-Date -Format s)" | Out-File -Append $st
$tel = Start-Process .\.venv\Scripts\python.exe -ArgumentList "$d\telemetry.py","$d\telemetry_repro.csv","$d\stop2.flag" -PassThru -WindowStyle Hidden
Start-Sleep 45
$plan = @(@(7,"none",0),@(8,"cpu",2),@(9,"mem",2),@(10,"mem",4),@(11,"none",0))
foreach ($c in $plan) {
  $r=$c[0]; $k=$c[1]; $n=$c[2]; $stop="$d\bgstop$r"
  if ($k -ne "none") { $bg = Start-Process .\.venv\Scripts\python.exe -ArgumentList "$d\bgload.py",$k,$n,$stop -PassThru -WindowStyle Hidden; Start-Sleep 5 }
  "LOAD r$r $k $n start $(Get-Date -Format s)" | Out-File -Append $st
  & .\.venv\Scripts\python.exe $d\speed_round.py rtn-int4 $r 1 *> "$d\speed-rtn-int4-r$r.log"
  "rtn-int4 r$r load=$k x$n exit=$LASTEXITCODE $(Get-Date -Format s)" | Out-File -Append $st
  if ($k -ne "none") { "x" | Out-File $stop; Start-Sleep 5 }
  Start-Sleep 30
}
"x" | Out-File "$d\stop2.flag"; Start-Sleep 3
"ALLDONE $(Get-Date -Format s)" | Out-File -Append $st
"done $(Get-Date -Format o)" | Out-File "$d\REPRO-DONE.txt"
[W.P]::SetThreadExecutionState(0x80000000) | Out-Null
