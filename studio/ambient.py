"""Local, periodic motion fields on the supplied 1672 × 941 illustration."""

import math

import cv2
import numpy as np

TAU = math.tau


def smooth(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3.0 - 2.0 * x)


def pulse(t, at, span):
    u = (t - at) / span
    return math.sin(math.pi * u) ** 2 if 0 < u < 1 else 0.0


class Room:
    def __init__(self, image):
        h, w = image.shape[:2]
        self.scale = w / 1672
        yy, xx = np.indices((h, w), np.float32)
        self.xy = np.dstack([xx, yy])
        self.x, self.y = xx / self.scale, yy / self.scale
        self.shape = (h, w)
        self.cat = self.mask(
            [
                (1308, 794),
                (1306, 750),
                (1324, 720),
                (1346, 691),
                (1380, 672),
                (1423, 654),
                (1469, 650),
                (1515, 654),
                (1551, 668),
                (1587, 688),
                (1571, 714),
                (1514, 769),
                (1495, 785),
                (1407, 792),
            ],
            4,
        )
        self.tail = self.mask(
            [
                (1315, 735),
                (1328, 743),
                (1340, 764),
                (1379, 774),
                (1424, 774),
                (1457, 773),
                (1483, 783),
                (1494, 800),
                (1480, 810),
                (1408, 813),
                (1359, 807),
                (1325, 796),
                (1309, 780),
            ],
            3,
        )
        self.ears = [self.bell(1535, 690, 17, 23), self.bell(1644, 713, 16, 18)]
        self.leaves = (
            self.mask(
                [
                    (0, 13),
                    (133, 0),
                    (248, 0),
                    (283, 97),
                    (243, 149),
                    (194, 160),
                    (145, 225),
                    (155, 264),
                    (115, 352),
                    (83, 501),
                    (37, 567),
                    (14, 546),
                    (60, 352),
                    (34, 304),
                    (62, 193),
                    (11, 201),
                ],
                7,
            ),
            self.mask(
                [
                    (906, 0),
                    (1019, 0),
                    (1030, 80),
                    (1005, 129),
                    (994, 207),
                    (966, 278),
                    (944, 281),
                    (957, 200),
                    (938, 150),
                ],
                5,
            ),
        )
        self.cloud = self.mask(
            [(1274, 89), (1324, 70), (1361, 69), (1403, 102), (1403, 153), (1273, 152)],
            4,
        ) + self.mask(
            [
                (1435, 136),
                (1518, 122),
                (1590, 111),
                (1614, 108),
                (1613, 147),
                (1435, 151),
            ],
            4,
        )
        # Keep the master pixels at the chin, wrist and sleeve, including the edge against the wall.
        # The CRT can still cast light on the hair, shoulder, mug and keyboard.
        self.hand_guard = self.mask(
            [
                (586, 486),
                (665, 452),
                (718, 458),
                (747, 524),
                (768, 566),
                (785, 605),
                (823, 645),
                (835, 695),
                (834, 756),
                (807, 789),
                (744, 801),
                (638, 826),
                (582, 827),
                (569, 723),
                (606, 609),
                (635, 558),
                (588, 533),
            ],
            4,
        )
        self.lamp = self.bell(1156, 236, 101, 65) + 0.35 * self.bell(993, 542, 240, 180)
        self.crt_cast = self.bell(878, 635, 240, 130) + 0.49 * self.bell(692, 394, 68, 131)
        self.head_led = self.bell(613, 374, 33, 30)
        self.glass = self.mask([(932, 349), (1198, 343), (1185, 568), (921, 556)], 2)
        self.stars = np.zeros((h, w), np.float32)
        for ax, ay in [
            (1358, 25),
            (1320, 28),
            (1290, 61),
            (1377, 57),
            (1453, 18),
            (1455, 49),
            (1481, 72),
            (1492, 27),
            (1471, 205),
            (1521, 206),
            (1502, 230),
            (1660, 20),
        ]:
            self.stars += self.bell(ax, ay, 3.5, 4.4)
        self.panes = [
            self.mask([(x, y), (x + 9, y), (x + 9, y + 12), (x, y + 12)], 0.7)
            for x, y in [
                (1513, 313),
                (1533, 335),
                (1559, 403),
                (1606, 358),
                (1473, 389),
            ]
        ]
        self.clock = self.mask([(1404, 590), (1416, 590), (1414, 621), (1401, 621)], 1)
        self.steam_box = self.box(766, 405, 846, 553)
        sy, sx = self.steam_box
        roi = image[sy, sx]
        ch = roi[:, :, 0].astype("float32")
        steam_shape = self.mask(
            [
                (777, 437),
                (788, 425),
                (791, 412),
                (798, 412),
                (818, 423),
                (825, 442),
                (842, 450),
                (837, 466),
                (815, 489),
                (827, 499),
                (840, 510),
                (836, 526),
                (820, 537),
                (821, 552),
                (805, 552),
                (804, 541),
                (793, 534),
                (792, 525),
                (804, 513),
                (794, 502),
                (778, 497),
                (773, 483),
                (771, 472),
                (784, 460),
                (805, 450),
                (796, 441),
            ],
            0,
        )[sy, sx]
        m = np.uint8(255 * ((ch > 40) & (steam_shape > 0.5)))
        m = cv2.dilate(m, np.ones((3, 3), np.uint8))
        clean = cv2.inpaint(roi, m, 3, cv2.INPAINT_TELEA)
        self.steam = (roi.astype(np.float32) - clean) * np.float32(m[:, :, None] / 255)
        ly, lx = np.indices(roi.shape[:2], np.float32)
        self.steam_grid = (lx, ly)
        self.zzz = []
        for rect, offset in [
            ((1582, 644, 1615, 677), 0.0),
            ((1610, 615, 1644, 646), 0.48),
        ]:
            iy, ix = self.box(*rect)
            part = image[iy, ix]
            white = part.min(axis=2) > 140
            mask = cv2.dilate(np.uint8(white) * 255, np.ones((3, 3), np.uint8))
            clean = cv2.inpaint(part, mask, 3, cv2.INPAINT_TELEA)
            delta = np.maximum(part.astype("float32") - clean, 0)
            pad = 8
            region = (slice(iy.start - pad, iy.stop + pad), slice(ix.start - pad, ix.stop + pad))
            self.zzz.append(
                (iy, ix, clean, np.pad(delta, ((pad, pad), (pad, pad), (0, 0))), region, offset)
            )
        self.bars = []
        for i, (left, right, base) in enumerate(
            [
                (419, 426, 90),
                (427, 434, 91),
                (438, 446, 92),
                (449, 456, 92),
                (457, 467, 92),
                (472, 480, 93),
                (485, 494, 94),
                (498, 505, 95),
                (509, 516, 96),
            ]
        ):
            iy, ix = self.box(left, 45, right + 1, base + 1)
            part = image[iy, ix]
            my, mx = np.indices(part.shape[:2], np.float32)
            self.bars.append((iy, ix, part, mx, my, i))

    def box(self, x0, y0, x1, y1):
        a, b, c, d = [round(v * self.scale) for v in (x0, y0, x1, y1)]
        return slice(b, d), slice(a, c)

    def bell(self, x, y, rx, ry):
        return np.exp(-(((self.x - x) / rx) ** 2) - ((self.y - y) / ry) ** 2)

    def mask(self, points, blur):
        m = np.zeros(self.shape, np.float32)
        cv2.fillPoly(m, [np.rint(np.array(points) * self.scale).astype("int32")], 1)
        return cv2.GaussianBlur(m, (0, 0), blur * self.scale) if blur else m

    def details(self, im, seconds, phase):
        iy, ix = self.steam_box
        lx, ly = self.steam_grid
        height = ly.shape[0]
        above = 1 - ly / (height - 1)
        dx = (1.2 * np.sin(phase * 3 + above * 8) + 0.5 * np.sin(phase * 2 + above * 15)) * above * 2.1
        dy = (1.3 + np.sin(phase * 3 + above * 7)) * above * 2.1
        vapor = cv2.remap(self.steam, np.float32(lx + dx), np.float32(ly + dy), cv2.INTER_LINEAR)
        density = 0.82 + 0.17 * np.cos(phase * 3 - above * 8)
        roi = im[iy, ix] + vapor * density[:, :, None] - self.steam
        im[iy, ix] = np.clip(roi, 0, 255).astype("uint8")
        for iy, ix, clean, _, _, _ in self.zzz:
            im[iy, ix] = clean
        for _, _, _, delta, region, offset in self.zzz:
            u = (seconds / 4 + offset + 0.23) % 1
            opacity = smooth(min(u / 0.30, (1 - u) / 0.40))
            dx, dy = (u - 0.38) * 4.6 * self.scale, (0.38 - u) * 14 * self.scale
            shifted = cv2.warpAffine(
                delta,
                np.float32([[1, 0, dx], [0, 1, dy]]),
                (delta.shape[1], delta.shape[0]),
                flags=cv2.INTER_LINEAR,
            )
            im[region] = np.uint8(np.clip(im[region] + shifted * opacity, 0, 255))
        for iy, ix, part, mx, my, i in self.bars:
            amp = (
                0.91
                + 0.32 * math.sin(phase * (3 + i % 3) + i * 0.73)
                + 0.12 * math.sin(phase * (6 + i % 4) - i * 0.57)
            )
            bottom = part.shape[0] - 1
            sy = np.maximum(0, bottom - (bottom - my) / amp).astype("float32")
            im[iy, ix] = cv2.remap(part, mx, sy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)

    def animate(self, image, seconds):
        p = TAU * seconds / 12
        y, x = self.y, self.x
        # Only the exposed flank rises. The paws, muzzle and contact with the desk are stationary.
        inhale = 0.5 - 0.5 * math.cos(3 * p + 0.12 * math.sin(p))
        flank = self.cat * np.clip((782 - y) / 118, 0, 1)
        dx = flank * (0.28 * inhale)
        dy = flank * (3.1 * inhale)
        near = pulse(seconds, 2.10, 0.64) - 0.27 * pulse(seconds, 2.78, 0.40)
        far = pulse(seconds, 8.57, 0.78)
        dy -= self.ears[0] * near * 2.35 + self.ears[1] * far * 1.9
        dx += self.ears[0] * near * 2.45 - self.ears[1] * far * 1.5
        swish = pulse(seconds, 5.2, 3.35) - 0.24 * pulse(seconds, 8.8, 1.55)
        tip = self.tail * np.clip((x - 1330) / 149, 0, 1)
        dy += tip * swish * 2.9
        dx += tip * swish * 1.9
        for i, m in enumerate(self.leaves):
            wave = np.sin(p * (i + 1) + y * 0.008) - np.sin(y * 0.008)
            dx += m * wave * (1.20 if not i else 1.0)
            dy += m * wave * 0.42
        dx += self.cloud * 3.7 * math.sin(p)
        maps = self.xy + np.dstack((dx, dy)).astype("float32") * self.scale
        im = cv2.remap(image, maps, None, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        self.details(im, seconds, p)
        warm = 0.66 * math.sin(2 * p) + 0.34 * math.sin(p)
        blue = 0.62 * math.sin(2 * p - 0.18) + 0.38 * math.sin(3 * p + 0.31)
        glow = self.lamp * (warm * 0.035)
        led = self.head_led * (0.12 * math.sin(2 * p - 0.45))
        luma = 1 + glow + led + self.stars * (0.32 * np.sin(3 * p + x * 0.019))
        for i, window in enumerate(self.panes):
            luma -= window * 0.33 * (0.5 + 0.5 * math.sin((i % 2 + 1) * p + i * 1.94)) ** 3
        luma -= self.clock * 0.83 * (0.5 - 0.5 * math.cos(seconds * TAU)) ** 1.35
        luma += self.glass * (0.011 * np.cos(y * 1.31 + p * 4) + 0.019 * blue)
        out = im.astype(np.float32) * luma[:, :, None]
        out += self.crt_cast[:, :, None] * np.array([0.8, 2.4, 5.7], np.float32) * blue
        out += self.lamp[:, :, None] * np.array([3.8, 1.4, 0.3], np.float32) * warm
        out += self.hand_guard[:, :, None] * (image - out)
        return np.uint8(np.clip(out + 0.5, 0, 255))
