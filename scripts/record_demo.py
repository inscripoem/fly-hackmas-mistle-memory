"""Edit a completed Playwright take into the 74-second Mistle-Memory film."""
import argparse
import json
import math
import random
import subprocess
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H, FPS, SECONDS = 1280, 720, 25, 74
RATE = 48000
DISPATCH, PRINT_START, FEED_FRAMES = 38.84, 39.04, 20
CREAM, GOLD, MINT, RED = "#fff3d4", "#ffd062", "#8be6c5", "#f54548"
INK, DARK = "#051926", "#092534"
DISPLAY, BODY, PIXEL = "lilita-one", "atkinson-hyperlegible", "press-start-2p"


def unit(x):
    return max(0, min(x, 1))


def ease(t, start, seconds):
    u = unit((t - start) / seconds)
    return u * u * (3 - 2 * u)


def mix(a, b, k):
    return a + (b - a) * k


def soundtrack(out):
    """Keep two editable stems. Level each line and leave space for the score."""
    def read(index, channels):
        raw = subprocess.check_output([
            "ffmpeg", "-loglevel", "error", "-i", Path(__file__).with_suffix(".mka"),
            "-map", f"0:a:{index}", "-ar", str(RATE), "-ac", str(channels), "-f", "f32le", "-",
        ])
        return np.frombuffer(raw, "<f4").reshape(-1, channels)[:RATE * SECONDS].copy()

    voice = read(0, 1)[:, 0]
    music = read(1, 2)
    if len(voice) != RATE * SECONDS or len(music) != len(voice):
        raise ValueError("The two audio stems must span the entire film")
    breaks = [0, 4.78, 9.55, 13.37, 16.82, 21.3, 26.3, 29.26, 31.4, 34.04, 37.43,
              39.85, 42.05, 44.96, 49, 52.3, 57.1, 61.5, 65.1, 69, 74]
    times, levels = [], []
    for a, b in zip(breaks, breaks[1:]):
        x = voice[round(a * RATE):round(b * RATE)]
        rms = np.sqrt(np.mean(x.reshape(-1, 480) ** 2, axis=1))
        gain = 0.115 / np.sqrt(np.mean(rms[rms > rms.max() * .07] ** 2))
        times.extend([a + .09, b - .09])
        levels.extend([gain, gain])
    clock = np.arange(len(voice)) / RATE
    voice *= np.interp(clock, times, levels)
    voice = .79 * np.tanh(voice / .79)
    # Leave the interruption and the printer carriage audible over the score.
    levels = [(0, 1.2), (3.9, 1.2), (4.4, .45), (16.7, .45), (17, .8), (18.52, .8),
              (18.86, .45), (28.95, .45), (29.2, .6), (29.42, .09), (31.24, .09),
              (31.55, .44), (38.86, .44), (39.02, .23), (39.85, .23), (40.3, .43),
              (57, .44), (59, 1.1), (61.1, 1.1), (61.6, .44), (68.5, .44),
              (69.1, 1), (72.9, 1.2), (73.8, .6), (74, 0)]
    music *= np.interp(clock, *zip(*levels))[:, None]

    # Short interface sounds, placed on the actual click frames.
    fx = np.zeros_like(music)
    def ping(start, pitch, volume, duration, pan=0):
        t = np.arange(round(duration * RATE)) / RATE
        phase = 2 * np.pi * pitch * t
        signal = np.sin(phase) + .26 * np.sin(2.01 * phase) + .1 * np.sin(4.12 * phase)
        signal *= np.minimum(t * 400, 1) * np.exp(-6 * t / duration) * volume
        offset = round(start * RATE)
        fx[offset:offset + len(t)] += signal[:, None] * [1 - pan, 1 + pan]

    for i in range(20):
        ping(45.56 + i * .07, 290 + i * 19 % 145, .023, .038, .22)
    for click in [17.92, 21.16, 29.08, DISPATCH, 44.96, 48.88]:
        ping(click, 670, .065, .065)
        ping(click + .065, 410, .04, .07)
    for at, pitches in [(21.36, [587, 440]), (29.28, [784, 520]), (39.87, [1318]),
                        (49.12, [740, 988]), (63.08, [494, 740, 988]), (72.77, [587, 880, 1175])]:
        for i, pitch in enumerate(pitches):
            ping(at + i * .105, pitch, .034 if at < 72 else .024, .88, .18 * (i - 1))

    # Four passes of a dot-matrix print head with a short feed click between lines.
    rng = np.random.default_rng(1997)
    for line in range(4):
        start = PRINT_START + line * .2
        t = np.arange(round(RATE * .165)) / RATE
        phase = 2 * np.pi * (142 + 7 * line) * t
        strikes = (.5 + .5 * np.cos(phase)) ** 6
        sound = .028 * np.sin(phase * 3) + strikes * (.047 * rng.normal(size=len(t)) + .07 * np.sin(phase * 11))
        sound *= np.minimum(np.minimum(t, .165 - t) * 230, 1)
        pan = np.linspace(-.4, .4, len(t)) * (-1) ** line
        j = round(start * RATE)
        fx[j:j + len(t)] += np.stack((sound * (1 - pan), sound * (1 + pan)), axis=1)
        ping(start + .167, 246, .064, .045)
    raw = music + fx + voice[:, None]
    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error", "-f", "f32le", "-ar", str(RATE), "-ac", "2",
        "-i", "-", "-af", "highpass=f=65,volume=1.4dB,alimiter=limit=0.78:level=0:latency=1",
        "-c:a", "pcm_s24le", out / "mix.wav",
    ], input=raw.astype("<f4").tobytes(), check=True)


