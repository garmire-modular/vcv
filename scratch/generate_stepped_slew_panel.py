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

    sys.path.insert(0, 'scratch')
    from skin_generator_helper import render_bracket_lines, text_width_mm

    # ---- Layout (docs/module_design.md A1/A2: centered UP / DOWN group sub-headers, no repeated UP/DOWN words) ----
    # Zone 2 (knobs)
    z2_up_hdr, z2_lbl, z2_r1, z2_dn_hdr, z2_r2 = 12.00, 15.20, 21.60, 29.60, 35.80
    div_1 = 42.80
    # Zone 3 (attenuverters)
    z3_up_hdr, z3_lbl, z3_r1, z3_dn_hdr, z3_r2 = 45.80, 48.50, 53.00, 59.00, 63.60
    div_2 = 68.80
    # Zone 4 (jacks)
    z4_up_hdr, z4_lbl, z4_r1, z4_dn_hdr, z4_r2 = 71.80, 74.50, 79.90, 86.90, 92.30
    r7_lbl, r7 = 99.40, 104.80
    r8_lbl, r8 = 112.10, 117.50

    br_l, br_r = col_1 - 5.0, col_3 + 5.0
    cap8, cap10 = 2.0, 2.5

    def group_header(text, baseline):
        tw = text_width_mm(ddin_cond_bold, text, trim_scale)
        return "\n".join([
            render_font_text(ddin_cond_bold, text, col_2, baseline, trim_scale, "#222222", f"{text} Group Sub-header"),
            render_bracket_lines(col_2, tw, baseline, br_l, br_r, cap_h=cap8),
        ])

    svg_parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{panel_w:.2f}mm" height="{panel_h:.2f}mm" viewBox="0 0 {panel_w:.2f} {panel_h:.2f}">',
        '  <!-- Panel Background: 12 HP -->',
        f'  <rect width="{panel_w:.2f}" height="{panel_h:.2f}" fill="#6e6e6e"/>',
        '  <g id="palette-badge">',
        '  </g>',
        '',
        f'  <!-- Delineator Line 1 (Above Attenuverters at Y = {div_1:.2f}mm) -->',
        render_section_divider(div_1, panel_w),
        '',
        f'  <!-- Delineator Line 2 (Above I/O Jacks at Y = {div_2:.2f}mm) -->',
        render_section_divider(div_2, panel_w),
        ''
    ]
    svg_parts.extend(title_block)

    # Zone 2: Primary Knobs
    svg_parts.append(group_header("UP", z2_up_hdr))
    svg_parts.append(render_font_text(ddin_cond_bold, "TIME", col_1, z2_lbl, knob_scale, "#222222", "TIME Knob Column"))
    svg_parts.append(render_font_text(ddin_cond_bold, "SHAPE", col_2, z2_lbl, knob_scale, "#222222", "SHAPE Knob Column"))
    svg_parts.append(render_font_text(ddin_cond_bold, "STEPS", col_3, z2_lbl, knob_scale, "#222222", "STEPS Knob Column"))
    svg_parts.append(group_header("DOWN", z2_dn_hdr))

    # Zone 3: CV Attenuverters
    svg_parts.append(group_header("UP", z3_up_hdr))
    svg_parts.append(render_font_text(ddin_cond, "TIME", col_1, z3_lbl, trim_scale, "#222222", "TIME Atten Column"))
    svg_parts.append(render_font_text(ddin_cond, "SHAPE", col_2, z3_lbl, trim_scale, "#222222", "SHAPE Atten Column"))
    svg_parts.append(render_font_text(ddin_cond, "STEPS", col_3, z3_lbl, trim_scale, "#222222", "STEPS Atten Column"))
    svg_parts.append(group_header("DOWN", z3_dn_hdr))

    # Zone 4: CV Jacks
    svg_parts.append(group_header("UP", z4_up_hdr))
    svg_parts.append(render_font_text(ddin_cond, "TIME", col_1, z4_lbl, trim_scale, "#222222", "TIME Jack Column"))
    svg_parts.append(render_font_text(ddin_cond, "SHAPE", col_2, z4_lbl, trim_scale, "#222222", "SHAPE Jack Column"))
    svg_parts.append(render_font_text(ddin_cond, "STEPS", col_3, z4_lbl, trim_scale, "#222222", "STEPS Jack Column"))
    svg_parts.append(group_header("DOWN", z4_dn_hdr))

    # Gates / Trigs
    svg_parts.append(render_font_text(ddin_cond, "UP", p_col_1, r7_lbl, trim_scale, "#222222", "UP GATE"))
    svg_parts.append(render_font_text(ddin_cond, "EOU", p_col_2, r7_lbl, trim_scale, "#222222", "EOU TRIG"))
    svg_parts.append(render_font_text(ddin_cond, "DOWN", p_col_3, r7_lbl, trim_scale, "#222222", "DOWN GATE"))
    svg_parts.append(render_font_text(ddin_cond, "EOD", p_col_4, r7_lbl, trim_scale, "#222222", "EOD TRIG"))

    # Main signal I/O
    svg_parts.append(render_font_text(ddin_cond, "IN", p_col_1, r8_lbl, trim_scale, "#222222", "IN JACK"))
    svg_parts.append(render_font_text(ddin_cond, "SLEW", p_col_2, r8_lbl, trim_scale, "#222222", "SLEW JACK"))
    svg_parts.append(render_font_text(ddin_cond, "STEP", p_col_3, r8_lbl, trim_scale, "#222222", "STEP JACK"))
    svg_parts.append(render_font_text(ddin_cond, "TRIG", p_col_4, r8_lbl, trim_scale, "#222222", "STEP TRIG"))

    svg_parts.append('</svg>\n')
    svg_content = "\n".join(svg_parts)

    out_file = 'res/SteppedSlew.svg'
    from skin_generator_helper import write_triple_skins
    write_triple_skins('SteppedSlew', svg_content)
    print(f"Generated {out_file} successfully.")

if __name__ == '__main__':
    main()
