#!/usr/bin/env python3
"""Hamster vs. Croissant: The Wordless Rescue - pure-stdlib raster illustration."""
import math
import os
import struct
import zlib

TAU = 2.0 * math.pi


def rot_pt(x, y, cx, cy, ang):
    ca, sa = math.cos(ang), math.sin(ang)
    dx, dy = x - cx, y - cy
    return (cx + dx * ca - dy * sa, cy + dx * sa + dy * ca)


def rot_about(x, y, ang):
    ca, sa = math.cos(ang), math.sin(ang)
    return (x * ca - y * sa, x * sa + y * ca)


class Canvas:
    def __init__(self, w=1024, h=1024, ss=2):
        self.w, self.h, self.S = w, h, ss
        self.W, self.H = w * ss, h * ss
        self.buf = bytearray(self.W * self.H * 3)
        self._cb = {}

    def _bytes(self, c):
        b = self._cb.get(c)
        if b is None:
            b = bytes((int(c[0]), int(c[1]), int(c[2])))
            self._cb[c] = b
        return b

    def _hspan(self, yi, x0, x1, c, a=255):
        if yi < 0 or yi >= self.H:
            return
        if x0 < 0:
            x0 = 0
        if x1 > self.W:
            x1 = self.W
        if x1 <= x0:
            return
        buf = self.buf
        off = (yi * self.W + x0) * 3
        n = x1 - x0
        if a >= 255:
            buf[off:off + n * 3] = self._bytes(c) * n
        elif a > 0:
            r, g, b = c
            ia = 255 - a
            end = off + n * 3
            for i in range(off, end, 3):
                buf[i] = (buf[i] * ia + r * a + 127) // 255
                buf[i + 1] = (buf[i + 1] * ia + g * a + 127) // 255
                buf[i + 2] = (buf[i + 2] * ia + b * a + 127) // 255

    def vgrad(self, x0, y0, x1, y1, c0, c1):
        S, W, H = self.S, self.W, self.H
        x0i = max(0, int(round(x0 * S)))
        x1i = min(W, int(round(x1 * S)))
        y0i = max(0, int(round(y0 * S)))
        y1i = min(H, int(round(y1 * S)))
        if x1i <= x0i or y1i <= y0i:
            return
        n = x1i - x0i
        den = max(1, y1i - y0i - 1)
        for yi in range(y0i, y1i):
            t = (yi - y0i) / den
            col = (int(c0[0] + (c1[0] - c0[0]) * t + 0.5),
                   int(c0[1] + (c1[1] - c0[1]) * t + 0.5),
                   int(c0[2] + (c1[2] - c0[2]) * t + 0.5))
            off = (yi * W + x0i) * 3
            self.buf[off:off + n * 3] = self._bytes(col) * n

    def rect(self, x0, y0, x1, y1, c, a=255):
        S = self.S
        x0i = max(0, int(math.floor(x0 * S)))
        x1i = min(self.W, int(math.ceil(x1 * S)))
        y0i = max(0, int(math.floor(y0 * S)))
        y1i = min(self.H, int(math.ceil(y1 * S)))
        for yi in range(y0i, y1i):
            self._hspan(yi, x0i, x1i, c, a)

    def polygon(self, pts, c, a=255):
        if len(pts) < 3:
            return
        S, H = self.S, self.H
        P = [(p[0] * S, p[1] * S) for p in pts]
        ys = [p[1] for p in P]
        ymin = max(0, int(math.floor(min(ys))))
        ymax = min(H - 1, int(math.ceil(max(ys))))
        edges = []
        n = len(P)
        for i in range(n):
            x1, y1 = P[i]
            x2, y2 = P[(i + 1) % n]
            if y1 != y2:
                edges.append((x1, y1, x2, y2))
        for yi in range(ymin, ymax + 1):
            y = yi + 0.5
            xs = []
            for x1, y1, x2, y2 in edges:
                if (y1 <= y < y2) or (y2 <= y < y1):
                    xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            if len(xs) < 2:
                continue
            xs.sort()
            for j in range(0, len(xs) - 1, 2):
                xa, xb = xs[j], xs[j + 1]
                if xb <= xa:
                    continue
                x0i = int(math.ceil(xa - 0.5))
                x1i = int(math.floor(xb - 0.5)) + 1
                self._hspan(yi, x0i, x1i, c, a)

    def ellipse(self, cx, cy, rx, ry, c, rot=0.0, a=255, n=48):
        if rx <= 0 or ry <= 0:
            return
        if abs(rot) < 1e-9:
            S = self.S
            cxi, cyi, rxi, ryi = cx * S, cy * S, rx * S, ry * S
            y0 = max(0, int(math.floor(cyi - ryi)))
            y1 = min(self.H - 1, int(math.ceil(cyi + ryi)))
            for yi in range(y0, y1 + 1):
                dy = (yi + 0.5 - cyi) / ryi
                if abs(dy) < 1.0:
                    hw = rxi * math.sqrt(max(0.0, 1.0 - dy * dy))
                    x0i = int(math.ceil(cxi - hw - 0.5))
                    x1i = int(math.floor(cxi + hw - 0.5)) + 1
                    self._hspan(yi, x0i, x1i, c, a)
        else:
            ca, sa = math.cos(rot), math.sin(rot)
            pts = []
            for k in range(n):
                t = TAU * k / n
                dx, dy = rx * math.cos(t), ry * math.sin(t)
                pts.append((cx + dx * ca - dy * sa, cy + dx * sa + dy * ca))
            self.polygon(pts, c, a)

    def circle(self, cx, cy, r, c, a=255):
        self.ellipse(cx, cy, r, r, c, 0.0, a)

    def round_rect(self, x0, y0, x1, y1, r, c, a=255):
        S = self.S
        x0i, y0i, x1i, y1i = x0 * S, y0 * S, x1 * S, y1 * S
        ri = max(0.0, r * S)
        yi0 = max(0, int(math.floor(y0i)))
        yi1 = min(self.H - 1, int(math.ceil(y1i)))
        for yi in range(yi0, yi1 + 1):
            y = yi + 0.5
            if y < y0i or y > y1i:
                continue
            dx = 0.0
            if y < y0i + ri:
                d = y0i + ri - y
                if d > ri:
                    continue
                dx = ri - math.sqrt(max(0.0, ri * ri - d * d))
            elif y > y1i - ri:
                d = y - (y1i - ri)
                if d > ri:
                    continue
                dx = ri - math.sqrt(max(0.0, ri * ri - d * d))
            xa, xb = x0i + dx, x1i - dx
            x0p = int(math.ceil(xa - 0.5))
            x1p = int(math.floor(xb - 0.5)) + 1
            self._hspan(yi, x0p, x1p, c, a)

    def thick_curve(self, pts, width, c, a=255, step=None):
        if not pts:
            return
        r = width * 0.5
        if len(pts) == 1:
            self.circle(pts[0][0], pts[0][1], r, c, a)
            return
        if step is None:
            step = max(0.8, width * 0.25)
        first = True
        for i in range(len(pts) - 1):
            x1, y1 = pts[i]
            x2, y2 = pts[i + 1]
            dx, dy = x2 - x1, y2 - y1
            dist = math.hypot(dx, dy)
            if dist < 1e-9:
                continue
            n = max(1, int(math.ceil(dist / step)))
            for k in range(0 if first else 1, n + 1):
                t = k / n
                self.circle(x1 + dx * t, y1 + dy * t, r, c, a)
            first = False
        if first:
            self.circle(pts[0][0], pts[0][1], r, c, a)

    def variable_curve(self, pts, radii, c, a=255):
        if len(pts) == 1:
            self.circle(pts[0][0], pts[0][1], radii[0], c, a)
            return
        first = True
        for i in range(len(pts) - 1):
            x1, y1 = pts[i]
            x2, y2 = pts[i + 1]
            r1, r2 = radii[i], radii[i + 1]
            dist = math.hypot(x2 - x1, y2 - y1)
            if dist < 1e-9:
                continue
            step = max(1.0, min(12.0, max(r1, r2, 1.0) * 0.22))
            n = max(1, int(math.ceil(dist / step)))
            for k in range(0 if first else 1, n + 1):
                t = k / n
                self.circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t,
                            r1 + (r2 - r1) * t, c, a)
            first = False
        if first:
            self.circle(pts[0][0], pts[0][1], radii[0], c, a)

    def soft_shape(self, cx, cy, rx, ry, c, alpha, falloff=2.0):
        S, W, H, buf = self.S, self.W, self.H, self.buf
        cxi, cyi, rxi, ryi = cx * S, cy * S, rx * S, ry * S
        x0 = max(0, int(math.floor(cxi - rxi)))
        x1 = min(W - 1, int(math.ceil(cxi + rxi)))
        y0 = max(0, int(math.floor(cyi - ryi)))
        y1 = min(H - 1, int(math.ceil(cyi + ryi)))
        if x1 < x0 or y1 < y0:
            return
        r, g, b = c
        for yi in range(y0, y1 + 1):
            dy = (yi + 0.5 - cyi) / ryi
            rem = 1.0 - dy * dy
            if rem <= 0:
                continue
            row = yi * W * 3
            for xi in range(x0, x1 + 1):
                dx = (xi + 0.5 - cxi) / rxi
                d2 = dx * dx + dy * dy
                if d2 >= 1.0:
                    continue
                f = 1.0 - math.sqrt(d2)
                a = int(alpha * (f ** falloff) + 0.5)
                if a <= 0:
                    continue
                ia = 255 - a
                i = row + xi * 3
                buf[i] = (buf[i] * ia + r * a + 127) // 255
                buf[i + 1] = (buf[i + 1] * ia + g * a + 127) // 255
                buf[i + 2] = (buf[i + 2] * ia + b * a + 127) // 255

    def downsample(self):
        W, w, h = self.W, self.w, self.h
        p = self.buf
        out = bytearray(w * h * 3)
        for y in range(h):
            r0 = (2 * y) * W * 3
            r1 = r0 + W * 3
            o = y * w * 3
            for x in range(w):
                i0 = r0 + x * 6
                i1 = r1 + x * 6
                out[o] = (p[i0] + p[i0 + 3] + p[i1] + p[i1 + 3] + 2) >> 2
                out[o + 1] = (p[i0 + 1] + p[i0 + 4] + p[i1 + 1] + p[i1 + 4] + 2) >> 2
                out[o + 2] = (p[i0 + 2] + p[i0 + 5] + p[i1 + 2] + p[i1 + 5] + 2) >> 2
                o += 3
        return bytes(out)


