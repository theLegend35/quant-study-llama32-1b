$env:PYTHONIOENCODING="utf-8"; Set-Location C:\Users\dhruv\quant-study
Add-Type -Namespace W -Name P -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint f);'
[W.P]::SetThreadExecutionState(0x80000003) | Out-Null
$st = "speed-p1r\status.txt"
while (!(Test-Path results\samples\PATCHED-ALLDONE.txt)) { Start-Sleep 30 }
"ACCDONE $(Get-Date -Format s)" | Out-File -Append $st
$m = "gptq-int4-l1down-rtn-int4"
if (!(Test-Path results\$m-ppl.DONE)) {
  .\.venv\Scripts\lm_eval --model openvino --model_args "pretrained=models/ov-$m,max_length=2048" --device gpu --tasks wikitext --batch_size 1 --seed 42 --output_path results\$m-ppl *> results\$m-ppl.log
  if ($LASTEXITCODE -eq 0) { "ok" | Out-File results\$m-ppl.DONE }
  "ppl exit=$LASTEXITCODE $(Get-Date -Format s)" | Out-File -Append $st
}
"TIMING START $(Get-Date -Format s) $(powercfg /getactivescheme)" | Out-File -Append $st
Start-Sleep 60
$L = @("fp16","rtn-int8","rtn-int4","gptq-int4","awq-int4","gptq-int4-l1down-rtn-int4")
for ($r = 1; $r -le 5; $r++) {
  $order = @(); for ($k = 0; $k -lt 6; $k++) { $order += $L[($k + $r - 1) % 6] }
  if ($r % 2 -eq 0) { [array]::Reverse($order) }
  for ($p = 0; $p -lt 6; $p++) {
    $mm = $order[$p]
    if (!(Test-Path speed-p1r\speed-$mm-r$r.json)) {
      & .\.venv\Scripts\python.exe speed-p1r\speed_round.py $mm $r ($p+1) *> speed-p1r\speed-$mm-r$r.log
      "$mm r$r pos$($p+1) exit=$LASTEXITCODE $(Get-Date -Format s)" | Out-File -Append $st
      Start-Sleep 30
    }
  }
}
"ALLDONE $(Get-Date -Format s)" | Out-File -Append $st
"done $(Get-Date -Format o)" | Out-File STAGE-ALLDONE.txt
[W.P]::SetThreadExecutionState(0x80000000) | Out-Null
