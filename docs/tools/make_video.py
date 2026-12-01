"""Usage: python make_video.py [voice] [output folder]. Needs edge-tts, imageio-ffmpeg, Pillow.

Short cinematic teaser for ChapterLab: neural voice (edge-tts), real screenshots, ffmpeg."""
import asyncio
import json
import subprocess
import sys
from pathlib import Path

import edge_tts
import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFilter, ImageFont

VOICE = sys.argv[1] if len(sys.argv) > 1 else "en-US-AndrewMultilingualNeural"
HERE = Path(sys.argv[2]) if len(sys.argv) > 2 else Path.cwd()  # output folder
WORK = HERE / "work"
WORK.mkdir(exist_ok=True)
SCREENS = Path(__file__).resolve().parents[1] / "screens"
FF = imageio_ffmpeg.get_ffmpeg_exe()
W, H, FPS = 1920, 1080, 30
NAVY, LIME, WHITE, SOFT = (22, 44, 55), (216, 233, 170), (255, 255, 255), (184, 200, 197)
SERIF = "C:/Windows/Fonts/georgiab.ttf"
SANS = "C:/Windows/Fonts/segoeui.ttf"

SCENES = [
    ("card", ["200 pages.", "One exam."], "Every student knows the feeling."),
    ("card", ["No way to check", "what you understood."], "A long reading, an exam on Friday, and no real way to check what you actually understood."),
    ("card", ["Can you trust", "the answer key?"], "AI can write practice questions in seconds. But some of its answers are not in your reading at all."),
    ("title", ["One rule."], "ChapterLab starts from one rule."),
    ("shot", "desktop-light-09-pack-review.png", "Every question must cite the paragraph it came from, and quote it, word for word."),
    ("card", ["No citation.", "No question."], "If the quote is not in your reading, the question never reaches you."),
    ("shot", "desktop-light-04-lesson-new-files.png", "Bring your notes, PDFs, Word files, even scanned pages."),
    ("shot", "desktop-light-11-feedback.png", "Practise with feedback that opens the exact passage."),
    ("shot", "desktop-dark-16-practice-hub.png", "Retry what you missed. Review it before you forget."),
    ("shot", "desktop-dark-17-exam.png", "Then sit the timed exam."),
    ("card", ["Your readings.", "Your questions.", "Every answer checkable."], "Your readings. Your questions. Every answer checkable."),
    ("logo", ["ChapterLab"], "ChapterLab."),
]


def font(path, size):
    return ImageFont.truetype(path, size)


