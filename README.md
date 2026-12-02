# CyStream

[![Cynthia](https://img.shields.io/github/v/release/serenagrace/cynthia?label=Cynthia)](https://github.com/serenagrace/cynthia)
[![Tests](https://github.com/serenagrace/cystream/actions/workflows/tests.yml/badge.svg)](https://github.com/serenagrace/cystream/actions/workflows/tests.yml)

Local MJPEG and WebRTC capture streaming for Cynthia. CyCapture is required;
CyAPI, CyCV, and Cynthia Twitch are optional.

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

Install Cynthia with Python 3.11, then list both plugins in `plugins.toml`:

```toml
plugins = ["serenagrace/cycapture", "serenagrace/cystream"]
```

Shorthand requires Cynthia 2.0.3 or later. Merge entries into your existing
`plugins` array. Older hosts require explicitly named `[[plugins]]`
entries with full GitHub URLs.

Cynthia 2.0.4 or later can resolve required plugins from their
`dependency_repositories` metadata. On older hosts, list each required
plugin explicitly as shown above.

Install plugins as the non-root owner of Cynthia's virtual environment and
restart Cynthia. The host listens on localhost only when a plugin registers
routes. Set `web.port` or `web.plugins.cystream.port` in `config.yaml` to
change its default port 8000. `/video_feed` serves the viewer; optional SSIM
requires both CyAPI and CyCV.

## Development

Install the Python 3.11 development dependencies, then run
`env/bin/pre-commit install --install-hooks` to enable formatting checks on
commits and pushes. Activate `env` before running `bin/black.sh` to format the
project.

Licensed under GPL-3.0-or-later; see [LICENSE](LICENSE).
