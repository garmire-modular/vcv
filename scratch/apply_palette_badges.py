"""
Apply Palette Badges to All Modules (Standard, Dark, Light SVGs + MetaModule PNGs)
==================================================================================
Reads all modules from plugin.json and their badge definitions from
scratch/palette/palette.json, then:
  1. Replaces <g id="palette-badge">...</g> in res/<Slug>.svg,
     res/<Slug>_Dark.svg, and res/<Slug>_Light.svg (preserving each variant's
     own panel background fill).
  2. Re-renders metamodule/assets/<Slug>.png synchronously (240px height).
  3. Leaves existing generator scripts intact while verifying zero <text> tags.
"""

import os
import re
import json
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from typing import Dict, Any

# Ensure MSYS2 DLLs are found for cairosvg / libcairo
msys_bin = r'C:\msys64\mingw64\bin'
if os.path.exists(msys_bin):
    os.environ['PATH'] = msys_bin + os.path.pathsep + os.environ.get('PATH', '')
    if hasattr(os, 'add_dll_directory'):
        try:
            os.add_dll_directory(msys_bin)
        except Exception:
            pass

import cairocffi
cairo_dll = os.path.join(msys_bin, 'libcairo-2.dll')
if os.path.exists(cairo_dll):
    cairocffi.cairo = cairocffi.ffi.dlopen(cairo_dll)
import cairosvg

PLUGIN_JSON_PATH = 'plugin.json'
PALETTE_JSON_PATH = 'scratch/palette/palette.json'
BADGE_WIDTH_MM = 2.54
BADGE_HEIGHT_MM = 88.90
BADGE_Y_START = 19.80


def get_svg_hp(svg_text: str) -> float:
    try:
        tree = ET.fromstring(svg_text)
        w_str = tree.get("width", "")
        if "mm" in w_str:
            return float(w_str.replace("mm", "").strip()) / 5.08
        vb = tree.get("viewBox", "").split()
        if len(vb) == 4:
            return float(vb[2]) / 5.08
    except Exception:
        pass
    return 6.0


def build_badge_svg_snippet(entry: Dict[str, Any]) -> str:
    """Generates the exact <g id="palette-badge"> XML snippet (width 2.540mm)."""
    start_x = 0.0
    cur_y = BADGE_Y_START
    width = BADGE_WIDTH_MM

    bands = entry.get("bands")
    if not bands:
        colors = entry.get("colors", [])
        weights = entry.get("weights", [1] * len(colors))
        total_w = sum(weights) or 1
        bands = [
            {"hex": c, "heightMm": (w / total_w) * BADGE_HEIGHT_MM}
            for c, w in zip(colors, weights)
        ]

    lines = [
        f'  <!-- Left Edge Color Badge (Centered {BADGE_HEIGHT_MM:.1f}mm x {width:.2f}mm, Flush X=0) -->',
        '  <g id="palette-badge">'
    ]
    for band in bands:
        h = float(band["heightMm"])
        hex_val = band["hex"]
        lines.append(
            f'    <rect x="{start_x:.3f}" y="{cur_y:.3f}" width="{width:.3f}" '
            f'height="{h:.3f}" fill="{hex_val}" stroke="none"/>'
        )
        cur_y += h
    lines.append('  </g>')
    return "\n".join(lines)


def replace_badge_in_svg(svg_text: str, badge_snippet: str) -> str:
    """Replaces <g id="palette-badge">...</g> in place without altering panel background."""
    content = svg_text

    # Remove existing badge comment + group if present
    pattern_with_comment = r'[ \t]*<!--\s*Left Edge Color Badge.*?-->\s*<g id="palette-badge">.*?</g>'
    if re.search(pattern_with_comment, content, flags=re.DOTALL):
        return re.sub(pattern_with_comment, badge_snippet, content, count=1, flags=re.DOTALL)

    pattern_group_only = r'[ \t]*<g id="palette-badge">.*?</g>'
    if re.search(pattern_group_only, content, flags=re.DOTALL):
        return re.sub(pattern_group_only, badge_snippet, content, count=1, flags=re.DOTALL)

    # Fallback: inject right after first background <rect .../>
    rect_match = re.search(r'(<rect\s+[^>]*?/>)', content)
    if rect_match:
        idx = rect_match.end()
        return content[:idx] + "\n" + badge_snippet + content[idx:]

    return content.replace('</svg>', f'\n{badge_snippet}\n</svg>')


def render_metamodule_png(slug: str, hp: float):
    svg_path = f'res/{slug}.svg'
    png_path = f'metamodule/assets/{slug}.png'
    os.makedirs('metamodule/assets', exist_ok=True)

    mm_w = hp * 5.08
    target_w = int(round(mm_w * (240.0 / 128.50)))
    target_h = 240
    cairosvg.svg2png(url=svg_path, write_to=png_path, output_width=target_w, output_height=target_h)


def main():
    with open(PLUGIN_JSON_PATH, 'r', encoding='utf-8') as f:
        pdata = json.load(f)
    with open(PALETTE_JSON_PATH, 'r', encoding='utf-8') as f:
        palette_data = json.load(f)

    slugs = [m['slug'] for m in pdata.get('modules', [])]
    updated_modules = 0
    updated_svgs = 0
    updated_pngs = 0

    for slug in slugs:
        entry = palette_data.get(slug)
        if not entry:
            print(f"[WARN] No palette entry for {slug}")
            continue

        badge_xml = build_badge_svg_snippet(entry)
        base_svg_path = f'res/{slug}.svg'
        if not os.path.exists(base_svg_path):
            print(f"[SKIP] {base_svg_path} not found")
            continue

        module_changed = False
        base_hp = 6.0

        for suffix in ['', '_Dark', '_Light']:
            svg_path = f'res/{slug}{suffix}.svg'
            if not os.path.exists(svg_path):
                continue
            with open(svg_path, 'r', encoding='utf-8') as f:
                orig = f.read()
            if suffix == '':
                base_hp = get_svg_hp(orig)

            new_svg = replace_badge_in_svg(orig, badge_xml)
            assert '<text' not in new_svg, f"Invariant violation: <text> tag in {svg_path}"

            if new_svg != orig:
                with open(svg_path, 'w', encoding='utf-8') as f:
                    f.write(new_svg)
                updated_svgs += 1
                module_changed = True

        if module_changed:
            render_metamodule_png(slug, base_hp)
            updated_pngs += 1
            updated_modules += 1
            print(f"[OK] {slug} ({base_hp:.1f} HP) -> SVGs + MetaModule PNG updated")

    print(f"\nDone! Updated {updated_modules} modules ({updated_svgs} SVGs, {updated_pngs} MetaModule PNGs).")

    # Sync updated SVGs to installed VCV Rack plugin folder if present
    local_app_data = os.environ.get('LOCALAPPDATA', '')
    rack_res_dir = os.path.join(local_app_data, 'Rack2', 'plugins-win-x64', 'Garmire', 'res')
    if local_app_data and os.path.isdir(rack_res_dir):
        synced = 0
        for fname in os.listdir('res'):
            if fname.endswith('.svg'):
                shutil.copy2(os.path.join('res', fname), os.path.join(rack_res_dir, fname))
                synced += 1
        print(f"Synced {synced} SVGs to VCV Rack plugin folder: {rack_res_dir}")

    # Rebuild standalone Palette Manager web app
    builder = os.path.join('scratch', 'palette', 'build_standalone.py')
    if os.path.exists(builder):
        subprocess.run([sys.executable, builder], check=True)


if __name__ == '__main__':
    main()
