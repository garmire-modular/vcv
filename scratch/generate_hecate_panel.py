import json
import os
from pathlib import Path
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
from PIL import Image

def get_simplified_glyph_path(font, char):
    cmap = font.getBestCmap()
    gname = cmap[ord(char)] if cmap and ord(char) in cmap else char
    gset = font.getGlyphSet()
    
    path = pathops.Path()
    pen = pathops.PathPen(path)
    gset[gname].draw(pen)
    
    simplified = pathops.simplify(path)
    svg_pen = SVGPathPen(None)
    simplified.draw(svg_pen)
    
    path_d = svg_pen.getCommands()
    path_d = re.sub(r'(\d+\.\d+)', lambda m: f'{float(m.group(1)):.1f}', path_d)
    path_d = re.sub(r'([MLCQZHVmlcqzhv])', r' \1 ', path_d)
    path_d = re.sub(r'\s+', ' ', path_d).strip()
    return path_d

ddin_bold = TTFont('res/D-DIN-Bold.otf')
ddin_cond_bold = TTFont('res/D-DINCondensed-Bold.otf')
ddin_cond = TTFont('res/D-DINCondensed.otf')
qs_reg_font = TTFont('res/Quicksand-Regular.ttf')

def render_text(font, text, center_x, baseline_y, scale, fill, comment="", align="center"):
    text_str = str(text)
    if ('v' in text_str and '.' in text_str) or 'version' in comment.lower():
        use_font = qs_reg_font
        use_scale = 0.001600
    elif font == ddin_bold:
        use_font = ddin_bold
        use_scale = scale
    else:
        # Explicit font per control role (no baseline_y heuristics; docs/module_design.md)
        use_font = font
        use_scale = scale
    
    cmap = use_font.getBestCmap()
    hmtx = use_font['hmtx']
    widths = [hmtx[cmap[ord(c)]][0] * use_scale if ord(c) in cmap else 500 * use_scale for c in text_str]
    total_w = sum(widths)
    if align == "right":
        start_x = center_x - total_w
    elif align == "left":
        start_x = center_x
    else:
        start_x = center_x - total_w / 2.0
    res = []
    if comment:
        res.append(f'  <!-- Label: "{comment}" -->')
    curr = start_x
    for c, w in zip(text_str, widths):
        if c != ' ':
            pd = get_simplified_glyph_path(use_font, c)
            res.append(f'    <g transform="translate({curr:.3f}, {baseline_y:.3f}) scale({use_scale:.6f}, {-use_scale:.6f})"><path d="{pd}" fill="{fill}"/></g>')
        curr += w
    return "\n".join(res)

sys.path.insert(0, 'scratch')
from skin_generator_helper import get_palette_badge_svg, render_bracket_lines, text_width_mm

