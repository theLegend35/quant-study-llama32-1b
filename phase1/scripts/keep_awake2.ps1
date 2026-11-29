Add-Type -Namespace W -Name P -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint f);'
[W.P]::SetThreadExecutionState(0x80000003) | Out-Null
while (!(Test-Path C:\Users\dhruv\quant-study\STAGE-ALLDONE.txt)) { Start-Sleep 60 }
[W.P]::SetThreadExecutionState(0x80000000) | Out-Null
