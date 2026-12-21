# Set M-Pesa Development Sandbox Credentials
# PowerShell Script for Windows Development Environment

# For Ujuzi.Space Development - Sandbox Credentials
# NOTE: Replace these with your actual Safaricom M-Pesa sandbox credentials

# Step 1: Get your sandbox credentials from:
# https://developer.safaricom.co.ke/login

# Step 2: Set environment variables after replacing every CHANGE_ME value.

Write-Host "Setting up M-Pesa Sandbox Credentials for Ujuzi.Space Development..." -ForegroundColor Green

# Sandbox Environment Variables (EXAMPLE - Replace with your actual credentials)
# Get these from https://developer.safaricom.co.ke

$MPesaCredentials = @{
    'MPESA_ENVIRONMENT' = 'sandbox'
    'MPESA_CONSUMER_KEY' = 'CHANGE_ME_SANDBOX_CONSUMER_KEY'
    'MPESA_CONSUMER_SECRET' = 'CHANGE_ME_SANDBOX_CONSUMER_SECRET'
    'MPESA_PASSKEY' = 'CHANGE_ME_SANDBOX_PASSKEY'
    'MPESA_SHORTCODE' = '174379'  # Safaricom Sandbox shortcode
    'MPESA_CALLBACK_URL' = 'http://127.0.0.1:8001/mpesa/callback/'
}

if ($MPesaCredentials.Values -match '^CHANGE_ME') {
    Write-Host "Replace every CHANGE_ME value in this script before running it." -ForegroundColor Red
    exit 1
}

# Set as environment variables for current session
foreach ($key in $MPesaCredentials.Keys) {
    [Environment]::SetEnvironmentVariable($key, $MPesaCredentials[$key], 'User')
    Write-Host "  ✓ $key = $(($MPesaCredentials[$key].substring(0, 10)) + '...')" -ForegroundColor Cyan
}

Write-Host ""
Write-Host "✓ Environment variables set successfully!" -ForegroundColor Green
Write-Host ""
Write-Host "Next steps:" -ForegroundColor Yellow
Write-Host "1. Replace the placeholder credentials above with your actual Safaricom sandbox credentials"
Write-Host "2. Restart your terminal or reload environment: `$profile"
Write-Host "3. Run: python manage.py runserver"
Write-Host ""
Write-Host "To get your own sandbox credentials:" -ForegroundColor Yellow
Write-Host "1. Visit: https://developer.safaricom.co.ke"
Write-Host "2. Create an account and app"
Write-Host "3. Go to your app settings to find:"
Write-Host "   - Consumer Key"
Write-Host "   - Consumer Secret"
Write-Host "   - Passkey (for STK Push)"
