"""Render a twelve-second loop from the original resting pose, local ambience and public commits."""

import itertools
import math

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .ambient import Room
from .graphics import ART

WIDTH, HEIGHT = 960, 540
FPS, SECONDS = 24, 12
FRAMES = FPS * SECONDS


def timings(units_per_second):
    # GIF stores centiseconds, WebP milliseconds. Round cumulative timestamps to avoid drift.
    edges = [round(i * units_per_second / FPS) for i in range(FRAMES + 1)]
    return [(b - a) * (1000 // units_per_second) for a, b in itertools.pairwise(edges)]


SCALE = WIDTH / 1672


class Terminal:
    def __init__(self, commits):
        width, height = self.size = (284, 128)
        self.font = ImageFont.truetype(str(ART / "fonts/Silkscreen-Regular.ttf"), 11)
        self.small = ImageFont.truetype(str(ART / "fonts/Silkscreen-Regular.ttf"), 9)
        self.strip = None
        if commits:
            self.period = 30 * len(commits)
            self.strip = Image.new("RGBA", (width, self.period + height), (0, 0, 0, 0))
            d = ImageDraw.Draw(self.strip)
            for i in range(len(commits) + math.ceil(height / 30) + 1):
                c = commits[i % len(commits)]
                y = 30 * i
                d.text((7, y), c["sha"][:7], font=self.font, fill="#83dfe6")
                d.text(
                    (66, y),
                    c["repo"].split("/")[-1][:27],
                    font=self.font,
                    fill="#d1abed",
                )
                d.text((14, y + 13), c["message"][:42], font=self.small, fill="#8ab8d0")
        self.template = Image.new("RGB", self.size)
        d = ImageDraw.Draw(self.template)
        for y in range(height):
            d.line((0, y, width, y), fill=(15, 28 + y // 17, 66 + y // 10))
        d.line((0, 0, width, 0), fill=(46, 86, 130))
        d.text((7, 3), "$ git log --oneline", font=self.small, fill="#8fbcd9")
        # The terminal occupies only the lower split of the illustrated code editor. The CRT's own
        # toolbar, file tree, upper syntax-highlighted code, status bar, bevel and glass remain visible.
        panel = np.float32([(994, 459), (1192, 459), (1186, 548), (985, 546)]) * SCALE
        self.origin = np.floor(panel.min(axis=0) - 2).astype(int)
        self.extent = tuple(np.ceil(panel.max(axis=0) + 2).astype(int) - self.origin)
        plane = np.float32([[0, 0], [width - 1, 0], [width - 1, height - 1], [0, height - 1]])
        self.matrix = cv2.getPerspectiveTransform(plane, np.float32(panel - self.origin))
        alpha = np.full((height, width), 238, np.uint8)
        alpha[:, [0, -1]] = 85
        alpha[[0, -1], :] = 110
        self.alpha = (
            cv2.warpPerspective(alpha, self.matrix, self.extent)[:, :, None].astype(np.float32) / 255
        )

    def composite(self, im, phase):
        term = self.template.copy()
        d = ImageDraw.Draw(term)
        if self.strip is not None:
            position = (self.period * phase) % self.period
            top = math.floor(position)
            bottom = top + self.size[1] - 20
            first = self.strip.crop((0, top, self.size[0], bottom))
            following = self.strip.crop((0, top + 1, self.size[0], bottom + 1))
            part = Image.blend(first, following, position - top)
            term.paste(part, (0, 19), part)
        else:
            d.text((7, 26), "No public commits", font=self.small, fill="#9ac0ce")
        blink = 0.5 + 0.5 * math.tanh(3.0 * math.cos(phase * math.tau * SECONDS))
        cursor = tuple(round(bg + blink * (fg - bg)) for bg, fg in zip((15, 28, 66), (147, 227, 216)))
        d.rectangle((129, 5, 133, 11), fill=cursor)
        pixels = np.array(term).astype(np.float32)
        lin = np.arange(self.size[1], dtype=np.float32)[:, None, None]
        pixels *= (
            1 + 0.014 * np.cos(lin * 1.6 + phase * math.tau * 3) + 0.018 * math.sin(phase * math.tau * 2)
        )
        proj = cv2.warpPerspective(pixels, self.matrix, self.extent, borderMode=cv2.BORDER_REPLICATE)
        x, y = self.origin
        w, h = self.extent
        dst = im[y : y + h, x : x + w]
        im[y : y + h, x : x + w] = (
            np.rint(dst * (1 - self.alpha) + proj * self.alpha).clip(0, 255).astype("uint8")
        )


class Studio:
    def __init__(self, commits):
        cv2.setNumThreads(1)
        with Image.open(ART / "studio.webp") as src:
            self.master = np.array(src.convert("RGB").resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS))
        self.room = Room(self.master)
        self.terminal = Terminal(commits)

    def frame(self, i):
        seconds = (i % FRAMES) / FPS
        image = self.room.animate(self.master, seconds)
        self.terminal.composite(image, seconds / SECONDS)
        return Image.fromarray(image)


def render(commits, dest):
    studio = Studio(commits)
    still = studio.frame(0)
    still.save(dest / "hero-still.png", optimize=True)
    # A shared palette avoids colour shimmer in the GIF. Frame zero contains the whole cast of objects.
    palette = still.quantize(256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    compact, indexed = [], []
    last = None
    for i in range(FRAMES):
        frame = still if i == 0 else studio.frame(i)
        rgb = np.array(frame, dtype=np.int16)
        # Encode differences relative to the first frame so gently fading light returns
        # to each original pixel colour on every pass through the loop.
        if i == 0:
            reference = rgb
            color = rgb.astype(np.uint8)
        else:
            delta = rgb - reference
            color = np.clip(reference + 3 * ((delta + 1) // 3), 0, 255).astype(np.uint8)
            hold = np.max(np.abs(rgb - last.astype(np.int16)), axis=2) < 4
            np.copyto(color, last, where=hold[:, :, None])
            at_rest = np.max(np.abs(delta), axis=2) <= 2
            np.copyto(color, reference.astype(np.uint8), where=at_rest[:, :, None])
        compact.append(Image.fromarray(color))
        indexed.append(frame.quantize(palette=palette, dither=Image.Dither.NONE))
        last = color
    compact[0].save(
        dest / "hero.webp",
        save_all=True,
        append_images=compact[1:],
        duration=timings(1000),
        loop=0,
        lossless=True,
        quality=70,
        method=3,
        kmin=FRAMES,
        kmax=FRAMES + 1,
    )
    del compact
    indexed[0].save(
        dest / "hero.gif",
        save_all=True,
        append_images=indexed[1:],
        duration=timings(100),
        loop=0,
        optimize=True,
        disposal=1,
    )