def write_png(path, w, h, rgb):
    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff))
    raw = bytearray()
    stride = w * 3
    for y in range(h):
        raw.append(0)
        raw.extend(rgb[y * stride:(y + 1) * stride])
    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
           chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


CROIS_CX, CROIS_CY, CROIS_R = 705.0, 432.0, 270.0
CROIS_TILT = math.radians(-14.0)
CROIS_A0, CROIS_A1 = 158.0, 22.0


def c_arc(ang_deg, off=0.0):
    a = math.radians(ang_deg)
    x = CROIS_CX + (CROIS_R + off) * math.cos(a)
    y = CROIS_CY + (CROIS_R + off) * math.sin(a)
    return rot_pt(x, y, CROIS_CX, CROIS_CY, CROIS_TILT)


def c_radii(t):
    base = 7.0 + 118.0 * (max(0.0, math.sin(math.pi * t)) ** 0.70)
    tip = max(0.0, min(1.0, t / 0.16, (1.0 - t) / 0.16))
    return base * (tip ** 0.85)


def arc_pts(a0, a1, off, n=28):
    return [c_arc(a0 + (a1 - a0) * k / (n - 1), off) for k in range(n)]


def draw_rope(cv, pts, width=14, color=(216, 164, 92), outline=(92, 56, 28), mark_step=None):
    cv.thick_curve(pts, width + 7, outline)
    cv.thick_curve(pts, width, color)
    spacing = mark_step or max(10.0, width * 1.3)
    for i in range(len(pts) - 1):
        x1, y1 = pts[i]
        x2, y2 = pts[i + 1]
        dx, dy = x2 - x1, y2 - y1
        dist = math.hypot(dx, dy)
        if dist < 1e-9:
            continue
        tx, ty = dx / dist, dy / dist
        nx, ny = -ty, tx
        n = max(1, int(dist / spacing))
        for k in range(n):
            t = (k + 0.5) / n
            px, py = x1 + dx * t, y1 + dy * t
            a, b = width * 0.36, width * 0.18
            p1 = (px - nx * a - tx * b, py - ny * a - ty * b)
            p2 = (px + nx * a + tx * b, py + ny * a + ty * b)
            cv.thick_curve([p1, p2], max(2.0, width * 0.22), (156, 104, 50))


