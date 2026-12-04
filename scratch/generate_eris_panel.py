import os
import re
import sys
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

def render_qs_text(font, text, center_x, baseline_y, scale, fill, comment="", pt_size=None):
    text_str = str(text)
    if pt_size is not None:
        use_font = font if font else ddin_cond
        use_scale = pt_size * 25.4 / (72.0 * 1000.0)
    elif font == ddin_bold:
        use_font = ddin_bold
        use_scale = scale
    elif 'knob' in comment.lower() or 'button' in comment.lower() or 'header' in comment.lower():
        use_font = ddin_cond_bold
        use_scale = 10.0 * 25.4 / (72.0 * 1000.0)  # 10pt = 0.003528
    else:
        use_font = ddin_cond
        use_scale = 8.0 * 25.4 / (72.0 * 1000.0)   # 8pt = 0.002822
    
    cmap = use_font.getBestCmap()
    hmtx = use_font['hmtx']
    widths = [hmtx[cmap[ord(c)]][0] * use_scale if ord(c) in cmap else 500 * use_scale for c in text_str]
    total_w = sum(widths)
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


def render_section_divider(center_y, panel_w, hi_color="#999999", sh_color="#505050"):
    divider_w = panel_w * 0.80
    x_start = panel_w - divider_w
    top_y = center_y - 0.150
    bot_y = center_y
    return f'''  <!-- Section Divider at Center Y = {center_y:.2f}mm (Width = {divider_w:.3f}mm, Right-Aligned, Total Height = 0.300mm) -->
  <g>
    <!-- Top Highlight Line ({hi_color}) -->
    <rect x="{x_start:.3f}" y="{top_y:.3f}" width="{divider_w:.3f}" height="0.150" fill="{hi_color}"/>
    <!-- Bottom Shadow Line ({sh_color}) -->
    <rect x="{x_start:.3f}" y="{bot_y:.3f}" width="{divider_w:.3f}" height="0.150" fill="{sh_color}"/>
  </g>'''

