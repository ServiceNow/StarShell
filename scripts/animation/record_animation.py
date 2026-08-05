"""Record the trajectory animation HTML as MP4 using Playwright + ffmpeg.
Uses clock.install() to freeze time and advance it manually per frame."""
import subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright

OUTPUT_DIR = Path(__file__).parent / "frames"
HTML_PATH = Path(__file__).parent / "trajectory_animation.html"
MP4_PATH = Path(__file__).parent / "trajectory_animation.mp4"

FPS = 30
ANIMATION_S = 10.0
HOLD_S = 2.0
WIDTH = 1200
FRAME_MS = 1000 / FPS  # ~33.3ms per frame


def capture_frames():
    OUTPUT_DIR.mkdir(exist_ok=True)
    for f in OUTPUT_DIR.glob("*.png"):
        f.unlink()

    total_duration = ANIMATION_S + HOLD_S
    total_frames = int(FPS * total_duration)

    with sync_playwright() as p:
        browser = p.chromium.launch()
        context = browser.new_context(viewport={"width": WIDTH, "height": 2000})

        # Install fake timers BEFORE page loads so setTimeout is controlled
        context.clock.install(time=0)

        page = context.new_page()
        page.goto(f"file://{HTML_PATH.resolve()}")

        # Advance time a bit for page to initialize
        context.clock.run_for(100)

        # Measure page height
        actual_height = page.evaluate('document.body.scrollHeight')
        actual_height += actual_height % 2
        print(f"Page height: {actual_height}px")
        page.set_viewport_size({"width": WIDTH, "height": actual_height})

        print(f"Capturing {total_frames} frames at {FPS} fps ({total_duration}s)...")

        for i in range(total_frames):
            frame_path = OUTPUT_DIR / f"frame_{i:05d}.png"
            page.screenshot(path=str(frame_path))
            # Advance browser time by exactly one frame
            context.clock.run_for(int(FRAME_MS))

            if (i + 1) % FPS == 0:
                print(f"  {(i+1)//FPS}s / {total_duration:.0f}s")

        browser.close()

    print(f"Captured {total_frames} frames")

    # Pad to 1:1 aspect ratio with white bars
    cmd = [
        "ffmpeg", "-y",
        "-framerate", str(FPS),
        "-i", str(OUTPUT_DIR / "frame_%05d.png"),
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-crf", "18",
        "-preset", "slow",
        "-vf", f"pad={WIDTH}:{WIDTH}:0:({WIDTH}-ih)/2:white",
        str(MP4_PATH),
    ]
    print("Encoding MP4...")
    subprocess.run(cmd, check=True)
    print(f"Done! Output: {MP4_PATH}")

    for f in OUTPUT_DIR.glob("*.png"):
        f.unlink()
    OUTPUT_DIR.rmdir()


if __name__ == "__main__":
    capture_frames()
