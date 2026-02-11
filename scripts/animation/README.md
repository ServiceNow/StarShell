# Trajectory Animation

Animated version of Figure 1 from "Terminal Agents Suffice for Enterprise Automation", showing the execution traces of MCP, Web, and Terminal agents ordering an iPad Pro.

## Files

- `trajectory_animation.html` — Self-contained HTML/SVG animation (open in browser to preview)
- `record_animation.py` — Script to record the animation as MP4
- `figure_header.png` — Paper title/authors screenshot (used by the HTML)
- `figure_caption.png` — Figure caption screenshot (used by the HTML)

## Prerequisites

```bash
pip install playwright
python -m playwright install chromium
```

Also requires `ffmpeg` installed (e.g. `brew install ffmpeg`).

## Generate MP4

```bash
cd animation
python record_animation.py
```

This produces `trajectory_animation.mp4` (1200x1200, ~12s, H.264).

## Configuration

Edit `record_animation.py` to adjust:

- `FPS` — Frame rate (default: 30)
- `ANIMATION_S` — Animation duration in seconds (default: 10)
- `HOLD_S` — Hold time at end showing complete figure (default: 2)
- `WIDTH` — Output width in pixels (default: 1200)

Edit the `timeline` array in `trajectory_animation.html` to adjust when each step appears (values in milliseconds).
