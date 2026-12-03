import os
import re
from pathlib import Path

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
quicksand = TTFont('res/Quicksand-Regular.ttf')

def render_text_centered(font, text, x_center, y_baseline, scale, color='#222222', comment=''):
    cmap = font.getBestCmap()
    hmtx = font['hmtx']
    gset = font.getGlyphSet()

    widths = [hmtx[cmap[ord(c)]][0] * scale if ord(c) in cmap else 500 * scale for c in text]
    total_w = sum(widths)
    cur_x = x_center - total_w / 2.0
    paths = []
    if comment:
        paths.append(f'  <!-- Label: "{comment}" -->')
    for c, w in zip(text, widths):
        if c != ' ':
            cp = ord(c)
            gname = cmap[cp] if cp in cmap else c
            path = pathops.Path()
            pen = pathops.PathPen(path)
            gset[gname].draw(pen)
            simplified = pathops.simplify(path)
            svg_pen = SVGPathPen(None)
            simplified.draw(svg_pen)
            d = svg_pen.getCommands()
            d_clean = clean_svg_path_numbers(d)
            paths.append(f'  <path d="{d_clean}" fill="{color}" transform="translate({cur_x:.3f},{y_baseline:.3f}) scale({scale:.6f},{-scale:.6f})" />')
        cur_x += w
    return '\n'.join(paths)

def render_text_right(font, text, x_right, y_baseline, scale, color='#aaaaaa', comment=''):
    cmap = font.getBestCmap()
    hmtx = font['hmtx']
    gset = font.getGlyphSet()

    widths = [hmtx[cmap[ord(c)]][0] * scale if ord(c) in cmap else 500 * scale for c in text]
    total_w = sum(widths)
    cur_x = x_right - total_w
    paths = []
    if comment:
        paths.append(f'  <!-- Label: "{comment}" -->')
    for c, w in zip(text, widths):
        if c != ' ':
            cp = ord(c)
            gname = cmap[cp] if cp in cmap else c
            path = pathops.Path()
            pen = pathops.PathPen(path)
            gset[gname].draw(pen)
            simplified = pathops.simplify(path)
            svg_pen = SVGPathPen(None)
            simplified.draw(svg_pen)
            d = svg_pen.getCommands()
            d_clean = clean_svg_path_numbers(d)
            paths.append(f'  <path d="{d_clean}" fill="{color}" transform="translate({cur_x:.3f},{y_baseline:.3f}) scale({scale:.6f},{-scale:.6f})" />')
        cur_x += w
    return '\n'.join(paths)

def render_section_divider(center_y, panel_w, hi_color='#999999', sh_color='#5e5e5e'):
    divider_w = panel_w * 0.80
    x_start = panel_w - divider_w
    top_y = center_y - 0.150
    bot_y = center_y
    return f'''  <!-- Section Divider at Center Y = {center_y:.2f}mm (Width = {divider_w:.3f}mm, Right-Aligned) -->
  <g>
    <rect x="{x_start:.3f}" y="{top_y:.3f}" width="{divider_w:.3f}" height="0.150" fill="{hi_color}" />
    <rect x="{x_start:.3f}" y="{bot_y:.3f}" width="{divider_w:.3f}" height="0.150" fill="{sh_color}" />
  </g>'''

