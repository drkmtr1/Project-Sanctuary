# M01 Northwest Shore Shipping candidate

On the EVO-2, run the candidate launcher from PowerShell. It opens a 1920×1080 game window. The full path works from any folder.

```powershell
& 'C:\Users\Will\Projects\Project-Sanctuary\scripts\launch-m01-northwest-shore.ps1'
```

Add `-Morning` for the early-morning preset. Each preset has its own settings directory under `.local/NWShoreShipping-user`. The launcher uses the local archive in `.local/package-NWShoreShipping-release/Windows`.

For looking around through Chrome Remote Desktop, enable **Relative mouse mode** in the sidebar on the device viewing the remote session. Escape releases relative mouse mode. [Google’s Chrome Remote Desktop guidance for a game client](https://github.com/googleforgames/global-multiplayer-demo/blob/main/README.md#running-the-launcher)

The input assets configure WASD for movement, mouse look and Space to jump. The arrow keys also appear in both the movement and keyboard-look mappings, so use WASD and the mouse for review. Physical controls, audible surf and operation with the network adapter disconnected remain unverified.

Keep the top-left overlay in shoreline screenshots. It shows local east and north offsets in meters and the camera’s grid heading in degrees.
