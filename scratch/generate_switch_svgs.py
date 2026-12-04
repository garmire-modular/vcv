#!/usr/bin/env python3
"""
Generate Garmire's original NanoSVG-compliant custom 2-position and 3-position
slide-switch SVGs (matching CKSS and CKSSThree dimensions for drop-in use)
and render a multi-skin preview sheet for visual inspection.
"""

import os
import sys
from pathlib import Path

# Ensure MSYS2 DLLs are found for cairosvg / libcairo on Windows
msys_bin = r"C:\msys64\mingw64\bin"
if os.path.exists(msys_bin):
    os.environ["PATH"] = msys_bin + os.path.pathsep + os.environ.get("PATH", "")
    if hasattr(os, "add_dll_directory"):
        try:
            os.add_dll_directory(msys_bin)
        except Exception:
            pass

import cairosvg
from PIL import Image, ImageDraw, ImageFont


def build_switch_svg(width: float, height: float, positions: int, active_index: int) -> str:
    """
    Build a NanoSVG-compliant slide switch SVG.
    - positions: 2 or 3
    - active_index: 0 = bottom, (positions - 1) = top
    """
    assert positions in (2, 3)
    assert 0 <= active_index < positions

    # Outer frame & recessed track geometry
    outer_r = 1.45
    bezel_inset = 0.55
    track_x = 1.45 if positions == 2 else 1.38
    track_y = 1.45 if positions == 2 else 1.40
    track_w = round(width - 2.0 * track_x, 3)
    track_h = round(height - 2.0 * track_y, 3)

    # Cap (actuator) geometry: 8.85 px tall, traveling cleanly between bottom and top
    cap_h = 8.85
    cap_x = round(track_x + 0.15, 3)
    cap_w = round(track_w - 0.30, 3)

    y_bottom = track_y + track_h - cap_h
    y_top = track_y
    if positions == 2:
        # index 0 -> bottom, index 1 -> top
        cap_y = y_bottom if active_index == 0 else y_top
    else:
        # index 0 -> bottom, index 1 -> middle, index 2 -> top
        if active_index == 0:
            cap_y = y_bottom
        elif active_index == 1:
            cap_y = 0.5 * (y_top + y_bottom)
        else:
            cap_y = y_top
    cap_y = round(cap_y, 3)

    # Subtle detent notch lines inside the recessed track (visible when uncovered)
    detent_lines = []
    for idx in range(positions):
        if positions == 2:
            dy = y_bottom + cap_h * 0.5 if idx == 0 else y_top + cap_h * 0.5
        else:
            if idx == 0:
                dy = y_bottom + cap_h * 0.5
            elif idx == 1:
                dy = 0.5 * (y_top + y_bottom) + cap_h * 0.5
            else:
                dy = y_top + cap_h * 0.5
        detent_lines.append(
            f'    <rect x="{track_x + 2.2:.3f}" y="{dy - 0.35:.3f}" width="{track_w - 4.4:.3f}" height="0.700" rx="0.35" fill="#252525" />'
        )

    # Cast shadow below the cap when it is not resting on the bottom wall
    shadow_svg = ""
    if active_index > 0:
        sh_y = round(cap_y + cap_h, 3)
        sh_h = round(min(2.8, (track_y + track_h) - sh_y), 3)
        if sh_h > 0.2:
            shadow_svg = (
                f'  <rect x="{track_x:.3f}" y="{sh_y:.3f}" width="{track_w:.3f}" '
                f'height="{sh_h:.3f}" fill="#050505" opacity="0.70" />\n'
            )

    # 4 tactile grip ridges + center high-contrast Garmire indicator bar (#e2e2e2)
    # Cap height is 8.85 -> place top bevel, 2 upper ridges, center bar, 2 lower ridges, bottom shadow
    ridge_offsets = [1.55, 2.85, 5.45, 6.75]
    ridges_svg = []
    for off in ridge_offsets:
        ry = round(cap_y + off, 3)
        ridges_svg.append(
            f'    <rect x="{cap_x + 0.45:.3f}" y="{ry:.3f}" width="{cap_w - 0.90:.3f}" height="0.550" fill="#171717" />'
        )
        ridges_svg.append(
            f'    <rect x="{cap_x + 0.45:.3f}" y="{ry + 0.55:.3f}" width="{cap_w - 0.90:.3f}" height="0.300" fill="#505050" />'
        )

    # Center indicator bar (matches #e2e2e2 pointer accent of res/knob.svg)
    ind_y = round(cap_y + 4.02, 3)
    ind_x = round(cap_x + 1.35, 3)
    ind_w = round(cap_w - 2.70, 3)

    svg = f'''<?xml version="1.0" encoding="utf-8"?>
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}px" height="{height}px">
  <defs>
    <linearGradient id="bezelGrad" x1="{width/2:.3f}" y1="0" x2="{width/2:.3f}" y2="{height}">
      <stop offset="0" stop-color="#545454" />
      <stop offset="0.18" stop-color="#303030" />
      <stop offset="0.85" stop-color="#222222" />
      <stop offset="1" stop-color="#141414" />
    </linearGradient>
    <linearGradient id="trackGrad" x1="{width/2:.3f}" y1="{track_y:.3f}" x2="{width/2:.3f}" y2="{track_y + track_h:.3f}">
      <stop offset="0" stop-color="#0b0b0b" />
      <stop offset="0.25" stop-color="#141414" />
      <stop offset="1" stop-color="#1c1c1c" />
    </linearGradient>
    <linearGradient id="capGrad" x1="{width/2:.3f}" y1="{cap_y:.3f}" x2="{width/2:.3f}" y2="{cap_y + cap_h:.3f}">
      <stop offset="0" stop-color="#484848" />
      <stop offset="0.45" stop-color="#333333" />
      <stop offset="1" stop-color="#222222" />
    </linearGradient>
  </defs>

  <!-- Outer Housing Shadow & Chamfered Metallic Bezel -->
  <rect x="0" y="0" width="{width}" height="{height}" rx="{outer_r}" fill="#111111" />
  <rect x="{bezel_inset:.3f}" y="{bezel_inset:.3f}" width="{width - 2*bezel_inset:.3f}" height="{height - 2*bezel_inset:.3f}" rx="1.05" fill="url(#bezelGrad)" />
  <rect x="{track_x - 0.25:.3f}" y="{track_y - 0.25:.3f}" width="{track_w + 0.50:.3f}" height="{track_h + 0.50:.3f}" rx="0.85" fill="#181818" />

  <!-- Recessed Switch Channel -->
  <rect x="{track_x:.3f}" y="{track_y:.3f}" width="{track_w:.3f}" height="{track_h:.3f}" rx="0.65" fill="url(#trackGrad)" />
  <rect x="{track_x:.3f}" y="{track_y:.3f}" width="{track_w:.3f}" height="1.150" rx="0.50" fill="#050505" opacity="0.65" />
  <g>
{chr(10).join(detent_lines)}
  </g>

  <!-- Actuator Cast Shadow -->
{shadow_svg}  <!-- Machined Slide Actuator Cap -->
  <g>
    <rect x="{cap_x:.3f}" y="{cap_y:.3f}" width="{cap_w:.3f}" height="{cap_h:.3f}" rx="0.55" fill="url(#capGrad)" stroke="#121212" stroke-width="0.40" />
    <rect x="{cap_x + 0.25:.3f}" y="{cap_y + 0.20:.3f}" width="{cap_w - 0.50:.3f}" height="0.650" rx="0.25" fill="#7c7c7c" />
    <rect x="{cap_x + 0.25:.3f}" y="{cap_y + cap_h - 0.75:.3f}" width="{cap_w - 0.50:.3f}" height="0.550" rx="0.20" fill="#151515" />
{chr(10).join(ridges_svg)}
    <rect x="{ind_x - 0.25:.3f}" y="{ind_y - 0.20:.3f}" width="{ind_w + 0.50:.3f}" height="1.300" rx="0.45" fill="#131313" />
    <rect x="{ind_x:.3f}" y="{ind_y:.3f}" width="{ind_w:.3f}" height="0.900" rx="0.35" fill="#e2e2e2" />
  </g>
</svg>
'''
    return svg


