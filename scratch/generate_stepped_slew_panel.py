import os
import re
import sys
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
import pathops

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

ddin_bold = TTFont('res/D-DIN-Bold.otf')
ddin_cond_bold = TTFont('res/D-DINCondensed-Bold.otf')
ddin_cond = TTFont('res/D-DINCondensed.otf')
qs_reg_font = TTFont('res/Quicksand-Regular.ttf')

def render_font_text(font, text, center_x, baseline_y, scale, fill="#222222", comment=""):
    cmap = font.getBestCmap()
    hmtx = font['hmtx']
    widths = [hmtx[cmap[ord(c)]][0] * scale if ord(c) in cmap else 500 * scale for c in str(text)]
    total_w = sum(widths)
    start_x = center_x - total_w / 2.0
    res = []
    if comment:
        res.append(f'  <!-- Label: "{comment}" -->')
    curr = start_x
    for c, w in zip(str(text), widths):
        if c != ' ':
            pd = get_simplified_glyph_path(font, c)
            res.append(f'    <g transform="translate({curr:.3f}, {baseline_y:.3f}) scale({scale:.6f}, {-scale:.6f})"><path d="{pd}" fill="{fill}"/></g>')
        curr += w
    return "\n".join(res)

def main():
    panel_w = 60.96
    panel_h = 128.50
    col_1 = 11.480
    col_2 = 30.480
    col_3 = 49.480
    p_col_1 = 9.980
    p_col_2 = 23.647
    p_col_3 = 37.313
    p_col_4 = 50.980

    base_title_scale = 16.0 * 25.4 / (72.0 * 1000.0)
    knob_scale = 10.0 * 25.4 / (72.0 * 1000.0)
    trim_scale = 8.0 * 25.4 / (72.0 * 1000.0)

    cmap = ddin_bold.getBestCmap()
    hmtx = ddin_bold['hmtx']
    raw_w = sum(hmtx[cmap[ord(c)]][0] * base_title_scale if ord(c) in cmap else 500 * base_title_scale for c in "STEPPED SLEW")
    title_scale = base_title_scale
    if raw_w > (panel_w - 3.0):
        title_scale = base_title_scale * ((panel_w - 3.0) / raw_w)

    title_block = [
        render_font_text(ddin_bold, "STEPPED SLEW", panel_w / 2.0, 8.000, title_scale, "#ffffff", "STEPPED SLEW")
    ]

    svg_parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{panel_w:.2f}mm" height="{panel_h:.2f}mm" viewBox="0 0 {panel_w:.2f} {panel_h:.2f}">',
        '  <!-- Panel Background: 12 HP -->',
        f'  <rect width="{panel_w:.2f}" height="{panel_h:.2f}" fill="#6e6e6e"/>',
        '  <!-- Left Edge Color Badge (Centered 88.9mm, Flush X=0) -->',
        '  <g id="palette-badge">',
        '    <rect x="0.000" y="19.800" width="2.540" height="88.900" fill="#5d5d5d" stroke="none"/>',
        '  </g>',
        '',
        '  <!-- Delineator Line 1 (Above Attenuverters at Y = 44.50mm) -->',
        render_section_divider(44.50, panel_w),
        '',
        '  <!-- Delineator Line 2 (Above I/O Jacks at Y = 69.50mm) -->',
        render_section_divider(69.50, panel_w),
        ''
    ]
    svg_parts.extend(title_block)
    # Zone 2: Primary Knobs (Center Y = 19.50, 36.50 -> Labels 13.75, 30.75 in 10pt Bold)
    svg_parts.append(render_font_text(ddin_cond_bold, "UP TIME", col_1, 13.750, knob_scale, "#222222", "UP TIME Knob"))
    svg_parts.append(render_font_text(ddin_cond_bold, "UP SHAPE", col_2, 13.750, knob_scale, "#222222", "UP SHAPE Knob"))
    svg_parts.append(render_font_text(ddin_cond_bold, "UP STEPS", col_3, 13.750, knob_scale, "#222222", "UP STEPS Knob"))

    svg_parts.append(render_font_text(ddin_cond_bold, "DOWN TIME", col_1, 30.750, knob_scale, "#222222", "DOWN TIME Knob"))
    svg_parts.append(render_font_text(ddin_cond_bold, "DOWN SHAPE", col_2, 30.750, knob_scale, "#222222", "DOWN SHAPE Knob"))
    svg_parts.append(render_font_text(ddin_cond_bold, "DOWN STEPS", col_3, 30.750, knob_scale, "#222222", "DOWN STEPS Knob"))

    # Zone 3: CV Attenuverters (Center Y = 52.00, 63.00 -> Labels 48.00, 59.00 in 8pt Regular)
    svg_parts.append(render_font_text(ddin_cond, "UP TIME", col_1, 48.000, trim_scale, "#222222", "UP TIME Atten"))
    svg_parts.append(render_font_text(ddin_cond, "UP SHAPE", col_2, 48.000, trim_scale, "#222222", "UP SHAPE Atten"))
    svg_parts.append(render_font_text(ddin_cond, "UP STEPS", col_3, 48.000, trim_scale, "#222222", "UP STEPS Atten"))

    svg_parts.append(render_font_text(ddin_cond, "DOWN TIME", col_1, 59.000, trim_scale, "#222222", "DOWN TIME Atten"))
    svg_parts.append(render_font_text(ddin_cond, "DOWN SHAPE", col_2, 59.000, trim_scale, "#222222", "DOWN SHAPE Atten"))
    svg_parts.append(render_font_text(ddin_cond, "DOWN STEPS", col_3, 59.000, trim_scale, "#222222", "DOWN STEPS Atten"))

    # Zone 4: I/O Jacks (13.00mm pitch: 78.50, 91.50, 104.50, 117.50 -> Labels -5.00mm)
    svg_parts.append(render_font_text(ddin_cond, "UP TIME", col_1, 73.500, trim_scale, "#222222", "UP TIME Jack"))
    svg_parts.append(render_font_text(ddin_cond, "UP SHAPE", col_2, 73.500, trim_scale, "#222222", "UP SHAPE Jack"))
    svg_parts.append(render_font_text(ddin_cond, "UP STEPS", col_3, 73.500, trim_scale, "#222222", "UP STEPS Jack"))

    svg_parts.append(render_font_text(ddin_cond, "DOWN TIME", col_1, 86.500, trim_scale, "#222222", "DOWN TIME Jack"))
    svg_parts.append(render_font_text(ddin_cond, "DOWN SHAPE", col_2, 86.500, trim_scale, "#222222", "DOWN SHAPE Jack"))
    svg_parts.append(render_font_text(ddin_cond, "DOWN STEPS", col_3, 86.500, trim_scale, "#222222", "DOWN STEPS Jack"))

    svg_parts.append(render_font_text(ddin_cond, "UP", p_col_1, 99.500, trim_scale, "#222222", "UP GATE"))
    svg_parts.append(render_font_text(ddin_cond, "EOU", p_col_2, 99.500, trim_scale, "#222222", "EOU TRIG"))
    svg_parts.append(render_font_text(ddin_cond, "DOWN", p_col_3, 99.500, trim_scale, "#222222", "DOWN GATE"))
    svg_parts.append(render_font_text(ddin_cond, "EOD", p_col_4, 99.500, trim_scale, "#222222", "EOD TRIG"))

    svg_parts.append(render_font_text(ddin_cond, "IN", p_col_1, 112.500, trim_scale, "#222222", "IN JACK"))
    svg_parts.append(render_font_text(ddin_cond, "SLEW", p_col_2, 112.500, trim_scale, "#222222", "SLEW JACK"))
    svg_parts.append(render_font_text(ddin_cond, "STEP", p_col_3, 112.500, trim_scale, "#222222", "STEP JACK"))
    svg_parts.append(render_font_text(ddin_cond, "TRIG", p_col_4, 112.500, trim_scale, "#222222", "STEP TRIG"))

    svg_parts.append('</svg>\n')
    svg_content = "\n".join(svg_parts)

    out_file = 'res/SteppedSlew.svg'
    import sys
    sys.path.insert(0, 'scratch')
    from skin_generator_helper import write_triple_skins
    write_triple_skins('SteppedSlew', svg_content)
    print(f"Generated {out_file} successfully.")

if __name__ == '__main__':
    main()