def draw_croissant(cv):
    N = 81
    pts, radii = [], []
    for i in range(N):
        t = i / (N - 1)
        pts.append(c_arc(CROIS_A0 + (CROIS_A1 - CROIS_A0) * t, 0.0))
        radii.append(c_radii(t))
    cv.variable_curve(pts, [r + 8.0 for r in radii], (132, 72, 24))
    cv.variable_curve(pts, radii, (233, 163, 58))
    cv.thick_curve(arc_pts(134, 46, 45), 26, (200, 118, 36))
    cv.thick_curve(arc_pts(128, 52, -42), 24, (255, 211, 107))
    cv.thick_curve(arc_pts(122, 58, 0), 16, (244, 184, 68))
    cv.thick_curve(arc_pts(126, 54, 22), 7, (176, 94, 28))
    cv.thick_curve(arc_pts(130, 50, -22), 5, (205, 126, 40))
    cv.thick_curve(arc_pts(118, 62, -52, 20), 8, (255, 231, 166))
    cv.thick_curve(arc_pts(112, 68, 18, 20), 6, (255, 224, 138))
    for a in (131, 120, 109, 98, 87, 76, 65, 54, 43):
        t = (CROIS_A0 - a) / (CROIS_A0 - CROIS_A1)
        half = c_radii(t) * 0.80
        ridge, ridge2 = [], []
        for k in range(9):
            u = -1.0 + 2.0 * k / 8.0
            off = half * u
            bend = 5.0 * math.sin(math.pi * (u + 1.0) * 0.5)
            ridge.append(c_arc(a + bend, off))
            ridge2.append(c_arc(a + 3.2 + bend, off))
        cv.thick_curve(ridge, 10.5, (146, 72, 20))
        cv.thick_curve(ridge2, 5.5, (255, 224, 132))
    for ang, off, rx, ry, rot in [(124, -36, 18, 8, -0.3), (106, -20, 14, 7, -0.2),
                                  (86, 32, 16, 7, -0.1), (66, 24, 10, 5, 0.0)]:
        x, y = c_arc(ang, off)
        cv.ellipse(x, y, rx, ry, (255, 249, 225), rot)
    for ang, off, rx, ry in [(100, 58, 14, 6), (78, 52, 11, 5), (56, 38, 9, 4), (140, 38, 8, 4)]:
        x, y = c_arc(ang, off)
        cv.ellipse(x, y, rx, ry, (206, 126, 40))
    ha = 138.0
    t = (CROIS_A0 - ha) / (CROIS_A0 - CROIS_A1)
    rb = c_radii(t)
    band = []
    for k in range(9):
        u = -1.0 + 2.0 * k / 8.0
        bend = 2.5 * math.sin(math.pi * (u + 1.0) * 0.5)
        band.append(c_arc(ha + bend, rb * 0.92 * u))
    draw_rope(cv, band, 17, (217, 166, 94), (92, 56, 28), mark_step=22)
    tie = c_arc(ha, rb * 0.92)
    cv.circle(tie[0], tie[1], 18, (92, 56, 28))
    cv.circle(tie[0], tie[1], 13, (217, 166, 94))
    cv.circle(tie[0] - 3, tie[1] - 4, 4, (244, 207, 143))
    return tie


