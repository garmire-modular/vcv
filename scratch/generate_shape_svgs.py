#!/usr/bin/env python3
"""
Generate 15 1:1 ratio, black-line, 1pt-stroke SVGs based on Garmire shape generators.
Outputs SVG files to G:/dupe/work/garmire/shapes/ and a visual contact sheet to
G:/dupe/work/garmire/scratch/shapes_contact_sheet.png.
"""

import io
import math
import os
import sys
from pathlib import Path

import resvg_py
from PIL import Image, ImageDraw

ROOT_DIR = Path(__file__).resolve().parent.parent
SHAPES_DIR = ROOT_DIR / "shapes"
CONTACT_SHEET_PATH = ROOT_DIR / "scratch" / "shapes_batch2_contact_sheet.png"

CANVAS_SIZE = 300.0
MARGIN = 24.0


def clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else (hi if v > hi else v)


# ---------------------------------------------------------------------------
# Ramer-Douglas-Peucker simplification + SVG normalization
# ---------------------------------------------------------------------------

def _perp_dist(pt, a, b) -> float:
    ax, ay = a
    bx, by = b
    px, py = pt
    dx = bx - ax
    dy = by - ay
    len_sq = dx * dx + dy * dy
    if len_sq < 1e-12:
        return math.hypot(px - ax, py - ay)
    t = clamp(((px - ax) * dx + (py - ay) * dy) / len_sq, 0.0, 1.0)
    proj_x = ax + t * dx
    proj_y = ay + t * dy
    return math.hypot(px - proj_x, py - proj_y)


def rdp_simplify(pts, eps: float):
    if len(pts) <= 2:
        return pts
    # Iterative stack-based RDP to avoid recursion depth limits on long paths
    keep = [False] * len(pts)
    keep[0] = True
    keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        start, end = stack.pop()
        if end <= start + 1:
            continue
        max_d = -1.0
        max_idx = -1
        a = pts[start]
        b = pts[end]
        for i in range(start + 1, end):
            d = _perp_dist(pts[i], a, b)
            if d > max_d:
                max_d = d
                max_idx = i
        if max_d > eps and max_idx != -1:
            keep[max_idx] = True
            stack.append((start, max_idx))
            stack.append((max_idx, end))
    return [pt for pt, k in zip(pts, keep) if k]


def polylines_to_svg(
    polylines,
    closed: bool = False,
    canvas_size: float = CANVAS_SIZE,
    margin: float = MARGIN,
    rdp_eps: float = 0.08,
) -> str:
    # Filter empty polylines
    valid = [pl for pl in polylines if len(pl) >= 2]
    if not valid:
        raise ValueError("No valid polylines to render")

    all_x = [p[0] for pl in valid for p in pl]
    all_y = [p[1] for pl in valid for p in pl]
    min_x, max_x = min(all_x), max(all_x)
    min_y, max_y = min(all_y), max(all_y)

    cx = 0.5 * (min_x + max_x)
    cy = 0.5 * (min_y + max_y)
    span = max(max_x - min_x, max_y - min_y)
    if span < 1e-9:
        span = 1.0
    scale = (canvas_size - 2.0 * margin) / span
    half_canvas = 0.5 * canvas_size

    path_cmds = []
    for pl in valid:
        mapped = [
            (half_canvas + (x - cx) * scale, half_canvas - (y - cy) * scale)
            for (x, y) in pl
        ]
        if rdp_eps > 0.0:
            mapped = rdp_simplify(mapped, rdp_eps)
        if len(mapped) < 2:
            continue

        # Remove consecutive duplicate rounded points
        deduped = [mapped[0]]
        for pt in mapped[1:]:
            if abs(pt[0] - deduped[-1][0]) >= 0.005 or abs(pt[1] - deduped[-1][1]) >= 0.005:
                deduped.append(pt)
        if len(deduped) < 2:
            continue

        if closed and math.hypot(deduped[0][0] - deduped[-1][0], deduped[0][1] - deduped[-1][1]) < 0.02:
            deduped.pop()
        if len(deduped) < 2:
            continue

        segs = [f"M {deduped[0][0]:.2f} {deduped[0][1]:.2f}"]
        for px, py in deduped[1:]:
            segs.append(f"L {px:.2f} {py:.2f}")
        if closed:
            segs.append("Z")
        path_cmds.append(" ".join(segs))

    d_attr = " ".join(path_cmds)
    size_str = f"{int(canvas_size)}pt"
    vb_str = f"0 0 {int(canvas_size)} {int(canvas_size)}"

    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size_str}" height="{size_str}" viewBox="{vb_str}">\n'
        f'  <path d="{d_attr}" fill="none" stroke="#000000" stroke-width="1" '
        'stroke-linecap="round" stroke-linejoin="round"/>\n'
        "</svg>\n"
    )


