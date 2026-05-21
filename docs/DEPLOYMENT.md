# AURA Deployment Guide - Windows Server (Air-Gapped)

## Prerequisites

### Software Requirements (Download Offline Installers)
- Windows Server 2019 or higher
- PostgreSQL 13+ for Windows
- Python 3.9+ for Windows (64-bit)
- Node.js 18+ LTS for Windows (64-bit)
- IIS (Internet Information Services) with URL Rewrite Module
- Active Directory (already configured on domain)
- Internal SMTP server access

### Python Packages (Download .whl files offline)
Required for air-gapped installation - download from PyPI on internet-connected machine:
```
Flask==3.0.0
Flask-CORS==4.0.0
Flask-SQLAlchemy==3.1.1
Flask-Mail==0.9.1
SQLAlchemy==2.0.23
psycopg2-binary==2.9.9
PyJWT==2.8.0
python-dotenv==1.0.0
ldap3==2.9.1
bcrypt==4.1.2
waitress==3.0.0
```

## Pre-Deployment (On Internet-Connected Machine)

### 1. Download Python Dependencies

```powershell
# Create a directory for offline packages
mkdir C:\AURA-offline-packages

# Download all required Python packages
pip download Flask Flask-CORS Flask-SQLAlchemy Flask-Mail SQLAlchemy psycopg2-binary PyJWT python-dotenv ldap3 bcrypt waitress -d C:\AURA-offline-packages

# Download Node dependencies (package entire node_modules)
cd C:\path\to\AURA-UI
npm install
# Copy the entire node_modules folder to USB drive
```

### 2. Transfer Files to Air-Gapped Server
- Copy AURA project folder to USB drive
- Copy `C:\AURA-offline-packages` to USB drive
- Copy PostgreSQL installer to USB drive
- Copy Python installer to USB drive
- Copy Node.js installer to USB drive

## Server Setup (Air-Gapped Windows Server)

### 1. Install PostgreSQL

```powershell
# Run PostgreSQL installer (e.g., postgresql-13-windows-x64.exe)
# During installation:
# - Set password for postgres user
# - Port: 5432 (default)
# - Locale: Default
# - Install pgAdmin 4 (optional, helpful for management)

# Add PostgreSQL to PATH (if not already)
$env:Path += ";C:\Program Files\PostgreSQL\13\bin"
[Environment]::SetEnvironmentVariable("Path", $env:Path, [EnvironmentVariableTarget]::Machine)
```

### 2. Install Python

```powershell
# Run Python installer (e.g., python-3.9.13-amd64.exe)
# Important: Check "Add Python to PATH" during installation

# Verify installation
python --version
pip --version
```

### 3. Install Node.js

```powershell
# Run Node.js installer (e.g., node-v18.18.0-x64.msi)
# Verify installation
node --version
npm --version
```

### 4. Create Application Directory

```powershell
# Create AURA directory
New-Item -Path "C:\AURA" -ItemType Directory -Force

# Copy project files from USB to C:\AURA
Copy-Item -Path "D:\AURA-UI\*" -Destination "C:\AURA" -Recurse -Force
```

### 5. PostgreSQL Database Setup

```powershell
# Open pgAdmin or use psql from PowerShell
psql -U postgres

-- In PostgreSQL console:
CREATE DATABASE aura_db;
CREATE USER aura_user WITH ENCRYPTED PASSWORD 'YourSecurePassword123!';
GRANT ALL PRIVILEGES ON DATABASE aura_db TO aura_user;
\q
```

## Backend Deployment

### 1. Setup Python Virtual Environment

```powershell
cd C:\AURA\backend

# Create virtual environment
python -m venv venv

# Activate virtual environment
.\venv\Scripts\Activate.ps1

# If you get execution policy error, run:
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser

# Install packages from offline directory
pip install --no-index --find-links="D:\AURA-offline-packages" -r requirements.txt

# Or if you have internet temporarily:
# pip install -r requirements.txt
```

### 2. Configure Environment

