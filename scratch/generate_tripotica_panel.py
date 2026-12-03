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

def render_section_divider(center_y, panel_w, hi_color='#999999', sh_color='#5e5e5e'):
    divider_w = panel_w * 0.80
    x_start = panel_w - divider_w
    top_y = center_y - 0.150
    bot_y = center_y
    return f'''  <!-- Section Divider at Center Y = {center_y:.2f}mm -->
  <g>
    <rect x="{x_start:.3f}" y="{top_y:.3f}" width="{divider_w:.3f}" height="0.150" fill="{hi_color}" />
    <rect x="{x_start:.3f}" y="{bot_y:.3f}" width="{divider_w:.3f}" height="0.150" fill="{sh_color}" />
  </g>'''

def generate_panel(skin):
    panel_w = 15.24  # 3 HP
    panel_h = 128.50
    cx = panel_w / 2.0  # 7.62 mm

    bg_color = skin['bg_color']
    title_color = skin['title_color']
    label_color = skin['label_color']
    version_color = skin['version_color']
    hi_color = skin['hi_color']
    sh_color = skin['sh_color']
    svg_filename = skin['filename']

    # Auto-scale single-line "TRIPOTICA" to fit 3 HP with clean side margins
    base_title_scale = 0.005644
    cmap = ddin_bold.getBestCmap()
    hmtx = ddin_bold['hmtx']
    raw_w = sum(hmtx[cmap[ord(c)]][0] * base_title_scale for c in 'TRIPOTICA')
    max_title_w = panel_w - 1.80  # 13.44 mm
    title_scale = min(base_title_scale, base_title_scale * (max_title_w / raw_w))

    svg = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{panel_w:.2f}mm" height="{panel_h:.2f}mm" viewBox="0 0 {panel_w:.2f} {panel_h:.2f}">',
        f'  <!-- Panel Background: 3 HP (15.24 mm x 128.50 mm) -->',
        f'  <rect x="0" y="0" width="{panel_w:.2f}" height="{panel_h:.2f}" fill="{bg_color}" />',
        '  <!-- Left Edge Color Badge (3 HP default placeholder: #5d5d5d) -->',
        '  <g id="palette-badge">',
        '    <rect x="0.000" y="19.800" width="1.350" height="88.900" fill="#5d5d5d" stroke="none" />',
        '  </g>',
        '',
        '  <!-- Zone 1: Header & Title -->',
        render_text_centered(ddin_bold, 'TRIPOTICA', cx, 5.800, title_scale, title_color, 'TRIPOTICA'),
        render_text_centered(quicksand, 'v1.0.0', cx, 8.600, 0.001600, version_color, 'v1.0.0'),
        '',
        '  <!-- Group A: Knob A (Y = 15.50 mm, unlabeled), + Out (Y = 28.00 mm), ± Out (Y = 40.00 mm) -->',
        render_text_centered(ddin_cond_bold, '+', cx, 22.800, 0.003100, label_color, 'Channel A Unipolar Label'),
        render_text_centered(ddin_cond_bold, '±', cx, 34.800, 0.003100, label_color, 'Channel A Bipolar Label'),
        '',
        render_section_divider(47.00, panel_w, hi_color, sh_color),
        '',
        '  <!-- Group B: Knob B (Y = 54.00 mm, unlabeled), + Out (Y = 66.50 mm), ± Out (Y = 78.50 mm) -->',
        render_text_centered(ddin_cond_bold, '+', cx, 61.300, 0.003100, label_color, 'Channel B Unipolar Label'),
        render_text_centered(ddin_cond_bold, '±', cx, 73.300, 0.003100, label_color, 'Channel B Bipolar Label'),
        '',
        render_section_divider(85.50, panel_w, hi_color, sh_color),
        '',
        '  <!-- Group C: Knob C (Y = 92.50 mm, unlabeled), + Out (Y = 105.00 mm), ± Out (Y = 117.00 mm) -->',
        render_text_centered(ddin_cond_bold, '+', cx, 99.800, 0.003100, label_color, 'Channel C Unipolar Label'),
        render_text_centered(ddin_cond_bold, '±', cx, 111.800, 0.003100, label_color, 'Channel C Bipolar Label'),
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
            'filename': 'res/Tripotica.svg',
            'bg_color': '#6e6e6e',
            'title_color': '#ffffff',
            'label_color': '#222222',
            'version_color': '#aaaaaa',
            'hi_color': '#999999',
            'sh_color': '#5e5e5e'
        },
        {
            'name': 'Light',
            'filename': 'res/Tripotica_Light.svg',
            'bg_color': '#c6c6c6',
            'title_color': '#333333',
            'label_color': '#222222',
            'version_color': '#666666',
            'hi_color': '#e4e4e4',
            'sh_color': '#a8a8a8'
        },
        {
            'name': 'Dark',
            'filename': 'res/Tripotica_Dark.svg',
            'bg_color': '#333333',
            'title_color': '#c6c6c6',
            'label_color': '#ffffff',
            'version_color': '#888888',
            'hi_color': '#585858',
            'sh_color': '#202020'
        }
    ]

    for s in skins:
        generate_panel(s)

    panel_w = 15.24
    panel_h = 128.50
    png_h = 240
    png_w = int(round(panel_w * (png_h / panel_h)))  # 3 HP => 28px

    os.makedirs('metamodule/assets', exist_ok=True)
    cairosvg.svg2png(url='res/Tripotica.svg', write_to='metamodule/assets/Tripotica.png', output_width=png_w, output_height=png_h)

    verify_png = 'scratch/tripotica_verify.png'
    cairosvg.svg2png(url='res/Tripotica.svg', write_to=verify_png, output_width=png_w * 4, output_height=png_h * 4)

    # Overlay verification footprints
    im = Image.open(verify_png)
    draw = ImageDraw.Draw(im)
    r_px = (png_w * 4) / panel_w
    cx = 7.62

    kr = 4.75 * r_px
    jr = 4.15 * r_px
    for ky in [15.50, 54.00, 92.50]:
        draw.ellipse([cx * r_px - kr, ky * r_px - kr, cx * r_px + kr, ky * r_px + kr], outline='#ffaa00', width=2)
    for jy in [28.00, 40.00, 66.50, 78.50, 105.00, 117.00]:
        draw.ellipse([cx * r_px - jr, jy * r_px - jr, cx * r_px + jr, jy * r_px + jr], outline='#00e5ff', width=2)

    im.save(verify_png)
    print(f'Rendered metamodule/assets/Tripotica.png ({png_w}x{png_h}) and {verify_png}')

if __name__ == '__main__':
    main()
