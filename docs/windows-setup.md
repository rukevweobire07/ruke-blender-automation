# Windows setup

## Install Blender 4.5 LTS from the Microsoft Store

Use the Store package **Blender 4.5 LTS** (`BlenderFoundation.Blender4.5LTS`).

### Why not the portable ZIP

On machines with **Smart App Control** turned on (Windows Security → App & browser
control), the portable ZIP from blender.org does not start. `blender.exe` is signed,
but most bundled DLLs are not, including `cycles_kernel_oneapi_aot.dll` and Blender's
own Python (`python311.dll`). Windows stops the process with exit code
`0xC0E90002`, prints nothing, and logs this in
*Event Viewer → Applications and Services Logs → Microsoft → Windows → CodeIntegrity → Operational* (event 3077):

> blender.exe attempted to load … cycles_kernel_oneapi_aot.dll that did not meet the Enterprise signing level requirements

You cannot delete the blocked DLL: `blender.exe` needs it to start (it then fails with "DLL not found").
The Store package runs normally with Smart App Control on.

## Running the Store version from scripts

- Start it through the app alias `%LOCALAPPDATA%\Microsoft\WindowsApps\blender-launcher.exe`.
  Starting `blender.exe` by its full path under `C:\Program Files\WindowsApps\…` fails with **"Access is denied"**.
- The launcher **drops console output** (stdout/stderr). Scripts therefore write their
  results to `renders/<name>_result.txt` and failures to `renders/<name>_error.txt`.
  `scripts/render.ps1` waits for those files.
- The launcher returns before Blender finishes. `render.ps1` waits for the report
  and watches only the Blender process running your script, never other open Blender windows.
- To use another Blender build, set `BLENDER_EXE` or pass `-Blender <path>` to `render.ps1`.

## FFmpeg

Needed only for validation in `render.ps1` (Blender renders the MP4 itself).
Any build with `ffmpeg` and `ffprobe` on PATH works, for example `winget install Gyan.FFmpeg.Essentials`.
Without it, `render.ps1` renders and skips validation with a warning.

## Integrated GPU (Intel UHD 620) notes

- Eevee runs on OpenGL 4.6 and is stable for these scenes: no crashes or driver resets in testing.
- Cycles has no GPU backend here (no CUDA, OptiX or HIP), so it renders on the CPU only: avoid it for animation.
- Keep it light: one shadowed sun, shadowless fill lights, low-poly primitives, raytracing off.
- Measured: about 1.8–2 s per frame at 640×360 with 16 samples. Higher resolutions or the
  `final` preset (64 samples) take several times longer.
- Eevee 4.2+ has no bloom setting. Emission materials glow without a halo.
