# CyStream

[![Cynthia](https://img.shields.io/github/v/release/serenagrace/cynthia?label=Cynthia)](https://github.com/serenagrace/cynthia)
[![Tests](https://github.com/serenagrace/cystream/actions/workflows/tests.yml/badge.svg)](https://github.com/serenagrace/cystream/actions/workflows/tests.yml)

Local MJPEG and WebRTC capture streaming for Cynthia. CyCapture is required;
CyAPI, CyCV, and Cynthia Twitch are optional.

## Installation

Install a Cynthia build with the shared plugin web host, then list both
plugins in `plugins.toml`:

```toml
[[plugins]]
name = "cycapture"
repository = "https://github.com/serenagrace/cycapture.git"

[[plugins]]
name = "cystream"
repository = "https://github.com/serenagrace/cystream.git"
```

Install plugins as the non-root owner of Cynthia's virtual environment and
restart Cynthia. The host listens on localhost only when a plugin registers
routes. Set `web.port` or `web.plugins.cystream.port` in `config.yaml` to
change its default port 8000. `/video_feed` serves the viewer; optional SSIM
requires both CyAPI and CyCV.

Python 3.11 and FFmpeg are required. MediaMTX is optional; when unavailable,
the video page falls back to MJPEG. For development, install `.[dev]`, run
`pre-commit install`, and run `python -m pytest`.

To bump the package version, run `python bin/bump_version.py patch` (or
`minor`, `major`, or an explicit `X.Y.Z`); add `--dry-run` to preview it.

Licensed under GPL-3.0-or-later; see [LICENSE](LICENSE).
