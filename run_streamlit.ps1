# PowerShell script to run the Streamlit OTBI & Fusion Query App

Write-Host "🚀 Starting OTBI & Fusion Query Streamlit App..." -ForegroundColor Green
Write-Host "===============================================" -ForegroundColor Cyan

# Check if Python is available
if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    Write-Host "❌ Python is not installed or not in PATH" -ForegroundColor Red
    exit 1
}

# Check if streamlit is installed
if (-not (python -c "import streamlit" 2>$null)) {
    Write-Host "📦 Installing Streamlit..." -ForegroundColor Yellow
    pip install streamlit
}

# Check if required packages are installed
Write-Host "🔍 Checking required packages..." -ForegroundColor Yellow
$required_packages = @("pandas", "requests", "lxml", "bs4", "xmltodict", "openpyxl")

foreach ($package in $required_packages) {
    if (-not (python -c "import $package" 2>$null)) {
        Write-Host "📦 Installing $package..." -ForegroundColor Yellow
        pip install $package
    }
}

# Install requirements from requirements.txt if it exists
if (Test-Path "app\requirements.txt") {
    Write-Host "📦 Installing requirements from app/requirements.txt..." -ForegroundColor Yellow
    pip install -r app\requirements.txt
}

# Set environment variables for better performance
$env:STREAMLIT_SERVER_PORT = "8501"
$env:STREAMLIT_SERVER_ADDRESS = "localhost"
$env:STREAMLIT_BROWSER_GATHER_USAGE_STATS = "false"

Write-Host ""
Write-Host "🌐 Starting Streamlit server..." -ForegroundColor Green
Write-Host "📍 Server will be available at: http://localhost:8501" -ForegroundColor Cyan
Write-Host ""
Write-Host "Press Ctrl+C to stop the server" -ForegroundColor Yellow
Write-Host "===============================================" -ForegroundColor Cyan

# Run the Streamlit app
try {
    streamlit run streamlit_app.py
}
catch {
    Write-Host "❌ Failed to start Streamlit app: $_" -ForegroundColor Red
    Write-Host "Please ensure all dependencies are installed correctly." -ForegroundColor Yellow
    exit 1
}