def main():
    node_font = ddin_bold
    qs_font = ddin_cond
    panel_w = 60.96
    panel_h = 128.50

    # Title "ERIS" in D-DIN-Bold (16pt, scale 0.005644, baseline 7.620)
    base_title_scale = 16.0 * 25.4 / (72.0 * 1000.0)
    cmap = ddin_bold.getBestCmap()
    hmtx = ddin_bold['hmtx']
    raw_w = sum(hmtx[cmap[ord(c)]][0] * base_title_scale if ord(c) in cmap else 500 * base_title_scale for c in "ERIS")
    title_scale = base_title_scale
    if raw_w > (panel_w - 3.0):
        title_scale = base_title_scale * ((panel_w - 3.0) / raw_w)

    title_block = [
        '  <!-- Label: "ERIS" (D-DIN-Bold) -->',
        render_qs_text(ddin_bold, "ERIS", panel_w / 2.0, 8.000, title_scale, "#ffffff", "ERIS")
    ]

    svg_parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{panel_w:.2f}mm" height="{panel_h:.1f}mm" viewBox="0 0 {panel_w:.2f} {panel_h:.1f}">',
        f'  <!-- Panel Background: 12 HP -->',
        f'  <rect width="{panel_w:.2f}" height="{panel_h:.1f}" fill="#6e6e6e"/>',
        '  <!-- Left Edge Color Badge (New module default placeholder: #5d5d5d neutral gray per AGENTS.md 7.6.2) -->',
        '  <g id="palette-badge">',
        '    <rect x="0.000" y="19.800" width="2.540" height="88.900" fill="#5d5d5d" stroke="none"/>',
        '  </g>',
        '',
        render_section_divider(57.00, panel_w),
        '',
        render_section_divider(82.00, panel_w),
        '',
        '  <!-- Range Button Indicator Ring Track (Center X = 23.16mm, Y = 20.00mm, R = 4.12mm, Stroke = 1.40mm) -->',
        '  <circle cx="23.160" cy="20.000" r="4.120" fill="none" stroke="#3a3a3a" stroke-width="1.400"/>',
        '',
        '  <!-- 2mm Red Light Bezel (Horizontally centered between Reseed and Rate: X = 45.660mm, Y = 37.00mm, D = 2.0mm) -->',
        '  <circle cx="45.660" cy="37.000" r="1.300" fill="#2b2b2b" stroke="#1c1c1c" stroke-width="0.250"/>',
        '  <circle cx="45.660" cy="37.000" r="1.000" fill="#4a1515"/>',
        '',
        '  <!-- Grouping Line between RESEED and RATE labels (Center Y = 30.20mm) -->',
        '  <line x1="44.000" y1="30.200" x2="48.700" y2="30.200" stroke="#3a3a3a" stroke-width="0.300"/>',
        ''
    ]
    svg_parts.extend(title_block)
    # 4 Columns across 60.96 mm: x = [8.16, 23.16, 38.16, 53.16] mm
    col_x = [8.16, 23.16, 38.16, 53.16]

    # Row 1 Knobs & Controls (Center Y = 20.00, label baseline Y = 14.500)
    # Col 0: FREQ, Col 1: RANGE, Col 2: FINE, Col 3: MODEL
    svg_parts.append(render_qs_text(ddin_cond_bold, "FREQ", col_x[0], 14.500, 0.003528, "#222222", "FREQ Knob Label", pt_size=10.0))
    svg_parts.append(render_qs_text(ddin_cond_bold, "RANGE", col_x[1], 14.500, 0.003528, "#222222", "RANGE Button Label", pt_size=10.0))
    svg_parts.append(render_qs_text(ddin_cond_bold, "FINE", col_x[2], 14.500, 0.003528, "#222222", "FINE Knob Label", pt_size=10.0))
    svg_parts.append(render_qs_text(ddin_cond_bold, "MODEL", col_x[3], 14.500, 0.003528, "#222222", "MODEL Knob Label", pt_size=10.0))

    # Row 2 Knobs & Controls (Center Y = 37.00, label baseline Y = 31.500)
    # Col 0: COMPLEX, Col 1: ORBIT, Col 2: RESEED (button), Col 3: RATE
    svg_parts.append(render_qs_text(ddin_cond_bold, "COMPLEX", col_x[0], 31.500, 0.003528, "#222222", "COMPLEX Knob Label", pt_size=10.0))
    svg_parts.append(render_qs_text(ddin_cond_bold, "ORBIT", col_x[1], 31.500, 0.003528, "#222222", "ORBIT Knob Label", pt_size=10.0))
    svg_parts.append(render_qs_text(ddin_cond_bold, "RESEED", col_x[2], 31.500, 0.003528, "#222222", "RESEED Button Label", pt_size=10.0))
    svg_parts.append(render_qs_text(ddin_cond_bold, "RATE", col_x[3], 31.500, 0.003528, "#222222", "RATE Knob Label", pt_size=10.0))

    # Zone 3: CV Attenuverter Trimpots (8pt Regular)
    svg_parts.append(render_qs_text(ddin_cond, "FREQ", col_x[0], 62.000, 0.002822, "#222222", "FREQ CV Trim Label", pt_size=8.0))
    svg_parts.append(render_qs_text(ddin_cond, "FM", col_x[1], 62.000, 0.002822, "#222222", "FM CV Trim Label", pt_size=8.0))
    svg_parts.append(render_qs_text(ddin_cond, "MODEL", col_x[2], 62.000, 0.002822, "#222222", "MODEL CV Trim Label", pt_size=8.0))
    svg_parts.append(render_qs_text(ddin_cond, "COMPLEX", col_x[3], 62.000, 0.002822, "#222222", "COMPLEX CV Trim Label", pt_size=8.0))

    svg_parts.append(render_qs_text(ddin_cond, "ORBIT", col_x[1], 73.000, 0.002822, "#222222", "ORBIT CV Trim Label", pt_size=8.0))
    svg_parts.append(render_qs_text(ddin_cond, "RATE", col_x[2], 73.000, 0.002822, "#222222", "RATE CV Trim Label", pt_size=8.0))
    svg_parts.append(render_qs_text(ddin_cond, "Z OUT", col_x[3], 73.000, 0.002822, "#222222", "Z OUT Trim Label", pt_size=8.0))

    # Zone 4: I/O Jacks (8pt Regular)
    svg_parts.append(render_qs_text(ddin_cond, "FREQ", col_x[0], 87.000, 0.002822, "#222222", "FREQ Jack Label", pt_size=8.0))
    svg_parts.append(render_qs_text(ddin_cond, "FM", col_x[1], 87.000, 0.002822, "#222222", "FM Jack Label", pt_size=8.0))
    svg_parts.append(render_qs_text(ddin_cond, "MODEL", col_x[2], 87.000, 0.002822, "#222222", "MODEL Jack Label", pt_size=8.0))
    svg_parts.append(render_qs_text(ddin_cond, "COMPLEX", col_x[3], 87.000, 0.002822, "#222222", "COMPLEX Jack Label", pt_size=8.0))

    svg_parts.append(render_qs_text(ddin_cond, "ORBIT", col_x[0], 100.500, 0.002822, "#222222", "ORBIT Jack Label", pt_size=8.0))
    svg_parts.append(render_qs_text(ddin_cond, "RESEED", col_x[1], 100.500, 0.002822, "#222222", "RESEED Jack Label", pt_size=8.0))
    svg_parts.append(render_qs_text(ddin_cond, "RATE", col_x[2], 100.500, 0.002822, "#222222", "RATE Jack Label", pt_size=8.0))
    svg_parts.append(render_qs_text(ddin_cond, "SYNC IN", col_x[3], 100.500, 0.002822, "#222222", "SYNC In Jack Label", pt_size=8.0))

    svg_parts.append(render_qs_text(ddin_cond, "X", col_x[0], 114.000, 0.002822, "#222222", "X Output Jack Label", pt_size=8.0))
    svg_parts.append(render_qs_text(ddin_cond, "Y", col_x[1], 114.000, 0.002822, "#222222", "Y Output Jack Label", pt_size=8.0))
    svg_parts.append(render_qs_text(ddin_cond, "Z", col_x[2], 114.000, 0.002822, "#222222", "Z Output Jack Label", pt_size=8.0))
    svg_parts.append(render_qs_text(ddin_cond, "SYNC OUT", col_x[3], 114.000, 0.002822, "#222222", "SYNC Output Jack Label", pt_size=8.0))

    svg_parts.append('</svg>\n')
    svg_content = "\n".join(svg_parts)

    out_svg = "res/Eris.svg"
    import sys
    sys.path.insert(0, 'scratch')
    from skin_generator_helper import write_triple_skins
    write_triple_skins('Eris', svg_content)
    print(f"Generated {out_svg}")

    # Render PNG for MetaModule (height 240px)
    png_h = 240
    png_w = int(round(panel_w * (png_h / panel_h)))  # 12 HP => 114px
    out_png = "metamodule/assets/Eris.png"
    cairosvg.svg2png(bytestring=svg_content.encode('utf-8'),
                     write_to=out_png,
                     output_width=png_w,
                     output_height=png_h)
    print(f"Generated {out_png} ({png_w}x{png_h})")

if __name__ == "__main__":
    main()
