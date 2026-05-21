# PowerShell script for offline installation on airgapped Windows server
# Run this on the airgapped server after copying the backend folder

Write-Host "=== AURA-UI Offline Installation ===" -ForegroundColor Green
Write-Host ""

# Check Python installation
Write-Host "Checking Python installation..." -ForegroundColor Cyan
try {
    $pythonVersion = python --version 2>&1
    Write-Host "Found: $pythonVersion" -ForegroundColor Green
} catch {
    Write-Host "ERROR: Python not found. Please install Python 3.10 or higher first." -ForegroundColor Red
    exit 1
}

# Check if offline_packages directory exists
if (-not (Test-Path "offline_packages")) {
    Write-Host "ERROR: offline_packages directory not found!" -ForegroundColor Red
    Write-Host "Please ensure you copied the entire backend folder including offline_packages/" -ForegroundColor Yellow
    exit 1
}

Write-Host ""
Write-Host "Installing packages from offline_packages directory..." -ForegroundColor Cyan
Write-Host ""

# Install packages
try {
    pip install --no-index --find-links=offline_packages -r requirements_offline.txt
    Write-Host ""
    Write-Host "Package installation completed successfully!" -ForegroundColor Green
} catch {
    Write-Host "ERROR during package installation:" -ForegroundColor Red
    Write-Host $_.Exception.Message -ForegroundColor Red
    Write-Host ""
    Write-Host "Attempting to install core packages individually..." -ForegroundColor Yellow

    # Try installing core packages one by one
    $corePackages = @(
        "httpx",
        "fastapi",
        "uvicorn",
        "starlette",
        "pydantic",
        "numpy"
    )

    foreach ($package in $corePackages) {
        Write-Host "Installing $package..." -ForegroundColor Cyan
        pip install --no-index --find-links=offline_packages $package
    }
}

Write-Host ""
Write-Host "=== Verification ===" -ForegroundColor Green
Write-Host ""

# Verify critical packages
$criticalPackages = @("httpx", "fastapi", "uvicorn", "pydantic", "numpy")
$allInstalled = $true

foreach ($package in $criticalPackages) {
    try {
        $result = pip show $package 2>&1
        if ($result -match "Version:") {
            $version = ($result | Select-String "Version:").Line
            Write-Host "[OK] $package - $version" -ForegroundColor Green
        }
    } catch {
        Write-Host "[MISSING] $package" -ForegroundColor Red
        $allInstalled = $false
    }
}

Write-Host ""
if ($allInstalled) {
    Write-Host "All critical packages installed successfully!" -ForegroundColor Green
} else {
    Write-Host "Some packages are missing. Installation may be incomplete." -ForegroundColor Yellow
}

Write-Host ""
Write-Host "=== Next Steps ===" -ForegroundColor Yellow
Write-Host ""
Write-Host "1. Ensure Ollama is installed and running:" -ForegroundColor White
Write-Host "   ollama serve" -ForegroundColor Green
Write-Host ""
Write-Host "2. Copy Ollama models to: C:\Users\$env:USERNAME\.ollama\models" -ForegroundColor White
Write-Host ""
Write-Host "3. Verify Ollama models are available:" -ForegroundColor White
Write-Host "   ollama list" -ForegroundColor Green
Write-Host ""
Write-Host "4. Create .env file with configuration:" -ForegroundColor White
Write-Host "   OLLAMA_URL=http://localhost:11434" -ForegroundColor Green
Write-Host "   API_PORT=8000" -ForegroundColor Green
Write-Host ""
Write-Host "5. Start the application:" -ForegroundColor White
Write-Host "   python src/app.py" -ForegroundColor Green
Write-Host "   OR" -ForegroundColor White
Write-Host "   uvicorn src.app:app --host 0.0.0.0 --port 8000" -ForegroundColor Green
Write-Host ""
Write-Host "6. Test the installation:" -ForegroundColor White
Write-Host "   curl http://localhost:8000/api/chat/stats" -ForegroundColor Green
Write-Host ""

Write-Host "For detailed instructions, see OFFLINE_INSTALLATION.md" -ForegroundColor Cyan
Write-Host ""
