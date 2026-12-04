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
    raw_w = sum(hmtx[cmap[ord(c)]][0] * title_scale if ord(c) in cmap else 500 * title_scale for c in "COPYCAT")
    if raw_w > (panel_w - 3.0):
        title_scale = title_scale * ((panel_w - 3.0) / raw_w)

    title_block = [
        '  <!-- Label: "COPYCAT" (D-DIN-Bold) -->',
        render_font_text(ddin_bold, "COPYCAT", panel_w / 2.0, 7.620, title_scale, "#ffffff", "COPYCAT")
    ]

    svg_parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<svg xmlns="http://www.w3.org/2000/svg" width="30.48mm" height="128.5mm" viewBox="0 0 30.48 128.5">',
        '  <!-- Panel Background: 6 HP -->',
        '  <rect width="30.48" height="128.5" fill="#6e6e6e"/>',
        '''  <g id="palette-badge">
    <rect x="0.000" y="19.800" width="1.350" height="44.450" fill="#FFFFFF" stroke="none"/>
    <rect x="0.000" y="64.250" width="1.350" height="28.448" fill="#CC79A7" stroke="none"/>
    <rect x="0.000" y="92.698" width="1.350" height="16.002" fill="#EBEC72" stroke="none"/>
  </g>''',
        '',
        '  <!-- Delineator Line 1 -->',
        render_section_divider(45.50, panel_w),
        '',
        '  <!-- Delineator Line 2 -->',
        render_section_divider(69.50, panel_w),
        ''
    ]
    svg_parts.extend(title_block)
    # Main Knobs (D-DINCondensed-Bold, 10pt = 0.003528)
    svg_parts.append(render_font_text(ddin_cond_bold, "COPIES", 7.62, 12.500, knob_scale, "#222222", "COPIES"))
    svg_parts.append(render_font_text(ddin_cond_bold, "SCALE", 22.86, 12.500, knob_scale, "#222222", "SCALE"))
    svg_parts.append(render_font_text(ddin_cond_bold, "SHIFT", 7.62, 30.500, knob_scale, "#222222", "SHIFT"))
    svg_parts.append(render_font_text(ddin_cond_bold, "ROTATE", 22.86, 30.500, knob_scale, "#222222", "ROTATE"))

    # Attenuverters & Toggle Switches (D-DINCondensed, 8pt = 0.002822)
    svg_parts.append(render_font_text(ddin_cond, "COPIES", 7.62, 48.800, trim_scale, "#222222", "COPIES"))
    svg_parts.append(render_font_text(ddin_cond, "SCALE", 15.24, 48.800, trim_scale, "#222222", "SCALE"))
    svg_parts.append(render_font_text(ddin_cond, "FLIP X", 22.86, 48.800, trim_scale, "#222222", "FLIP X"))
    svg_parts.append(render_font_text(ddin_cond, "SHIFT", 7.62, 59.300, trim_scale, "#222222", "SHIFT"))
    svg_parts.append(render_font_text(ddin_cond, "ROTATE", 15.24, 59.300, trim_scale, "#222222", "ROTATE"))
    svg_parts.append(render_font_text(ddin_cond, "FLIP Y", 22.86, 59.300, trim_scale, "#222222", "FLIP Y"))

    # I/O Jacks (D-DINCondensed, 8pt = 0.002822, uniform 13.00mm pitch)
    svg_parts.append(render_font_text(ddin_cond, "X IN", 7.62, 73.700, trim_scale, "#222222", "X IN"))
    svg_parts.append(render_font_text(ddin_cond, "Y IN", 22.86, 73.700, trim_scale, "#222222", "Y IN"))
    svg_parts.append(render_font_text(ddin_cond, "COPIES", 7.62, 86.700, trim_scale, "#222222", "COPIES CV"))
    svg_parts.append(render_font_text(ddin_cond, "SCALE", 22.86, 86.700, trim_scale, "#222222", "SCALE CV"))
    svg_parts.append(render_font_text(ddin_cond, "SHIFT", 7.62, 99.700, trim_scale, "#222222", "SHIFT CV"))
    svg_parts.append(render_font_text(ddin_cond, "ROTATE", 22.86, 99.700, trim_scale, "#222222", "ROTATE CV"))
    svg_parts.append(render_font_text(ddin_cond, "X OUT", 7.62, 112.700, trim_scale, "#222222", "X OUT"))
    svg_parts.append(render_font_text(ddin_cond, "Y OUT", 22.86, 112.700, trim_scale, "#222222", "Y OUT"))

    svg_parts.append('</svg>\n')

    sys.path.insert(0, 'scratch')
    from skin_generator_helper import write_triple_skins
    write_triple_skins('Copycat', "\n".join(svg_parts) + "\n")
    print("Generated res/Copycat.svg with D-DIN font hierarchy successfully.")

if __name__ == '__main__':
    main()
