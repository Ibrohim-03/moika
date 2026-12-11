"""
Озвучка ролика: нейросетевой голос (edge-tts, бесплатно) + музыка, которая
сама становится тише под голосом. Результат — moika_promo.mp4.

Сначала соберите видео без голоса:  py promo/render.py
Потом:                              py promo/voice.py
Женский голос:                      py promo/voice.py ru-RU-SvetlanaNeural
"""
import asyncio
import re
import subprocess
import sys
from pathlib import Path

import edge_tts
import imageio_ffmpeg

ROOT = Path(__file__).parent
FF = imageio_ffmpeg.get_ffmpeg_exe()
VOICE = sys.argv[1] if len(sys.argv) > 1 else "ru-RU-DmitryNeural"

# (начало, конец сцены в секундах, текст) — совпадает со сценами в promo.html
# Без длинного тире «—»: с ним сервис голоса не отвечает
LINES = [
    (0.2, 3.3, "Всё ещё считаете мойщиков в тетрадке?"),
    (4.55, 7.2, "Мойка Учёт, тетрадка в телефоне!"),
    (7.4, 11.0, "Мойщик, услуга, готово! Всего два клика."),
    (11.2, 14.4, "Никаких споров, мойщик видит свой заработок."),
    (14.75, 19.3, "Закрыли день, и сайт сам посчитал, кому сколько."),
    (19.6, 24.3, "Отчёты, авансы, расходы. Хозяин видит всё из дома."),
    (24.6, 29.7, "Два месяца бесплатно! Напишите нам, подключим и всё настроим сами."),
]


def duration(path: Path) -> float:
    out = subprocess.run([FF, "-i", str(path)], capture_output=True, text=True).stderr
    h, m, s = re.search(r"Duration: (\d+):(\d+):([\d.]+)", out).groups()
    return int(h) * 3600 + int(m) * 60 + float(s)


async def make_lines():
    folder = ROOT / "voice"
    folder.mkdir(exist_ok=True)
    files = []
    for i, (_, _, text) in enumerate(LINES):
        path = folder / f"line{i}.mp3"
        # edge-tts иногда «ломается» на конкретном звуке — пробуем чуть другую скорость/тон
        tries = [(r, p) for p in ("+0Hz", "+2Hz", "-2Hz") for r in ("+18%", "+17%", "+19%", "+16%", "+20%", "+21%")]
        for rate, pitch in tries:
            try:
                await edge_tts.Communicate(text, VOICE, rate=rate, pitch=pitch).save(str(path))
                break
            except edge_tts.exceptions.NoAudioReceived:
                await asyncio.sleep(0.5)
        else:
            raise RuntimeError(f"Не получилось озвучить: {text}")
        files.append(path)
    return files


def main():
    files = asyncio.run(make_lines())

    inputs = ["-i", str(ROOT / "music.wav")]
    chains, labels = [], []
    for i, ((start, end, text), path) in enumerate(zip(LINES, files), start=1):
        inputs += ["-i", str(path)]
        d = duration(path)
        tempo = min(1.3, max(1.0, d / (end - start)))  # не влезает — чуть ускоряем
        if d / tempo > end - start + 0.05:
            print(f"! Реплика длиннее сцены: «{text}» ({d:.1f} c)")
        ms = int(start * 1000)
        chains.append(
            f"[{i}:a]atempo={tempo:.3f},highpass=f=90,acompressor=threshold=0.12:ratio=3:attack=5:release=120,"
            f"aresample=44100,adelay={ms}|{ms}[v{i}]"
        )
        labels.append(f"[v{i}]")
        print(f"{start:5.1f}s  {d / tempo:4.1f}s  {text}")

    graph = ";".join(chains) + ";" + "".join(labels) + (
        f"amix=inputs={len(labels)}:normalize=0,volume=1.8,asplit=2[vo1][vo2];"
        "[0:a]volume=0.85[m];"
        "[m][vo1]sidechaincompress=threshold=0.02:ratio=10:attack=15:release=400[md];"
        # громкость как принято в соцсетях: -14 LUFS
        "[md][vo2]amix=inputs=2:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11,aresample=44100,apad[out]"
    )
    mix = ROOT / "music_voice.wav"
    subprocess.run([FF, "-y", "-loglevel", "error", *inputs, "-filter_complex", graph,
                    "-map", "[out]", "-t", "30", str(mix)], check=True)

    # Видео не пересобираем — только меняем звук
    video = ROOT / "moika_promo_bez_golosa.mp4"
    out = ROOT / "moika_promo.mp4"
    subprocess.run([FF, "-y", "-loglevel", "error", "-i", str(video), "-i", str(mix),
                    "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                    "-shortest", "-movflags", "+faststart", str(out)], check=True)
    print("Готово:", out)


if __name__ == "__main__":
    main()