def card(lines, big=96, color=WHITE):
    im = Image.new("RGB", (W, H), NAVY)
    d = ImageDraw.Draw(im)
    f = font(SERIF, big)
    heights = [d.textbbox((0, 0), t, font=f)[3] for t in lines]
    y = (H - sum(heights) - 30 * (len(lines) - 1)) // 2
    for i, t in enumerate(lines):
        w = d.textbbox((0, 0), t, font=f)[2]
        d.text(((W - w) // 2, y), t, font=f, fill=LIME if (i == len(lines) - 1 and len(lines) > 1) else color)
        y += heights[i] + 30
    return im


def logo():
    im = card(["ChapterLab"], big=150)
    d = ImageDraw.Draw(im)
    f = font(SANS, 40)
    t = "chapterlab.posinventory.space"
    w = d.textbbox((0, 0), t, font=f)[2]
    d.text(((W - w) // 2, H // 2 + 130), t, font=f, fill=SOFT)
    return im


def shot(name):
    src = Image.open(SCREENS / name).convert("RGB")
    sw = src.width
    crop = src.crop((0, 0, sw, min(src.height, int(sw * 9 / 16))))
    bg = crop.resize((W, H)).filter(ImageFilter.GaussianBlur(40))
    bg = Image.blend(bg, Image.new("RGB", (W, H), NAVY), 0.6)
    fg = crop.resize((int(W * 0.8), int(W * 0.8 * crop.height / crop.width)))
    shadow = Image.new("RGBA", (fg.width + 80, fg.height + 80), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle((40, 50, fg.width + 40, fg.height + 50), 24, fill=(0, 0, 0, 140))
    shadow = shadow.filter(ImageFilter.GaussianBlur(24))
    x, y = (W - fg.width) // 2, (H - fg.height) // 2
    bg.paste(shadow, (x - 40, y - 40), shadow)
    mask = Image.new("L", fg.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, *fg.size), 18, fill=255)
    bg.paste(fg, (x, y), mask)
    return bg


async def speak(text, out):
    for attempt in range(4):
        try:
            await edge_tts.Communicate(text, VOICE, rate="-8%").save(str(out))
            return
        except Exception:
            await asyncio.sleep(3 + attempt * 3)
    raise RuntimeError("voice service failed for: " + text[:40])


def duration(path):
    r = subprocess.run([FF, "-i", str(path)], capture_output=True, text=True)
    for line in r.stderr.splitlines():
        if "Duration:" in line:
            h, m, s = line.split("Duration:")[1].split(",")[0].strip().split(":")
            return int(h) * 3600 + int(m) * 60 + float(s)
    raise RuntimeError(path)


def run(args):
    subprocess.run([FF, "-hide_banner", "-loglevel", "error", "-y", *args], check=True)


clips, audios = [], []
for i, (kind, data, line) in enumerate(SCENES):
    img = WORK / f"s{i:02d}.png"
    {"card": lambda: card(data), "title": lambda: card(data, big=150, color=LIME), "logo": logo, "shot": lambda: shot(data)}[kind]().save(img)
    mp3 = WORK / f"a{i:02d}_{VOICE}.mp3"
    if not mp3.exists() or mp3.stat().st_size == 0:
        asyncio.run(speak(line, mp3))
    dur = duration(mp3) + (1.6 if kind == "logo" else 0.9)
    frames = int(dur * FPS)
    clip = WORK / f"c{i:02d}.mp4"
    zoom = "min(zoom+0.0006,1.08)" if kind == "shot" else "min(zoom+0.0003,1.04)"
    vf = (
        f"scale={W*2}:{H*2},zoompan=z='{zoom}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={W}x{H}:fps={FPS},"
        f"fade=t=in:st=0:d=0.5,fade=t=out:st={dur-0.5:.2f}:d=0.5,format=yuv420p"
    )
    run(["-loop", "1", "-i", str(img), "-vf", vf, "-t", f"{dur:.2f}", "-r", str(FPS), "-c:v", "libx264", "-preset", "medium", "-crf", "20", str(clip)])
    # pad narration with silence to the clip length
    wav = WORK / f"a{i:02d}.wav"
    run(["-i", str(mp3), "-af", f"adelay=250|250,apad", "-t", f"{dur:.2f}", "-ar", "48000", "-ac", "2", str(wav)])
    clips.append(clip)
    audios.append(wav)
    print(i, kind, f"{dur:.1f}s")

(WORK / "v.txt").write_text("".join(f"file '{c.as_posix()}'\n" for c in clips))
(WORK / "a.txt").write_text("".join(f"file '{a.as_posix()}'\n" for a in audios))
run(["-f", "concat", "-safe", "0", "-i", str(WORK / "v.txt"), "-c", "copy", str(WORK / "video.mp4")])
run(["-f", "concat", "-safe", "0", "-i", str(WORK / "a.txt"), str(WORK / "voice.wav")])
total = duration(WORK / "voice.wav")

# soft ambient pad: a low chord with slow swell, generated so no music licence is involved
pad = (
    "aevalsrc='0.05*sin(2*PI*110*t)+0.035*sin(2*PI*164.81*t)+0.03*sin(2*PI*220*t)+0.02*sin(2*PI*277.18*t)"
    f"|0.05*sin(2*PI*110.4*t)+0.035*sin(2*PI*165.2*t)+0.03*sin(2*PI*220.6*t)+0.02*sin(2*PI*329.63*t)':s=48000:d={total:.2f}"
)
run(["-f", "lavfi", "-i", pad, "-af", f"lowpass=f=900,tremolo=f=0.15:d=0.4,afade=t=in:d=3,afade=t=out:st={total-3:.2f}:d=3,volume=0.9", str(WORK / "pad.wav")])
run(["-i", str(WORK / "voice.wav"), "-i", str(WORK / "pad.wav"), "-filter_complex", "[0:a]volume=1.0[v];[1:a]volume=0.55[m];[v][m]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95", str(WORK / "mix.wav")])
out = HERE / f"ChapterLab_Cinematic_{VOICE.split('-')[2].replace('MultilingualNeural','').replace('Neural','')}.mp4"
run(["-i", str(WORK / "video.mp4"), "-i", str(WORK / "mix.wav"), "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(out)])
print("wrote", out, f"{total:.1f}s")