def draw_teardrop(cv, x, y, s, rot, fill=(158, 222, 236), outline=(70, 148, 172)):
    def shape(sc):
        p = [(0.0, -1.55 * s * sc)]
        for k in range(11):
            a = math.radians(180.0 - 180.0 * k / 10.0)
            p.append((s * sc * math.cos(a), 0.35 * s * sc + s * sc * math.sin(a)))
        out = []
        ca, sa = math.cos(rot), math.sin(rot)
        for px, py in p:
            out.append((x + px * ca - py * sa, y + px * sa + py * ca))
        return out
    cv.polygon(shape(1.16), outline)
    cv.polygon(shape(1.0), fill)
    hx, hy = rot_about(-0.35 * s, 0.35 * s, rot)
    cv.ellipse(x + hx, y + hy, s * 0.22, s * 0.32, (238, 250, 252), rot)


def draw_pawprint(cv, x, y, s, rot, color=(246, 230, 202), alpha=235):
    cv.ellipse(x, y, 0.58 * s, 0.46 * s, color, rot, alpha)
    for ox, oy in [(-0.55, -0.55), (-0.85, -0.1), (-0.75, 0.45), (-0.3, 0.75)]:
        rx, ry = rot_about(ox * s, oy * s, rot)
        cv.ellipse(x + rx, y + ry, 0.22 * s, 0.28 * s, color, rot, alpha)


def draw_crumb(cv, x, y, s, col, rot=0.0):
    pts = []
    for k in range(6):
        a = rot + TAU * k / 6
        rr = s * (0.78 + 0.24 * math.sin(3 * a + rot * 4.0))
        pts.append((x + rr * math.cos(a), y + rr * math.sin(a) * 0.85))
    cv.polygon(pts, col)


