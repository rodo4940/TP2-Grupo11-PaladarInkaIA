$h = Invoke-RestMethod http://127.0.0.1:8000/api/v1/health; $r = Invoke-RestMethod http://127.0.0.1:8000/api/v1/ready
Write-Host "health:" $h.ok " ready:" $r.db
