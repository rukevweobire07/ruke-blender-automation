# Changelog

Engineering journal, newest first. Each entry is added in the same commit as its
change, so find the hash with `git log -- CHANGELOG.md`.

## 2026-12-18: Reject odd dimensions before building the scene

- **Problem:** An odd width or height failed only at the render step, after the scene
  was built, with `width not divisible by 2`.
- **Change:** `Config` raises `ValueError` for odd sizes, naming the H.264 requirement
  and a size that works. `run` writes it to `renders/<name>_error.txt`.
- **Files:** `ruke_blender/template.py`, `tests/test_config.py`, `README.md`.
- **Tests:** 15 unit tests pass, 3 of them new. No Blender run was needed.

## 2026-12-18: Reject invalid scene options before rendering

- **Problem:** Zero, negative or non-finite sizes, fps and durations were accepted.
  Malformed options stopped the script without writing `renders/<name>_error.txt`,
  the file `render.ps1` waits for.
- **Change:** `Config` raises `ValueError` unless width, height, fps and seconds are
  positive and finite. `parse_config` raises `ValueError` for malformed options, and
  `run` writes every option error to the report.
- **Files:** `ruke_blender/template.py`, `tests/test_config.py`, `README.md`.
- **Tests:** 12 fast unit tests with `bpy` stubbed. In Blender 4.5 LTS, `--fps 0` is
  reported without rendering, and a valid 100x56 single-frame render still passes.
