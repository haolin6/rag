param(
  [string]$ProjectRoot = (Resolve-Path "$PSScriptRoot\..").Path,
  [string]$PythonExe = "$env:USERPROFILE\anaconda3\envs\new_project\python.exe",
  [string]$ConfigPath = "",
  [string]$LogPath = ""
)

$ErrorActionPreference = "Stop"

if ([string]::IsNullOrWhiteSpace($ConfigPath)) {
  $ConfigPath = Join-Path $ProjectRoot "configs\llamafactory\qwen3_aligned_4domain_oracle_dpo_v1_smoke.yaml"
}

if ([string]::IsNullOrWhiteSpace($LogPath)) {
  $stamp = Get-Date -Format "yyyy-MM-dd_HHmmss"
  $LogPath = Join-Path $ProjectRoot "reports\experiments\aligned_sft_dpo_rebuild\S05_dpo_training\dpo_$stamp.log"
}

function Assert-ExistingPath {
  param(
    [string]$Path,
    [string]$Label
  )
  if (-not (Test-Path -LiteralPath $Path)) {
    throw "$Label not found: $Path"
  }
}

function Invoke-LoggedNative {
  param(
    [string]$FilePath,
    [string[]]$Arguments,
    [string]$TargetLogPath,
    [switch]$Append
  )

  $previousErrorActionPreference = $ErrorActionPreference
  $ErrorActionPreference = "Continue"
  try {
    if (-not $Append) {
      Set-Content -LiteralPath $TargetLogPath -Value "" -Encoding UTF8
    }
    & $FilePath @Arguments 2>&1 | ForEach-Object {
      $line = $_.ToString()
      Add-Content -LiteralPath $TargetLogPath -Value $line -Encoding UTF8
      Write-Host $line
    }
    return $LASTEXITCODE
  } finally {
    $ErrorActionPreference = $previousErrorActionPreference
  }
}

Assert-ExistingPath -Path $PythonExe -Label "Historical GPU LlamaFactory Python"
Assert-ExistingPath -Path (Join-Path $ProjectRoot "repos\LlamaFactory\src") -Label "LlamaFactory source path"
Assert-ExistingPath -Path $ConfigPath -Label "DPO config"
Assert-ExistingPath -Path (Join-Path $ProjectRoot "models\Qwen3-4B-Instruct-2507") -Label "Local model directory"
Assert-ExistingPath -Path (Join-Path $ProjectRoot "saves\qwen3-4b\aligned-4domain-oracle-sft-v1\adapter_config.json") -Label "S04 SFT adapter config"
Assert-ExistingPath -Path (Join-Path $ProjectRoot "data\llamafactory\dataset_info.json") -Label "LlamaFactory dataset_info"
Assert-ExistingPath -Path (Join-Path $ProjectRoot "data\preference\aligned_4domain_preference_dpo_train_v1.jsonl") -Label "Aligned DPO train data"
Assert-ExistingPath -Path (Join-Path $ProjectRoot "data\preference\aligned_4domain_preference_dpo_val_v1.jsonl") -Label "Aligned DPO validation data"

$env:PYTHONPATH = Join-Path $ProjectRoot "repos\LlamaFactory\src"
$env:HF_DATASETS_CACHE = Join-Path $ProjectRoot ".cache\hf_datasets"

New-Item -ItemType Directory -Force -Path $env:HF_DATASETS_CACHE | Out-Null
New-Item -ItemType Directory -Force -Path (Split-Path -Parent $LogPath) | Out-Null

Write-Host "ProjectRoot: $ProjectRoot"
Write-Host "PythonExe: $PythonExe"
Write-Host "ConfigPath: $ConfigPath"
Write-Host "LogPath: $LogPath"

$importExitCode = Invoke-LoggedNative -FilePath $PythonExe -Arguments @("-c", "import sys; print(sys.version); import llamafactory, llamafactory.cli; print('LLAMAFACTORY_IMPORT_OK')") -TargetLogPath $LogPath
if ($importExitCode -ne 0) {
  throw "LlamaFactory import check failed. See log: $LogPath"
}

$trainExitCode = Invoke-LoggedNative -FilePath $PythonExe -Arguments @("-m", "llamafactory.cli", "train", $ConfigPath) -TargetLogPath $LogPath -Append
if ($trainExitCode -ne 0) {
  throw "DPO train failed. See log: $LogPath"
}

Write-Host "DPO train completed. Log: $LogPath"
