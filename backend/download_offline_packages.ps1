# PowerShell script to download all required packages for offline installation
# Run this on an internet-connected Windows machine with Python 3.10+

Write-Host "=== AURA-UI Offline Package Downloader ===" -ForegroundColor Green
Write-Host ""

# Create offline packages directory
$PackageDir = "offline_packages"
if (-not (Test-Path $PackageDir)) {
    New-Item -ItemType Directory -Path $PackageDir | Out-Null
    Write-Host "Created directory: $PackageDir" -ForegroundColor Yellow
}

Write-Host "Downloading Python packages..." -ForegroundColor Cyan
Write-Host ""

# Core Flask packages (existing application)
Write-Host "[1/6] Downloading Flask and extensions..." -ForegroundColor Magenta
pip download -d $PackageDir `
    Flask==3.0.0 `
    Flask-CORS==4.0.0 `
    Flask-SQLAlchemy==3.1.1 `
    Flask-Migrate==4.0.5 `
    Flask-JWT-Extended==4.6.0 `
    Flask-Mail==0.9.1 `
    waitress==3.0.0

# Database and auth
Write-Host "[2/6] Downloading database and authentication packages..." -ForegroundColor Magenta
pip download -d $PackageDir `
    psycopg2-binary==2.9.11 `
    SQLAlchemy==2.0.23 `
    PyJWT==2.8.0 `
    bcrypt==4.1.2 `
    python-dotenv==1.0.0 `
    ldap3==2.9.1

# Utilities
Write-Host "[3/6] Downloading utility packages..." -ForegroundColor Magenta
pip download -d $PackageDir `
    docker==7.0.0 `
    requests==2.31.0 `
    marshmallow==3.20.1 `
    python-dateutil==2.8.2 `
    pytz==2023.3

# FastAPI and async packages
Write-Host "[4/6] Downloading FastAPI and async packages..." -ForegroundColor Magenta
pip download -d $PackageDir `
    httpx `
    fastapi `
    uvicorn `
    starlette `
    pydantic `
    anyio `
    h11 `
    httpcore

# Numpy (pre-built wheel)
Write-Host "[5/6] Downloading numpy..." -ForegroundColor Magenta
pip download -d $PackageDir numpy

# Optional: Try to download sentence-transformers (may require compilation)
Write-Host "[6/6] Attempting to download optional ML packages..." -ForegroundColor Magenta
Write-Host "(These may fail on Windows without compilers - that's OK)" -ForegroundColor Yellow
pip download -d $PackageDir sentence-transformers --no-deps 2>$null

Write-Host ""
Write-Host "=== Download Complete ===" -ForegroundColor Green
Write-Host ""
Write-Host "Package directory: $((Get-Item $PackageDir).FullName)" -ForegroundColor Cyan
Write-Host "Total files: $((Get-ChildItem $PackageDir).Count)" -ForegroundColor Cyan
Write-Host "Total size: $([math]::Round((Get-ChildItem $PackageDir | Measure-Object -Property Length -Sum).Sum / 1MB, 2)) MB" -ForegroundColor Cyan
Write-Host ""
Write-Host "Next steps:" -ForegroundColor Yellow
Write-Host "1. Copy the entire 'backend' folder to your airgapped server" -ForegroundColor White
Write-Host "2. On the airgapped server, run:" -ForegroundColor White
Write-Host "   pip install --no-index --find-links=offline_packages -r requirements_offline.txt" -ForegroundColor Green
Write-Host ""
Write-Host "3. For Ollama models, export from internet-connected machine:" -ForegroundColor White
Write-Host "   Windows: xcopy %USERPROFILE%\.ollama\models D:\transfer\ollama-models\ /E /I" -ForegroundColor Green
Write-Host ""

# Create simplified requirements file for offline installation
$OfflineReqs = @"
# Core Flask packages
Flask>=3.0.0
Flask-CORS>=4.0.0
Flask-SQLAlchemy>=3.1.1
Flask-Migrate>=4.0.5
Flask-JWT-Extended>=4.6.0
Flask-Mail>=0.9.1
waitress>=3.0.0

# Database
psycopg2-binary>=2.9.11
SQLAlchemy>=2.0.23

# Auth
PyJWT>=2.8.0
bcrypt>=4.1.2
python-dotenv>=1.0.0
ldap3>=2.9.1

# Utilities
requests>=2.31.0
marshmallow>=3.20.1
python-dateutil>=2.8.2

# RAG/AI packages
httpx
fastapi
uvicorn
starlette
pydantic
numpy
"@

$OfflineReqs | Out-File -FilePath "requirements_offline.txt" -Encoding UTF8
Write-Host "Created requirements_offline.txt for airgapped installation" -ForegroundColor Green
Write-Host ""