# ---------------------------------------------------------------------------
# 15 Shape Generators (ported directly from src/*.cpp and src/**/*.hpp)
# ---------------------------------------------------------------------------

def gen_01_lisa_lissajous():
    rx, ry = 3.0, 4.0
    phase_rad = math.radians(45.0)
    n = 1200
    pts = []
    for i in range(n):
        t = i / n
        x = math.sin(2.0 * math.pi * rx * t + phase_rad)
        y = math.sin(2.0 * math.pi * ry * t)
        pts.append((x, y))
    return [pts], True


def gen_02_daisy_rose():
    k = 5.0
    a = 0.35
    n = 1400
    pts = []
    for i in range(n):
        t = i / n
        theta = 2.0 * math.pi * t
        r = a + math.cos(k * theta)
        pts.append((r * math.cos(theta), r * math.sin(theta)))
    return [pts], True


def _polly_shape(
    n_sides: int,
    base_angle_deg: float,
    split_val: float,
    twist_val: float,
    pinch_val: float,
    bevel_val: float,
    n_pts: int = 1600,
):
    base_angle_rad = math.radians(base_angle_deg)

    def compute_vertex(idx: int):
        base_theta = idx * (2.0 * math.pi / n_sides)
        theta = base_angle_rad + base_theta
        m = n_sides // 2
        split_wave = math.cos(m * idx * (2.0 * math.pi / n_sides))
        r = 1.0 + split_val * 0.40 * split_wave
        return r * math.cos(theta), r * math.sin(theta)

    verts = [compute_vertex(i) for i in range(n_sides)]
    pts = []
    for i in range(n_pts):
        p = i / n_pts
        side_progress = p * n_sides
        side_idx = int(side_progress)
        if side_idx >= n_sides:
            side_idx = 0
        t = side_progress - side_idx
        next_idx = (side_idx + 1) % n_sides

        v1x, v1y = verts[side_idx]
        v2x, v2y = verts[next_idx]

        s_pos = clamp(0.5 + twist_val * 0.38, 0.05, 0.95)
        base_mid_x = (1.0 - s_pos) * v1x + s_pos * v2x
        base_mid_y = (1.0 - s_pos) * v1y + s_pos * v2y

        edg_x = v2x - v1x
        edg_y = v2y - v1y
        edg_len = math.hypot(edg_x, edg_y)
        norm_x = -edg_y / edg_len if edg_len > 1e-5 else 0.0
        norm_y = edg_x / edg_len if edg_len > 1e-5 else 0.0

        sec_x = base_mid_x + (pinch_val * 0.75) * norm_x
        sec_y = base_mid_y + (pinch_val * 0.75) * norm_y

        if t < s_pos:
            u = t / s_pos
            cur_x = (1.0 - u) * v1x + u * sec_x
            cur_y = (1.0 - u) * v1y + u * sec_y
        else:
            u = (t - s_pos) / (1.0 - s_pos)
            cur_x = (1.0 - u) * sec_x + u * v2x
            cur_y = (1.0 - u) * sec_y + u * v2y

        corner_dist = t if t < 0.5 else (1.0 - t)
        if corner_dist < 0.40 and abs(bevel_val) > 0.001:
            blend = ((0.40 - corner_dist) / 0.40) ** 2
            if bevel_val > 0.0:
                circ_r = 0.85
                rad = math.hypot(cur_x, cur_y)
                if rad > 1e-5:
                    tx = (cur_x / rad) * circ_r
                    ty = (cur_y / rad) * circ_r
                    cur_x = (1.0 - blend * bevel_val) * cur_x + (blend * bevel_val) * tx
                    cur_y = (1.0 - blend * bevel_val) * cur_y + (blend * bevel_val) * ty
            else:
                pull = clamp(blend * abs(bevel_val) * 2.1, 0.0, 0.95)
                cur_x *= (1.0 - pull)
                cur_y *= (1.0 - pull)

        pts.append((cur_x, cur_y))

    return [pts], True


def gen_03_polly_star():
    return _polly_shape(
        n_sides=8,
        base_angle_deg=22.5,
        split_val=0.45,
        twist_val=0.20,
        pinch_val=-0.35,
        bevel_val=0.20,
        n_pts=1600,
    )