def generate_panel(skin):
    panel_w = 60.96
    panel_h = 128.50

    # 3 Columns across 12 HP: [12.00, 30.48, 48.96] mm
    col_x = [12.00, 30.48, 48.96]

    bg_color = skin['bg_color']
    title_color = skin['title_color']
    label_color = skin['label_color']
    version_color = skin['version_color']
    hi_color = skin['hi_color']
    sh_color = skin['sh_color']
    ring_color = skin['ring_color']
    svg_filename = skin['filename']

    svg = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{panel_w:.2f}mm" height="{panel_h:.2f}mm" viewBox="0 0 {panel_w:.2f} {panel_h:.2f}">',
        f'  <!-- Panel Background: 12 HP (60.96 mm x 128.50 mm) -->',
        f'  <rect x="0" y="0" width="{panel_w:.2f}" height="{panel_h:.2f}" fill="{bg_color}" />',
        '  <!-- Left Edge Color Badge (Assigned Palette) -->',
        '  <g id="palette-badge">',
        '    <rect x="0.000" y="19.800" width="2.540" height="40.894" fill="#1A1A1A" stroke="none" />',
        '    <rect x="0.000" y="60.694" width="2.540" height="28.448" fill="#EBEC72" stroke="none" />',
        '    <rect x="0.000" y="89.142" width="2.540" height="19.558" fill="#CC79A7" stroke="none" />',
        '  </g>',
        '',
        '  <!-- Zone 1: Header & Title (Fixed Y = 8.000 mm) -->',
        render_text_centered(ddin_bold, 'ANNETTE', panel_w / 2.0, 8.000, 0.005644, title_color, 'ANNETTE'),
        render_text_right(quicksand, 'v1.0.1', panel_w - 2.150, 8.000, 0.001600, version_color, 'v1.0.1'),
        '',
        '  <!-- Zone 2: Primary Knobs (Top-Down: Row 1 = 18.00 mm, Row 2 = 34.00 mm, Label Offset = -5.75 mm) -->',
        '  <!-- Row 1 (Center Y = 18.00 mm, Label Baseline = 12.250 mm): FREQ, RANGE, FINE -->',
        render_text_centered(ddin_cond_bold, 'FREQ', col_x[0], 12.250, 0.003528, label_color, 'FREQ Knob Label'),
        render_text_centered(ddin_cond_bold, 'RANGE', col_x[1], 12.250, 0.003528, label_color, 'RANGE Button Label'),
        render_text_centered(ddin_cond_bold, 'FINE', col_x[2], 12.250, 0.003528, label_color, 'FINE Knob Label'),
        f'  <!-- Range Button Indicator Ring Track (Center X = 30.48 mm, Y = 18.00 mm, R = 4.12 mm, Stroke = 1.40 mm) -->',
        f'  <circle cx="{col_x[1]:.3f}" cy="18.000" r="4.120" fill="none" stroke="{ring_color}" stroke-width="1.400" />',
        '',
        '  <!-- Row 2 (Center Y = 34.00 mm, Label Baseline = 28.250 mm): FIGURE, PARAM 1, PARAM 2 -->',
        render_text_centered(ddin_cond_bold, 'FIGURE', col_x[0], 28.250, 0.003528, label_color, 'FIGURE Knob Label'),
        render_text_centered(ddin_cond_bold, 'PARAM 1', col_x[1], 28.250, 0.003528, label_color, 'PARAM 1 Knob Label'),
        render_text_centered(ddin_cond_bold, 'PARAM 2', col_x[2], 28.250, 0.003528, label_color, 'PARAM 2 Knob Label'),
        '',
        render_section_divider(53.00, panel_w, hi_color, sh_color),
        '',
        '  <!-- Zone 3: CV Attenuverters (Pitch = 11.00 mm, Label Offset = -4.00 mm) -->',
        '  <!-- Row 1 Trimpots (Center Y = 63.00 mm, Label Baseline = 59.000 mm): FREQ, FM -->',
        render_text_centered(ddin_cond, 'FREQ', col_x[0], 59.000, 0.002822, label_color, 'FREQ CV Trim Label'),
        render_text_centered(ddin_cond, 'FM', col_x[1], 59.000, 0.002822, label_color, 'FM CV Trim Label'),
        '',
        '  <!-- Row 2 Trimpots (Center Y = 74.00 mm, Label Baseline = 70.000 mm): FIGURE, PARAM 1, PARAM 2 -->',
        render_text_centered(ddin_cond, 'FIGURE', col_x[0], 70.000, 0.002822, label_color, 'FIGURE CV Trim Label'),
        render_text_centered(ddin_cond, 'PARAM 1', col_x[1], 70.000, 0.002822, label_color, 'PARAM 1 CV Trim Label'),
        render_text_centered(ddin_cond, 'PARAM 2', col_x[2], 70.000, 0.002822, label_color, 'PARAM 2 CV Trim Label'),
        '',
        render_section_divider(81.00, panel_w, hi_color, sh_color),
        '',
        '  <!-- Zone 4: I/O Jacks (Bottom-Up from Y = 117.00 mm, Pitch = 13.00 mm, Label Offset = -5.00 mm) -->',
        '  <!-- Jack Row 1 (Center Y = 91.00 mm, Label Baseline = 86.000 mm): FREQ, FM, SYNC IN -->',
        render_text_centered(ddin_cond, 'FREQ', col_x[0], 86.000, 0.002822, label_color, 'FREQ Jack Label'),
        render_text_centered(ddin_cond, 'FM', col_x[1], 86.000, 0.002822, label_color, 'FM Jack Label'),
        render_text_centered(ddin_cond, 'SYNC IN', col_x[2], 86.000, 0.002822, label_color, 'SYNC IN Jack Label'),
        '',
        '  <!-- Jack Row 2 (Center Y = 104.00 mm, Label Baseline = 99.000 mm): FIGURE, PARAM 1, PARAM 2 -->',
        render_text_centered(ddin_cond, 'FIGURE', col_x[0], 99.000, 0.002822, label_color, 'FIGURE Jack Label'),
        render_text_centered(ddin_cond, 'PARAM 1', col_x[1], 99.000, 0.002822, label_color, 'PARAM 1 Jack Label'),
        render_text_centered(ddin_cond, 'PARAM 2', col_x[2], 99.000, 0.002822, label_color, 'PARAM 2 Jack Label'),
        '',
        '  <!-- Jack Row 3 (Center Y = 117.00 mm, Label Baseline = 112.000 mm): X, Y, SYNC OUT -->',
        render_text_centered(ddin_cond, 'X', col_x[0], 112.000, 0.002822, label_color, 'X Output Jack Label'),
        render_text_centered(ddin_cond, 'Y', col_x[1], 112.000, 0.002822, label_color, 'Y Output Jack Label'),
        render_text_centered(ddin_cond, 'SYNC OUT', col_x[2], 112.000, 0.002822, label_color, 'SYNC OUT Jack Label'),
        '</svg>'
    ]

    os.makedirs('res', exist_ok=True)
    with open(svg_filename, 'w', encoding='utf-8') as f:
        f.write('\n'.join(svg) + '\n')
    print(f'Generated {svg_filename}')

