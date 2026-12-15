# Fall recovery trial

This opt-in Unreal Engine 5.9 component returns a locally controlled first-person pawn to recent grounded terrain when it falls out of a supported area. It waits for a sustained descent below the last grounded height and checks for nearby landing geometry. A cleared, walkable capsule position on static ground is required for the return. The pawn stays in the same level and retains its heading. After a return, it consumes movement input until the player releases it for 0.2 seconds.

The fall check allows support within 30 m below the pawn and along a short projected movement path, including steep slopes. Recent recovery locations must be within 60 m. If the recent location is missing or blocked, the component tries the closest authored PlayerStart with physically verified footing. If both checks fail, it stops movement and sets the recovery-unavailable state. R remains available for an explicit level reset. The trial does not address multiplayer movement, swimming, or the source geometry and collision gaps themselves.

## Reproduce in a disposable copy

Run the commands from the repository root. The staging script copies the saved `.local/ProductionCheckE462` project content and config to a fresh `.local/FallRecoveryTrial` directory, verifies the copied pawn Blueprint, and enables the plugin in the copy. The normal project and the source candidate remain separate.

```powershell
./scripts/stage-fall-recovery-trial.ps1
$trialProject = (Resolve-Path '.local/FallRecoveryTrial/Sanctuary.uproject').Path
$trialPlugin = (Resolve-Path '.local/FallRecoveryTrial/Plugins/SanctuaryFallRecovery/SanctuaryFallRecovery.uplugin').Path
$engine = 'C:/UE59Sanctuary/Engine'
$trialBuildLog = (Resolve-Path 'reports/local').Path + '/fall-recovery-build.log'
Push-Location "$engine/Source"
try {
    & "$engine/Binaries/ThirdParty/DotNet/10.0/win-x64/dotnet.exe" "${engine}/Binaries/DotNET/UnrealBuildTool/UnrealBuildTool.dll" UnrealEditor Win64 Development "-Project=$trialProject" "-Plugin=$trialPlugin" '-CompilerVersion=14.50.35741' -NoUBA -NoUBALocal -NoXGE -NoFASTBuild -NoSNDBS -NoUBTMakefiles -NoHotReload -WaitMutex "-Log=$trialBuildLog"
} finally {
    Pop-Location
}
```

Start the disposable Unreal editor with the approved loopback MCP configuration.

```powershell
Start-Process "$engine/Binaries/Win64/UnrealEditor.exe" -ArgumentList @(
    ('"' + $trialProject + '"'), '/Game/GeneratedLocal/Maps/L_BeachPreview',
    '-nullrhi', '-unattended', '-NoSplash', '-NoSound', '-NoLiveCoding',
    '-NoTraceServer', '-UDPMESSAGING_TRANSPORT_ENABLE=0',
    '-ModelContextProtocolPort=8019', '-ModelContextProtocolStartServer'
) -WindowStyle Hidden
```

The installer requires the editor to identify itself as the disposable project. It attaches the component and removes the fall-triggered level reload from the copied pawn's Event Graph. The explicit R reset stays available. Tests start PIE, use synthetic movement, and write frame samples in the disposable project. The test platforms and relocated PlayerStarts are temporary and the test restores the editor scene without saving it.

```powershell
.venv/Scripts/python.exe scripts/fall_recovery_trial.py install
.venv/Scripts/python.exe scripts/fall_recovery_trial.py test
```

Choose a fresh `--report RecoveryQA_<name>` to repeat a test and `--case` to select individual cases. NullRHI movement tests do not establish Shipping behavior, physical input, rendering, or performance.

## Test outside PIE

The development-only `-SanctuaryRecoverySmokeTest` flag runs the known west-coast fall using native input and reports PASS or FAIL to the log before exiting. Run a separate game process from the source engine with `UnrealEditor.exe <trial .uproject> /Game/GeneratedLocal/Maps/L_BeachPreview -game -nullrhi -unattended -NoTraceServer -UDPMESSAGING_TRANSPORT_ENABLE=0 -SanctuaryRecoverySmokeTest`. This tests the same-world recovery outside PIE.

