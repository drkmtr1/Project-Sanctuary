$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
$package=Join-Path $root '.local\package-lanikai-candidate\Windows'
$exe=Join-Path $package 'Sanctuary\Binaries\Win64\Sanctuary-Win64-Shipping.exe'
if(-not (Test-Path -LiteralPath $exe)){throw 'Candidate package missing'}
$game=$null
try {
 $game=Start-Process -FilePath $exe -WorkingDirectory (Split-Path $exe) -ArgumentList '-windowed -ResX=1280 -ResY=720 -ForceRes' -WindowStyle Hidden -PassThru
 Start-Sleep -Seconds 20
 $game=Get-Process -Id $game.Id -ErrorAction SilentlyContinue
 $result=[pscustomobject]@{running=($null -ne $game);responding=($null -ne $game -and $game.Responding);limitations='Hidden startup only; gameplay, physical input, sound, offline use and performance untested.'}
 $result | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $root 'reports\local\lanikai-candidate-startup.json')
 $result
 if(-not $result.running -or -not $result.responding){throw 'Candidate did not remain responsive'}
} finally {
 if($game -and -not $game.HasExited){Stop-Process -Id $game.Id -ErrorAction SilentlyContinue}
}
