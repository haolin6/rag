param(
  [string]$ProjectRoot = (Resolve-Path "$PSScriptRoot\..").Path,
  [string]$PythonExe = "$env:USERPROFILE\anaconda3\envs\new_project\python.exe",
  [string]$LogPath = ""
)

$ErrorActionPreference = "Stop"

if ([string]::IsNullOrWhiteSpace($LogPath)) {
  $stamp = Get-Date -Format "yyyy-MM-dd_HHmmss"
  $LogPath = Join-Path $ProjectRoot "reports\experiments\aligned_sft_dpo_rebuild\S08_dpo_v2_training\dpo_v2_$stamp.log"
}

$configPath = Join-Path $ProjectRoot "configs\llamafactory\qwen3_aligned_4domain_oracle_dpo_v2.yaml"
$runnerPath = Join-Path $ProjectRoot "scripts\run_aligned_dpo_train.ps1"

& $runnerPath -ProjectRoot $ProjectRoot -PythonExe $PythonExe -ConfigPath $configPath -LogPath $LogPath
