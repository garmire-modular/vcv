import os
import re
import sys

# Ensure MSYS2 DLLs are found for cairosvg / libcairo
msys_bin = r'C:\msys64\mingw64\bin'
if os.path.exists(msys_bin):
    os.environ['PATH'] = msys_bin + os.path.pathsep + os.environ.get('PATH', '')
    if hasattr(os, 'add_dll_directory'):
        try:
            os.add_dll_directory(msys_bin)
        except Exception:
            pass

from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
import pathops
import cairosvg
from PIL import Image, ImageDraw

sys.path.insert(0, 'scratch')
from skin_generator_helper import (
    get_palette_badge_svg,
    render_link_arrow,
    render_bracket_lines,
    text_width_mm,
    write_triple_skins,
)


def clean_svg_path_numbers(d_str):
    d_str = re.sub(r'([MLHVCSQTAZmlhvcsqtaz])', r' \1 ', d_str)
    tokens = d_str.split()
    out = []
    for t in tokens:
        if re.match(r'^-?\d+(\.\d+)?$', t):
            out.append(f'{float(t):.1f}')
        else:
            out.append(t)
    return ' '.join(out)


ddin_bold = TTFont('res/D-DIN-Bold.otf')
ddin_cond_bold = TTFont('res/D-DINCondensed-Bold.otf')
ddin_cond = TTFont('res/D-DINCondensed.otf')


def render_font_text(font, text, center_x, baseline_y, scale, fill='#222222', comment=''):
    cmap = font.getBestCmap()
    hmtx = font['hmtx']
    gset = font.getGlyphSet()
    widths = [hmtx[cmap[ord(c)]][0] * scale if ord(c) in cmap else 500 * scale for c in str(text)]
    total_w = sum(widths)
    curr = center_x - total_w / 2.0
    res = []
    if comment:
        res.append(f'  <!-- Label: "{comment}" -->')
    for c, w in zip(str(text), widths):
        if c != ' ':
            gname = cmap[ord(c)] if cmap and ord(c) in cmap else c
            path = pathops.Path()
            pen = pathops.PathPen(path)
            gset[gname].draw(pen)
            simplified = pathops.simplify(path)
            svg_pen = SVGPathPen(None)
            simplified.draw(svg_pen)
            d_clean = clean_svg_path_numbers(svg_pen.getCommands())
            if d_clean:
                res.append(
                    f'  <path d="{d_clean}" fill="{fill}" '
                    f'transform="translate({curr:.3f}, {baseline_y:.3f}) scale({scale:.6f}, {-scale:.6f})"/>'
                )
        curr += w
    return '\n'.join(res)


def render_section_divider(center_y, panel_w, hi_color='#999999', sh_color='#5e5e5e'):
    divider_w = panel_w * 0.80
    x_start = panel_w - divider_w
    top_y = center_y - 0.150
    bot_y = center_y
    return (
        f'  <!-- Section Divider at Center Y = {center_y:.2f}mm (Width = {divider_w:.3f}mm, Right-Aligned) -->\n'
        f'  <g>\n'
        f'    <rect x="{x_start:.3f}" y="{top_y:.3f}" width="{divider_w:.3f}" height="0.150" fill="{hi_color}" />\n'
        f'    <rect x="{x_start:.3f}" y="{bot_y:.3f}" width="{divider_w:.3f}" height="0.150" fill="{sh_color}" />\n'
        f'  </g>'
    )


