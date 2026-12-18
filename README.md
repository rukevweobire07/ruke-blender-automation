# ruke-blender-automation

Procedural 3D animation with the Blender Python API. Scenes are plain Python
scripts: they build geometry, materials, lights, 3D text and camera moves, save a
`.blend` project and render an H.264 MP4 with Eevee.

Defaults suit an integrated GPU (tested on Intel UHD 620, 16 GB RAM):
640×360, 24 fps, Eevee without raytracing, one shadowed light, low-poly meshes.

## Requirements

- Windows 10/11
- Blender 4.5 LTS, Microsoft Store version (see [docs/windows-setup.md](docs/windows-setup.md) for why)
- FFmpeg on PATH (`ffprobe`/`ffmpeg`), used only to validate renders. Blender has its own encoder.

## Quick start

```powershell
# Smoke test: Blender starts, Eevee renders, MP4 export works (about 1.5 min on UHD 620)
.\scripts\render.ps1 tests\spin_cube.py

# Sample technology explainer, 6 s (about 4.5 min on UHD 620)
.\scripts\render.ps1 scenes\tech_explainer.py

# Faster draft, 4 s
.\scripts\render.ps1 scenes\tech_explainer.py -SceneArgs --quality,draft,--seconds,4
```

`render.ps1` starts Blender in the background, waits for the script's report,
then checks the MP4's frame count and duration and decodes it fully. It ends with `PASS` or `FAIL`.

## Scene options

Passed after `--` to Blender, or through `-SceneArgs` in `render.ps1`:

| Option | Default | Notes |
|---|---|---|
| `--name` | script name | Output file names |
| `--width` / `--height` | 640 / 360 | |
| `--fps` | 24 | |
| `--seconds` | 6 | Scene timing is written in fractions of the duration, so it rescales |
| `--quality` | `preview` | `draft` (8 samples), `preview` (16), `final` (64) |

Width, height, fps and seconds must be greater than zero, and width and height must be
even (an H.264 requirement). A bad option stops the run before anything renders, and the
reason is written to `renders/<name>_error.txt`.

## Outputs

All generated, all gitignored:

| Path | Content |
|---|---|
| `renders/<name>.mp4` | Rendered video |
| `renders/<name>_result.txt` | Blender version, GPU, frames, render time |
| `renders/<name>_error.txt` | Python traceback, only when a run fails |
| `projects/<name>.blend` | Saved Blender project, to open in the Blender UI |

## Layout

```
ruke_blender/template.py   helper library: config, scene setup, materials, objects,
                           3D text, camera, lights, animation, .blend save, MP4 render
scenes/                    one script per scene
tests/spin_cube.py         standalone smoke test (does not use the library)
tests/test_config.py       fast option and timing tests, no Blender needed:
                           python -m unittest discover tests
scripts/render.ps1         render, wait and validate
docs/windows-setup.md      install notes and known Windows issues
```

## Make a new scene

Copy `scenes/tech_explainer.py` to `scenes/<your_scene>.py`, replace the body of
`build(cfg)` and change the name in `run(build, "<your_scene>")`.

Helpers in `ruke_blender.template`:

- **Objects:** `add_box`, `add_sphere`, `add_cylinder`, `add_plane`, `add_link` (a cylinder between two points)
- **Text:** `add_text` (`face=camera` keeps a label turned toward the camera)
- **Materials:** `make_material` (with optional emission), `apply_material`
- **Lights and camera:** `set_world`, `add_sun`, `add_fill`, `add_camera` (aims at a target empty)
- **Animation:** `animate(obj, prop, [(frame, value), ...])`, `pop_in`, `spin`, `travel`
- **Timing:** `cfg.frame_at(0.5)` gives the frame halfway through the scene

## Performance (Intel UHD 620, 640×360, preview quality)

| Render | Frames | Time | Per frame |
|---|---|---|---|
| `tests/spin_cube.py` | 48 | ~94 s | ~1.95 s |
| `scenes/tech_explainer.py` | 144 | ~263 s | ~1.83 s |

## License

MIT, see [LICENSE](LICENSE).