def tile(draw, x, y, size, color):
    x, y = round(x), round(y)
    draw.rectangle((x, y, x + size - 1, y + size - 1), fill=color)


def star(draw, x, y, size, color):
    for dx, dy in [(0, 0), (-1, 0), (1, 0), (0, 1), (0, -1)]:
        tile(draw, x + size * dx, y + size * dy, size, color)


def backdrop():
    # Knit trim, cold sky, several layers of evergreen silhouettes.
    img = Image.new("RGB", (W, H), INK)
    d = ImageDraw.Draw(img)
    for y in range(605):
        r = y / 605
        d.line((0, y, W, y), (8, round(26 + r * 52), round(43 + r * 36)))
    rng = random.Random(24)
    for level, shade, base in [(0, "#13565a", 520), (1, "#0a4145", 565), (2, "#062f36", 608)]:
        for x in range(-40, W + 80, 44 + level * 11):
            y = base - rng.randint(0, 70) - int(75 * abs(x / 640 - 1) ** 2)
            size = rng.choice((4, 5, 6)) + level
            for i in range(24):
                span = (min(i, 14) // 2 - (2 if i in (7, 8, 13, 14) else 0)) * size
                d.rectangle((x - span, y + i * size, x + span + size, y + (i + 1) * size), shade)
            d.rectangle((x - 8 * size, y + 20 * size, x + 8 * size, 800), shade)
    for edge in (0, 696):
        d.rectangle((0, edge, W, edge + 23), "#992938")
        for x in range(0, W, 48):
            for i in range(6):
                for shift in (i, 5 - i):
                    tile(d, x + 4 * shift, edge + i * 4, 4, CREAM)
            star(d, x + 34, edge + 10, 4, GOLD)
    return img


def santa(draw, x, y, scale, asleep=False, mouth=False):
    # Draw the hat, sweater, beard and face on a 32-pixel grid.
    def block(x1, y1, x2, y2, color):
        a, b = x - 16 * scale, y - 16 * scale
        draw.rectangle((a + x1 * scale, b + y1 * scale,
                        a + (x2 + 1) * scale - 1, b + (y2 + 1) * scale - 1), color)
    ruby, pink, white, ice = "#bc2438", "#ff997a", "#fff6df", "#a9cfcf"
    block(4, 27, 27, 31, ruby)
    block(2, 29, 29, 31, RED)
    for i in (3, 7, 23, 27):
        block(i, 30, i, 30, white)
    block(5, 11, 26, 22, ice)
    block(7, 19, 24, 25, ice)
    block(9, 22, 22, 27, ice)
    block(12, 26, 19, 29, ice)
    block(7, 13, 24, 23, white)
    block(9, 17, 22, 25, white)
    block(12, 24, 19, 27, white)
    block(14, 27, 17, 28, white)
    block(6, 14, 25, 18, pink)
    block(8, 12, 23, 19, "#ffcb91")
    for a in (9, 18):
        block(a, 13, a + 4, 13, white)
        if asleep:
            block(a, 16, a + 3, 16, INK)
        else:
            block(a + 1, 15, a + 2, 17, INK)
            block(a + 1, 15, a + 1, 15, white)
        block(a - 1 if a == 9 else a + 2, 18, a + 1 if a == 9 else a + 4, 19, pink)
    for a in (10, 16):
        block(a, 19, a + 5, 21, white)
    block(13, 21, 18, 21, ruby)
    block(14, 22, 17, 22, ruby)
    if mouth:
        block(14, 22, 17, 23, "#ff746a")
    block(14, 17, 17, 19, "#fa795c")
    block(14, 17, 16, 17, pink)
    block(7, 7, 24, 10, ruby)
    block(8, 5, 25, 9, RED)
    block(10, 3, 26, 6, RED)
    block(13, 1, 23, 4, RED)
    block(23, 4, 26, 7, ruby)
    block(25, 6, 27, 9, ruby)
    block(12, 4, 14, 4, "#ff8780")
    block(10, 6, 11, 7, "#ff8780")
    block(5, 10, 25, 12, ice)
    block(6, 9, 24, 11, white)
    block(26, 10, 29, 13, ice)
    block(26, 9, 29, 12, white)


def cursor(d, x, y, t, at):
    x, y = round(x), round(y)
    u = unit((t - at) / .4)
    if 0 < u < 1:
        r = round(14 + u * 30)
        d.ellipse((x - r, y - r, x + r, y + r), outline=GOLD, width=round(6 - u * 5))
    shape = [(0, 0), (0, 37), (10, 28), (18, 44), (25, 40), (17, 25), (30, 24)]
    points = [(x + a, y + b) for a, b in shape]
    d.polygon(points, CREAM)
    d.line(points + points[:1], INK, 3, joint="curve")


def rectangle(box):
    return tuple(box[k] for k in ("x", "y", "width", "height"))


def crop(img, box):
    x, y, w, h = box
    return img.crop(tuple(round(2 * z) for z in (x, y, x + w, y + h)))


def place(canvas, source, cx, cy, width):
    width = round(width)
    height = round(source.height * width / source.width)
    pos = (round(cx - width / 2), round(cy - height / 2))
    canvas.paste(source.resize((width, height), Image.Resampling.LANCZOS), pos)
    return (*pos, width, height)


def project(area, box, element):
    x, y, w, h = area
    a, b, bw, bh = box
    ex, ey, ew, eh = rectangle(element)
    return (x + w * (ex - a) / bw, y + h * (ey - b) / bh, w * ew / bw, h * eh / bh)


def focus(d, area, t, pad=5, arrow=True):
    x, y, w, h = area
    bounds = (x - pad, y - pad, x + w + pad, y + h + pad)
    d.rectangle(bounds, outline=INK, width=6)
    d.rectangle(bounds, outline=GOLD, width=4)
    if not arrow:
        return
    a, b = x - pad - 9 + 4 * math.sin(7 * t), y + h / 2
    d.polygon([(a, b), (a - 23, b - 17), (a - 23, b + 17)], fill=GOLD, outline=INK, width=2)


SUBTITLES = [
    (0, "Ho, ho! A treehouse or a bicycle?"),
    (3, "Nina changed her mind!"),
    (4.84, "I’m Santa, your personal agent on a Fly.io Sprite."),
    (9.52, "I save wishes in Pinecone through a Sprites connector."),
    (13.36, "The API key stays with the Fly organization."),
    (16.8, "Dear Santa,"), (18.68, "A bicycle for Christmas."),
    (21.36, "Ho, ho, hold it!"),
    (23.6, "Pinecone found her old wish."),
    (26.32, "Let’s replace the treehouse with a bike."),
    (29.28, "Wait! Stop the sleigh!"),
    (31.48, "That treehouse is already wrapped!"),
    (34.2, "Look! Leo asked for a treehouse, too."),
    (37.44, "Let’s reroute it."),
    (PRINT_START, "[Printer whirrs]"),
    (39.96, "Off comes Nina’s name."),
    (42.12, "On goes Leo’s!"),
    (45.28, "Now ask me. What does Nina want?"),
    (49.12, "A bicycle! Just the bicycle."),
    (52.32, "There’s the proof. The date, the source, and the match score."),
    (57.12, "Time for a nap. My Sprite goes to sleep."),
    (61.44, "One HTTP request wakes me up."),
    (65.16, "Still there, in my Big Red Book!"),
]


class Film:
    def __init__(self, work):
        self.take = work / "capture"
        self.fonts = work / "fonts"
        self.bg = backdrop()
        rng = random.Random(1997)
        self.snow = [(rng.randrange(W), rng.randrange(H), rng.choice([2, 3, 4, 6]))
                     for _ in range(96)]
        self.box = {n: json.loads((self.take / f"{n}.json").read_text())
                    for n in ("tell", "conflict", "sleigh", "label", "ask", "answer", "before", "after", "wake")}

    @lru_cache(maxsize=16)
    def shot(self, name):
        return Image.open(self.take / f"{name}.png").convert("RGB")

    @lru_cache(maxsize=80)
    def font(self, family, size):
        weight = 700 if family == BODY else 400
        return ImageFont.truetype(self.fonts / f"{family}-latin-{weight}-normal.ttf", size)

    def label(self, x, y, line, size, color=CREAM, family=DISPLAY, maxwidth=1190, shadow=False):
        font = self.font(family, size)
        while font.getlength(line) > maxwidth:
            size -= 1
            font = self.font(family, size)
        if shadow:
            self.d.text((x + 3, y + 5), line, font=font, fill=INK, anchor="mm")
        self.d.text((x, y), line, font=font, fill=color, anchor="mm")

    def winter(self, t):
        self.img = self.bg.copy()
        self.d = ImageDraw.Draw(self.img)
        for i, (x, y, s) in enumerate(self.snow):
            x = (x + t * 6 + math.sin(t + i) * 7) % W
            y = 28 + (y + t * (9 + 4 * s)) % 573
            if i % 10 == 0:
                star(self.d, x, y, 3, "#72b0af")
            else:
                tile(self.d, x, y, s, "#548186" if s < 4 else "#729493")
        for i, x in enumerate([55, 459, 817, 1106, 1190]):
            star(self.d, x, 76 + i * 83 % 152, round(4 + 2 * math.sin(3 * t + i)), GOLD)

    def caption(self, t):
        text = next(s for start, s in reversed(SUBTITLES) if start <= t)
        self.d.rectangle((0, 608, W, 695), fill=INK)
        self.d.line((0, 608, W, 608), "#467375", 2)
        self.label(640, 650, text, 39, "#fff9ed", BODY)
        self.d.rectangle((0, 691, W * t / SECONDS, 695), GOLD)

    def opening(self, t):
        self.label(269, 80, "FLY.IO HACK-MAS 2026", 16, MINT, PIXEL)
        y = round(214 + 5 * math.sin(3 * t))
        santa(self.d, 267, y, 7, 2.38 < t < 2.54, int(t * 7) % 2 == 0)
        self.label(262, 382, "Mistle-Memory", 72, GOLD, maxwidth=440, shadow=True)
        self.label(262, 463, "Santa notices", 44)
        self.label(262, 512, "when wishes change.", 43)
        box = self.box["conflict"]
        region = rectangle(box["modal"])
        source = self.shot("blink" if int(t * 2.8) % 2 else "conflict")
        width = round(682 + 24 * ease(t, 0, 4.8))
        self.d.rectangle((876 - width / 2, 331 - width * .355,
                          876 + width / 2, 331 + width * .355), INK)
        area = place(self.img, crop(source, region), 863, 317, width)
        if 1.08 <= t < 2.96:
            focus(self.d, project(area, region, box["old" if t < 1.96 else "new"]), t, 5, arrow=False)

    def poster(self):
        self.winter(3.4)
        self.label(640, 111, "STOP THE SLEIGH!", 107, GOLD, shadow=True)
        self.label(640, 207, "Nina changed her mind. Leo still wants the treehouse.", 40, CREAM, BODY)
        santa(self.d, 229, 385, 8, mouth=True)
        self.label(228, 562, "Mistle-Memory", 53, GOLD, shadow=True)
        box = self.box["label"]
        region = rectangle(box["box"])
        area = place(self.img, crop(self.shot("label"), region), 834, 427, 706)
        focus(self.d, project(area, region, box["to"]), 2, 8, arrow=False)
        self.label(640, 647, "Fly.io Hack-mas 2026    /    Fly.io Sprite + Pinecone connector", 31, MINT, BODY)
        return self.img

    @lru_cache(maxsize=1)
    def homepage_clip(self):
        # Locate the blue ticker after navigation. Ignore blank frames and the scroll.
        movie = self.take / "main.webm"
        cmd = ["ffmpeg", "-v", "error", "-i", movie, "-t", "45", "-vf", "scale=160:90",
               "-pix_fmt", "rgb24", "-f", "rawvideo", "-"]
        scan = np.frombuffer(subprocess.check_output(cmd), np.uint8).reshape(-1, 90, 160, 3)
        blue = scan[:, 15, 45:115].astype(int)
        visible = ((blue[:, :, 2] - blue[:, :, 0]).mean(axis=1) > 65) & (scan[:, 26, 55, 0] > 215)
        count = round((7.24 - 4.84) * FPS)
        starts = np.flatnonzero(np.convolve(visible, np.ones(count), "valid") == count)
        if len(starts) == 0:
            return [self.shot("home").resize((W, H))] * count
        start = int(starts[0])
        raw = subprocess.check_output([
            "ffmpeg", "-v", "error", "-ss", str(start / FPS), "-i", movie, "-frames:v", str(count),
            "-pix_fmt", "rgb24", "-f", "rawvideo", "-",
        ])
        return [Image.fromarray(frame) for frame in np.frombuffer(raw, np.uint8).reshape(-1, H, W, 3)]

    def homepage(self, t):
        source = self.homepage_clip()[round((t - 4.84) * FPS)]
        pan = round(90 * ease(t, 4.84, 2.4))
        self.img.paste(source.crop((0, 16 + pan, W, 600 + pan)), (0, 24))

    def route(self, t):
        self.label(640, 113, "How Santa remembers", 77, shadow=True)
        centers = [150, 460, 789, 1115]
        d = self.d
        for i, (a, b) in enumerate(zip(centers, centers[1:])):
            for x in range(a + 89, b - 99, 15):
                d.rectangle((x, 265, x + 7, 270), fill=MINT)
            x = b - 94
            d.polygon([(x, 268), (x - 20, 254), (x - 20, 282)], fill=MINT)
            phase = ((t - 5) * .72 - i) % 3
            if phase < 1:
                star(d, mix(a + 84, b - 110, phase), 264, 7, GOLD)

        # A browser, agent, connector and index, with a single packet in flight.
        d.rectangle((83, 217, 217, 314), fill="#bdcece", outline=INK, width=6)
        d.rectangle((92, 226, 208, 242), fill="#2c62a7")
        d.rectangle((92, 246, 208, 304), fill=CREAM)
        for i in range(3):
            tile(d, 174 + i * 11, 230, 7, GOLD)
        d.rectangle((119, 256, 181, 294), fill=RED)
        d.line([(119, 256), (150, 277), (181, 256)], fill=CREAM, width=4)
        santa(d, 461, 262, 5, 7.5 < t < 7.7 or 12.9 < t < 13.1, int(t * 6) % 2)
        for x, j in [(725, 1), (854, -1)]:
            d.line((x, 268, x + j * 28, 268), fill=CREAM, width=15)
            d.rectangle((min(x + j * 24, x + j * 54), 232,
                         max(x + j * 24, x + j * 54), 304), fill=GOLD if j == 1 else MINT)
        for y in [245, 273]:
            d.rectangle((781, y, 799, y + 12), fill=CREAM)
        for i in range(3):
            y = 205 + i * 43
            d.rectangle((1053, y, 1177, y + 34), fill=(MINT, "#49bf9d", "#35a591")[i])
            tile(d, 1065, y + 11, 12, INK)
            tile(d, 1085, y + 11, 12, INK)
            d.rectangle((1124, y + 14, 1161, y + 19), INK)
        for x, name, sub in zip(centers, ["Browser", "Fly.io Sprite", "Pinecone connector", "Pinecone"],
                                ["Nina’s letter", "Santa · HTTP service", "Sprites gateway", "Saved wishes"]):
            self.label(x, 384, name, 42, GOLD, maxwidth=314)
            self.label(x, 433, sub, 29, CREAM, BODY)
        if t >= 12.96:
            y = round(533 + 20 * (1 - ease(t, 12.96, .3)))
            self.d.rectangle((245, y - 37, 1035, y + 33), INK)
            self.label(640, y, "The Pinecone API key never enters the Sprite.", 33, MINT, BODY)
        else:
            self.label(640, 535, "READ  /  WRITE" if t >= 9.5 else "MISTLE-MEMORY", 19, MINT, PIXEL)

    def form(self, t, tell):
        name = "tell" if tell else "ask"
        click = 21.16 if tell else 48.88
        box = self.box[name]
        region = rectangle(box["card"])
        if tell:
            shot = "tell" if t < 17.92 else "sample" if t < 18.12 else "filled"
        else:
            x, y, w, _ = region
            region = (x, y, w, box["send"]["y"] + box["send"]["height"] - y + 17)
            shot = "asked" if t >= 46.96 else "ask"
        if t >= click:
            shot = "send" if tell else "consult"
        card = crop(self.shot(shot), region)
        if not tell and 45.56 <= t < 46.96:
            part = min(20, 1 + int((t - 45.56) / .07))
            data = box["input"]
            offset = (round(2 * (data["x"] - region[0])), round(2 * (data["y"] - region[1])))
            card.paste(self.shot(f"question-{part}"), offset)
        t0 = 16.8 if tell else 45.28
        size = 604 if tell else 653
        area = place(self.img, card, 886 + 90 * (1 - ease(t, t0, .35)), 315, size)
        x = 300
        self.label(x, 114, "01 / TELL SANTA" if tell else "04 / ASK SANTA", 21, MINT, PIXEL)
        self.label(x, 216, "Nina’s new" if tell else "Which wish", 76, shadow=True)
        self.label(x, 296, "letter" if tell else "stayed?", 88, GOLD, shadow=True)
        if tell:
            y = round(443 + 5 * math.sin(4 * t))
            self.d.rectangle((205, y - 58, 395, y + 58), "#efb973")
            self.d.polygon([(205, y + 58), (300, y - 10), (395, y + 58)], fill=CREAM)
            self.d.polygon([(205, y - 58), (300, y + 12), (395, y - 58)], fill="#ffdfac")
            self.d.ellipse((278, y - 18, 322, y + 26), fill=RED)
            star(self.d, 297, y + 1, 7, CREAM)
        else:
            santa(self.d, x, 450, 6, False, int(t * 7) % 2)
        if tell and 17.18 <= t < 18.56:
            sample = project(area, region, box["sample"])
            bx, by, bw, bh = sample
            focus(self.d, sample, t, 5)
            cursor(self.d, bx + .78 * bw + 83 * (1 - ease(t, 17.18, .57)), by + bh * .79, t, 17.92)
        if t > click - 1.05:
            bx, by, bw, bh = project(area, region, box["send"])
            k = ease(t, click - 1.05, .72)
            cursor(self.d, bx + bw * .8 + 110 * (1 - k), by + bh * .68 - 125 * (1 - k), t, click)

    def conflict(self, t):
        box = self.box["conflict"]
        modal = rectangle(box["modal"])
        source = self.shot("replace" if t >= 29.08 else "blink" if int(t * 3) % 2 else "conflict")
        if t < 23.56:
            k = ease(t, 21.36, .2)
            place(self.img, crop(source, modal), 640, 315, 694 + 92 * k)
            return
        self.label(640, 73, "02 / REPLACE OR KEEP BOTH?", 22, MINT, PIXEL)
        region = (modal[0], box["old"]["y"] - 8, modal[2],
                  box["replace"]["y"] + box["replace"]["height"] - box["old"]["y"] + 25)
        area = place(self.img, crop(source, region), 640, 355, 1140)
        if t < 26.32:
            focus(self.d, project(area, region, box["meta"]), t, 5)
            return
        left = project(area, region, box["replace"])
        right = project(area, region, box["both"])
        k = ease(t, 26.32, .69)
        x = mix(right[0] + .65 * right[2], left[0] + .78 * left[2], k)
        y = left[1] + .62 * left[3] - math.sin(k * math.pi) * 38
        if t > 27:
            focus(self.d, left, t, 6)
        cursor(self.d, x, y, t, 29.08)

    def sleigh(self, t):
        box = self.box["sleigh"]
        pressed = t >= DISPATCH
        shot = self.shot("dispatch" if pressed else "sleigh")
        if t < 34.2:
            # Retain the alert's actual striped surround without looping the flashing CSS.
            self.img.paste(shot.resize((W, H)).crop((0, 68, W, 652)), (0, 24))
            place(self.img, crop(shot, rectangle(box["box"])), 640, 313, 788 + 100 * ease(t, 29.28, .28))
            return
        self.label(640, 92, "03 / A MATCH FOR LEO", 25, MINT, PIXEL)
        x, y, w, _ = rectangle(box["candidate"])
        bottom = box["reroute"]["y"] + box["reroute"]["height"]
        region = (x - 24, y - 19, w + 48, bottom - y + 39)
        area = place(self.img, crop(shot, region), 640, 352, 1120)
        if t < 37.44:
            focus(self.d, project(area, region, box["candidate"]), t, 9)
        else:
            target = project(area, region, box["reroute"])
            focus(self.d, target, t, 11)
            x, y, w, h = target
            k = 1 - ease(t, 37.44, .8)
            cursor(self.d, x + .8 * w + 145 * k, y + .71 * h - 98 * k, t, DISPATCH)

    def printer(self, t):
        box = self.box["label"]
        region = rectangle(box["box"])
        if t < PRINT_START + FEED_FRAMES / FPS:
            paper = self.shot(f"feed-{round((t - PRINT_START) * FPS)}")
        else:
            paper = crop(self.shot("file" if t >= 44.96 else "label"), region)
        area = place(self.img, paper, 640, 316, 1028)
        if 39.96 <= t < 44.24:
            mark = "from" if t < 42.12 else "to"
            focus(self.d, project(area, region, box[mark]), t, 10, arrow=False)
        if t >= 44.12:
            x, y, w, h = project(area, region, box["close"])
            k = 1 - ease(t, 44.12, .64)
            cursor(self.d, x + w * .82 + 116 * k, y + h * .71 - 66 * k, t, 44.96)

    def evidence(self, t):
        self.label(640, 97, "One answer. One match.", 68, GOLD, shadow=True)
        box = self.box["answer"]
        x, y, w, _ = rectangle(box["reply"])
        bottom = box["evidence"]["y"] + box["evidence"]["height"]
        region = (x - 10, y - 10, w + 20, bottom - y + 22)
        zoom = ease(t, 52.28, .6)
        area = place(self.img, crop(self.shot("answer"), region), 640, 365, 917 + 144 * zoom)
        focus(self.d, project(area, region, box["evidence" if t >= 52.32 else "reply"]), t, 7)

    def nap(self, t):
        awake = t >= 63.08
        info = self.box["wake"]["awake" if awake else "asleep"]
        self.label(640, 96, "05 / THE NAP TEST", 22, MINT, PIXEL)
        y = round(315 + 5 * math.sin(t * 2))
        santa(self.d, 266, y, 10, not awake, awake)
        if not awake:
            for i in range(3):
                self.label(404 + 24 * i, 239 - 40 * i + 6 * math.sin(t * 3 + i), "Z", 24 + i * 5, CREAM, PIXEL)
        d = self.d
        d.rectangle((506, 180, 1194, 437), INK, outline="#669c9e", width=3)
        d.rectangle((506, 180, 1194, 234), "#285663")
        self.label(850, 208, "fly sprites info", 27, CREAM, PIXEL)
        self.label(850, 281, info["name"], 43, CREAM, BODY)
        self.label(850, 369, info["status"], 73, MINT if awake else GOLD)
        if t >= 61.44:
            self.label(640, 526, "GET /     >>     HTTP 200 OK" if awake else "Browser     >>     GET /", 34, GOLD, BODY)
        else:
            self.label(640, 526, "After about 30 seconds of inactivity", 34, CREAM, BODY)

    def book(self, t):
        self.label(640, 95, "The Big Red Book", 71, GOLD, shadow=True)
        self.label(640, 167, "After wake  /  Saved on the Sprite’s disk", 32, MINT, BODY)
        box = self.box["after"]
        shot = self.shot("after")
        x, y, _, h = rectangle(box["nina"])
        place(self.img, crop(shot, (x - 11, y - 3, 486, h + 5)), 640, 289, 945)
        top = box["title"]["y"]
        bottom = box["route"]["y"] + box["route"]["height"]
        region = (x - 11, top - 10, 486, bottom - top + 12)
        area = place(self.img, crop(shot, region), 640, 473, 945)
        if t >= 65.86:
            focus(self.d, area, t, 8)

    def end(self, t):
        santa(self.d, 640, round(150 + 3 * math.sin(t * 3)), 7, t >= 70.47, False)
        self.label(640, 328, "Mistle-Memory", 104, GOLD, shadow=True)
        self.label(640, 435, "Santa naps. His sweater remembers.", 55, shadow=True)
        self.label(640, 543, "github.com/inscripoem/fly-hackmas-mistle-memory", 40, MINT, BODY)
        self.label(640, 638, "Built for Fly.io Hack-mas 2026 · Fly Sprites + Pinecone connector", 29, CREAM, BODY)

    def render(self, t):
        self.winter(t)
        if t < 4.84:
            self.opening(t)
        elif t < 7.24:
            self.homepage(t)
        elif t < 16.8:
            self.route(t)
        elif t < 21.36:
            self.form(t, True)
        elif t < 29.28:
            self.conflict(t)
        elif t < PRINT_START:
            self.sleigh(t)
        elif t < 45.28:
            self.printer(t)
        elif t < 49.12:
            self.form(t, False)
        elif t < 57.12:
            self.evidence(t)
        elif t < 65.16:
            self.nap(t)
        elif t < 69:
            self.book(t)
        else:
            self.end(t)
        if t < 69:
            self.caption(t)
        return self.img


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path, help="directory containing capture/ and fonts/")
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args()
    film = Film(args.work)
    out = args.work / "render"
    out.mkdir(exist_ok=True)
    film.poster().save(out / "poster.png")
    soundtrack(out)
    if args.preview:
        for t in (0, 2.5, 5.12, 6.8, 7.6, 11, 14, 18, 20, 21.16, 22, 25, 29.08, 29.28, 31,
                  34.4, 38.84, PRINT_START, 39.36, 41, 43, 45, 47, 50, 54, 59, 64, 67, 72):
            film.render(t).save(out / f"at-{t}.png")
        return
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pixel_format", "rgb24",
           "-video_size", f"{W}x{H}", "-framerate", str(FPS), "-i", "-", "-i", out / "mix.wav",
           "-vf", "scale=out_color_matrix=bt709,format=yuv420p", "-colorspace", "bt709",
           "-color_primaries", "bt709", "-color_trc", "bt709", "-c:v", "libx264", "-crf", "16",
           "-preset", "medium", "-g", "50", "-c:a", "aac", "-b:a", "192k", "-ar", str(RATE),
           "-movflags", "+faststart", "-metadata", "title=Mistle-Memory | Fly.io Hack-mas 2026",
           out / "mistle-memory-demo.mp4"]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as encoder:
        for i in range(FPS * SECONDS):
            encoder.stdin.write(film.render(i / FPS).tobytes())
    if encoder.returncode:
        raise SystemExit(encoder.returncode)


if __name__ == "__main__":
    main()