```powershell
cd C:\AURA\backend

# Copy example env file
Copy-Item .env.example .env

# Edit .env file with Notepad
notepad .env

# Update these critical values:
# SECRET_KEY - Generate with: python -c "import secrets; print(secrets.token_hex(32))"
# JWT_SECRET_KEY - Generate with: python -c "import secrets; print(secrets.token_hex(32))"
# DATABASE_URL=postgresql://aura_user:YourSecurePassword123!@localhost:5432/aura_db
# AD_SERVER=ldap://your-domain-controller.ecobank.com
# AD_BASE_DN=DC=ecobank,DC=com
# AD_SERVICE_ACCOUNT=CN=aura-service,OU=Service Accounts,DC=ecobank,DC=com
# AD_SERVICE_PASSWORD=YourADServicePassword
# SMTP_HOST=your-exchange-server.ecobank.com
# FRONTEND_URL=http://localhost:8080
# CORS_ORIGINS=http://localhost:8080,http://server-name
```

### 3. Initialize Database

```powershell
cd C:\AURA\backend
.\venv\Scripts\Activate.ps1

# Run database initialization script
python init_db.py --seed

# This will:
# - Create all database tables
# - Seed with sample users (optional)
# - Verify database connection
```

### 4. Create Windows Service with NSSM

```powershell
# Download NSSM (Non-Sucking Service Manager) offline
# Extract nssm.exe to C:\AURA\tools\

# Install backend as Windows Service
C:\AURA\tools\nssm.exe install AURABackend "C:\AURA\backend\venv\Scripts\python.exe" "C:\AURA\backend\run_waitress.py"

# Configure service
C:\AURA\tools\nssm.exe set AURABackend AppDirectory "C:\AURA\backend"
C:\AURA\tools\nssm.exe set AURABackend DisplayName "AURA Backend API"
C:\AURA\tools\nssm.exe set AURABackend Description "AURA Audit Intelligence Platform Backend API"
C:\AURA\tools\nssm.exe set AURABackend Start SERVICE_AUTO_START

# Set environment file
C:\AURA\tools\nssm.exe set AURABackend AppEnvironmentExtra FLASK_ENV=production

# Configure logging
C:\AURA\tools\nssm.exe set AURABackend AppStdout "C:\AURA\logs\backend-output.log"
C:\AURA\tools\nssm.exe set AURABackend AppStderr "C:\AURA\logs\backend-error.log"

# Start the service
Start-Service AURABackend

# Check service status
Get-Service AURABackend
```

### 5. Create Log Directories

```powershell
New-Item -Path "C:\AURA\logs" -ItemType Directory -Force
```

## Frontend Deployment

### 1. Install Node Modules (Air-Gapped)

```powershell
cd C:\AURA

# If you copied node_modules from internet-connected machine:
# Already have node_modules folder from USB drive

# Or if you need to install (requires offline npm cache):
# npm install --offline
```

### 2. Configure Environment

```powershell
cd C:\AURA

# Copy example env file
Copy-Item .env.example .env.production

# Edit .env.production
notepad .env.production

# Update VITE_API_URL to your production backend URL
# VITE_API_URL=http://your-server-name:5000/api
# Or if using IIS reverse proxy:
# VITE_API_URL=http://your-server-name/api
```

### 3. Build Frontend

```powershell
cd C:\AURA

# Build for production
npm run build

# This creates C:\AURA\dist folder with optimized production files
```

## IIS (Internet Information Services) Configuration

### 1. Install IIS and Required Modules

```powershell
# Install IIS with PowerShell (requires admin)
Install-WindowsFeature -name Web-Server -IncludeManagementTools

# Install URL Rewrite Module (download offline installer from Microsoft)
# Run: rewrite_amd64_en-US.msi

# Install Application Request Routing (ARR) for reverse proxy
# Download and install: ARR3_setup_amd64_en-us.exe
```

### 2. Configure IIS Site for Frontend

```powershell
# Import IIS module
Import-Module WebAdministration

# Create application pool
New-WebAppPool -Name "AURAAppPool"
Set-ItemProperty IIS:\AppPools\AURAAppPool -Name "managedRuntimeVersion" -Value ""

# Create website
New-Website -Name "AURA" -Port 80 -PhysicalPath "C:\AURA\dist" -ApplicationPool "AURAAppPool"

# If using HTTPS, bind SSL certificate:
# New-WebBinding -Name "AURA" -Protocol https -Port 443
# Get-ChildItem cert:\LocalMachine\My | Where-Object {$_.Subject -like "*aura.ecobank.com*"}
# $cert = Get-ChildItem cert:\LocalMachine\My\<THUMBPRINT>
# New-Item -Path IIS:\SslBindings\0.0.0.0!443 -Value $cert
```

