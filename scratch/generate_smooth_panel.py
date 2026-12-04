import os
import re
import sys
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
import pathops

ddin_bold = TTFont('res/D-DIN-Bold.otf')
ddin_cond_bold = TTFont('res/D-DINCondensed-Bold.otf')
ddin_cond = TTFont('res/D-DINCondensed.otf')
qs_reg_font = TTFont('res/Quicksand-Regular.ttf')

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

def render_font_text(font, text, center_x, baseline_y, scale, fill, comment=""):
    cmap = font.getBestCmap()
    hmtx = font['hmtx']
    widths = [hmtx[cmap[ord(c)]][0] * scale if ord(c) in cmap else 500 * scale for c in text]
    total_w = sum(widths)
    start_x = center_x - total_w / 2.0
    res = []
    if comment:
        res.append(f'  <!-- Label: "{comment}" -->')
    curr = start_x
    for c, w in zip(text, widths):
        if c != ' ':
            pd = get_simplified_glyph_path(font, c)
            res.append(f'    <g transform="translate({curr:.3f}, {baseline_y:.3f}) scale({scale:.6f}, {-scale:.6f})"><path d="{pd}" fill="{fill}"/></g>')
        curr += w
    return "\n".join(res)

def main():
    panel_w = 30.48
    panel_h = 128.50

    # Scales per docs/TYPOGRAPHY.md
    title_scale = 16.0 * 25.4 / (72.0 * 1000.0)  # 0.005644
    knob_scale  = 10.0 * 25.4 / (72.0 * 1000.0)  # 0.003528
    trim_scale  = 8.0 * 25.4 / (72.0 * 1000.0)   # 0.002822
    ver_scale   = 0.001600                        # 4.5 pt

    # Fit title width if needed
    cmap = ddin_bold.getBestCmap()
    hmtx = ddin_bold['hmtx']
    raw_w = sum(hmtx[cmap[ord(c)]][0] * title_scale if ord(c) in cmap else 500 * title_scale for c in "SMOOTH")
    if raw_w > (panel_w - 3.0):
        title_scale = title_scale * ((panel_w - 3.0) / raw_w)

    title_block = [
        '  <!-- Label: "SMOOTH" (D-DIN-Bold) -->',
        render_font_text(ddin_bold, "SMOOTH", panel_w / 2.0, 7.620, title_scale, "#ffffff", "SMOOTH")
    ]

    svg_parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<svg xmlns="http://www.w3.org/2000/svg" width="30.48mm" height="128.5mm" viewBox="0 0 30.48 128.5">',
        '  <!-- Panel Background: 6 HP -->',
        '  <rect width="30.48" height="128.5" fill="#6e6e6e"/>',
        '''  <g id="palette-badge">
    <rect x="0.000" y="19.800" width="1.350" height="16.002" fill="#FFFFFF" stroke="none"/>
    <rect x="0.000" y="35.802" width="1.350" height="44.450" fill="#005566" stroke="none"/>
    <rect x="0.000" y="80.252" width="1.350" height="28.448" fill="#FF8866" stroke="none"/>
  </g>''',
        '',
        '  <!-- Delineator Line 1 -->',
        render_section_divider(52.50, panel_w),
        '',
        '  <!-- Delineator Line 2 -->',
        render_section_divider(80.50, panel_w),
        ''
    ]
    svg_parts.extend(title_block)
    # Main Knobs (D-DINCondensed-Bold, 10pt = 0.003528)
    svg_parts.append(render_font_text(ddin_cond_bold, "X", 7.62, 13.070, knob_scale, "#222222", "X Smooth"))
    svg_parts.append(render_font_text(ddin_cond_bold, "SMOOTH", 15.24, 13.070, knob_scale, "#222222", "SMOOTH Group Header"))
    svg_parts.append(render_font_text(ddin_cond_bold, "Y", 22.86, 13.070, knob_scale, "#222222", "Y Smooth"))
    svg_parts.append(render_font_text(ddin_cond_bold, "SLOPE", 15.24, 34.500, knob_scale, "#222222", "SLOPE Group Header"))

    # Attenuverters (D-DINCondensed, 8pt = 0.002822)
    svg_parts.append(render_font_text(ddin_cond, "X SMOOTH", 7.62, 56.500, trim_scale, "#222222", "X SMOOTH CV Trim"))
    svg_parts.append(render_font_text(ddin_cond, "Y SMOOTH", 22.86, 56.500, trim_scale, "#222222", "Y SMOOTH CV Trim"))
    svg_parts.append(render_font_text(ddin_cond, "X SLOPE", 7.62, 68.500, trim_scale, "#222222", "X SLOPE CV Trim"))
    svg_parts.append(render_font_text(ddin_cond, "Y SLOPE", 22.86, 68.500, trim_scale, "#222222", "Y SLOPE CV Trim"))

    # I/O Jacks (D-DINCondensed, 8pt = 0.002822)
    svg_parts.append(render_font_text(ddin_cond, "X", 7.62, 84.000, trim_scale, "#222222", "X"))
    svg_parts.append(render_font_text(ddin_cond, "Y", 22.86, 84.000, trim_scale, "#222222", "Y"))
    svg_parts.append(render_font_text(ddin_cond, "IN", 15.24, 88.000, trim_scale, "#222222", "IN"))
    svg_parts.append(render_font_text(ddin_cond, "SMOOTH", 15.24, 97.500, trim_scale, "#222222", "SMOOTH"))
    svg_parts.append(render_font_text(ddin_cond, "SLOPE", 15.24, 107.000, trim_scale, "#222222", "SLOPE"))
    svg_parts.append(render_font_text(ddin_cond, "OUT", 15.24, 116.500, trim_scale, "#222222", "OUT"))

    svg_parts.append('</svg>\n')

    sys.path.insert(0, 'scratch')
    from skin_generator_helper import write_triple_skins
    write_triple_skins('Smooth', "\n".join(svg_parts) + "\n")
    print("Generated res/Smooth.svg with D-DIN font hierarchy successfully.")

if __name__ == '__main__':
    main()
