# CyStream

[![Cynthia](https://img.shields.io/github/v/release/serenagrace/cynthia?label=Cynthia)](https://github.com/serenagrace/cynthia)
[![Tests](https://github.com/serenagrace/cystream/actions/workflows/tests.yml/badge.svg)](https://github.com/serenagrace/cystream/actions/workflows/tests.yml)

Local MJPEG and WebRTC capture streaming for Cynthia. CyCapture and CyAPI are
required; CyCV, CyNX, and Cynthia Twitch are optional.

## Installation

Install FFmpeg:

```bash
# Debian / Ubuntu
sudo apt install ffmpeg

# Arch Linux
sudo pacman -S ffmpeg
```

WebRTC additionally needs an NVIDIA GPU and driver and FFmpeg with
`h264_nvenc`. Download the matching Linux archive from
[MediaMTX releases](https://github.com/bluenviron/mediamtx/releases), extract
it, and install the executable:

```bash
sudo install -m 755 mediamtx /usr/local/bin/mediamtx
mediamtx --version
```

MediaMTX is optional; without it the viewer falls back to MJPEG. Cynthia
starts MediaMTX itself, so do not start a separate service. See
[CyCapture](https://github.com/serenagrace/cycapture) for capture dependencies.

Install Cynthia 2.1 or later with Python 3.11, then list CyStream in `plugins.toml`:

```toml
plugins = ["serenagrace/cystream"]
```

Merge entries into your existing `plugins` array. Cynthia resolves CyCapture
and CyAPI from the declared dependencies.

Install plugins as the non-root owner of Cynthia's virtual environment and
restart Cynthia. Configure shared listener ports in `cyapi.ports`; see the
[CyAPI README](https://github.com/serenagrace/cyapi). `/video_feed` serves the
viewer, and the proxy must allow the desired `/api/` routes. Optional SSIM and
controller features require their respective plugins. The localhost-only
MediaMTX WebRTC signaling port remains separately configurable.

## Development

Install the Python 3.11 development dependencies, then run
`env/bin/pre-commit install --install-hooks` to enable formatting checks on
commits and pushes. Activate `env` before running `bin/black.sh` to format the
project. The full viewer integration test also needs Chromium or Google Chrome.

Licensed under GPL-3.0-or-later; see [LICENSE](LICENSE).
