param(
  [string]$Port = "COM3",
  [int]$Seconds = 6,
  [string]$Commands = "",
  [int]$GapMs = 500,
  [int]$Dtr = 0,
  [int]$Rts = 0
)

$ErrorActionPreference = "Stop"
$sp = New-Object System.IO.Ports.SerialPort $Port, 115200, ([System.IO.Ports.Parity]::None), 8, ([System.IO.Ports.StopBits]::One)
$sp.ReadTimeout = 200
$sp.WriteTimeout = 500
$sp.DtrEnable = ($Dtr -ne 0)
$sp.RtsEnable = ($Rts -ne 0)
$sp.Open()

$sb = New-Object System.Text.StringBuilder
$sw = [System.Diagnostics.Stopwatch]::StartNew()
$sent = $false

function Drain {
  try {
    $s = $script:sp.ReadExisting()
    if ($s) { [void]$script:sb.Append($s) }
  } catch {}
}

$deadlineOpen = 1200
while ($sw.ElapsedMilliseconds -lt $deadlineOpen) { Drain; Start-Sleep -Milliseconds 40 }

if ($Commands -ne "") {
  foreach ($line in ($Commands -split "`n")) {
    $cmd = $line.Trim()
    if ($cmd -eq "") { continue }
    $sp.WriteLine($cmd)
    $t = [System.Diagnostics.Stopwatch]::StartNew()
    while ($t.ElapsedMilliseconds -lt $GapMs) { Drain; Start-Sleep -Milliseconds 30 }
  }
  $sent = $true
}

while ($sw.Elapsed.TotalSeconds -lt $Seconds) { Drain; Start-Sleep -Milliseconds 40 }
$sp.Close()

[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$text = $sb.ToString()
$text = $text -replace "`r", ""
Write-Output $text