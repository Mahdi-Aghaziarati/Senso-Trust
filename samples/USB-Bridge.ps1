param(
    [Parameter(Mandatory)][ValidatePattern('^COM[0-9]+$')][string]$Port,
    [Parameter(Mandatory)][ValidatePattern('^[a-f0-9]{32}$')][string]$DeviceId,
    [Parameter(Mandatory)][long]$FirstSequence,
    [ValidateRange(1,65535)][int]$ServerPort=8765
)
$ErrorActionPreference = 'Stop'
$secret = Read-Host 'Device key (not saved)' -AsSecureString
$key = [System.Net.NetworkCredential]::new('', $secret).Password
$serial = [System.IO.Ports.SerialPort]::new($Port,115200)
$serial.ReadTimeout = 6000
$serial.DtrEnable = $false
$serial.RtsEnable = $false
$counter = $FirstSequence
try {
    $serial.Open()
    Write-Host 'Press Ctrl+C to stop. Only local readings are sent.'
    while ($serial.IsOpen) {
        try { $line=$serial.ReadLine() } catch [System.TimeoutException] { continue }
        if ($line.Length -gt 512 -or -not $line.Trim().StartsWith('{')) { continue }
        try { $r = ConvertFrom-Json -InputObject $line } catch { continue }
        if ($null -eq $r.temperature -or $null -eq $r.humidity) { continue }
        $body = @{
            device_id=$DeviceId
            timestamp=[DateTime]::UtcNow.ToString('yyyy-MM-ddTHH:mm:ss.fffZ')
            temperature=[double]$r.temperature
            humidity=[double]$r.humidity
            sequence=$counter
        } | ConvertTo-Json -Compress
        $res = Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:$ServerPort/api/v1/telemetry" -Headers @{'X-Device-Key'=$key} -Body $body -ContentType 'application/json'
        Write-Host $counter $res.final_status
        $counter++
    }
} finally {
    $serial.Dispose()
    $key = $null
    $secret.Dispose()
}

