"""
Собирает рекламный ролик: открывает promo.html в Edge, снимает каждый кадр
и склеивает их с музыкой в MP4 (1080×1920, 30 кадров/сек — для Reels, Stories, TikTok).

Запуск:            py promo/render.py
Только кадры:      py promo/render.py --stills 1.5,9.7,16.5   (для проверки)
"""
import subprocess
import sys
from pathlib import Path

import imageio_ffmpeg
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).parent
FPS = 30
DURATION = 30.0


def open_page(p):
    browser = p.chromium.launch(channel="msedge")
    page = browser.new_page(viewport={"width": 1080, "height": 1920})
    page.add_init_script("window.__RENDER = true")
    page.goto((ROOT / "promo.html").as_uri())
    page.wait_for_function("window.ready === true", timeout=60000)
    return browser, page


def stills(times):
    out = ROOT / "stills"
    out.mkdir(exist_ok=True)
    with sync_playwright() as p:
        browser, page = open_page(p)
        for t in times:
            page.evaluate(f"seek({t})")
            page.screenshot(path=out / f"t{t:05.2f}.png")
        browser.close()
    print("Кадры сохранены в", out)


def video():
    out = ROOT / "moika_promo_bez_golosa.mp4"  # голос добавляет voice.py
    cmd = [
        imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error",
        "-f", "image2pipe", "-framerate", str(FPS), "-i", "-",
        "-i", str(ROOT / "music.wav"),
        # кадры JPEG в полном диапазоне -> обычный ТВ-диапазон (иначе в Instagram цвета блёклые)
        "-vf", "scale=in_range=full:out_range=tv,format=yuv420p", "-color_range", "tv",
        "-c:v", "libx264", "-preset", "slow", "-crf", "17",
        "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart",
        str(out),
    ]
    ffmpeg = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    total = int(DURATION * FPS)
    with sync_playwright() as p:
        browser, page = open_page(p)
        for i in range(total):
            page.evaluate(f"seek({i / FPS})")
            ffmpeg.stdin.write(page.screenshot(type="jpeg", quality=96))
            if i % 90 == 0:
                print(f"кадр {i}/{total}", flush=True)
        browser.close()
    ffmpeg.stdin.close()
    ffmpeg.wait()
    print("Готово:", out)


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--stills":
        stills([float(x) for x in sys.argv[2].split(",")])
    else:
        video()