def gen_04_circe_crescent():
    eclipse_val = 0.62
    d = 2.0 - eclipse_val * 1.85
    alpha = math.acos(clamp(d * 0.5, -1.0, 1.0))
    p_split = 1.0 - alpha / math.pi
    phase_rad = math.radians(-25.0)
    cos_p = math.cos(phase_rad)
    sin_p = math.sin(phase_rad)

    n = 900
    pts = []
    for i in range(n):
        p = i / n
        if p < p_split:
            th = alpha + 2.0 * math.pi * p
            raw_x = math.cos(th)
            raw_y = math.sin(th)
        else:
            u = (p - p_split) / max(1e-6, alpha / math.pi)
            phi = (math.pi + alpha) - u * 2.0 * alpha
            raw_x = d + math.cos(phi)
            raw_y = math.sin(phi)
        rx = raw_x * cos_p - raw_y * sin_p
        ry = raw_x * sin_p + raw_y * cos_p
        pts.append((rx, ry))

    return [pts], True


def _waveform_morph(phase: float, morph: float) -> float:
    phase = phase % 1.0
    morph = clamp(morph, 0.0, 1.0)
    sine = math.sin(2.0 * math.pi * phase)
    triangle = 4.0 * abs(phase - 0.5) - 1.0
    saw = 2.0 * phase - 1.0
    square = 1.0 if phase < 0.5 else -1.0
    pulse = 1.0 if phase < 0.1 else -1.0

    if morph < 0.25:
        t = morph * 4.0
        return sine * (1.0 - t) + triangle * t
    if morph < 0.5:
        t = (morph - 0.25) * 4.0
        return triangle * (1.0 - t) + saw * t
    if morph < 0.75:
        t = (morph - 0.5) * 4.0
        return saw * (1.0 - t) + square * t
    t = (morph - 0.75) * 4.0
    return square * (1.0 - t) + pulse * t


def _maude_shape(
    num_div: int,
    ratio: int,
    shape: float,
    depth: float,
    split: float,
    fold: float,
    twist: float,
    n: int = 2400,
):
    total_cycles = 2 * num_div
    pts = []
    drive = 1.0 + 2.5 * fold
    for i in range(n):
        sub_phase = i / n
        carrier_phase = (sub_phase * total_cycles) % 1.0
        raw_x = _waveform_morph(carrier_phase, shape)
        raw_y = _waveform_morph((carrier_phase + 0.25) % 1.0, shape)

        theta_x = 4.0 * math.pi * sub_phase * ratio
        theta_y = theta_x + twist * math.pi

        split_mod_x = (1.0 - split) * math.cos(theta_x) + split * math.cos(0.5 * theta_x)
        split_mod_y = (1.0 - split) * math.cos(theta_y) + split * math.cos(0.5 * theta_y)

        mod_x = math.sin(drive * split_mod_x * (math.pi * 0.5))
        mod_y = math.sin(drive * split_mod_y * (math.pi * 0.5))

        out_x = (1.0 - depth) * raw_x + depth * (raw_x * mod_x)
        out_y = (1.0 - depth) * raw_y + depth * (raw_y * mod_y)
        pts.append((out_x, out_y))

    return [pts], True


def gen_05_maude_rosette():
    return _maude_shape(
        num_div=5,
        ratio=3,
        shape=0.0,
        depth=0.85,
        split=0.25,
        fold=0.30,
        twist=0.15,
        n=2400,
    )


def _regular_polygon_radius(k: int, th: float) -> float:
    two_pi = 2.0 * math.pi
    th = th % two_pi
    sector = two_pi / k
    half_sec = math.pi / k
    local_th = th % sector
    diff = local_th - half_sec
    cos_diff = math.cos(diff)
    if abs(cos_diff) < 1e-4:
        cos_diff = 1e-4
    return math.cos(half_sec) / cos_diff


def gen_06_ampara_warp():
    shape_val = 6
    warp = 0.45
    env = 0.70
    n = 1400
    pts = []
    for i in range(n):
        p = i / n
        theta = 2.0 * math.pi * p
        warp_angle = theta + warp * (0.8 * env + 0.2) * math.sin(shape_val * theta)
        r_geom = _regular_polygon_radius(shape_val, warp_angle) * (
            1.0 + warp * 0.4 * math.cos(2.0 * theta)
        )
        disp = 0.15 * (0.65 * math.sin(12.0 * theta) + 0.35 * math.cos(18.0 * theta))
        r = r_geom + disp
        pts.append((r * math.cos(theta), r * math.sin(theta)))
    return [pts], True