To verify a cooked Windows executable, build the `Sanctuary Win64 Development` target using the same compiler and local executor options above. Run `./scripts/package-fall-recovery-trial.ps1 -TrialName FallRecoveryTrialV2` (or use the matching staged trial name). Run the packaged executable with `-nullrhi -unattended -NoTraceServer -UDPMESSAGING_TRANSPORT_ENABLE=0 -SanctuaryRecoverySmokeTest`. The smoke driver is excluded from Shipping and Test configurations.

## Run the M01 packaged beach traverse

The optional native traverse follows the certified dry route in the saved daytime map for at least 181 seconds of wall and game time. It records each tick's position, ground contact, clearance above the approximate wave envelope, and fall-recovery state. A changed world or pawn fails the test. The runner independently checks the sampled path against the route's certified capsule corridor.

Use the isolated `FallRecoveryTrialV2` copy with this plugin staged and the M01 route audit already passed. The audit inputs are listed in `pipeline/audit_m01_beach_traverse.py`. Build the `Sanctuary Win64 Development` target and use a fresh archive at `.local/package-FallRecoveryTrialV2-Traverse`.

```powershell
$engine = 'C:/UE59Sanctuary/Engine'
$trialProject = (Resolve-Path '.local/FallRecoveryTrialV2/Sanctuary.uproject').Path
$trialArchive = Join-Path (Get-Location).Path '.local/package-FallRecoveryTrialV2-Traverse'
if (Test-Path -LiteralPath $trialArchive) { throw 'Use a fresh traverse archive.' }
& "$engine/Build/BatchFiles/RunUAT.bat" BuildCookRun "-project=$trialProject" -noP4 -platform=Win64 -clientconfig=Development -skipbuild -cook -stage -pak -archive "-archivedirectory=$trialArchive" "-unrealexe=$engine/Binaries/Win64/UnrealEditor-Cmd.exe" '-AdditionalCookerOptions=-NoTraceServer -UDPMESSAGING_TRANSPORT_ENABLE=0 -SkipZenStore' -utf8output -unattended
if ($LASTEXITCODE -ne 0) { throw 'Traverse packaging failed.' }
Copy-Item -LiteralPath 'docs/PROTOTYPE-CREDITS.md' -Destination "$trialArchive/Windows/Sanctuary/Binaries/Win64/CREDITS.md"
.venv/Scripts/python.exe scripts/check_m01_packaged_beach_traverse.py --run radeon --fall-control
```

Choose a fresh `--run` label to repeat the test. The runner starts the standalone Development game using the D3D12 renderer at a requested 1920×1080 and saves logs, frame samples and an audit summary under `reports/local`. Use `--null-rhi` for a movement-only control. This test uses synthetic movement and starts muted through `-NoSound`. Physical input, audible playback, visual review and gameplay performance require their own checks.

## Capture ground-level M01 visuals

Build the isolated Development game with the visual audit source staged and cook a separate `.local/package-FallRecoveryTrialV2-Visual` archive using the commands above with the changed archive name. Include the prototype credits as above, and retain `reports/local/m01-packaged-beach-traverse-radeon` from the verified daytime traverse. If the two trials share a staging project, restore the earlier executable and sources after archiving the visual package to preserve the earlier walk check.

```powershell
.venv/Scripts/python.exe scripts/capture_m01_packaged_beach_views.py --run radeon-day
```

The capture runner puts the normal first-person pawn at sampled points from the verified walk and checks the grounded view, compass heading and screenshot size. It saves the original Radeon D3D12 screenshots and camera readings in a new directory under `reports/local`. The repeated south-bend view samples two moments at the same camera. It does not establish continuous wave behavior. Use a fresh `--run` label to repeat the capture. The screenshots only contain the rendered prototype, whose terrain and material provenance is listed in the prototype credits.
