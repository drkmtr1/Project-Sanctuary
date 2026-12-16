# M01 Trade Clouds Shipping candidate

From PowerShell on the EVO-2, launch the local 1920×1080 game window with this command. The full path works from any folder.

```powershell
& 'C:\Users\Will\Projects\Project-Sanctuary\scripts\launch-m01-trade-clouds.ps1'
```

Add `-Morning` for early-morning lighting. The game package is at `.local/package-TradeCloudShipping-candidate/Windows/Sanctuary.exe`. The launcher keeps daylight and morning settings under `.local/TradeCloudShipping-user` and preserves existing preferences.

Use **WASD** to walk, the **mouse** to look and **Space** to jump. The arrow keys are also assigned to keyboard look, so use WASD for movement. On Chrome Remote Desktop, **Relative mouse mode** in the remote session sidebar can help with mouse look. Escape releases that mode. [Chrome Remote Desktop guidance for a game client](https://github.com/googleforgames/global-multiplayer-demo/blob/main/README.md#running-the-launcher).

Keep the upper-left local grid readout in screenshots so the east and north coordinates and view heading are readable. This version adds an illustrative shallow trade-wind cloud layer. Morning views can show a stronger sun reflection. The pale band at the base of the mainland ridge remains visible.

Both lighting presets rendered in the exact local Shipping executable. The three-minute automated walk used the separate Development package with matching cooked world assets. Physical controls, audible surf, displayed frame rate, and operation with the network disconnected still require direct testing. This package is for local review.