def _georgia_project(p3, p2d, rot_x_param, rot_y_param, rot_z_param, depth):
    px, py, pz = p3
    rot_x = 0.5 * math.pi + rot_x_param * 2.0 * math.pi
    rot_y = rot_y_param * 2.0 * math.pi
    rot_z = rot_z_param * 2.0 * math.pi

    cx, sx = math.cos(rot_x), math.sin(rot_x)
    y1 = py * cx - pz * sx
    z1 = py * sx + pz * cx

    cy, sy = math.cos(rot_y), math.sin(rot_y)
    x2 = px * cy + z1 * sy
    z2 = -px * sy + z1 * cy

    cz, sz = math.cos(rot_z), math.sin(rot_z)
    x3 = x2 * cz - y1 * sz
    y3 = x2 * sz + y1 * cz

    x2d = p2d[0] * cz - p2d[1] * sz
    y2d = p2d[0] * sz + p2d[1] * cz

    d_cam = 3.0
    z_eff = max(0.2, 1.0 + depth * (z2 / d_cam))
    x3d = x3 / z_eff
    y3d = y3 / z_eff

    proj_x = (1.0 - depth) * x2d + depth * x3d
    proj_y = (1.0 - depth) * y2d + depth * y3d
    return proj_x, proj_y


def gen_07_georgia_toroid():
    r1, r2 = 0.65, 0.30
    k = 14.0
    k_toroid = k * 2.0
    rot_x_param = -0.16
    rot_y_param = 0.0
    rot_z_param = 0.0
    depth = 0.85

    n = 3200
    pts = []
    for i in range(n):
        phase = i / n
        u_tor = 2.0 * math.pi * ((phase * k_toroid) % 1.0)
        cu, su = math.cos(u_tor), math.sin(u_tor)
        phi = 2.0 * math.pi * phase
        cphi, sphi = math.cos(phi), math.sin(phi)
        p3 = ((r1 + r2 * cu) * cphi, (r1 + r2 * cu) * sphi, r2 * su)
        p2d = ((r1 + r2 * cu) * cphi, (r1 + r2 * cu) * sphi, 0.0)
        pts.append(_georgia_project(p3, p2d, rot_x_param, rot_y_param, rot_z_param, depth))
    return [pts], True


def gen_08_georgia_catenoid():
    k = 18.0
    rot_x_param = -0.07
    rot_y_param = 0.0
    rot_z_param = 0.04
    depth = 0.85

    n = 2400
    pts = []
    for i in range(n):
        phase = i / (n - 1)
        t = phase
        z = -0.85 + 1.70 * t
        r = 0.25 * math.cosh(z / 0.45)
        u = 2.0 * math.pi * (phase * k)
        cu, su = math.cos(u), math.sin(u)
        p3 = (r * cu, r * su, z)
        p2d = (0.25 * cu, 0.25 * su, 0.0)
        pts.append(_georgia_project(p3, p2d, rot_x_param, rot_y_param, rot_z_param, depth))
    return [pts], False


def gen_09_crissy_bowtie():
    pinch = 0.25
    n = 1000
    pts = []
    for i in range(n):
        u = i / n
        theta = 2.0 * math.pi * u
        sx = math.cos(theta)
        sy = math.sin(2.0 * theta)
        r = math.hypot(sx, sy)
        if r > 1e-6:
            r_mod = r ** (1.0 + 2.0 * pinch)
            scale = r_mod / r
            pts.append((sx * scale, sy * scale))
        else:
            pts.append((0.0, 0.0))
    return [pts], True


