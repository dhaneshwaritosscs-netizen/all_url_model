@echo off
REM Batch script to run the pipeline with API token set

if "%~1"=="" (
    echo Usage: run_pipeline.bat ^<URL^>
    echo Example: run_pipeline.bat "https://www.flipkart.com/product-url"
    exit /b 1
)

echo Setting API Token...
set HF_TOKEN=YXzyDmU7DWCCn2ehudOJS4V6QRef1mf4
echo Processing URL: %1
echo.

python pipeline.py %1

if errorlevel 1 (
    echo.
    echo Note: If you see 'HF_TOKEN not set' error, check the token in this script.
)