def draw_hamster(cv):
    dark = (74, 42, 20)
    fur = (217, 138, 69)
    cream = (251, 227, 184)
    pink = (246, 199, 168)
    blush = (244, 176, 160)
    cv.circle(198, 808, 18, dark)
    cv.circle(198, 808, 14, fur)
    cv.ellipse(265, 790, 64, 78, dark, math.radians(-18))
    cv.ellipse(265, 790, 58, 72, fur, math.radians(-18))
    cv.ellipse(292, 804, 34, 46, cream, math.radians(-18))
    for pts, w in [([(278, 832), (286, 846)], 26), ([(300, 828), (316, 844)], 28)]:
        cv.thick_curve(pts, w, dark)
        cv.thick_curve(pts, w - 8, fur)
    for fx, fy, rx, ry, rot in [(282, 858, 30, 15, math.radians(-8)),
                                (328, 850, 33, 16, math.radians(-10))]:
        cv.ellipse(fx, fy, rx + 4, ry + 4, dark, rot)
        cv.ellipse(fx, fy, rx, ry, pink, rot)
        cv.thick_curve([(fx + rx * 0.35, fy - ry * 0.1), (fx + rx * 0.65, fy - ry * 0.15)], 2.5, dark)
        cv.thick_curve([(fx + rx * 0.25, fy + ry * 0.35), (fx + rx * 0.55, fy + ry * 0.35)], 2.5, dark)
    far_arm = [(302, 750), (335, 738), (365, 728), (394, 724)]
    near_arm = [(304, 766), (340, 756), (374, 746), (406, 738)]
    cv.thick_curve(far_arm, 22, dark)
    cv.thick_curve(far_arm, 15, fur)
    cv.thick_curve(near_arm, 24, dark)
    cv.thick_curve(near_arm, 17, fur)
    for ex, ey, r in [(294, 674, 23), (329, 664, 21)]:
        cv.circle(ex, ey, r + 4, dark)
        cv.circle(ex, ey, r, fur)
        cv.circle(ex, ey, r * 0.58, (242, 167, 165))
    hrot = math.radians(8)
    cv.ellipse(318, 718, 61, 57, dark, hrot)
    cv.ellipse(318, 718, 55, 51, fur, hrot)
    cv.ellipse(348, 736, 36, 30, cream, hrot)
    cv.circle(306, 752, 27, dark)
    cv.circle(306, 752, 23, cream)
    cv.circle(348, 748, 30, dark)
    cv.circle(348, 748, 26, cream)
    cv.ellipse(342, 756, 11, 6, blush, math.radians(-5))
    cv.ellipse(307, 758, 9, 5, blush, math.radians(-5))
    for ex, ey in [(336, 702), (359, 704)]:
        cv.thick_curve([(ex - 7, ey - 6), (ex + 4, ey), (ex - 7, ey + 6)], 4.5, (52, 28, 12))
    cv.thick_curve([(321, 687), (333, 693)], 5, (52, 28, 12))
    cv.thick_curve([(350, 688), (364, 695)], 5, (52, 28, 12))
    cv.ellipse(375, 722, 12, 10, dark)
    cv.ellipse(375, 722, 9, 7, (232, 134, 138))
    cv.ellipse(372, 719, 3, 2, (255, 225, 220))
    cv.round_rect(363, 733, 382, 747, 3.5, dark)
    cv.round_rect(365.5, 735.5, 379.5, 744.5, 2.0, (255, 250, 238))
    cv.rect(371.5, 734.5, 373.5, 745.5, (120, 70, 36))
    cv.thick_curve([(370, 730), (382, 726), (390, 724)], 2.2, (108, 67, 36))
    cv.thick_curve([(372, 736), (384, 735), (392, 736)], 2.2, (108, 67, 36))
    cv.thick_curve([(370, 742), (382, 747), (390, 751)], 2.2, (108, 67, 36))
    for x, y, s, rot in [(268, 652, 11, -0.55), (238, 678, 9, -0.85), (296, 630, 12, -0.25),
                         (222, 718, 8, -1.1), (352, 640, 9, 0.05), (384, 678, 7, 0.45)]:
        draw_teardrop(cv, x, y, s, rot)
    for px, py, r in [(394, 724, 15), (406, 738, 16)]:
        cv.circle(px, py, r + 4, dark)
        cv.circle(px, py, r, pink)
        cv.ellipse(px - 4, py - 5, r * 0.36, r * 0.24, (255, 236, 212))
        cv.thick_curve([(px + 4, py - 7), (px + 9, py + 1)], 2.2, (158, 96, 70))
        cv.thick_curve([(px + 1, py + 5), (px + 7, py + 11)], 2.2, (158, 96, 70))


def draw_window(cv):
    dark = (109, 69, 36)
    cv.round_rect(46, 78, 254, 428, 18, dark)
    cv.round_rect(52, 84, 248, 422, 14, (176, 118, 68))
    cv.vgrad(62, 94, 238, 412, (216, 236, 240), (255, 244, 214))
    cv.circle(112, 150, 28, (255, 250, 224))
    cv.polygon([(62, 390), (100, 375), (140, 392), (180, 370), (238, 390), (238, 412), (62, 412)], (206, 220, 174))
    cv.round_rect(144, 94, 156, 412, 3, dark)
    cv.round_rect(62, 242, 238, 254, 3, dark)
    cv.round_rect(32, 420, 268, 442, 8, dark)
    cv.rect(38, 422, 262, 428, (181, 124, 72))
    cv.soft_shape(150, 448, 110, 10, (62, 34, 16), 50, 1.8)


