"""Place upright labels around moving SVG planets, including the loop boundary."""

import math
import textwrap
from dataclasses import dataclass
from functools import lru_cache

import numpy as np
from PIL import ImageFont

SAMPLES = 120
PERIOD = 264
START_ANGLES = (251, 291, 228, 319)
METRIC_FONT = ImageFont.load_default(size=100)


@dataclass
class OrbitPlan:
    width: int
    height: int
    center: tuple
    radius: float
    avatar_radius: float
    font_size: float
    ellipses: list
    rings: np.ndarray
    planets: np.ndarray
    labels: np.ndarray
    sizes: np.ndarray
    lines: list
    widths: list
    occupied: np.ndarray


def candidates(width, height, radius):
    # Continuous paths can move around either side of their planet.
    result = []
    for gap in (3, 9, 16, 26):
        x_limit = width / 2 + radius + gap
        y_limit = height / 2 + radius + gap
        for side in (-1, 1):
            result.extend((x, side * y_limit) for x in np.linspace(-x_limit, x_limit, 9))
            result.extend((side * x_limit, y) for y in np.linspace(-y_limit, y_limit, 7)[1:-1])
    return np.array(result)


def swept_overlaps(centers, half_size, obstacles, extents):
    """Intersect moving rectangles analytically between neighboring SVG keyframes."""
    delta = centers[:, None, :] - obstacles
    velocity = np.roll(delta, -1, axis=0) - delta
    reach = half_size + extents
    fixed = np.abs(velocity) < 1e-9
    divisor = np.where(fixed, 1, velocity)
    first = (-reach - delta) / divisor
    last = (reach - delta) / divisor
    inside = abs(delta) < reach
    enter = np.where(fixed, np.where(inside, -np.inf, np.inf), np.minimum(first, last))
    leave = np.where(fixed, np.where(inside, np.inf, -np.inf), np.maximum(first, last))
    return np.maximum(0, enter.max(2)) < np.minimum(1, leave.min(2)) - 1e-9


def label_track(planet, size, radius, obstacles, extents, width, height):
    offsets = candidates(*size, radius)
    centers = planet[:, None, :] + offsets[None, :, :]
    half = size / 2
    distance = np.abs(centers[:, :, None, :] - obstacles[:, None, :, :])
    legal = ~((distance < half + extents + 2.25).all(3)).any(2)
    legal &= ((centers >= half + [4, 41]) & (centers <= [width - 4, height - 26] - half)).all(2)

    # Prefer the space immediately below the mark. Moving text has a higher cost.
    preferred = np.array([0, size[1] / 2 + radius + 3])
    preference = np.square(offsets - preferred).sum(1) * 0.75 / 350
    move = np.square(offsets[:, None, :] - offsets[None, :, :]).sum(2)
    impossible = 1e12
    transition = np.where(move <= 14**2, 0.085 * move, impossible)
    steps, count = legal.shape
    start = int(np.argmin(legal.sum(1)))
    timeline = (np.arange(steps) + start) % steps
    seeds = np.flatnonzero(legal[start])
    rejected = {}
    for seed in seeds[np.argsort(preference[seeds])]:
        for _ in range(9):
            scores = np.full(count, impossible)
            scores[seed] = 0
            parents = np.empty((steps, count), dtype=np.int16)
            for i in range(steps):
                source, target = timeline[i], timeline[(i + 1) % steps]
                choices = scores[:, None] + transition
                for left, right in rejected.get(source, ()):
                    choices[left, right] = impossible
                best = choices.argmin(0)
                parents[i] = best
                scores = choices[best, np.arange(count)] + preference
                scores[~legal[target]] = impossible
            if scores[seed] >= impossible / 2:
                break
            path = np.empty(steps, dtype=np.int16)
            cursor = seed
            for i in range(steps - 1, -1, -1):
                cursor = parents[i, cursor]
                path[timeline[i]] = cursor
            result = planet + offsets[path]
            hits = swept_overlaps(result, half, obstacles, extents + 1.2)
            if not hits.any():
                return result
            for i in np.flatnonzero(hits.any(1)):
                rejected.setdefault(i, set()).add((path[i], path[(i + 1) % steps]))
    return None


def ring_indices(records):
    # Preserve declared orbit order and relative order within each orbit. Split overfull rings.
    assignments = np.empty(len(records), dtype=int)
    ring = 0
    for number in sorted({orbit for _, orbit, _ in records}):
        members = [i for i, (_, orbit, _) in enumerate(records) if orbit == number]
        for group in np.array_split(members, math.ceil(len(members) / 7)):
            assignments[group] = ring
            ring += 1
    return assignments, ring