def gen_10_ziggy_serpentine():
    num_lines = 7
    tilt = 0.20
    smooth = 0.70
    x_max = 0.88
    dy = 2.0 / num_lines
    turn_frac = 0.20
    sweep_frac = 1.0 - turn_frac
    u_max = (num_lines - 0.08) / num_lines

    n = 1800
    pts = []
    for i in range(n):
        u = (i / (n - 1)) * u_max
        w = u * num_lines
        k = int(math.floor(w))
        if k >= num_lines:
            k = num_lines - 1
        v = w - k
        yk = -1.0 + (2.0 * k + 1.0) / num_lines
        is_even = (k % 2 == 0)

        # Mode A: serpentine zigzag
        x_tri = (-x_max + 2.0 * x_max * v) if is_even else (x_max - 2.0 * x_max * v)
        x_sin = (-x_max * math.cos(math.pi * v)) if is_even else (x_max * math.cos(math.pi * v))
        x_a = (1.0 - smooth) * x_tri + smooth * x_sin
        y_a = -1.0 + 2.0 * u

        # Mode B: stepped raster with turnaround caps
        if k < num_lines - 1:
            if v < sweep_frac:
                s = v / sweep_frac
                x_b = (-x_max + 2.0 * x_max * s) if is_even else (x_max - 2.0 * x_max * s)
                y_b = yk
            else:
                p = (v - sweep_frac) / turn_frac
                bulge = (dy * 0.75) * smooth * math.sin(math.pi * p)
                x_b = (x_max + bulge) if is_even else (-x_max - bulge)
                s_curve = 0.5 * (1.0 - math.cos(math.pi * p))
                vert_p = (1.0 - smooth) * p + smooth * s_curve
                y_b = yk + dy * vert_p
        else:
            fly_frac = 0.08
            sweep_frac_last = 1.0 - fly_frac
            s = clamp(v / sweep_frac_last, 0.0, 1.0)
            x_b = (-x_max + 2.0 * x_max * s) if is_even else (x_max - 2.0 * x_max * s)
            y_b = yk

        raw_x = (1.0 - tilt) * x_b + tilt * x_a
        raw_y = (1.0 - tilt) * y_b + tilt * y_a
        pts.append((raw_x, raw_y))

    return [pts], False


def gen_11_annette_combinee():
    p1 = 6.0
    p2 = 0.80
    n = 1400
    pts = []
    for i in range(n):
        phi = i / n
        theta = 2.0 * math.pi * phi
        x = (1.0 - 0.5 * p2) * 0.55 * math.cos(theta) + 0.35 * p2 * math.cos(theta * p1)
        y = (1.0 - 0.5 * p2) * 0.55 * math.sin(theta) + 0.35 * p2 * math.sin(theta * p1)
        pts.append((x, y))
    return [pts], True


def gen_12_annette_spirale():
    p1 = 4.5
    p2 = 0.95
    n = 1600
    pts = []
    for i in range(n):
        p = i / (n - 1)
        r = 0.15 + 0.80 * p2 * (0.5 + 0.5 * math.sin(math.pi * p))
        theta = 2.0 * math.pi * p * p1
        pts.append((r * math.cos(theta), r * math.sin(theta)))
    return [pts], False


def _rk4_step(deriv_fn, s, dt):
    k1 = deriv_fn(s)
    k2 = deriv_fn((s[0] + 0.5 * dt * k1[0], s[1] + 0.5 * dt * k1[1], s[2] + 0.5 * dt * k1[2]))
    k3 = deriv_fn((s[0] + 0.5 * dt * k2[0], s[1] + 0.5 * dt * k2[1], s[2] + 0.5 * dt * k2[2]))
    k4 = deriv_fn((s[0] + dt * k3[0], s[1] + dt * k3[1], s[2] + dt * k3[2]))
    return (
        s[0] + (dt / 6.0) * (k1[0] + 2.0 * k2[0] + 2.0 * k3[0] + k4[0]),
        s[1] + (dt / 6.0) * (k1[1] + 2.0 * k2[1] + 2.0 * k3[1] + k4[1]),
        s[2] + (dt / 6.0) * (k1[2] + 2.0 * k2[2] + 2.0 * k3[2] + k4[2]),
    )


def gen_13_eris_lorenz():
    sigma = 10.0
    beta = 8.0 / 3.0
    c = 0.45
    rho = 14.0 + 31.0 * c  # 27.95

    def deriv(s):
        x, y, z = s
        return (
            clamp(sigma * (y - x), -500.0, 500.0),
            clamp(x * (rho - z) - y, -500.0, 500.0),
            clamp(x * y - beta * z, -500.0, 500.0),
        )

    s = (0.1, 0.1, 0.1)
    dt = 0.010
    for _ in range(400):
        s = _rk4_step(deriv, s, dt)
    pts = []
    for _ in range(2000):
        s = _rk4_step(deriv, s, dt)
        pts.append((s[0], s[2]))  # projX=0, projY=2
    return [pts], False