def draw_jar(cv, x, top, w, bottom, fill, lid, icon, label=True):
    dark, glass = (86, 52, 28), (228, 238, 226)
    cv.round_rect(x - 4, top - 4, x + w + 4, bottom + 4, 16, dark)
    cv.round_rect(x, top, x + w, bottom, 13, glass)
    cv.round_rect(x + 5, top + 8, x + w - 5, bottom - 4, 10, fill)
    if icon == "cookie":
        for ox, oy in [(0.32, 0.55), (0.64, 0.45), (0.48, 0.73)]:
            cv.circle(x + w * ox, top + (bottom - top) * oy, w * 0.13, (174, 112, 62))
            cv.circle(x + w * ox - 2, top + (bottom - top) * oy - 2, w * 0.04, (222, 168, 104))
    cv.round_rect(x + 9, top + 14, x + 16, bottom - 10, 4, (255, 249, 232))
    cv.round_rect(x + w - 18, top + 12, x + w - 13, bottom - 18, 2, (255, 249, 232))
    cv.round_rect(x + 9, top - 12, x + w - 9, top + 6, 5, dark)
    cv.round_rect(x + 12, top - 9, x + w - 12, top + 4, 3, (219, 228, 214))
    cv.round_rect(x + 6, top - 24, x + w - 6, top - 10, 6, dark)
    cv.round_rect(x + 9, top - 21, x + w - 9, top - 13, 4, lid)
    cv.round_rect(x + 12, top - 19, x + 22, top - 15, 2, (255, 232, 196))
    lx0, lx1 = x + 13, x + w - 13
    ly0, ly1 = top + 24, bottom - 18
    if label and ly1 - ly0 >= 16:
        cv.round_rect(lx0, ly0, lx1, ly1, 4, (250, 237, 206))
        cx, cy = (lx0 + lx1) / 2.0, (ly0 + ly1) / 2.0
        if icon == "jam":
            cv.circle(cx, cy + 1, 7, (190, 47, 54))
            cv.ellipse(cx - 2, cy - 1, 2, 3, (238, 126, 126))
            cv.polygon([(cx - 6, cy - 4), (cx, cy - 9), (cx + 6, cy - 4), (cx, cy - 2)], (92, 138, 70))
        elif icon == "flour":
            cv.thick_curve([(cx, cy - 8), (cx, cy + 7)], 2.5, (190, 140, 68))
            for oy in (-6, -1, 4):
                cv.ellipse(cx - 4, cy + oy, 3.5, 2.0, (226, 178, 92), -0.5)
                cv.ellipse(cx + 4, cy + oy, 3.5, 2.0, (226, 178, 92), 0.5)
        elif icon == "honey":
            cv.polygon([(cx, cy - 8), (cx + 7, cy + 1), (cx, cy + 8), (cx - 7, cy + 1)], (226, 158, 42))
            cv.ellipse(cx - 2, cy + 1, 2, 3, (255, 224, 150))


def draw_shelf(cv):
    cv.soft_shape(838, 192, 170, 18, (62, 34, 16), 45, 1.8)
    cv.polygon([(700, 198), (734, 198), (734, 234)], (118, 73, 38))
    cv.polygon([(940, 198), (974, 198), (974, 234)], (118, 73, 38))
    cv.round_rect(672, 176, 1002, 198, 6, (92, 55, 28))
    cv.round_rect(676, 178, 998, 193, 4, (165, 105, 58))
    cv.rect(680, 179, 994, 183, (205, 143, 85))
    draw_jar(cv, 698, 104, 58, 176, (192, 53, 58), (190, 138, 78), "jam")
    draw_jar(cv, 778, 94, 56, 176, (240, 224, 194), (190, 138, 78), "flour")
    draw_jar(cv, 856, 112, 58, 176, (232, 164, 54), (190, 138, 78), "honey")
    draw_jar(cv, 936, 128, 48, 176, (214, 164, 106), (190, 138, 78), "cookie", False)


def draw_lamp(cv):
    cv.soft_shape(540, 215, 125, 115, (255, 232, 160), 48, 1.5)
    cv.thick_curve([(540, 0), (540, 104)], 6, (72, 44, 24))
    cv.round_rect(528, -4, 552, 14, 4, (72, 44, 24))
    cv.polygon([(508, 96), (572, 96), (616, 192), (464, 192)], (74, 38, 22))
    cv.polygon([(514, 103), (566, 103), (606, 185), (474, 185)], (196, 106, 60))
    cv.polygon([(521, 108), (536, 108), (512, 180), (492, 180)], (227, 143, 91))
    cv.ellipse(540, 188, 70, 14, (74, 38, 22))
    cv.ellipse(540, 188, 62, 9, (255, 230, 150))
    cv.circle(540, 193, 18, (240, 197, 110))
    cv.circle(540, 193, 14, (255, 248, 206))
    cv.ellipse(536, 188, 4, 3, (255, 255, 240))


def draw_pan(cv):
    dark = (76, 42, 22)
    cv.soft_shape(864, 362, 82, 80, (70, 38, 18), 40, 1.8)
    cv.circle(856, 250, 10, dark)
    cv.circle(856, 250, 5, (196, 150, 90))
    cv.round_rect(847, 258, 865, 304, 8, dark)
    cv.round_rect(850, 260, 862, 302, 6, (176, 96, 50))
    cv.round_rect(852, 264, 856, 296, 2, (224, 150, 92))
    cv.circle(856, 356, 71, dark)
    cv.circle(856, 356, 65, (186, 102, 52))
    cv.circle(856, 356, 54, (224, 146, 82))
    cv.circle(856, 356, 46, (204, 122, 62))
    arc = [(856 + 36 * math.cos(math.radians(a)), 356 + 36 * math.sin(math.radians(a)))
           for a in range(198, 262, 6)]
    cv.thick_curve(arc, 8, (246, 190, 128))
    cv.ellipse(834, 336, 9, 5, (255, 224, 176), -0.5)
    cv.circle(856, 356, 6, dark)
    cv.circle(856, 356, 3, (214, 150, 92))