### 3. Configure URL Rewrite for SPA (Single Page Application)

Create `C:\AURA\dist\web.config`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<configuration>
  <system.webServer>
    <rewrite>
      <rules>
        <rule name="React Routes" stopProcessing="true">
          <match url=".*" />
          <conditions logicalGrouping="MatchAll">
            <add input="{REQUEST_FILENAME}" matchType="IsFile" negate="true" />
            <add input="{REQUEST_FILENAME}" matchType="IsDirectory" negate="true" />
            <add input="{REQUEST_URI}" pattern="^/(api)" negate="true" />
          </conditions>
          <action type="Rewrite" url="/" />
        </rule>
      </rules>
    </rewrite>
    <staticContent>
      <mimeMap fileExtension=".json" mimeType="application/json" />
      <mimeMap fileExtension=".woff" mimeType="application/font-woff" />
      <mimeMap fileExtension=".woff2" mimeType="application/font-woff2" />
    </staticContent>
  </system.webServer>
</configuration>
```

### 4. Configure Reverse Proxy for Backend API

Create reverse proxy rule in IIS for `/api/*` requests:

```powershell
# Enable proxy in ARR
Set-WebConfigurationProperty -pspath 'MACHINE/WEBROOT/APPHOST' -filter "system.webServer/proxy" -name "enabled" -value "True"

# Add URL rewrite rule for API proxy
# This can be done through IIS Manager GUI:
# 1. Open IIS Manager
# 2. Select AURA site
# 3. Double-click "URL Rewrite"
# 4. Add Rule -> Reverse Proxy
# 5. Server: localhost:5000
# 6. Pattern: ^api/(.*)
```

Or add to web.config:

```xml
<rule name="Reverse Proxy to Backend" stopProcessing="true">
  <match url="^api/(.*)" />
  <action type="Rewrite" url="http://localhost:5000/api/{R:1}" />
</rule>
```

## Post-Deployment Checks

### 1. Test Backend API

```powershell
# Using PowerShell Invoke-RestMethod
$body = @{
    username = "samuel.acheampong"
    password = "your-password"
} | ConvertTo-Json

Invoke-RestMethod -Uri "http://localhost:5000/api/auth/login" `
    -Method POST `
    -ContentType "application/json" `
    -Body $body

# Expected response: {"token": "...", "user": {...}}
```

### 2. Test Frontend

Open browser: `http://your-server-name` or `http://localhost`

### 3. Check Service Status

```powershell
# Check backend service
Get-Service AURABackend

# View backend logs
Get-Content C:\AURA\logs\backend-output.log -Tail 50
Get-Content C:\AURA\logs\backend-error.log -Tail 50

# Check IIS site
Get-Website -Name "AURA"

# View IIS logs
Get-Content C:\inetpub\logs\LogFiles\W3SVC*\*.log -Tail 50
```

### 4. Verify Database Connection

```powershell
# Test database connection
psql -U aura_user -h localhost -d aura_db

# In psql:
\dt  # List tables
SELECT COUNT(*) FROM users;
\q
```

## Maintenance

### Update Backend (Air-Gapped)

```powershell
# Stop service
Stop-Service AURABackend

# Copy new files from USB drive
Copy-Item -Path "D:\AURA-UI-Updated\backend\*" -Destination "C:\AURA\backend" -Recurse -Force

# Activate virtual environment
cd C:\AURA\backend
.\venv\Scripts\Activate.ps1

# Install any new packages (from offline directory)
pip install --no-index --find-links="D:\AURA-offline-packages" -r requirements.txt

# Run database migrations if needed
python init_db.py --verify

# Start service
Start-Service AURABackend
```

### Update Frontend (Air-Gapped)

```powershell
# Copy new files from USB drive
Copy-Item -Path "D:\AURA-UI-Updated\*" -Destination "C:\AURA" -Recurse -Force

# Rebuild
cd C:\AURA
npm run build

# IIS will automatically serve the new build from C:\AURA\dist
```

### Database Backup

```powershell
# Create backup directory
New-Item -Path "C:\AURA\backups" -ItemType Directory -Force

# Backup database
$date = Get-Date -Format "yyyyMMdd_HHmmss"
pg_dump -U aura_user -h localhost aura_db > "C:\AURA\backups\aura_backup_$date.sql"

# Compress backup
Compress-Archive -Path "C:\AURA\backups\aura_backup_$date.sql" -DestinationPath "C:\AURA\backups\aura_backup_$date.zip"

# Schedule automatic backups with Task Scheduler
$action = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-File "C:\AURA\scripts\backup.ps1"'
$trigger = New-ScheduledTaskTrigger -Daily -At 2am
Register-ScheduledTask -Action $action -Trigger $trigger -TaskName "AURA Database Backup" -Description "Daily backup of AURA database"
```

### Database Restore

```powershell
# Stop backend service
Stop-Service AURABackend

# Restore from backup
psql -U aura_user -h localhost -d aura_db < "C:\AURA\backups\aura_backup_20240115.sql"

# Start backend service
Start-Service AURABackend
```

## Troubleshooting

### Backend Service Won't Start

```powershell
# Check service status
Get-Service AURABackend | Format-List *

# Check event logs for errors
Get-EventLog -LogName Application -Source "AURABackend" -Newest 20

# View backend error logs
Get-Content C:\AURA\logs\backend-error.log -Tail 100

# Check if port 5000 is available
netstat -ano | findstr :5000

# Test backend directly (without service)
cd C:\AURA\backend
.\venv\Scripts\Activate.ps1
python run_waitress.py
```

### Database Connection Issues

```powershell
# Test PostgreSQL connection
psql -U aura_user -h localhost -d aura_db

# Check PostgreSQL service is running
Get-Service postgresql*

# Start PostgreSQL if stopped
Start-Service postgresql-x64-13

# Check PostgreSQL logs
Get-Content "C:\Program Files\PostgreSQL\13\data\log\*.log" -Tail 50

# Test connection from Python
cd C:\AURA\backend
.\venv\Scripts\Activate.ps1
python -c "from sqlalchemy import create_engine; engine = create_engine('postgresql://aura_user:password@localhost:5432/aura_db'); conn = engine.connect(); print('Connection successful')"
```

### AD Authentication Not Working

```powershell
# Test LDAP connection with PowerShell
$searcher = New-Object DirectoryServices.DirectorySearcher
$searcher.SearchRoot = "LDAP://DC=ecobank,DC=com"
$searcher.Filter = "(sAMAccountName=your.username)"
$result = $searcher.FindOne()
$result

# Check AD configuration
Get-Content C:\AURA\backend\.env | Select-String "AD_"

# Test AD authentication directly
cd C:\AURA\backend
.\venv\Scripts\Activate.ps1
python -c "from src.services.ad_service_production import ProductionADService; result = ProductionADService.authenticate('your.username', 'your.password'); print(result)"
```

### Email Notifications Not Sending

```powershell
# Test SMTP connection with PowerShell
$smtp = New-Object Net.Mail.SmtpClient("smtp.ecobank.com", 587)
$smtp.EnableSsl = $true
$smtp.Credentials = New-Object System.Net.NetworkCredential("aura-noreply@ecobank.com", "password")
$msg = New-Object Net.Mail.MailMessage
$msg.From = "aura-noreply@ecobank.com"
$msg.To.Add("test@ecobank.com")
$msg.Subject = "AURA Test Email"
$msg.Body = "Test email from AURA"
$smtp.Send($msg)
Write-Host "Email sent successfully"

# Test with Python
cd C:\AURA\backend
.\venv\Scripts\Activate.ps1
python -c "from src.services.email_service import EmailService; EmailService.init_app(None); print('Email service initialized')"
```

### IIS Website Not Loading

```powershell
# Check IIS site status
Get-Website -Name "AURA"

# Start IIS site if stopped
Start-Website -Name "AURA"

# Check application pool
Get-WebAppPoolState -Name "AURAAppPool"

# Restart application pool
Restart-WebAppPool -Name "AURAAppPool"

# Check URL Rewrite module is installed
Get-WindowsFeature -Name Web-Url-Rewrite

# Test if dist folder exists and has files
Get-ChildItem C:\AURA\dist

# Check IIS logs for errors
Get-Content C:\inetpub\logs\LogFiles\W3SVC*\*.log -Tail 50
```

### Port 80/443 Already in Use

```powershell
# Check what's using port 80
netstat -ano | findstr :80

# Stop default IIS site if needed
Stop-Website -Name "Default Web Site"

# Or change AURA site to use different port
Set-WebBinding -Name "AURA" -BindingInformation "*:80:" -PropertyName Port -Value 8080
```

### Python Module Import Errors

```powershell
# Verify all packages installed
cd C:\AURA\backend
.\venv\Scripts\Activate.ps1
pip list

# Reinstall specific package
pip install --no-index --find-links="D:\AURA-offline-packages" Flask==3.0.0

# Check Python path
python -c "import sys; print('\n'.join(sys.path))"
```

## Security Checklist (Windows)

- [ ] Changed SECRET_KEY and JWT_SECRET_KEY from defaults (generate with Python secrets)
- [ ] SSL certificate bound to IIS site (if using HTTPS)
- [ ] Windows Firewall configured (allow only necessary ports)
- [ ] Database password is strong and unique
- [ ] AD service account has minimum required permissions (read-only domain user)
- [ ] SMTP credentials secured in .env file
- [ ] .env file permissions restricted (only AURA service account can read)
- [ ] Regular database backups scheduled with Task Scheduler
- [ ] CORS origins restricted to production domain only
- [ ] PostgreSQL configured to allow only localhost connections
- [ ] Backend service running as dedicated service account (not Administrator)
- [ ] All sensitive files outside IIS web root (C:\AURA\backend not accessible via web)

## Performance Tuning

### Waitress Configuration

Edit `C:\AURA\backend\.env`:
```ini
# Adjust based on server CPU cores (typically 4-8 threads)
WAITRESS_THREADS=4
WAITRESS_HOST=0.0.0.0
WAITRESS_PORT=5000
```

### PostgreSQL Configuration

Edit `C:\Program Files\PostgreSQL\13\data\postgresql.conf`:
```ini
max_connections = 100
shared_buffers = 256MB
effective_cache_size = 1GB
work_mem = 4MB
maintenance_work_mem = 64MB
```

Restart PostgreSQL after changes:
```powershell
Restart-Service postgresql-x64-13
```

### IIS Performance Tuning

```powershell
# Enable static content compression
Set-WebConfigurationProperty -Filter /system.webServer/httpCompression -Name directory -Value C:\inetpub\temp\IIS Temporary Compressed Files
Set-WebConfigurationProperty -Filter /system.webServer/httpCompression/scheme[@name='gzip'] -Name staticCompressionLevel -Value 9

# Set output caching for static files
Add-WebConfigurationProperty -PSPath "IIS:\Sites\AURA" -Filter "system.webServer/caching/profiles" -Name "." -Value @{extension='.js';policy='CacheUntilChange';kernelCachePolicy='CacheUntilChange'}
Add-WebConfigurationProperty -PSPath "IIS:\Sites\AURA" -Filter "system.webServer/caching/profiles" -Name "." -Value @{extension='.css';policy='CacheUntilChange';kernelCachePolicy='CacheUntilChange'}
```

## Monitoring

### Windows Performance Monitoring

```powershell
# Monitor CPU usage
Get-Counter '\Processor(_Total)\% Processor Time' -Continuous

# Monitor memory
Get-Counter '\Memory\Available MBytes' -Continuous

# Monitor disk space
Get-PSDrive C | Select-Object Used,Free

# Monitor process memory
Get-Process python,w3wp | Select-Object Name,CPU,WorkingSet

# Create performance monitor for continuous monitoring
# Open: perfmon.msc
# Add counters for CPU, Memory, Disk, Network
```

### Application Health Monitoring

```powershell
# Test backend health endpoint
Invoke-RestMethod -Uri "http://localhost:5000/api/system/health"

# Schedule health check script with Task Scheduler
$action = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-File "C:\AURA\scripts\health_check.ps1"'
$trigger = New-ScheduledTaskTrigger -Once -At (Get-Date) -RepetitionInterval (New-TimeSpan -Minutes 5) -RepetitionDuration ([TimeSpan]::MaxValue)
Register-ScheduledTask -Action $action -Trigger $trigger -TaskName "AURA Health Check"
```

### Log Monitoring

```powershell
# Monitor backend logs in real-time
Get-Content C:\AURA\logs\backend-error.log -Wait -Tail 20

# Check for errors in last hour
Get-Content C:\AURA\logs\backend-error.log | Select-String "ERROR" | Select-Object -Last 50

# Monitor IIS logs
Get-Content C:\inetpub\logs\LogFiles\W3SVC*\*.log -Wait -Tail 20
```

## Air-Gapped Deployment Checklist

### Pre-Deployment (Internet-Connected Machine)

- [ ] Download Python 3.9+ Windows installer
- [ ] Download PostgreSQL 13+ Windows installer
- [ ] Download Node.js 18+ Windows installer
- [ ] Download NSSM (Non-Sucking Service Manager)
- [ ] Download IIS URL Rewrite Module
- [ ] Download IIS Application Request Routing (ARR)
- [ ] Download all Python packages with `pip download`
- [ ] Install and build node_modules folder
- [ ] Copy entire AURA project to USB drive
- [ ] Copy all installers to USB drive

### Deployment Day

- [ ] Install all required software (Python, PostgreSQL, Node.js, NSSM)
- [ ] Install IIS with URL Rewrite and ARR modules
- [ ] Copy AURA files to C:\AURA
- [ ] Install Python packages from offline directory
- [ ] Configure .env files with production values
- [ ] Create and configure PostgreSQL database
- [ ] Initialize database with init_db.py script
- [ ] Create Windows Service with NSSM
- [ ] Build frontend with npm run build
- [ ] Configure IIS site and application pool
- [ ] Configure URL Rewrite rules for SPA and API proxy
- [ ] Test backend API endpoints
- [ ] Test frontend in browser
- [ ] Test AD authentication
- [ ] Test email notifications
- [ ] Configure Windows Firewall
- [ ] Schedule database backups
- [ ] Configure health check monitoring
- [ ] Document all passwords and credentials securely

## Quick Start Summary

```powershell
# 1. Install prerequisites (Python, PostgreSQL, Node.js, IIS, NSSM)

# 2. Setup backend
cd C:\AURA\backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install --no-index --find-links="D:\offline-packages" -r requirements.txt
Copy-Item .env.example .env
# Edit .env with production values
python init_db.py --seed

# 3. Create Windows Service
C:\AURA\tools\nssm.exe install AURABackend "C:\AURA\backend\venv\Scripts\python.exe" "C:\AURA\backend\run_waitress.py"
Start-Service AURABackend

# 4. Build frontend
cd C:\AURA
Copy-Item .env.example .env.production
# Edit .env.production
npm run build

# 5. Configure IIS
New-WebAppPool -Name "AURAAppPool"
New-Website -Name "AURA" -Port 80 -PhysicalPath "C:\AURA\dist" -ApplicationPool "AURAAppPool"
# Add URL Rewrite rules for SPA and API proxy

# 6. Test
Invoke-RestMethod -Uri "http://localhost:5000/api/system/health"
# Open http://localhost in browser
```

## Additional Resources

- **PostgreSQL Windows Installation**: https://www.postgresql.org/download/windows/
- **Python Windows Installation**: https://www.python.org/downloads/windows/
- **Node.js Windows Installation**: https://nodejs.org/en/download/
- **NSSM Download**: https://nssm.cc/download
- **IIS URL Rewrite**: https://www.iis.net/downloads/microsoft/url-rewrite
- **IIS ARR**: https://www.iis.net/downloads/microsoft/application-request-routing

## Support

For deployment issues or questions, contact the AURA development team.

**Important Air-Gap Notes:**
- All installers and packages must be downloaded on internet-connected machine
- Use USB drives for file transfer to air-gapped server
- Keep offline package directory updated for future updates
- Document all manual configuration steps for repeatability
