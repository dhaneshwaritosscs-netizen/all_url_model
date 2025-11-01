# PowerShell script to run the pipeline with API token set
param(
    [Parameter(Mandatory=$true)]
    [string]$Url
)

# Set the Mistral API token
$env:HF_TOKEN = "YXzyDmU7DWCCn2ehudOJS4V6QRef1mf4"

Write-Host "API Token set. Processing URL: $Url" -ForegroundColor Green

# Run the pipeline
python .\pipeline.py $Url

# Check if token is still needed
if ($LASTEXITCODE -ne 0) {
    Write-Host "`nNote: If you see 'HF_TOKEN not set' error, make sure the token is correct." -ForegroundColor Yellow
}