def draw_counter(cv):
    cv.vgrad(0, 678, 1024, 1024, (211, 150, 86), (160, 96, 50))
    cv.rect(0, 676, 1024, 686, (236, 190, 127))
    cv.rect(0, 686, 1024, 694, (141, 85, 42))
    for y, amp, ph, col, w in [(728, 9, 0.0, (186, 121, 63), 6), (792, 12, 1.2, (180, 113, 56), 7),
                               (858, 9, 2.1, (210, 146, 84), 5), (926, 11, 0.6, (174, 108, 53), 6),
                               (988, 8, 2.5, (205, 139, 77), 5)]:
        pts = [(x, y + amp * math.sin(x / 95.0 + ph)) for x in range(-20, 1045, 40)]
        cv.thick_curve(pts, w, col)
    for y, col in [(756, (146, 89, 44)), (904, (142, 86, 42))]:
        pts = [(x, y + 6 * math.sin(x / 160.0)) for x in range(-20, 1045, 40)]
        cv.thick_curve(pts, 3.5, col)


def draw_jam_jar(cv):
    dark, glass = (72, 44, 24), (214, 230, 220)
    cv.round_rect(38, 892, 158, 962, 24, dark)
    cv.round_rect(43, 897, 153, 957, 20, glass)
    cv.round_rect(49, 920, 148, 953, 14, (178, 47, 55))
    cv.round_rect(54, 930, 142, 949, 10, (142, 32, 42))
    cv.round_rect(74, 908, 124, 938, 6, (250, 237, 206))
    cv.circle(99, 923, 8, (190, 47, 54))
    cv.ellipse(96, 920, 2.5, 3.5, (238, 126, 126))
    cv.polygon([(92, 919), (99, 913), (106, 919), (99, 921)], (92, 138, 70))
    cv.round_rect(50, 903, 60, 950, 4, (255, 250, 238))
    cv.round_rect(62, 904, 70, 944, 3, (240, 248, 238))
    cv.round_rect(150, 904, 174, 950, 10, dark)
    cv.round_rect(154, 908, 170, 946, 7, glass)
    cv.ellipse(174, 927, 12, 28, dark)
    cv.ellipse(174, 927, 8, 23, (190, 52, 58))
    cv.ellipse(171, 918, 3, 8, (238, 126, 126))
    cv.ellipse(210, 958, 44, 16, (181, 53, 64))
    cv.ellipse(242, 966, 20, 10, (181, 53, 64))
    cv.ellipse(198, 953, 18, 5, (232, 120, 120))
    cv.thick_curve([(177, 944), (182, 958), (192, 970)], 9, (181, 53, 64))
    cv.ellipse(222, 908, 24, 10, dark)
    cv.ellipse(222, 906, 19, 7, (190, 86, 70))
    cv.ellipse(216, 903, 7, 2, (244, 172, 150))