def gen_14_eris_aizawa():
    a = 0.95
    b = 0.7
    param_c = 0.6
    e = 0.25
    d = 3.5
    f = 0.1

    def deriv(s):
        x, y, z = s
        return (
            clamp((z - b) * x - d * y, -500.0, 500.0),
            clamp(d * x + (z - b) * y, -500.0, 500.0),
            clamp(param_c + a * z - (z ** 3) / 3.0 - (x * x + y * y) * (1.0 + e * z) + f * z * (x ** 3), -500.0, 500.0),
        )

    s = (0.1, 0.0, 0.0)
    dt = 0.015
    for _ in range(500):
        s = _rk4_step(deriv, s, dt)
    pts = []
    for _ in range(2400):
        s = _rk4_step(deriv, s, dt)
        pts.append((s[0], s[1]))  # projX=0, projY=1
    return [pts], False


def gen_15_joy_ridgeline():
    num_lines = 20
    samples = 240
    tilt = 0.15
    decay = 0.88
    win_half = 0.82
    height_scale = 0.65

    front_scale = 1.0 + 2.0 * tilt
    y_travel_comp = 1.0 - 0.45 * tilt

    occlusion = [-10.0] * samples
    polylines = []

    for line_idx in range(num_lines):
        z_depth = line_idx / (num_lines - 1)
        persp = front_scale / (1.0 + 4.0 * tilt * z_depth)
        rel_line = (line_idx - (num_lines - 1) * 0.5) / ((num_lines - 1) * 0.5)
        crawl = math.copysign(abs(rel_line) ** (1.0 + 1.2 * tilt), rel_line)
        y_base = crawl * decay * 0.65 * y_travel_comp

        # Deterministic multi-peak pulsar ridge waveform per line
        c1 = -0.22 + 0.18 * math.sin(line_idx * 0.65 + 0.4)
        c2 = 0.05 + 0.14 * math.cos(line_idx * 0.52 - 0.8)
        c3 = 0.28 + 0.15 * math.sin(line_idx * 0.85 + 1.9)
        a1 = 0.42 + 0.25 * (0.5 + 0.5 * math.sin(line_idx * 1.13))
        a2 = 0.55 + 0.30 * (0.5 + 0.5 * math.cos(line_idx * 0.77 + 0.5))
        a3 = 0.36 + 0.22 * (0.5 + 0.5 * math.sin(line_idx * 1.41 + 2.1))
        w1 = 0.065 + 0.025 * math.cos(line_idx * 0.9)
        w2 = 0.050 + 0.020 * math.sin(line_idx * 1.2)
        w3 = 0.070 + 0.025 * math.cos(line_idx * 0.7 + 1.0)

        current_seg = []
        for s_idx in range(samples):
            u = s_idx / (samples - 1)
            x_norm = u * 2.0 - 1.0
            abs_x = abs(x_norm)
            taper = 0.5 * (1.0 + math.cos(math.pi * abs_x / win_half)) if abs_x < win_half else 0.0

            # Pulsar multi-Gaussian ridge + subtle high-freq detail
            g1 = a1 * math.exp(-((x_norm - c1) / w1) ** 2)
            g2 = a2 * math.exp(-((x_norm - c2) / w2) ** 2)
            g3 = a3 * math.exp(-((x_norm - c3) / w3) ** 2)
            ripple = 0.05 * math.sin(36.0 * x_norm + line_idx * 1.7) + 0.03 * math.cos(58.0 * x_norm - line_idx * 2.3)
            wave = max(0.0, g1 + g2 + g3 + ripple * (g1 + g2 + g3 + 0.15))

            disp = wave * taper
            y_peak = disp * height_scale * persp * (1.0 - 0.25 * tilt)
            x_out = x_norm * persp
            y_out = y_base + y_peak

            if y_out > occlusion[s_idx]:
                occlusion[s_idx] = y_out
                current_seg.append((x_out, y_out))
            else:
                if len(current_seg) >= 2:
                    polylines.append(current_seg)
                current_seg = []

        if len(current_seg) >= 2:
            polylines.append(current_seg)

    return polylines, False


