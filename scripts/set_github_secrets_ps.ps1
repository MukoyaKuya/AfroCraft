$names = 'MPESA_CONSUMER_KEY','MPESA_CONSUMER_SECRET','MPESA_PASSKEY','GEMINI_API_KEY','EMAIL_HOST_PASSWORD','SUPERUSER_PASSWORD','SEED_USER_PASSWORD','TEST_USER_PASSWORD'
foreach ($n in $names) {
  $v = Read-Host "Value for $n (paste, Enter to skip)"
  if ($v -and $v.Trim().Length -gt 0) {
    Write-Host "Setting $n..."
    $bytes = [System.Text.Encoding]::UTF8.GetBytes($v)
    $mem = New-Object System.IO.MemoryStream(, $bytes)
    $mem.Position = 0
    $writer = [System.IO.StreamReader]::new($mem)
    $writer.ReadToEnd() | & 'C:\Program Files\GitHub CLI\gh.exe' secret set $n -R MukoyaKuya/Wakili -b-
    Write-Host "$n set"
  } else {
    Write-Host "Skipping $n"
  }
}
Write-Host "Done. Verify secrets with: gh secret list -R MukoyaKuya/Wakili"
