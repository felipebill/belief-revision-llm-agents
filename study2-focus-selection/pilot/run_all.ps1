# Runs the Study 2 pilot for the five local models, one after the other.
# Usage (PowerShell, in this folder):  powershell -ExecutionPolicy Bypass -File run_all.ps1
$models = @("qwen3.5:2b", "llama3.2:3b", "qwen3.5:4b", "llama3.1:8b", "granite4.2:8b")
foreach ($m in $models) {
    $tag = ($m -replace '[^A-Za-z0-9]+', '-').Trim('-')
    if (Test-Path "results/llm_raw_$tag.csv") { Write-Output "skip $m"; continue }
    python run_llm.py --model $m --episodes 20 *>&1 | Tee-Object -FilePath "results/log_$tag.txt"
}
