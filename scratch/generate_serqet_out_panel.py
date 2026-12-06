import os
import re
import sys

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

sys.path.insert(0, 'scratch')
from skin_generator_helper import get_palette_badge_svg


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
ddin_cond = TTFont('res/D-DINCondensed.otf')
ddin_cond_bold = TTFont('res/D-DINCondensed-Bold.otf')


def render_text(font, text, x_center, y_baseline, pt_size, color='#222222'):
    scale = (pt_size * 25.4) / (72.0 * font['head'].unitsPerEm)
    cmap = font.getBestCmap()
    hmtx = font['hmtx']
    gset = font.getGlyphSet()

    widths = [hmtx[cmap[ord(c)]][0] * scale for c in text]
    total_w = sum(widths)
    cur_x = x_center - total_w / 2.0
    paths = []
    for c, w in zip(text, widths):
        cp = ord(c)
        gname = cmap[cp]
        path = pathops.Path()
        pen = pathops.PathPen(path)
        gset[gname].draw(pen)
        simplified = pathops.simplify(path)
        svg_pen = SVGPathPen(None)
        simplified.draw(svg_pen)
        d = svg_pen.getCommands()
        if d.strip():
            d_clean = clean_svg_path_numbers(d)
            paths.append(
                f'  <path d="{d_clean}" fill="{color}" '
                f'transform="translate({cur_x:.3f},{y_baseline:.3f}) scale({scale:.6f},{-scale:.6f})" />'
            )
        cur_x += w
    return '\n'.join(paths)


def render_delineator(y_center, panel_w, hi_color, sh_color):
    x0 = 0.20 * panel_w
    w = panel_w - x0
    return '\n'.join([
        f'  <rect x="{x0:.3f}" y="{y_center - 0.150:.3f}" width="{w:.3f}" height="0.150" fill="{hi_color}" />',
        f'  <rect x="{x0:.3f}" y="{y_center:.3f}" width="{w:.3f}" height="0.150" fill="{sh_color}" />',
    ])


def generate_panel(skin):
    panel_hp = 6
    panel_w = panel_hp * 5.08  # 30.48 mm
    panel_h = 128.50           # Eurorack 3U
    mid_x = panel_w / 2.0      # 15.24 mm
    col_l = 8.240
    col_r = 22.240

    bg_color = skin['bg_color']
    title_color = skin['title_color']
    label_color = skin['label_color']
    hi_color = skin['hi_color']
    sh_color = skin['sh_color']
    bezel_color = '#383838' if bg_color != '#333333' else '#202020'

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{panel_w:.2f}mm" height="{panel_h:.2f}mm" viewBox="0 0 {panel_w:.2f} {panel_h:.2f}">',
        f'  <rect x="0" y="0" width="{panel_w:.2f}" height="{panel_h:.2f}" fill="{bg_color}" />',
        get_palette_badge_svg('SerqetOut', panel_w),
        '  <!-- Zone 1: Header Title -->',
        render_text(ddin_bold, 'OUT', mid_x, 8.000, 16.0, title_color),
        '  <!-- Status LEDs: LINK / LIVE -->',
        render_text(ddin_cond, 'LINK', col_l, 18.000, 8.0, label_color),
        render_text(ddin_cond, 'LIVE', col_r, 18.000, 8.0, label_color),
        f'  <circle cx="{col_l:.3f}" cy="22.000" r="2.000" fill="none" stroke="{bezel_color}" stroke-width="0.300" />',
        f'  <circle cx="{col_r:.3f}" cy="22.000" r="2.000" fill="none" stroke="{bezel_color}" stroke-width="0.300" />',
        render_delineator(31.000, panel_w, hi_color, sh_color),
        '  <!-- Zone 2: SETTINGS (2x2 Switch Grid) -->',
        render_text(ddin_cond_bold, 'SETTINGS', mid_x, 39.000, 10.0, label_color),
        '  <!-- Row 1 Switches (Y = 55.00 mm): ON/OFF & MAIN/CUE -->',
        render_text(ddin_cond, 'ON', col_l, 48.500, 8.0, label_color),
        render_text(ddin_cond, 'MAIN', col_r, 48.500, 8.0, label_color),
        render_text(ddin_cond, 'OFF', col_l, 63.500, 8.0, label_color),
        render_text(ddin_cond, 'CUE', col_r, 63.500, 8.0, label_color),
        '  <!-- Row 2 Switches (Y = 85.00 mm): 1080P/720P/480P & 60 FPS/30 FPS -->',
        render_text(ddin_cond, '1080P', col_l, 77.000, 8.0, label_color),
        render_text(ddin_cond, '60 FPS', col_r, 77.000, 8.0, label_color),
        f'  <line x1="10.900" y1="85.000" x2="11.600" y2="85.000" stroke="{label_color}" stroke-width="0.250" />',
        render_text(ddin_cond, '720P', 14.300, 86.000, 8.0, label_color),
        render_text(ddin_cond, '480P', col_l, 94.500, 8.0, label_color),
        render_text(ddin_cond, '30 FPS', col_r, 94.500, 8.0, label_color),
        '</svg>',
    ]

    out_file = skin['filename']
    with open(out_file, 'w', encoding='utf-8') as f:
        f.write('\n'.join(svg))
    print(f'Generated {out_file}')


if __name__ == '__main__':
    os.makedirs('res', exist_ok=True)
    os.makedirs('metamodule/assets', exist_ok=True)
    os.makedirs('scratch', exist_ok=True)

    skins = [
        {
            'name': 'Medium',
            'filename': 'res/SerqetOut.svg',
            'bg_color': '#6e6e6e',
            'title_color': '#ffffff',
            'label_color': '#222222',
            'hi_color': '#999999',
            'sh_color': '#5e5e5e',
        },
        {
            'name': 'Light',
            'filename': 'res/SerqetOut_Light.svg',
            'bg_color': '#c6c6c6',
            'title_color': '#333333',
            'label_color': '#222222',
            'hi_color': '#e4e4e4',
            'sh_color': '#a8a8a8',
        },
        {
            'name': 'Dark',
            'filename': 'res/SerqetOut_Dark.svg',
            'bg_color': '#333333',
            'title_color': '#c6c6c6',
            'label_color': '#ffffff',
            'hi_color': '#585858',
            'sh_color': '#202020',
        },
    ]

    for s in skins:
        generate_panel(s)

    cairosvg.svg2png(url='res/SerqetOut.svg', write_to='metamodule/assets/SerqetOut.png', output_width=57, output_height=240)
    cairosvg.svg2png(url='res/SerqetOut.svg', write_to='scratch/serqet_out_verify.png', output_width=57 * 4, output_height=240 * 4)
    print('Rendered metamodule/assets/SerqetOut.png and scratch/serqet_out_verify.png')
