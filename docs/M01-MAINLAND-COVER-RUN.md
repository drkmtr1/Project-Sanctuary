# M01 mainland-cover Shipping candidate

Run this from PowerShell on the EVO-2. The full path works from any folder and opens a 1920×1080 game window.

```powershell
& 'C:\Users\Will\Projects\Project-Sanctuary\scripts\launch-m01-mainland-cover.ps1'
```

Add `-Morning` for the early-morning map. The launcher keeps each preset in a separate `.local/MainlandCoverShipping-user` profile and preserves existing preferences. The executable is under `.local/package-MainlandCoverShipping-candidate/Windows`. Your regular Sanctuary preview and the Northwest Shipping launcher remain available at their usual paths.

The input mappings use **WASD** to walk, the **mouse** to look, and **Space** to jump. For mouse look through Chrome Remote Desktop, enable **Relative mouse mode** in the remote session sidebar. Escape releases relative mouse mode. [Chrome Remote Desktop guidance for a game client](https://github.com/googleforgames/global-multiplayer-demo/blob/main/README.md#running-the-launcher)

Keep the top-left overlay visible in screenshots. It shows local east and north offsets in metres and your grid heading in degrees.

Both maps rendered in the Shipping executable during the local 1080p checks. The package includes the softer mainland shading, Popoiʻa material update and the previously validated shoreline and surf assets. The pale ribbon remains visible near the lower mainland ridge. The exact Development content also passed the three-minute automated route. Physical controls, audible surf, displayed frame rate and operation with the network disconnected are still pending direct checks.
