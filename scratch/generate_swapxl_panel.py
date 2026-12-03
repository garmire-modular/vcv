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
    return f'''  <!-- Section Divider at Center Y = {center_y:.2f}mm -->
  <g>
    <rect x="{x_start:.3f}" y="{top_y:.3f}" width="{divider_w:.3f}" height="0.150" fill="{hi_color}" />
    <rect x="{x_start:.3f}" y="{bot_y:.3f}" width="{divider_w:.3f}" height="0.150" fill="{sh_color}" />
  </g>'''

def generate_panel(skin):
    panel_w = 50.80  # 10 HP
    panel_h = 128.50

    # 5 Columns across 10 HP (7.00 mm outer margins, 9.20 mm pitch, center at W/2 = 25.40 mm)
    col_x = [7.00, 16.20, 25.40, 34.60, 43.80]
    col_headers = ['IN 1', 'IN 2', 'SW', 'OUT 1', 'OUT 2']

    bg_color = skin['bg_color']
    title_color = skin['title_color']
    label_color = skin['label_color']
    version_color = skin['version_color']
    hi_color = skin['hi_color']
    sh_color = skin['sh_color']
    svg_filename = skin['filename']

    svg = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{panel_w:.2f}mm" height="{panel_h:.2f}mm" viewBox="0 0 {panel_w:.2f} {panel_h:.2f}">',
        f'  <!-- Panel Background: 10 HP ({panel_w:.2f} mm x {panel_h:.2f} mm) -->',
        f'  <rect x="0" y="0" width="{panel_w:.2f}" height="{panel_h:.2f}" fill="{bg_color}" />',
        '  <!-- Left Edge Color Badge (Default placeholder: #5d5d5d per docs/module_design.md Section 8) -->',
        '  <g id="palette-badge">',
        '    <rect x="0.000" y="19.800" width="2.540" height="88.900" fill="#5d5d5d" stroke="none" />',
        '  </g>',
        '',
        '  <!-- Zone 1: Header & Title (Fixed Y = 8.000 mm) -->',
        render_text_centered(ddin_bold, 'SWAP XL', panel_w / 2.0, 8.000, 0.005644, title_color, 'SWAP XL'),
        render_text_right(quicksand, 'v1.0.0', panel_w - 2.150, 8.000, 0.001600, version_color, 'v1.0.0'),
        '',
        '  <!-- Column Headers (Y = 15.500 mm) -->',
    ]

    for header, cx in zip(col_headers, col_x):
        svg.append(render_text_centered(ddin_cond_bold, header, cx, 15.500, 0.002822, label_color, f'Header: {header}'))

    svg.append('')
    svg.append(render_section_divider(54.00, panel_w, hi_color, sh_color))
    svg.append('')
    svg.append(render_section_divider(108.00, panel_w, hi_color, sh_color))
    svg.append('')

    # 6 Rows: X, Y, R, G, B, I (Bottom anchored at 117.00 mm, pitch 18.00 mm matching Switch XL / Route XL)
    row_data = [
        ('X', 27.00),
        ('Y', 45.00),
        ('R', 63.00),
        ('G', 81.00),
        ('B', 99.00),
        ('I', 117.00),
    ]

    svg.append('  <!-- 6 Signal Rows: X, Y, R, G, B, I (Single centered row label at ry - 5.60 mm) -->')
    for r_label, ry in row_data:
        svg.append(render_text_centered(ddin_cond, r_label, panel_w / 2.0, ry - 5.600, 0.002822, label_color, f'Row: {r_label}'))

    svg.append('</svg>')

    os.makedirs('res', exist_ok=True)
    with open(svg_filename, 'w', encoding='utf-8') as f:
        f.write('\n'.join(svg) + '\n')
    print(f'Generated {svg_filename}')

def main():
    skins = [
        {
            'name': 'Medium',
            'filename': 'res/SwapXL.svg',
            'bg_color': '#6e6e6e',
            'title_color': '#ffffff',
            'label_color': '#222222',
            'version_color': '#aaaaaa',
            'hi_color': '#999999',
            'sh_color': '#5e5e5e'
        },
        {
            'name': 'Light',
            'filename': 'res/SwapXL_Light.svg',
            'bg_color': '#c6c6c6',
            'title_color': '#333333',
            'label_color': '#222222',
            'version_color': '#666666',
            'hi_color': '#e4e4e4',
            'sh_color': '#a8a8a8'
        },
        {
            'name': 'Dark',
            'filename': 'res/SwapXL_Dark.svg',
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

    panel_w = 50.80
    panel_h = 128.50
    png_h = 240
    png_w = int(round(panel_w * (png_h / panel_h)))  # 10 HP => 95px

    os.makedirs('metamodule/assets', exist_ok=True)
    cairosvg.svg2png(url='res/SwapXL.svg', write_to='metamodule/assets/SwapXL.png', output_width=png_w, output_height=png_h)

    verify_png = 'scratch/swapxl_verify.png'
    cairosvg.svg2png(url='res/SwapXL.svg', write_to=verify_png, output_width=png_w * 4, output_height=png_h * 4)

    im = Image.open(verify_png)
    draw = ImageDraw.Draw(im)
    r_px = (png_w * 4) / panel_w
    jr = 4.15 * r_px
    col_x = [7.00, 16.20, 25.40, 34.60, 43.80]
    row_y = [27.00, 45.00, 63.00, 81.00, 99.00, 117.00]
    for ry in row_y:
        for cx in col_x:
            draw.ellipse([cx * r_px - jr, ry * r_px - jr, cx * r_px + jr, ry * r_px + jr], outline='#00e5ff', width=2)
    im.save(verify_png)
    print(f'Rendered metamodule/assets/SwapXL.png ({png_w}x{png_h}) and {verify_png}')

if __name__ == '__main__':
    main()
