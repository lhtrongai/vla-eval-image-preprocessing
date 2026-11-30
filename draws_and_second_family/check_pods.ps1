<#
.SYNOPSIS
  Lists the pods of the RunPod account and flags every pod that runs longer than draws_and_second_family/cells.json
  expects.

.DESCRIPTION
  Run on your own computer (Windows PowerShell 5.1 or PowerShell 7) during a batch and after it
  (draws_and_second_family/RUN_GUIDE.md). The API key is read from the environment variable RUNPOD_API_KEY only (a
  read-only key is enough) and is never printed. Pods are matched to the plan by name, so name every pod by its label.
  With -Pi05SinglePod, the label pi05-reference gets the expected time and cap of the single pi0.5 pod (PLAN.md section
  3.5); use it only while that pod runs.
  For each pod: name, id, status, hours since it was created, the expected hours and deadline of its label, and:
    OK             running within the expected time of its label
    OVER EXPECTED  running longer than expected: look at its notifications or chain.log
    OVER DEADLINE  running longer than its deadline plus 15 minutes, both counted from its creation: its watchdog
                   should have removed it; terminate it
    NOT IN PLAN    its name is not a label of the plan; flagged once it has run for more than one hour
    STOPPED        not running but not terminated: still billed for its disk
    UNKNOWN AGE    the API gave no creation or start time: look at the pod in the console
  The last lines add up, for the pods of the plan still running, the hours so far and the hours left to their caps:
  the numbers of the budget rule (RUN_GUIDE.md, rule 6).
  Exit code: 0 nothing flagged, 1 some pod over expected, not in the plan, stopped or of unknown age, 2 some pod over
  its deadline or the API could not be read.

.EXAMPLE
  $k = Read-Host "RunPod API key" -AsSecureString
  $env:RUNPOD_API_KEY = [Runtime.InteropServices.Marshal]::PtrToStringBSTR([Runtime.InteropServices.Marshal]::SecureStringToBSTR($k))
  powershell -ExecutionPolicy Bypass -File draws_and_second_family\check_pods.ps1
  powershell -ExecutionPolicy Bypass -File draws_and_second_family\check_pods.ps1 -WatchMinutes 30
#>
param(
  [int]$WatchMinutes = 0,
  [switch]$Pi05SinglePod,
  [string]$CellsJson = (Join-Path $PSScriptRoot "cells.json"),
  [string]$ApiBase = "https://api.runpod.io/v2"
)