def generate_hecate_svg(skin):
    panel_w = 91.440   # 18 HP
    panel_h = 128.500  # 3U
    mid_x = panel_w / 2.0 # 45.720 mm
    
    # 4 Columns: margins 9.720 mm, pitch 24.000 mm
    x0 = 9.720
    x1 = 33.720
    x2 = 57.720
    x3 = 81.720
    
    # Colors for current skin
    bg_color = skin['bg_color']
    title_color = skin['title_color']
    label_color = skin['label_color']
    line_color = skin['line_color']
    hi_color = skin['hi_color']
    sh_color = skin['sh_color']
    disp_border = skin['disp_border']
    disp_bg = skin['disp_bg']
    
    # Text scales
    s_title = 0.005644      # 16 pt
    s_version = 0.001600    # 4.5 pt
    s_knob = 0.003528       # 10 pt
    s_trim = 0.002822       # 8 pt
    s_jack = 0.002822       # 8 pt
    
    svg = []
    svg.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{panel_w:.3f}mm" height="{panel_h:.3f}mm" viewBox="0 0 {panel_w:.3f} {panel_h:.3f}">')
    svg.append(f'  <!-- Background -->')
    svg.append(f'  <rect x="0" y="0" width="{panel_w:.3f}" height="{panel_h:.3f}" fill="{bg_color}" stroke="none"/>')
    svg.append(f'')
    svg.append(get_palette_badge_svg("Hecate", panel_w))
    svg.append(f'')
    
    # ZONE 1: HEADER & TITLE
    svg.append(f'  <!-- ZONE 1: HEADER & TITLE -->')
    svg.append(render_text(ddin_bold, "HECATE", mid_x, 8.000, s_title, title_color, "HECATE Title"))
    svg.append(f'')
    
    # ZONE 2: 3-BAND DISPLAY FRAME (spanning Columns 1, 2, 3)
    # Display box: X = 20.500 to 86.500 (w = 66.000), Y = 12.500 to 34.500 (h = 22.000)
    disp_x = 20.500
    disp_y = 12.500
    disp_w = 66.000
    disp_h = 22.000
    disp_rx = 1.500
    svg.append(f'  <!-- ZONE 2: 3-BAND DISPLAY BEZEL & SCREEN AREA -->')
    svg.append(f'  <rect x="{disp_x:.3f}" y="{disp_y:.3f}" width="{disp_w:.3f}" height="{disp_h:.3f}" rx="{disp_rx:.3f}" fill="{disp_bg}" stroke="{disp_border}" stroke-width="0.350"/>')
    svg.append(f'')
    
    # Column 0 Knobs beside display:
    # TIME knob at Y = 16.500 -> label 11.200
    svg.append(render_text(ddin_cond_bold, "TIME", x0, 11.200, s_knob, label_color, "TIME knob"))
    # LOW/MID knob at Y = 30.200 -> label 24.800
    svg.append(render_text(ddin_cond_bold, "LOW/MID", x0, 24.800, s_knob, label_color, "LOW/MID knob"))
    svg.append(f'')

    # Non-duplication standard (docs/module_design.md A1/A3): LOW / MID / HIGH band column headers once
    # beneath the display, then single centered AMP / SMOOTH row labels spanning Cols 1-3 with bracket lines.
    br_l, br_r = x1 - 6.0, x3 + 6.0

    def row_label(text, baseline, font, scale, cap_h, comment):
        tw = text_width_mm(font, text, scale)
        return "\n".join([
            render_text(font, text, x2, baseline, scale, label_color, comment),
            render_bracket_lines(x2, tw, baseline, br_l, br_r, cap_h=cap_h, color=label_color),
        ])

    svg.append(render_text(ddin_cond_bold, "LOW", x1, 37.300, s_trim, label_color, "LOW band column header"))
    svg.append(render_text(ddin_cond_bold, "MID", x2, 37.300, s_trim, label_color, "MID band column header"))
    svg.append(render_text(ddin_cond_bold, "HIGH", x3, 37.300, s_trim, label_color, "HIGH band column header"))
    svg.append(f'')

    # ZONE 2: PRIMARY KNOB ROW 1 (Y = 46.200 mm -> label 40.600, 10pt Bold)
    svg.append(render_text(ddin_cond_bold, "MID/HIGH", x0, 40.600, s_knob, label_color, "MID/HIGH knob"))
    svg.append(row_label("AMP", 40.600, ddin_cond_bold, s_knob, 2.5, "AMP knob row"))
    svg.append(f'')

    # PRIMARY KNOB ROW 2 (Y = 59.900 mm -> label 54.300, 10pt Bold; TRIM trimpot label 8pt)
    svg.append(render_text(ddin_cond, "TRIM", x0, 55.900, s_trim, label_color, "AUDIO TRIM trimpot"))
    svg.append(row_label("SMOOTH", 54.300, ddin_cond_bold, s_knob, 2.5, "SMOOTH knob row"))
    svg.append(f'')

    # DELINEATOR LINE 1 (Y = 66.800 mm)
    delin1_y = 66.800
    delin_x_start = panel_w * 0.20
    svg.append(f'  <!-- Delineator Line 1 -->')
    svg.append(f'  <rect x="{delin_x_start:.3f}" y="{delin1_y - 0.150:.3f}" width="{panel_w - delin_x_start:.3f}" height="0.150" fill="{hi_color}" />')
    svg.append(f'  <rect x="{delin_x_start:.3f}" y="{delin1_y:.3f}" width="{panel_w - delin_x_start:.3f}" height="0.150" fill="{sh_color}" />')
    svg.append(f'')

    # ZONE 3: CV ATTENUVERTERS (8pt Regular for every label, incl. AMP and SMOOTH)
    # Row 1 at Y = 74.200 mm -> label 70.300
    svg.append(render_text(ddin_cond, "L/M", x0, 70.300, s_trim, label_color, "LOW/MID trimpot"))
    svg.append(row_label("AMP", 70.300, ddin_cond, s_trim, 2.0, "AMP trimpot row"))
    svg.append(f'')
    # Row 2 at Y = 84.000 mm -> label 80.400
    svg.append(render_text(ddin_cond, "M/H", x0, 80.400, s_trim, label_color, "MID/HIGH trimpot"))
    svg.append(row_label("SMOOTH", 80.400, ddin_cond, s_trim, 2.0, "SMOOTH trimpot row"))
    svg.append(f'')

    # DELINEATOR LINE 2 (Y = 89.000 mm)
    delin2_y = 89.000
    svg.append(f'  <!-- Delineator Line 2 -->')
    svg.append(f'  <rect x="{delin_x_start:.3f}" y="{delin2_y - 0.150:.3f}" width="{panel_w - delin_x_start:.3f}" height="0.150" fill="{hi_color}" />')
    svg.append(f'  <rect x="{delin_x_start:.3f}" y="{delin2_y:.3f}" width="{panel_w - delin_x_start:.3f}" height="0.150" fill="{sh_color}" />')
    svg.append(f'')

    # ZONE 4: JACKS (rows at 96.60, 107.30, 118.00 mm, 8pt Regular)
    svg.append(render_text(ddin_cond, "AUDIO", x0, 92.200, s_jack, label_color, "AUDIO in jack"))
    svg.append(row_label("AMP", 92.200, ddin_cond, s_jack, 2.0, "AMP CV jack row"))
    svg.append(f'')
    svg.append(render_text(ddin_cond, "L/M", x0, 103.000, s_jack, label_color, "LOW/MID CV jack"))
    svg.append(row_label("SMOOTH", 103.000, ddin_cond, s_jack, 2.0, "SMOOTH CV jack row"))
    svg.append(f'')
    # Jack Row 3 at Y = 118.000 mm (Bottom Outputs & M/H CV)
    svg.append(render_text(ddin_cond, "M/H", x0, 113.600, s_jack, label_color, "MID/HIGH CV jack"))
    svg.append(render_text(ddin_cond, "LOW", x1, 113.600, s_jack, label_color, "LOW OUT jack"))
    svg.append(render_text(ddin_cond, "MID", x2, 113.600, s_jack, label_color, "MID OUT jack"))
    svg.append(render_text(ddin_cond, "HIGH", x3, 113.600, s_jack, label_color, "HIGH OUT jack"))
    svg.append(f'')
    
    svg.append('</svg>')
    return "\n".join(svg)

