# Scans the release files and writes dist/scan.md for the release notes.
# Windows Defender (on the build machine) always runs. VirusTotal runs too when the repository has the
# secret VT_API_KEY (a free key from virustotal.com: Profile > API key).
param([string[]]$Files)
$ErrorActionPreference = "Continue"
$lines = @("### Virus scan", "")
$mp = Join-Path $env:ProgramFiles "Windows Defender\MpCmdRun.exe"
try { Update-MpSignature -ErrorAction SilentlyContinue } catch {}
foreach ($f in $Files) {
    $name = Split-Path $f -Leaf
    $hash = (Get-FileHash $f -Algorithm SHA256).Hash.ToLower()
    $def = "not run"
    if (Test-Path $mp) {
        $out = & $mp -Scan -ScanType 3 -File (Resolve-Path $f) -DisableRemediation 2>&1 | Out-String
        # Judge by what Defender says, not only its exit code: a scan that can't start (0x800106BA = the Defender
        # service is off on the build machine) also exits with 2, which once read as "threat found" (v0.15.0).
        $code = $LASTEXITCODE
        if ($out -match "Failed with hr = (0x[0-9a-fA-F]+)") {
            $def = "could not scan (Defender wasn't running on the build machine, $($Matches[1]))"
        } elseif ($out -match "found (\d+) threats?" -and [int]$Matches[1] -gt 0) {
            $def = "**threat found**"
        } elseif ($code -eq 0 -or $out -match "found no threats") {
            $def = "clean"
        } else {
            $def = "could not scan (code $code)"
        }
        Write-Host $out
    }
    $vt = ""
    if ($env:VT_API_KEY) {
        try {
            $h = @{ "x-apikey" = $env:VT_API_KEY }
            $up = Invoke-RestMethod -Uri "https://www.virustotal.com/api/v3/files" -Method Post -Headers $h `
                -Form @{ file = Get-Item $f }
            $id = $up.data.id
            $stats = $null
            for ($i = 0; $i -lt 40; $i++) {
                Start-Sleep -Seconds 15
                $a = Invoke-RestMethod -Uri "https://www.virustotal.com/api/v3/analyses/$id" -Headers $h
                if ($a.data.attributes.status -eq "completed") { $stats = $a.data.attributes.stats; break }
            }
            $link = "https://www.virustotal.com/gui/file/$hash"
            if ($stats) {
                $bad = [int]$stats.malicious + [int]$stats.suspicious
                $total = $bad + [int]$stats.undetected + [int]$stats.harmless
                $vt = " · VirusTotal: [$bad / $total engines flag it]($link)"
            } else { $vt = " · VirusTotal: [still scanning]($link)" }
        } catch { $vt = " · VirusTotal: upload failed ($($_.Exception.Message))" }
    }
    $lines += "- ``$name`` · SHA-256 ``$hash`` · Windows Defender: $def$vt"
}
$lines += ""
$lines += "Unsigned programs that press keys (like this one) are sometimes flagged by a few engines; the code is open in this repository."
$lines | Set-Content -Encoding utf8 dist/scan.md
Get-Content dist/scan.md
exit 0