$ErrorActionPreference = "Stop"
[Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12

function Get-Plan {
  $cfg = Get-Content -Raw -Path $CellsJson | ConvertFrom-Json
  $plan = @{}
  foreach ($group in @($cfg.pods, $cfg.other_pods)) {
    foreach ($p in $group.PSObject.Properties) {
      $plan[$p.Name] = @{ Expected = [double]$p.Value.expected_hours; Deadline = [double]$p.Value.deadline_hours }
    }
  }
  if ($Pi05SinglePod) {
    $single = $cfg.pi05_single_pod
    $plan[[string]$single.label] = @{ Expected = [double]$single.expected_hours; Deadline = [double]$single.deadline_hours }
  }
  return $plan
}

function ConvertTo-Utc($value) {
  # PowerShell 5.1 keeps API dates as strings; PowerShell 7 may turn them into DateTime or DateTimeOffset.
  if ($null -eq $value -or "$value" -eq "") { return $null }
  if ($value -is [DateTimeOffset]) { return $value.UtcDateTime }
  if ($value -is [DateTime]) {
    if ($value.Kind -eq [DateTimeKind]::Unspecified) { return [DateTime]::SpecifyKind($value, [DateTimeKind]::Utc) }
    return $value.ToUniversalTime()
  }
  $styles = [Globalization.DateTimeStyles]::AssumeUniversal -bor [Globalization.DateTimeStyles]::AdjustToUniversal
  try { return [DateTime]::Parse("$value", [Globalization.CultureInfo]::InvariantCulture, $styles) }
  catch { return $null }   # an unexpected date gives UNKNOWN AGE instead of ending the watch
}

function Get-Pods {
  $key = $env:RUNPOD_API_KEY
  if (-not $key) { throw "RUNPOD_API_KEY is not set in this window (see the example in the header of this script)" }
  $headers = @{ Authorization = "Bearer $key" }
  $pods = @()
  $cursor = $null
  do {
    $uri = "$ApiBase/pods?limit=1000"
    if ($cursor) { $uri += "&cursor=" + [uri]::EscapeDataString($cursor) }
    $resp = Invoke-RestMethod -Method Get -Uri $uri -Headers $headers -TimeoutSec 30
    $pods += @($resp.pods)
    $cursor = $resp.pagination.nextCursor
  } while ($resp.pagination.hasNextPage -and $cursor)
  return $pods
}

function Show-Check {
  $plan = Get-Plan
  $nowUtc = (Get-Date).ToUniversalTime()
  try { $pods = Get-Pods } catch {
    Write-Host ("Could not read the pod list: " + $_.Exception.Message) -ForegroundColor Red
    return 2
  }
  $worst = 0
  $leftSum = 0.0
  $capCount = 0
  $rows = foreach ($pod in $pods) {
    if ($pod.status -eq "TERMINATED") { continue }
    $start = ConvertTo-Utc $pod.createdAt
    if (-not $start) { $start = ConvertTo-Utc $pod.startedAt }
    $hours = if ($start) { ($nowUtc - $start).TotalHours } else { [double]::NaN }
    $label = $plan[[string]$pod.name]
    $isRunning = @("RUNNING", "PROVISIONING", "STARTING") -contains $pod.status
    if (-not $isRunning) { $verdict = "STOPPED"; $level = 1 }
    elseif ([double]::IsNaN($hours)) { $verdict = "UNKNOWN AGE"; $level = 1 }
    elseif (-not $label) {
      if ($hours -gt 1) { $verdict = "NOT IN PLAN"; $level = 1 } else { $verdict = "OK"; $level = 0 }
    }
    elseif ($hours -gt $label.Deadline + 0.25) { $verdict = "OVER DEADLINE"; $level = 2 }
    elseif ($hours -gt $label.Expected) { $verdict = "OVER EXPECTED"; $level = 1 }
    else { $verdict = "OK"; $level = 0 }
    if ($level -gt $worst) { $worst = $level }
    $leftToCap = "-"
    if ($label -and $isRunning -and -not [double]::IsNaN($hours)) {
      $leftValue = [math]::Max(0.0, [double]$label.Deadline - $hours)
      $leftSum += $leftValue
      $capCount += 1
      $leftToCap = [math]::Round($leftValue, 2)
    }
    [pscustomobject]@{
      Name      = $pod.name
      Id        = $pod.id
      Status    = $pod.status
      Hours     = [math]::Round($hours, 2)
      Expected  = if ($label) { $label.Expected } else { "-" }
      Deadline  = if ($label) { $label.Deadline } else { "-" }
      LeftToCap = $leftToCap
      UsdHour   = $pod.cost
      Verdict   = $verdict
    }
  }
  Write-Host ("RunPod pods at {0:u} (UTC)" -f $nowUtc)
  if (-not $rows) { Write-Host "No pod." -ForegroundColor Green; return 0 }
  $rows | Format-Table -AutoSize | Out-String -Width 200 | Write-Host
  foreach ($r in $rows) {
    if ($r.Verdict -eq "OVER DEADLINE") {
      Write-Host ("{0} ({1}) runs past its deadline: terminate it in the console (Pods, trash icon), or:" -f $r.Name, $r.Id) -ForegroundColor Red
      Write-Host ('  Invoke-RestMethod -Method Delete -Uri "{0}/pods/{1}" -Headers @{{ Authorization = "Bearer $env:RUNPOD_API_KEY" }}' -f $ApiBase, $r.Id) -ForegroundColor Red
    }
    elseif ($r.Verdict -ne "OK") {
      Write-Host ("{0} ({1}): {2}" -f $r.Name, $r.Id, $r.Verdict) -ForegroundColor Yellow
    }
  }
  $runningRows = @($rows | Where-Object { $_.Status -eq "RUNNING" })
  $gpuHours = ($runningRows | Measure-Object -Property Hours -Sum).Sum
  Write-Host ("{0} running pod(s), {1:N2} hours so far for the pods now listed." -f $runningRows.Count, $gpuHours)
  Write-Host ("Budget rule (RUN_GUIDE.md, rule 6): hours left to the caps of the {0} running pod(s) of the plan: {1:N2}. A new pod fits only if hours billed so far + {1:N2} + its cap + 1 (pull-logs) <= 45." -f $capCount, $leftSum)
  return $worst
}

if ($WatchMinutes -gt 0) {
  while ($true) {
    $code = Show-Check
    if ($code -eq 2) { [console]::beep(880, 600) }
    Start-Sleep -Seconds ($WatchMinutes * 60)
  }
}
else {
  exit (Show-Check)
}