def render_metamodule_asset(svg_path, out_png_path):
    # MetaModule standard bitmap: height 240 px, width proportional (18 HP = 171 px)
    target_h = 240
    target_w = int(round(91.440 / 128.500 * 240)) # 171 px
    cairosvg.svg2png(url=svg_path, write_to=out_png_path, output_width=target_w, output_height=target_h)

def main():
    skins = [
        {
            'name': 'Medium',
            'filename': 'res/Hecate.svg',
            'bg_color': '#6e6e6e',
            'title_color': '#ffffff',
            'label_color': '#222222',
            'line_color': '#222222',
            'hi_color': '#999999',
            'sh_color': '#5e5e5e',
            'disp_border': '#333333',
            'disp_bg': '#141416'
        },
        {
            'name': 'Light',
            'filename': 'res/Hecate_Light.svg',
            'bg_color': '#c6c6c6',
            'title_color': '#333333',
            'label_color': '#222222',
            'line_color': '#222222',
            'hi_color': '#e4e4e4',
            'sh_color': '#a8a8a8',
            'disp_border': '#888888',
            'disp_bg': '#18181c'
        },
        {
            'name': 'Dark',
            'filename': 'res/Hecate_Dark.svg',
            'bg_color': '#333333',
            'title_color': '#c6c6c6',
            'label_color': '#ffffff',
            'line_color': '#ffffff',
            'hi_color': '#585858',
            'sh_color': '#202020',
            'disp_border': '#222222',
            'disp_bg': '#0f0f12'
        }
    ]
    
    os.makedirs('res', exist_ok=True)
    os.makedirs('metamodule/assets', exist_ok=True)
    os.makedirs('scratch', exist_ok=True)
    
    for skin in skins:
        svg_content = generate_hecate_svg(skin)
        with open(skin['filename'], 'w', encoding='utf-8') as f:
            f.write(svg_content)
        print(f"Generated {skin['filename']}")
        
    render_metamodule_asset('res/Hecate.svg', 'metamodule/assets/Hecate.png')
    render_metamodule_asset('res/Hecate.svg', 'scratch/hecate_verify.png')
    print("Rendered metamodule/assets/Hecate.png and scratch/hecate_verify.png successfully.")

if __name__ == '__main__':
    main()