def _rk4_step_t(deriv_fn, s, t, dt):
    k1 = deriv_fn(s, t)
    k2 = deriv_fn((s[0] + 0.5 * dt * k1[0], s[1] + 0.5 * dt * k1[1], s[2] + 0.5 * dt * k1[2]), t + 0.5 * dt)
    k3 = deriv_fn((s[0] + 0.5 * dt * k2[0], s[1] + 0.5 * dt * k2[1], s[2] + 0.5 * dt * k2[2]), t + 0.5 * dt)
    k4 = deriv_fn((s[0] + dt * k3[0], s[1] + dt * k3[1], s[2] + dt * k3[2]), t + dt)
    return (
        s[0] + (dt / 6.0) * (k1[0] + 2.0 * k2[0] + 2.0 * k3[0] + k4[0]),
        s[1] + (dt / 6.0) * (k1[1] + 2.0 * k2[1] + 2.0 * k3[1] + k4[1]),
        s[2] + (dt / 6.0) * (k1[2] + 2.0 * k2[2] + 2.0 * k3[2] + k4[2]),
    )


def gen_16_georgia_pyramid():
    k = 16.0
    rot_x_param = -0.06
    rot_y_param = 0.08
    rot_z_param = 0.0
    depth = 0.85

    n = 2200
    pts = []
    for i in range(n):
        phase = i / (n - 1)
        h = phase
        z = -0.85 + 1.70 * h
        r_h = h * 0.85
        u = 2.0 * math.pi * (phase * k)
        cu, su = math.cos(u), math.sin(u)
        denom = max(abs(cu), abs(su), 1e-6)
        p3 = (r_h * cu / denom, r_h * su / denom, z)
        p2d = (0.425 * cu / denom, 0.425 * su / denom, 0.0)
        pts.append(_georgia_project(p3, p2d, rot_x_param, rot_y_param, rot_z_param, depth))
    return [pts], False


def gen_17_georgia_cube_grid():
    cube_size = 0.85 * 0.975
    cube_span = 2.0 * cube_size
    k_sec = 4.0
    rot_x_param = -0.09
    rot_y_param = 0.11
    rot_z_param = 0.03
    depth = 1.0

    n_pass = 800
    passes = [[], [], []]
    for i in range(n_pass):
        sub = i / (n_pass - 1)
        u_sec = 2.0 * math.pi * (sub * k_sec)
        cu, su = math.cos(u_sec), math.sin(u_sec)
        den = max(abs(cu), abs(su), 1e-6)
        p2d = (cube_size * cu / den, cube_size * su / den, 0.0)

        p3_0 = (cube_size * cu / den, cube_size * su / den, cube_size - sub * cube_span)
        p3_1 = (cube_size - sub * cube_span, cube_size * cu / den, cube_size * su / den)
        p3_2 = (cube_size * cu / den, -cube_size + sub * cube_span, cube_size * su / den)

        passes[0].append(_georgia_project(p3_0, p2d, rot_x_param, rot_y_param, rot_z_param, depth))
        passes[1].append(_georgia_project(p3_1, p2d, rot_x_param, rot_y_param, rot_z_param, depth))
        passes[2].append(_georgia_project(p3_2, p2d, rot_x_param, rot_y_param, rot_z_param, depth))

    return passes, False


def gen_18_polly_pinwheel_star():
    return _polly_shape(
        n_sides=6,
        base_angle_deg=0.0,
        split_val=0.0,
        twist_val=0.35,
        pinch_val=0.55,
        bevel_val=-0.18,
        n_pts=1600,
    )


def gen_19_annette_enveloppement():
    p1 = 0.92
    p2 = 5.0
    n = 1600
    pts = []
    for i in range(n):
        phi = i / n
        theta = 2.0 * math.pi * phi
        r = p1 * (0.5 + 0.5 * math.sin(theta))
        theta_c = theta * p2
        pts.append((r * math.cos(theta_c), r * math.sin(theta_c)))
    return [pts], True


def gen_20_eris_duffing():
    e = 0.25
    m0 = -0.0845
    m1 = 0.66
    omega = 1.0
    c = 0.95
    gamma = 0.18 + 0.185 * c  # 0.35575

    def deriv(s, t):
        x, y, _ = s
        pwl = -m1 * x - 0.5 * (m0 - m1) * (abs(x + 1.0) - abs(x - 1.0))
        return (
            clamp(y, -500.0, 500.0),
            clamp(pwl - e * y + gamma * math.cos(omega * t), -500.0, 500.0),
            clamp(-omega * math.sin(omega * t), -500.0, 500.0),
        )

    s = (0.1, 0.1, 0.1)
    dt = 0.05
    t = 0.0
    for _ in range(400):
        s = _rk4_step_t(deriv, s, t, dt)
        t += dt
    pts = []
    for _ in range(2400):
        s = _rk4_step_t(deriv, s, t, dt)
        t += dt
        pts.append((s[0], s[1]))
    return [pts], False