def render_svg_to_pil(svg_path: Path, scale: float) -> Image.Image:
    png_bytes = cairosvg.svg2png(url=str(svg_path), scale=scale)
    from io import BytesIO
    return Image.open(BytesIO(png_bytes)).convert("RGBA")


def main():
    root = Path(r"g:\dupe\work\garmire")
    res_dir = root / "res"
    scratch_dir = root / "scratch"
    artifact_dir = Path(r"C:\Users\Pat\.gemini\antigravity\brain\0089eeb1-3fb0-411e-a393-377faab96d76")

    specs = [
        ("switch_2_0.svg", 14.0, 20.64111, 2, 0, "2-Pos Bot\n(Frame 0)"),
        ("switch_2_1.svg", 14.0, 20.64111, 2, 1, "2-Pos Top\n(Frame 1)"),
        ("switch_3_0.svg", 13.457, 28.34766, 3, 0, "3-Pos Bot\n(Frame 0)"),
        ("switch_3_1.svg", 13.457, 28.34766, 3, 1, "3-Pos Mid\n(Frame 1)"),
        ("switch_3_2.svg", 13.457, 28.34766, 3, 2, "3-Pos Top\n(Frame 2)"),
    ]

    generated_paths = []
    for fname, w, h, pos, idx, _ in specs:
        svg_text = build_switch_svg(w, h, pos, idx)
        out_path = res_dir / fname
        out_path.write_text(svg_text, encoding="utf-8")
        generated_paths.append(out_path)
        print(f"Wrote {out_path}")

    # Build multi-skin visual inspection sheet
    skins = [
        ("Medium (#6e6e6e)", (110, 110, 110, 255), (255, 255, 255, 255)),
        ("Light (#c6c6c6)", (198, 198, 198, 255), (34, 34, 34, 255)),
        ("Dark (#333333)", (51, 51, 51, 255), (220, 220, 220, 255)),
    ]

    col_w = 150
    left_label_w = 185
    header_h = 72
    row_h = 225
    scale_row_h = 115
    total_w = left_label_w + col_w * len(specs) + 24
    total_h = header_h + row_h * len(skins) + scale_row_h + 24

    sheet = Image.new("RGBA", (total_w, total_h), (28, 28, 30, 255))
    draw = ImageDraw.Draw(sheet)

    try:
        font_title = ImageFont.truetype(str(res_dir / "D-DIN-Bold.otf"), 20)
        font_label = ImageFont.truetype(str(res_dir / "D-DINCondensed-Bold.otf"), 16)
        font_small = ImageFont.truetype(str(res_dir / "D-DIN.otf"), 13)
    except Exception:
        font_title = ImageFont.load_default()
        font_label = font_title
        font_small = font_title

    draw.text((20, 16), "Garmire Custom Slide Switches - Preview (6x Detail + 1x / 0.5x Actual Scale)", fill=(240, 240, 240, 255), font=font_title)

    # Column headers
    for c_idx, (fname, _, _, _, _, caption) in enumerate(specs):
        cx = left_label_w + c_idx * col_w + col_w // 2
        draw.text((cx - 48, 44), fname, fill=(185, 215, 255, 255), font=font_small)

    # 3 Skin strips at 6x zoom
    zoom_6x = [render_svg_to_pil(res_dir / s[0], 6.0) for s in specs]
    for r_idx, (skin_name, bg_rgba, fg_rgba) in enumerate(skins):
        ry = header_h + r_idx * row_h
        # Skin background strip
        draw.rounded_rectangle([14, ry + 4, total_w - 14, ry + row_h - 6], radius=8, fill=bg_rgba)
        draw.text((28, ry + 92), skin_name, fill=fg_rgba, font=font_label)

        for c_idx, img in enumerate(zoom_6x):
            cx = left_label_w + c_idx * col_w + col_w // 2
            cy = ry + (row_h - 28) // 2 + 2
            px = cx - img.width // 2
            py = cy - img.height // 2
            sheet.alpha_composite(img, (px, py))

        for c_idx, (_, _, _, _, _, caption) in enumerate(specs):
            cx = left_label_w + c_idx * col_w + col_w // 2
            short_cap = caption.replace("\n", " ")
            draw.text((cx - 56, ry + row_h - 26), short_cap, fill=fg_rgba, font=font_small)

    # Bottom row: 1x and 0.5x actual scale on Medium skin (#6e6e6e)
    sy = header_h + len(skins) * row_h
    draw.rounded_rectangle([14, sy + 4, total_w - 14, sy + scale_row_h - 6], radius=8, fill=(110, 110, 110, 255))
    draw.text((28, sy + 28), "Actual Size (Medium)", fill=(255, 255, 255, 255), font=font_label)
    draw.text((28, sy + 52), "Top: 1x (HsvRgb/Eunice)", fill=(230, 230, 230, 255), font=font_small)
    draw.text((28, sy + 70), "Bot: 0.5x (Chromance/Copycat)", fill=(230, 230, 230, 255), font=font_small)

    scale_1x = [render_svg_to_pil(res_dir / s[0], 1.0) for s in specs]
    scale_05x = [render_svg_to_pil(res_dir / s[0], 0.5) for s in specs]
    for c_idx in range(len(specs)):
        cx = left_label_w + c_idx * col_w + col_w // 2
        im1 = scale_1x[c_idx]
        im05 = scale_05x[c_idx]
        sheet.alpha_composite(im1, (cx - im1.width // 2, sy + 18))
        sheet.alpha_composite(im05, (cx - im05.width // 2, sy + 64))

    preview_scratch = scratch_dir / "switch_svgs_preview.png"
    sheet.save(preview_scratch)
    print(f"Wrote {preview_scratch}")

    if artifact_dir.exists():
        preview_artifact = artifact_dir / "switch_svgs_preview.png"
        sheet.save(preview_artifact)
        print(f"Wrote {preview_artifact}")


if __name__ == "__main__":
    main()
