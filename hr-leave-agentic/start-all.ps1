# HR Leave Agentic — Start All Services (Windows PowerShell)
# Run this script from the hr-leave-agentic/ directory

Write-Host "🚀 Starting HR Leave Agentic System..." -ForegroundColor Cyan

# Copy .env if it doesn't exist
if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "✅ Created .env from .env.example" -ForegroundColor Green
    Write-Host "⚠️  Edit .env to set ANTHROPIC_API_KEY (or leave as MOCK)" -ForegroundColor Yellow
}

# Function to start a service in a new window
function Start-Service {
    param($Name, $Dir, $Command)
    Write-Host "Starting $Name..." -ForegroundColor Yellow
    Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$Dir'; $Command" -WindowStyle Normal
    Start-Sleep -Seconds 1
}

$base = (Get-Location).Path

# 1. Leave Microservice (port 8001)
Start-Service "Leave Microservice" "$base\microservices\leave-service" `
    "pip install -r requirements.txt -q; python -m uvicorn main:app --port 8001 --reload"

Start-Sleep -Seconds 3

# 2. Notification Service (port 8002)
Start-Service "Notification Service" "$base\microservices\notification-service" `
    "pip install -r requirements.txt -q; python -m uvicorn main:app --port 8002 --reload"

Start-Sleep -Seconds 2

# 3. MCP Server (port 8003)
Start-Service "MCP Server" "$base\mcp-server" `
    "pip install -r requirements.txt -q; python -m uvicorn main:app --port 8003 --reload"

Start-Sleep -Seconds 2

# 4. BFF (port 8000)
Start-Service "BFF" "$base\bff" `
    "pip install -r requirements.txt -q; python -m uvicorn main:app --port 8000 --reload"

Start-Sleep -Seconds 3

# 5. UI (port 5173)
Start-Service "React UI" "$base\ui" `
    "npm install; npm run dev"

Write-Host ""
Write-Host "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" -ForegroundColor Cyan
Write-Host "✅ All services starting..." -ForegroundColor Green
Write-Host ""
Write-Host "🌐 UI:                  http://localhost:5173" -ForegroundColor White
Write-Host "📡 BFF API:             http://localhost:8000/swagger-ui" -ForegroundColor White
Write-Host "🔧 MCP Server:          http://localhost:8003/swagger-ui" -ForegroundColor White
Write-Host "🏥 Leave Microservice:  http://localhost:8001/swagger-ui" -ForegroundColor White
Write-Host "📧 Notification:        http://localhost:8002/swagger-ui" -ForegroundColor White
Write-Host ""
Write-Host "🔑 Login: E001 / password123" -ForegroundColor Yellow
Write-Host "💬 Try:   'Apply casual leave for 3 days'" -ForegroundColor Yellow
Write-Host "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" -ForegroundColor Cyan