def gen_21_maude_triangle_mandala():
    return _maude_shape(
        num_div=6,
        ratio=2,
        shape=0.25,
        depth=0.90,
        split=0.0,
        fold=0.25,
        twist=0.0,
        n=2400,
    )


GENERATORS = [
    ("01_lisa_lissajous.svg", "Lisa", gen_01_lisa_lissajous),
    ("02_daisy_rose.svg", "Daisy", gen_02_daisy_rose),
    ("03_polly_star.svg", "Polly", gen_03_polly_star),
    ("04_circe_crescent.svg", "Circe", gen_04_circe_crescent),
    ("05_maude_rosette.svg", "Maude", gen_05_maude_rosette),
    ("06_ampara_warp.svg", "Ampara", gen_06_ampara_warp),
    ("07_georgia_toroid.svg", "Georgia Toroid", gen_07_georgia_toroid),
    ("08_georgia_catenoid.svg", "Georgia Catenoid", gen_08_georgia_catenoid),
    ("09_crissy_bowtie.svg", "Crissy", gen_09_crissy_bowtie),
    ("10_ziggy_serpentine.svg", "Ziggy", gen_10_ziggy_serpentine),
    ("11_annette_combinee.svg", "Annette Combinee", gen_11_annette_combinee),
    ("12_annette_spirale.svg", "Annette Spirale", gen_12_annette_spirale),
    ("13_eris_lorenz.svg", "Eris Lorenz", gen_13_eris_lorenz),
    ("14_eris_aizawa.svg", "Eris Aizawa", gen_14_eris_aizawa),
    ("15_joy_ridgeline.svg", "Joy", gen_15_joy_ridgeline),
    ("16_georgia_pyramid.svg", "Georgia Pyramid", gen_16_georgia_pyramid),
    ("17_georgia_cube_grid.svg", "Georgia Cube Grid", gen_17_georgia_cube_grid),
    ("18_polly_pinwheel_star.svg", "Polly Pinwheel", gen_18_polly_pinwheel_star),
    ("19_annette_enveloppement.svg", "Annette Enveloppement", gen_19_annette_enveloppement),
    ("20_eris_duffing.svg", "Eris Duffing", gen_20_eris_duffing),
    ("21_maude_triangle_mandala.svg", "Maude Triangle", gen_21_maude_triangle_mandala),
]


def render_contact_sheet(svg_entries):
    cols, rows = 3, 2
    cell_w, cell_h = 340, 370
    img_size = 320
    sheet = Image.new("RGB", (cols * cell_w, rows * cell_h), (245, 245, 245))
    draw = ImageDraw.Draw(sheet)

    for idx, (filename, label, svg_text) in enumerate(svg_entries):
        r = idx // cols
        c = idx % cols
        x0 = c * cell_w + (cell_w - img_size) // 2
        y0 = r * cell_h + 10

        # Render SVG onto white tile using resvg_py
        svg_px = svg_text.replace('width="300pt"', f'width="{img_size}"').replace(
            'height="300pt"', f'height="{img_size}"'
        )
        png_bytes = resvg_py.svg_to_bytes(svg_string=svg_px, width=img_size, height=img_size)
        tile_rgba = Image.open(io.BytesIO(png_bytes)).convert("RGBA")
        tile_bg = Image.new("RGBA", (img_size, img_size), (255, 255, 255, 255))
        tile_comp = Image.alpha_composite(tile_bg, tile_rgba).convert("RGB")
        sheet.paste(tile_comp, (x0, y0))
        draw.rectangle([x0, y0, x0 + img_size - 1, y0 + img_size - 1], outline=(210, 210, 210), width=1)
        draw.text((x0 + 4, y0 + img_size + 8), f"{filename} ({label})", fill=(30, 30, 30))

    CONTACT_SHEET_PATH.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(CONTACT_SHEET_PATH)
    print(f"Saved contact sheet: {CONTACT_SHEET_PATH}")


def main():
    SHAPES_DIR.mkdir(parents=True, exist_ok=True)
    rendered = []
    for filename, label, fn in GENERATORS:
        polylines, closed = fn()
        svg_text = polylines_to_svg(polylines, closed=closed)
        out_path = SHAPES_DIR / filename
        out_path.write_text(svg_text, encoding="utf-8")
        rendered.append((filename, label, svg_text))
        print(f"Generated {out_path} ({len(svg_text)} bytes)")

    render_contact_sheet(rendered[15:])


if __name__ == "__main__":
    main()