def main():
    skins = [
        {
            'name': 'Medium',
            'filename': 'res/Annette.svg',
            'bg_color': '#6e6e6e',
            'title_color': '#ffffff',
            'label_color': '#222222',
            'version_color': '#aaaaaa',
            'hi_color': '#999999',
            'sh_color': '#5e5e5e',
            'ring_color': '#484848'
        },
        {
            'name': 'Light',
            'filename': 'res/Annette_Light.svg',
            'bg_color': '#c6c6c6',
            'title_color': '#333333',
            'label_color': '#222222',
            'version_color': '#666666',
            'hi_color': '#e4e4e4',
            'sh_color': '#a8a8a8',
            'ring_color': '#9e9e9e'
        },
        {
            'name': 'Dark',
            'filename': 'res/Annette_Dark.svg',
            'bg_color': '#333333',
            'title_color': '#c6c6c6',
            'label_color': '#ffffff',
            'version_color': '#888888',
            'hi_color': '#585858',
            'sh_color': '#202020',
            'ring_color': '#222222'
        }
    ]

    for s in skins:
        generate_panel(s)

    panel_w = 60.96
    panel_h = 128.50
    png_h = 240
    png_w = int(round(panel_w * (png_h / panel_h)))  # 12 HP => 114px

    os.makedirs('metamodule/assets', exist_ok=True)
    cairosvg.svg2png(url='res/Annette.svg', write_to='metamodule/assets/Annette.png', output_width=png_w, output_height=png_h)

    verify_png = 'scratch/annette_verify.png'
    cairosvg.svg2png(url='res/Annette.svg', write_to=verify_png, output_width=png_w * 4, output_height=png_h * 4)

    # Overlay verification footprints
    im = Image.open(verify_png)
    draw = ImageDraw.Draw(im)
    r_px = (png_w * 4) / panel_w
    col_x = [12.00, 30.48, 48.96]

    # Row 1: FREQ & FINE knobs (R = 4.75 mm), RANGE button (R = 2.60 mm) + halo ring (R = 4.12 mm) at Y = 18.00 mm
    kr = 4.75 * r_px
    for kx in [col_x[0], col_x[2]]:
        draw.ellipse([kx * r_px - kr, 18.00 * r_px - kr, kx * r_px + kr, 18.00 * r_px + kr], outline='#ffaa00', width=2)
    btn_r = 2.60 * r_px
    ring_r = 4.12 * r_px
    draw.ellipse([col_x[1] * r_px - btn_r, 18.00 * r_px - btn_r, col_x[1] * r_px + btn_r, 18.00 * r_px + btn_r], outline='#f0e442', width=2)
    draw.ellipse([col_x[1] * r_px - ring_r, 18.00 * r_px - ring_r, col_x[1] * r_px + ring_r, 18.00 * r_px + ring_r], outline='#40b0a6', width=2)

    # Row 2: FIGURE, PARAM 1, PARAM 2 knobs at Y = 34.00 mm
    for kx in col_x:
        draw.ellipse([kx * r_px - kr, 34.00 * r_px - kr, kx * r_px + kr, 34.00 * r_px + kr], outline='#ffaa00', width=2)

    # Zone 3: Attenuverters (R = 3.04 mm) at Y = 63.00 mm (2) and Y = 74.00 mm (3)
    tr = 3.04 * r_px
    for tx in [col_x[0], col_x[1]]:
        draw.ellipse([tx * r_px - tr, 63.00 * r_px - tr, tx * r_px + tr, 63.00 * r_px + tr], outline='#00ff88', width=2)
    for tx in col_x:
        draw.ellipse([tx * r_px - tr, 74.00 * r_px - tr, tx * r_px + tr, 74.00 * r_px + tr], outline='#00ff88', width=2)

    # Zone 4: Jacks (R = 4.15 mm) at Y = 91.00, 104.00, 117.00 mm
    jr = 4.15 * r_px
    for jy in [91.00, 104.00, 117.00]:
        for jx in col_x:
            draw.ellipse([jx * r_px - jr, jy * r_px - jr, jx * r_px + jr, jy * r_px + jr], outline='#00e5ff', width=2)

    im.save(verify_png)
    print(f'Rendered metamodule/assets/Annette.png ({png_w}x{png_h}) and {verify_png}')

if __name__ == '__main__':
    main()