def main():
    panel_w = 40.64  # 8 HP
    panel_h = 128.50
    mid_x = panel_w / 2.0  # 20.32 mm

    title_scale = 16.0 * 25.4 / (72.0 * 1000.0)  # 0.005644
    knob_scale = 10.0 * 25.4 / (72.0 * 1000.0)   # 0.003528
    jack_scale = 8.0 * 25.4 / (72.0 * 1000.0)    # 0.002822

    # Fit title width if needed
    raw_w = text_width_mm(ddin_bold, 'SELENE', title_scale)
    if raw_w > (panel_w - 3.0):
        title_scale = title_scale * ((panel_w - 3.0) / raw_w)

    col_x = [7.00, 20.32, 33.64]

    svg_parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{panel_w:.2f}mm" height="{panel_h:.2f}mm" viewBox="0 0 {panel_w:.2f} {panel_h:.2f}">',
        '  <!-- Panel Background: 8 HP -->',
        f'  <rect width="{panel_w:.2f}" height="{panel_h:.2f}" fill="#6e6e6e"/>',
        get_palette_badge_svg('Selene', panel_w),
        '',
        '  <!-- Zone 1: Header Title (Fixed Y = 8.000 mm) -->',
        render_font_text(ddin_bold, 'SELENE', mid_x, 8.000, title_scale, '#ffffff', 'SELENE'),
        '',
        '  <!-- Zone 2: Threshold Knobs & X -> Y Link Switch -->',
        render_font_text(ddin_cond_bold, 'X', 10.16, 15.000, knob_scale, '#222222', 'X Knob'),
        render_font_text(ddin_cond_bold, 'THRESH', mid_x, 15.000, knob_scale, '#222222', 'THRESH Header'),
        render_font_text(ddin_cond_bold, 'Y', 30.48, 15.000, knob_scale, '#222222', 'Y Knob'),
        render_link_arrow(mid_x, 18.29),
        '',
        '  <!-- Delineator Line 1 (Between Knobs and Inputs) -->',
        render_section_divider(51.50, panel_w),
        '',
        '  <!-- Zone 4A: IN Section (X, Y, I / R, G, B) -->',
        render_font_text(ddin_cond_bold, 'IN', mid_x, 57.500, knob_scale, '#222222', 'IN Group Header'),
        render_bracket_lines(mid_x, text_width_mm(ddin_cond_bold, 'IN', knob_scale), 57.500, 7.00, 33.64, cap_h=2.5, gap=1.5),
    ]

    for lbl, cx in zip(['X', 'Y', 'I'], col_x):
        svg_parts.append(render_font_text(ddin_cond, lbl, cx, 62.500, jack_scale, '#222222', f'{lbl} In'))
    for lbl, cx in zip(['R', 'G', 'B'], col_x):
        svg_parts.append(render_font_text(ddin_cond, lbl, cx, 75.500, jack_scale, '#222222', f'{lbl} In'))

    svg_parts.extend([
        '',
        '  <!-- Delineator Line 2 (Between Inputs and Outputs) -->',
        render_section_divider(88.50, panel_w),
        '',
        '  <!-- Zone 4B: OUT Section (X, Y, I / R, G, B) -->',
        render_font_text(ddin_cond_bold, 'OUT', mid_x, 94.000, knob_scale, '#222222', 'OUT Group Header'),
        render_bracket_lines(mid_x, text_width_mm(ddin_cond_bold, 'OUT', knob_scale), 94.000, 7.00, 33.64, cap_h=2.5, gap=1.5),
    ])

    for lbl, cx in zip(['X', 'Y', 'I'], col_x):
        svg_parts.append(render_font_text(ddin_cond, lbl, cx, 99.000, jack_scale, '#222222', f'{lbl} Out'))
    for lbl, cx in zip(['R', 'G', 'B'], col_x):
        svg_parts.append(render_font_text(ddin_cond, lbl, cx, 112.000, jack_scale, '#222222', f'{lbl} Out'))

    svg_parts.append('</svg>')

    write_triple_skins('Selene', '\n'.join(svg_parts) + '\n')

    # Render 4x verification PNG with widget overlays
    png_h = 240
    png_w = round(png_h * (panel_w / panel_h))  # 76 px
    verify_png = 'scratch/selene_verify.png'
    cairosvg.svg2png(url='res/Selene.svg', write_to=verify_png, output_width=png_w * 4, output_height=png_h * 4)

    im = Image.open(verify_png)
    draw = ImageDraw.Draw(im)
    r_px = (png_w * 4) / panel_w

    # Knobs (r = 4.82 mm) at (10.16, 21.59) and (30.48, 21.59)
    kr = 4.82 * r_px
    for kx in [10.16, 30.48]:
        draw.ellipse([kx * r_px - kr, 21.59 * r_px - kr, kx * r_px + kr, 21.59 * r_px + kr], outline='#ffaa00', width=2)

    # Half-scale link switch (2.37 x 3.50 mm) centered at (20.32, 21.59)
    sw_w = (2.37 * 0.5) * r_px
    sw_h = (3.50 * 0.5) * r_px
    draw.rectangle([mid_x * r_px - sw_w, 21.59 * r_px - sw_h, mid_x * r_px + sw_w, 21.59 * r_px + sw_h], outline='#ff00ff', width=2)

    # Jacks (r = 3.89 mm) across 4 rows
    jr = 3.89 * r_px
    for ry in [67.50, 80.50, 104.00, 117.00]:
        for cx in col_x:
            draw.ellipse([cx * r_px - jr, ry * r_px - jr, cx * r_px + jr, ry * r_px + jr], outline='#00e5ff', width=2)

    im.save(verify_png)
    print(f'Rendered verification bitmap: {verify_png} ({png_w * 4}x{png_h * 4})')


if __name__ == '__main__':
    main()