def plan_layout(tech, mobile):
    return layout(
        tuple((item["name"], item["orbit"], bool(item.get("github_language"))) for item in tech), mobile
    )


@lru_cache(maxsize=16)
def layout(records, mobile):
    rings, ring_count = ring_indices(records)
    font_size = 12.5 if mobile else 13
    radius, avatar = (10.8, 18) if mobile else (16.5, 29)
    lines = [
        textwrap.wrap(name, width=11 if mobile else 14, break_long_words=True, break_on_hyphens=False)
        for name, _, _ in records
    ]
    widths = [[METRIC_FONT.getlength(line) / 100 * font_size for line in label] for label in lines]
    sizes = np.array(
        [(max(lengths) + 2, len(lengths) * (font_size + 1.4)) for lengths in widths]
    ).reshape(-1, 2)
    if mobile:
        rx = [48 + 34 * i for i in range(ring_count)]
        ry = ([86, 166, 247, 337] + [337 + 86 * i for i in range(1, max(1, ring_count - 3))])[
            :ring_count
        ]
        base_width, base_height = (
            max(344, 2 * max(rx, default=48) + 44),
            max(370, 2 * max(ry, default=86) + 156),
        )
    else:
        rx = ([101, 193, 283, 368] + [368 + 88 * i for i in range(1, max(1, ring_count - 3))])[
            :ring_count
        ]
        ry = ([81, 157, 230, 296] + [296 + 74 * i for i in range(1, max(1, ring_count - 3))])[
            :ring_count
        ]
        base_width, base_height = (
            max(848, 2 * max(rx, default=101) + 112),
            max(370, 2 * max(ry, default=81) + 172),
        )
    phases = np.zeros(len(records))
    for i in range(ring_count):
        members = rings == i
        angle = START_ANGLES[i] if i < len(START_ANGLES) else (319 + 137 * (i - 3)) % 360
        phases[members] = np.arange(members.sum()) * math.tau / members.sum() + math.radians(angle)
    angles = np.arange(SAMPLES)[:, None] * (math.tau / SAMPLES) + phases
    occupied = np.array([radius + (3 if uses_moon else 0.5) for _, _, uses_moon in records])
    # Try different angular offsets before widening the native canvas. New entries can
    # therefore keep the same mobile text size whenever an alternative placement fits.
    for x_scale, y_scale, rotation in (
        (1, 1, 0),
        (1, 1.08, 31),
        (1, 1.14, -47),
        (1, 1.24, 66),
        (1.08, 1.20, 17),
        (1.16, 1.32, -27),
        (1.30, 1.50, 51),
        (1.55, 1.75, 19),
        (1.85, 2.1, -41),
        (2.3, 2.5, 0),
    ):
        width, height = round(base_width * x_scale), round(base_height * y_scale)
        center = (width / 2, height / 2 - 7)
        x_radii = [round(a * x_scale) for a in rx]
        y_radii = np.array(ry) * y_scale
        trial_angles = angles + np.deg2rad(rotation * rings)
        planets = np.stack(
            (
                center[0] + np.array(x_radii)[rings] * np.cos(trial_angles),
                center[1] + y_radii[rings] * np.sin(trial_angles),
            ),
            axis=2,
        )
        labels = np.zeros_like(planets)
        obstacles = np.concatenate((planets, np.tile([[center]], (SAMPLES, 1, 1))), axis=1)
        extents = np.repeat(np.r_[occupied, avatar + 3][:, None], 2, axis=1)
        for i in np.argsort(-(sizes.prod(1) + 120 / (rings + 1))):
            route = label_track(planets[:, i], sizes[i], occupied[i], obstacles, extents, width, height)
            if route is None:
                break
            labels[:, i] = route
            obstacles = np.concatenate((obstacles, route[:, None, :]), axis=1)
            extents = np.vstack((extents, sizes[i] / 2))
        else:
            return OrbitPlan(
                width,
                height,
                center,
                radius,
                avatar,
                font_size,
                list(zip(x_radii, y_radii)),
                rings,
                planets,
                labels,
                sizes,
                lines,
                widths,
                occupied,
            )
    raise ValueError(
        "The selected names do not fit safely. Distribute them across more orbit numbers in config.json."
    )