def draw_scene(cv):
    cv.vgrad(0, 0, 1024, 612, (250, 234, 207), (243, 214, 169))
    cv.rect(0, 612, 1024, 678, (235, 198, 146))
    cv.rect(0, 610, 1024, 616, (249, 228, 189))
    cv.rect(0, 616, 1024, 621, (213, 167, 112))
    for x in (96, 232, 368, 504, 640, 776, 912):
        cv.thick_curve([(x, 624), (x, 678)], 4, (224, 185, 132))
    cv.soft_shape(150, 260, 150, 200, (255, 244, 200), 35, 1.6)
    draw_window(cv)
    draw_shelf(cv)
    draw_lamp(cv)
    draw_pan(cv)
    draw_counter(cv)
    cv.polygon([(118, 132), (208, 110), (570, 820), (430, 850)], (255, 248, 220), 22)
    cv.polygon([(70, 260), (150, 238), (360, 820), (240, 850)], (255, 248, 220), 16)
    cv.polygon([(492, 190), (588, 190), (660, 700), (420, 700)], (255, 244, 200), 12)
    for y, x0, x1, col in [(848, 760, 980, (150, 94, 48)), (862, 790, 990, (170, 110, 60)),
                           (832, 820, 970, (190, 130, 74))]:
        pts = [(x0 + (x1 - x0) * k / 6, y + 8 * math.sin(k * 1.1)) for k in range(7)]
        cv.thick_curve(pts, 5, col)
    for pts in [[(972, 500), (996, 508)], [(980, 540), (1004, 548)], [(974, 580), (998, 588)]]:
        cv.thick_curve(pts, 5, (255, 242, 214))
    for dx, dy, rx, ry in [(978, 836, 18, 10), (1000, 850, 14, 8), (956, 846, 12, 7)]:
        cv.ellipse(dx, dy, rx, ry, (247, 232, 204), 0, 180)
    cv.soft_shape(756, 808, 336, 54, (62, 34, 16), 105, 1.8)
    cv.soft_shape(742, 816, 240, 26, (62, 34, 16), 80, 1.8)
    cv.soft_shape(278, 854, 132, 34, (62, 34, 16), 105, 1.8)
    cv.soft_shape(116, 962, 98, 22, (62, 34, 16), 90, 1.8)
    trail = [(46, 986), (92, 994), (140, 982), (188, 991), (236, 980),
             (284, 966), (330, 946), (374, 926), (416, 909), (454, 899)]
    for idx, (tx, ty) in enumerate(trail):
        ax, ay = trail[max(idx - 1, 0)]
        bx, by = trail[min(idx + 1, len(trail) - 1)]
        hx, hy = bx - ax, by - ay
        hl = math.hypot(hx, hy) or 1.0
        hx, hy = hx / hl, hy / hl
        side = 1.0 if idx % 2 == 0 else -1.0
        ox, oy = tx - hy * 12.0 * side, ty + hx * 12.0 * side
        prot = math.atan2(hy, hx) + math.pi + 0.20 * side
        cv.soft_shape(ox, oy, 27, 16, (255, 241, 214), 70, 1.5)
        draw_pawprint(cv, ox, oy, 16.0, prot, (255, 248, 230), 255)
    trail_crumbs = [(455, 865, 7, (214, 144, 62), 0.3), (420, 888, 5, (190, 116, 44), 1.1),
                    (392, 870, 6, (233, 172, 86), 0.7), (350, 900, 5, (170, 98, 38), 0.2),
                    (310, 884, 7, (220, 150, 70), 1.4), (270, 905, 5, (245, 196, 110), 0.9),
                    (230, 890, 6, (150, 86, 32), 0.5), (195, 912, 4, (214, 144, 62), 0.8),
                    (165, 900, 5, (233, 172, 86), 0.2), (140, 928, 4, (190, 116, 44), 1.0)]
    for x, y, s, col, rot in trail_crumbs:
        draw_crumb(cv, x, y, s, col, rot)
    tie = draw_croissant(cv)
    rope = [tie, (tie[0] - 32, tie[1] - 10), (tie[0] - 66, tie[1] - 2),
            (434, 722), (411, 731), (396, 737)]
    draw_rope(cv, rope, 14, (216, 164, 92), (92, 56, 28))
    for pts in [[(178, 770), (135, 762), (105, 766)], [(170, 800), (125, 795), (95, 800)],
                [(180, 832), (140, 828), (112, 834)], [(250, 872), (212, 870), (182, 876)],
                [(262, 886), (222, 888), (186, 896)]]:
        cv.thick_curve(pts, 5, (248, 229, 198))
    for dx, dy, rx, ry in [(256, 866, 28, 16), (232, 852, 22, 13), (330, 880, 24, 12),
                           (354, 886, 15, 9), (300, 884, 20, 10)]:
        cv.ellipse(dx, dy, rx, ry, (246, 231, 204), 0, 200)
    draw_hamster(cv)
    draw_jam_jar(cv)
    fg_crumbs = [(820, 846, 8, (214, 144, 62), 0.3), (866, 864, 6, (190, 116, 44), 1.1),
                 (906, 838, 9, (233, 172, 86), 0.7), (946, 864, 5, (170, 98, 38), 0.2),
                 (978, 886, 7, (220, 150, 70), 1.4), (794, 866, 6, (245, 196, 110), 0.9),
                 (886, 890, 5, (150, 86, 32), 0.5), (754, 858, 5, (233, 172, 86), 0.4),
                 (830, 900, 4, (245, 196, 110), 1.0), (922, 914, 5, (214, 144, 62), 0.6)]
    for x, y, s, col, rot in fg_crumbs:
        draw_crumb(cv, x, y, s, col, rot)
    for x, y, s in [(70, 930, 3), (160, 948, 2.5), (280, 930, 3), (350, 940, 2.5), (450, 920, 3),
                    (560, 940, 2.5), (650, 915, 3), (730, 930, 2.5), (980, 930, 3)]:
        cv.circle(x, y, s, (247, 232, 206))


def main():
    out_dir = os.environ.get("OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    cv = Canvas(1024, 1024, 2)
    draw_scene(cv)
    rgb = cv.downsample()
    out_path = os.path.join(out_dir, "entry.png")
    write_png(out_path, 1024, 1024, rgb)
    print("wrote %s (%d bytes)" % (out_path, os.path.getsize(out_path)))


if __name__ == "__main__":
    main()
