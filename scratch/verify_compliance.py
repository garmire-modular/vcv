#!/usr/bin/env python3
"""
Garmire Compliance Verification Script
-------------------------------------
Scans source files, SVG faceplates, and plugin metadata against mandatory AGENTS.md rules.
Can run against either:
  1) All files: python scratch/verify_compliance.py --all
  2) Git staged/recent changes (default): python scratch/verify_compliance.py
  3) Specific files/modules: python scratch/verify_compliance.py src/Eris.cpp res/Eris.svg
"""

import sys
import os
import re
import glob
import json
import math
import argparse
import subprocess
import xml.etree.ElementTree as ET
from collections import defaultdict

VALID_CLASSES = {"Generate", "Transform", "Utility", "Control"}

WIDGET_RADII_MM = {
    "knob": 4.82,
    "trimpot": 3.04,
    "port": 3.89,
    "button": 2.60,
}

def get_git_modified_files():
    """Get unstaged + staged + recent commit modified files."""
    files = set()
    try:
        # Unstaged & staged files
        res = subprocess.run(["git", "status", "--porcelain"], capture_output=True, text=True, check=True)
        for line in res.stdout.splitlines():
            if len(line) > 3:
                filepath = line[3:].strip()
                # Handle renamed files "old -> new"
                if " -> " in filepath:
                    filepath = filepath.split(" -> ")[1].strip()
                files.add(filepath.replace('\\', '/'))
        
        # Files changed in the last commit (HEAD~1..HEAD)
        res_head = subprocess.run(["git", "diff", "--name-only", "HEAD~1..HEAD"], capture_output=True, text=True)
        if res_head.returncode == 0:
            for line in res_head.stdout.splitlines():
                if line.strip():
                    files.add(line.strip().replace('\\', '/'))
    except Exception:
        pass
    return files

def check_cpp_file(filepath):
    errors = []
    warnings = []
    
    with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
        lines = f.readlines()

    for idx, line in enumerate(lines, start=1):
        # 1. Virtual screws check
        if re.search(r'\b(ScrewSilver|ScrewBlack)\b', line):
            errors.append(f"Line {idx}: Forbidden virtual screw widget instantiated: '{line.strip()}' (AGENTS.md Section 7.5.6)")

        # 2. Redundant "input" / "output" check in configInput / configOutput
        # Match configInput(..., "...input...", ...) or configOutput(..., "...output...", ...)
        m_in = re.search(r'configInput\s*\(\s*[^,]+,\s*"([^"]+)"', line)
        if m_in:
            tooltip = m_in.group(1)
            # Check for standalone word "input" (case insensitive) or ending with " input" / " in"
            if re.search(r'\b(input|in)\b', tooltip, re.IGNORECASE):
                # Allow if part of a parameter like "Left in" only if explicitly desired, but standard says no redundant input/output
                # Specifically catch "X input", "CV input", "Gate input"
                errors.append(f"Line {idx}: Redundant 'input'/'in' in configInput tooltip \"{tooltip}\" (AGENTS.md Section 7.5.1)")

        m_out = re.search(r'configOutput\s*\(\s*[^,]+,\s*"([^"]+)"', line)
        if m_out:
            tooltip = m_out.group(1)
            if re.search(r'\b(output|out)\b', tooltip, re.IGNORECASE):
                errors.append(f"Line {idx}: Redundant 'output'/'out' in configOutput tooltip \"{tooltip}\" (AGENTS.md Section 7.5.1)")

        # 3. Attenuverter tooltip format check
        # Look for params with "CV" and "depth" or attenuverter params
        # Format must be: "[X|Y ]<Parameter> CV depth" with 'depth' lowercase and 'CV' uppercase
        m_param = re.search(r'configParam\s*\(\s*[^,]+,\s*[^,]+,\s*[^,]+,\s*[^,]+,\s*"([^"]+)"', line)
        if m_param:
            param_tooltip = m_param.group(1)
            # If tooltip contains "depth" or "depth" in name
            if re.search(r'\bcv\b.*\bdepth\b', param_tooltip, re.IGNORECASE):
                # Check strict format
                # e.g., "Depth" (uppercase) is invalid, "cv" (lowercase) is invalid
                if "CV Depth" in param_tooltip or "cv depth" in param_tooltip or "Cv depth" in param_tooltip:
                    errors.append(f"Line {idx}: Attenuverter tooltip casing invalid in \"{param_tooltip}\". Must use '<Parameter> CV depth' (AGENTS.md Section 7.5.4)")
                if re.search(r'\battenuverter\b', param_tooltip, re.IGNORECASE):
                    errors.append(f"Line {idx}: Forbidden word 'Attenuverter' in tooltip \"{param_tooltip}\" (AGENTS.md Section 7.5.4)")

        # 4. Sentence case check for all configParam tooltips
        if m_param:
            param_tooltip = m_param.group(1)
            # Split words, check that words after first word (unless an acronym/CV/VCA/LFO/RGB/X/Y) are not capitalized
            words = param_tooltip.split()
            if len(words) > 1:
                for w in words[1:]:
                    # Strip punctuation
                    clean_w = re.sub(r'[^a-zA-Z0-9]', '', w)
                    # Allowed uppercase abbreviations:
                    allowed_acronyms = {"CV", "VCA", "LFO", "VCO", "RGB", "OKLCH", "HSV", "HSL", "FM", "AM", "X", "Y", "Z", "L", "R", "I", "II", "III", "IV", "A", "B", "C", "D"}
                    if clean_w.isupper() and clean_w in allowed_acronyms:
                        continue
                    if clean_w.istitle() and clean_w.lower() not in {"and", "or", "to", "of", "in"}:
                        # Check if it looks like Title Case rather than sentence case
                        # e.g., "Frequency Modulation Depth" -> "Modulation" is capitalized
                        warnings.append(f"Line {idx}: Possible Title Case in param tooltip \"{param_tooltip}\" (word '{w}'). Use sentence case (AGENTS.md Section 7.5.5)")
                        break

    return errors, warnings

def check_svg_file(filepath):
    errors = []
    warnings = []
    
    with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
        content = f.read()

    # 1. Zero <text> elements
    if re.search(r'<text\b', content):
        errors.append(f"SVG contains forbidden `<text>` tag(s). Typography must be cubic paths (<path d=\"...\">) (AGENTS.md Section 7.5)")

    # 1b. Zero <style> elements (Illustrator export hazard causing black shapes in NanoSVG)
    if re.search(r'<style\b', content):
        errors.append(f"SVG contains forbidden `<style>` tag(s). Run 'python scratch/illustrator_svg_export_fix.py <file>' to inline presentation attributes for NanoSVG (AGENTS.md Section 7.4.1)")

    # 2. Virtual screw cutouts check in SVG
    if re.search(r'id=["\']?screw', content, re.IGNORECASE) or re.search(r'class=["\']?screw', content, re.IGNORECASE):
        errors.append(f"SVG contains screw cutouts or screw tags (AGENTS.md Section 7.5.6)")

    # 3. Initial version starting check (e.g. v2.26.0 on a panel when it should be v1.0.X)
    m_ver = re.search(r'Label:\s*"(v\d+\.\d+\.\d+)"', content)
    if m_ver:
        ver_str = m_ver.group(1)
        if ver_str.startswith("v2.26") or ver_str.startswith("v2.25"):
            warnings.append(f"Faceplate version is '{ver_str}'. Ensure module version is independent (e.g. v1.0.x) and not matching the suite version v2.26.0 (AGENTS.md Section 2)")

    # 3b. Palette badge authority: colors + width synced from scratch/palette/palette.json (docs/module_design.md A4)
    errors.extend(check_palette_badge(filepath, content))

    # 4. Skin background check on all 3U 128.5mm module faceplates
    is_faceplate = bool(re.search(r'viewBox="0 0 [\d.]+ 128\.50*"', content))
    is_base_medium = not (filepath.endswith("_Light.svg") or filepath.endswith("_Dark.svg"))
    if is_faceplate:
        exp_bg = "#c6c6c6" if filepath.endswith("_Light.svg") else ("#333333" if filepath.endswith("_Dark.svg") else "#6e6e6e")
        no_badge = re.sub(r'<g id="palette-badge">.*?</g>', '', content, flags=re.S)
        m_bg = re.search(r'<rect\b([^>]+)>', no_badge)
        if m_bg:
            m_fill = re.search(r'fill="([^"]+)"', m_bg.group(1))
            got_bg = m_fill.group(1).lower() if m_fill else "none"
            if got_bg != exp_bg:
                errors.append(f"Panel background fill '{got_bg}' does not match skin standard '{exp_bg}' (docs/module_design.md Section 9)")

    # 5. Medium-skin SVG geometry & color authority checks (only on 3U 128.5mm module faceplates, Medium skin)
    if is_faceplate and is_base_medium:
        svg_errors, svg_warnings = check_svg_layout_and_color(filepath, content)
        errors.extend(svg_errors)
        warnings.extend(svg_warnings)

    return errors, warnings


_PALETTE = None


def _load_palette():
    global _PALETTE
    if _PALETTE is None:
        try:
            with open("scratch/palette/palette.json", "r", encoding="utf-8") as f:
                _PALETTE = json.load(f)
        except Exception:
            _PALETTE = {}
    return _PALETTE


def check_palette_badge(filepath, content):
    """Badge band colors must exactly match palette.json; width 1.35mm (<=31mm panels) or 2.54mm (wider)."""
    errors = []
    base = os.path.splitext(os.path.basename(filepath))[0]
    slug = re.sub(r'_(Light|Dark)$', '', base)
    pal = _load_palette()
    if slug not in pal:
        return errors
    m_vb = re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', content)
    if not m_vb:
        return errors
    panel_w = float(m_vb.group(1))
    exp_w = 1.35 if panel_w <= 31.0 else 2.54
    exp_hex = [b['hex'].upper() for b in pal[slug].get('bands', [])]
    bm = re.search(r'<g id="palette-badge">(.*?)</g>', content, re.S)
    if not bm:
        errors.append(f"Missing <g id=\"palette-badge\"> (expected bands {exp_hex} from scratch/palette/palette.json)")
        return errors
    act_hex, widths = [], []
    for r in re.finditer(r'<rect[^>]+>', bm.group(1)):
        tag = r.group(0)
        fm = re.search(r'fill="(#[0-9a-fA-F]{6})"', tag)
        wm = re.search(r'width="([\d.]+)"', tag)
        if fm:
            act_hex.append(fm.group(1).upper())
        if wm:
            widths.append(float(wm.group(1)))
    if act_hex != exp_hex:
        errors.append(f"Palette badge colors {act_hex} do not match scratch/palette/palette.json {exp_hex}; use skin_generator_helper.get_palette_badge_svg()")
    bad_w = [w for w in widths if abs(w - exp_w) > 0.05]
    if bad_w or not widths:
        errors.append(f"Palette badge width {sorted(set(widths))} must be {exp_w:.2f}mm for a {panel_w:.2f}mm panel (docs/module_design.md A4)")
    return errors


def _parse_path_bbox(d):
    tokens = re.findall(r'[MLCQHVZmlcqhvz]|[-+]?(?:\d*\.\d+|\d+)(?:[eE][-+]?\d+)?', d)
    xs, ys = [], []
    cmd = None
    i = 0
    while i < len(tokens):
        t = tokens[i]
        if t.isalpha():
            cmd = t
            i += 1
            if cmd in 'Zz':
                continue
        if cmd in ('M', 'L', 'T') and i + 1 < len(tokens):
            xs.append(float(tokens[i])); ys.append(float(tokens[i + 1])); i += 2
        elif cmd == 'Q' and i + 3 < len(tokens):
            xs.extend([float(tokens[i]), float(tokens[i + 2])])
            ys.extend([float(tokens[i + 1]), float(tokens[i + 3])]); i += 4
        elif cmd == 'C' and i + 5 < len(tokens):
            xs.extend([float(tokens[i]), float(tokens[i + 2]), float(tokens[i + 4])])
            ys.extend([float(tokens[i + 1]), float(tokens[i + 3]), float(tokens[i + 5])]); i += 6
        elif cmd == 'H' and i < len(tokens):
            xs.append(float(tokens[i])); i += 1
        elif cmd == 'V' and i < len(tokens):
            ys.append(float(tokens[i])); i += 1
        else:
            i += 1
    if not xs:
        return None
    return (min(xs), min(ys), max(xs), max(ys))


def _extract_svg_geometry(content):
    m_vb = re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', content)
    panel_w = float(m_vb.group(1)) if m_vb else 0.0
    root = ET.fromstring(content)
    glyphs = []
    dividers = []
    badges = []
    rings = []

    def walk(elem, ptx=0.0, pty=0.0, psx=1.0, psy=1.0, in_badge=False):
        tf = elem.attrib.get('transform', '')
        tx, ty, sx, sy = ptx, pty, psx, psy
        if tf:
            mt = re.search(r'translate\(([-\d.]+)[,\s]+([-\d.]+)\)', tf)
            ms = re.search(r'scale\(([-\d.]+)(?:[,\s]+([-\d.]+))?\)', tf)
            if mt:
                tx += float(mt.group(1)) * sx
                ty += float(mt.group(2)) * sy
            if ms:
                sx *= float(ms.group(1))
                sy *= float(ms.group(2) if ms.group(2) else ms.group(1))
        eid = elem.attrib.get('id', '')
        now_badge = in_badge or (eid.lower() == 'palette-badge')
        tag = elem.tag.split('}')[-1]
        if tag == 'rect':
            rw = float(elem.attrib.get('width', 0) or 0) * abs(sx)
            rh = float(elem.attrib.get('height', 0) or 0) * abs(sy)
            rx = tx + float(elem.attrib.get('x', 0) or 0) * sx
            ry = ty + float(elem.attrib.get('y', 0) or 0) * sy
            if now_badge:
                badges.append((rx, ry, rx + rw, ry + rh))
            elif panel_w > 0 and rw >= panel_w * 0.70 and rh <= 0.45 and 10.0 < ry < 120.0:
                dividers.append((rx, ry, rx + rw, ry + rh))
        elif tag == 'circle':
            cx = tx + float(elem.attrib.get('cx', 0) or 0) * sx
            cy = ty + float(elem.attrib.get('cy', 0) or 0) * sy
            r = float(elem.attrib.get('r', 0) or 0) * abs(sx)
            sw = float(elem.attrib.get('stroke-width', 0) or 0) * abs(sx)
            if r >= 2.8:
                rings.append((cx, cy, r + sw * 0.5))
        elif tag == 'path' and 'd' in elem.attrib and 1e-6 < abs(sx) < 0.05:
            bb = _parse_path_bbox(elem.attrib['d'])
            if bb:
                x0 = min(tx + bb[0] * sx, tx + bb[2] * sx)
                x1 = max(tx + bb[0] * sx, tx + bb[2] * sx)
                y0 = min(ty + bb[1] * sy, ty + bb[3] * sy)
                y1 = max(ty + bb[1] * sy, ty + bb[3] * sy)
                glyphs.append({
                    'x0': x0, 'y0': y0, 'x1': x1, 'y1': y1,
                    'tx': tx, 'ty': ty, 'scale': abs(sx),
                    'd': re.sub(r'\s+', ' ', elem.attrib['d']).strip()
                })
        for c in elem:
            walk(c, tx, ty, sx, sy, now_badge)

    walk(root)

    # Cluster glyphs into labels (same baseline_y within 0.15mm, same scale within 2%, horizontal gap <= max_gap)
    glyphs.sort(key=lambda g: (round(g['ty'], 1), g['x0']))
    labels = []
    for g in glyphs:
        placed = False
        for lb in reversed(labels):
            if abs(lb['ty'] - g['ty']) < 0.15 and abs(lb['scale'] - g['scale']) / max(lb['scale'], 1e-9) < 0.02:
                gap = g['x0'] - lb['x1']
                max_gap = max(2.2, g['scale'] * 900.0)
                if -0.5 <= gap <= max_gap:
                    lb['x0'] = min(lb['x0'], g['x0'])
                    lb['y0'] = min(lb['y0'], g['y0'])
                    lb['x1'] = max(lb['x1'], g['x1'])
                    lb['y1'] = max(lb['y1'], g['y1'])
                    lb['sig'].append(g['d'])
                    placed = True
                    break
        if not placed:
            labels.append({
                'x0': g['x0'], 'y0': g['y0'], 'x1': g['x1'], 'y1': g['y1'],
                'ty': g['ty'], 'scale': g['scale'], 'sig': [g['d']]
            })
    return panel_w, glyphs, labels, dividers, badges, rings


def _parse_cpp_widgets_for_slug(slug, cpp_path):
    txt = open(cpp_path, encoding='utf-8', errors='ignore').read()
    txt = re.sub(r'//[^\n]*', '', txt)
    txt = re.sub(r'/\*.*?\*/', '', txt, flags=re.S)
    m_model = re.search(rf'createModel\s*<[^>]+,\s*([A-Za-z0-9_:<>,\s]+)>\s*\(\s*"{re.escape(slug)}"\s*\)', txt)
    if m_model:
        cls = m_model.group(1).split('<')[0].strip()
    else:
        cls = f'{slug}Widget'
    m_ctor = re.search(rf'\b{re.escape(cls)}\s*\([^)]*\)\s*\{{', txt)
    if not m_ctor:
        return []
    start = m_ctor.end()
    depth, i = 1, start
    while i < len(txt) and depth > 0:
        if txt[i] == '{': depth += 1
        elif txt[i] == '}': depth -= 1
        i += 1
    body = txt[start:i - 1]
    body = re.sub(r'#\s*ifndef\s+METAMODULE\b(.*?)#\s*endif',
                  lambda m: re.split(r'#\s*else\b', m.group(0), maxsplit=1)[0], body, flags=re.S)

    def split_args(s):
        out, cur, d = [], [], 0
        for ch in s:
            if ch in '([{': d += 1; cur.append(ch)
            elif ch in ')]}': d = max(0, d - 1); cur.append(ch)
            elif ch == ',' and d == 0: out.append(''.join(cur).strip()); cur = []
            else: cur.append(ch)
        if cur: out.append(''.join(cur).strip())
        return out

    def eval_num(expr, env):
        e = re.sub(r'(?<=[\d.])f\b', '', expr.strip())
        def r_idx(m):
            a, ix = m.group(1), m.group(2)
            if a in env and isinstance(env[a], (list, tuple)):
                try: return repr(env[a][int(eval(ix, {"__builtins__": {}}, env))])
                except Exception: return m.group(0)
            return m.group(0)
        for _ in range(3):
            e = re.sub(r'\b([A-Za-z_]\w*)\s*\[([^\]]+)\]', r_idx, e)
        try:
            return float(eval(e, {"__builtins__": {}, "math": math}, env))
        except Exception:
            return None

    widgets = []

    def scan(block, env):
        idx_c, nn = 0, len(block)
        while idx_c < nn:
            if block[idx_c].isspace():
                idx_c += 1; continue
            if block[idx_c] == '#':
                nl = block.find('\n', idx_c)
                idx_c = nn if nl < 0 else nl + 1; continue
            m_for = re.match(r'for\s*\(\s*(?:int|size_t)\s+(\w+)\s*=\s*([^;]+);\s*\w+\s*<\s*([^;]+);\s*(?:\+\+\w+|\w+\+\+)\s*\)\s*\{', block[idx_c:])
            if m_for:
                vname = m_for.group(1)
                vs, ve = eval_num(m_for.group(2), env), eval_num(m_for.group(3), env)
                bs = idx_c + m_for.end()
                d, j = 1, bs
                while j < nn and d > 0:
                    if block[j] == '{': d += 1
                    elif block[j] == '}': d -= 1
                    j += 1
                if vs is not None and ve is not None and 0 <= int(ve) - int(vs) <= 64:
                    sub = dict(env)
                    for kv in range(int(vs), int(ve)):
                        sub[vname] = kv
                        scan(block[bs:j - 1], sub)
                idx_c = j; continue
            j, pd, bd = idx_c, 0, 0
            while j < nn:
                ch = block[j]
                if ch == '(': pd += 1
                elif ch == ')': pd = max(0, pd - 1)
                elif ch == '{': bd += 1
                elif ch == '}':
                    if bd == 0: j += 1; break
                    bd -= 1
                elif ch == ';' and pd == 0 and bd == 0:
                    j += 1; break
                j += 1
            st = block[idx_c:j].strip()
            idx_c = j
            if not st: continue
            m_arr = re.match(r'(?:static\s+)?(?:const(?:expr)?\s+)?(?:float|double|int)\s+(\w+)\s*\[\s*\d*\s*\]\s*=\s*\{([^}]+)\}\s*;$', st, flags=re.S)
            if m_arr:
                env[m_arr.group(1)] = [eval_num(x, env) or 0.0 for x in split_args(m_arr.group(2))]
                continue
            m_decl = re.match(r'(?:float|double|int)\s+(\w+)\s*\[(\d+)\]\s*;$', st)
            if m_decl:
                env[m_decl.group(1)] = [0.0] * int(m_decl.group(2))
                continue
            m_aset = re.match(r'(\w+)\s*\[([^\]]+)\]\s*=\s*([^;]+);$', st)
            if m_aset and m_aset.group(1) in env:
                ix, vl = eval_num(m_aset.group(2), env), eval_num(m_aset.group(3), env)
                if ix is not None and vl is not None and 0 <= int(ix) < len(env[m_aset.group(1)]):
                    env[m_aset.group(1)][int(ix)] = vl
                continue
            m_var = re.match(r'(?:static\s+)?(?:const(?:expr)?\s+)?(?:(?:float|double|int)\s+)?(\w+)\s*=\s*([^;]+);$', st)
            if m_var and 'addParam' not in st and 'addInput' not in st and 'addOutput' not in st and 'addChild' not in st and '->' not in st:
                vl = eval_num(m_var.group(2), env)
                if vl is not None: env[m_var.group(1)] = vl
                continue
            if any(k in st for k in ('addParam(', 'addInput(', 'addOutput(')):
                mw = re.search(r'create(?:Param|Input|Output)(?:Centered)?<\s*([^>]+?)\s*>', st)
                wt = mw.group(1).lower() if mw else ''
                kind = None
                if 'trimpot' in wt: kind = 'trimpot'
                elif 'knob' in wt: kind = 'knob'
                elif 'port' in wt: kind = 'port'
                elif 'button' in wt: kind = 'button'
                vi = st.find('Vec(')
                if kind and vi >= 0:
                    p0, d2, k2 = vi + 4, 1, vi + 4
                    while k2 < len(st) and d2 > 0:
                        if st[k2] == '(': d2 += 1
                        elif st[k2] == ')': d2 -= 1
                        k2 += 1
                    pts = split_args(st[p0:k2 - 1])
                    if len(pts) == 2:
                        xv, yv = eval_num(pts[0], env), eval_num(pts[1], env)
                        if xv is not None and yv is not None:
                            is_range = ('RANGE_PARAM' in st)
                            widgets.append((kind, xv, yv, is_range))

    scan(body, {})
    return widgets


def check_svg_layout_and_color(filepath, content):
    errors = []
    warnings = []

    # 1. Medium-skin deprecated label colors (#1c1c1c, #2c2c2c, #3c3c3c) outside palette-badge
    no_badge = re.sub(r'<g id="palette-badge">.*?</g>', '', content, flags=re.S)
    depr = sorted(set(re.findall(r'fill="(#[123][cC]1[cC]|#[23][cC]2[cC]2[cC]|#3[cC]3[cC]3[cC])"', no_badge)))
    if depr:
        errors.append(f"Deprecated Medium-skin label color(s) {depr} found outside #palette-badge; use #222222 (docs/module_design.md)")

    try:
        panel_w, glyphs, labels, dividers, badges, rings = _extract_svg_geometry(content)
    except Exception as e:
        warnings.append(f"Could not parse SVG geometry: {e}")
        return errors, warnings

    # 2. Divider vs Label overlap
    for lb in labels:
        for dx0, dy0, dx1, dy1 in dividers:
            if min(lb['x1'], dx1) - max(lb['x0'], dx0) > 0.05 and min(lb['y1'], dy1) - max(lb['y0'], dy0) > 0.01:
                errors.append(f"Label bbox [{lb['x0']:.2f},{lb['x1']:.2f}]x[{lb['y0']:.2f},{lb['y1']:.2f}] intersects section divider at Y={dy0:.2f}..{dy1:.2f}mm")

    # 3. Palette badge vs Label overlap
    for lb in labels:
        for bx0, by0, bx1, by1 in badges:
            if min(lb['x1'], bx1) - max(lb['x0'], bx0) > 0.05 and min(lb['y1'], by1) - max(lb['y0'], by0) > 0.05:
                errors.append(f"Label bbox [{lb['x0']:.2f},{lb['x1']:.2f}]x[{lb['y0']:.2f},{lb['y1']:.2f}] overlaps left palette badge (X<={bx1:.2f}mm)")

    # 4. Label-to-label overlap
    for i in range(len(labels)):
        a = labels[i]
        for j in range(i + 1, len(labels)):
            b = labels[j]
            ox = min(a['x1'], b['x1']) - max(a['x0'], b['x0'])
            oy = min(a['y1'], b['y1']) - max(a['y0'], b['y0'])
            if ox > 0.05 and oy > 0.05:
                errors.append(f"Label-to-label overlap ({ox:.2f}x{oy:.2f}mm) at Y={a['ty']:.2f}mm")

    # 5. Mixed point sizes on same horizontal non-title row
    rows = defaultdict(list)
    for lb in labels:
        if lb['ty'] < 10.0:
            continue
        rows[round(lb['ty'] * 2.0) / 2.0].append(lb)
    for ry, rlbs in sorted(rows.items()):
        pts = sorted(set(round(l['scale'] / (25.4 / 72000.0), 1) for l in rlbs))
        if len(pts) > 1 and (max(pts) - min(pts)) > 0.4:
            errors.append(f"Mixed font point sizes {pts} on same horizontal row Y~{ry:.2f}mm")

    # 5b. Non-duplication standard (docs/module_design.md A1): no identical adjacent labels on the same row
    row_groups = defaultdict(list)
    for lb in labels:
        if lb['ty'] < 10.5 or len(lb.get('sig', [])) < 2:
            continue
        row_groups[(round(lb['ty'] * 2.0) / 2.0, round(lb['scale'], 5))].append(lb)
    for (ry, _sc), rlbs in sorted(row_groups.items()):
        rlbs.sort(key=lambda l: l['x0'])
        for a, b in zip(rlbs, rlbs[1:]):
            if a['sig'] == b['sig']:
                errors.append(f"Duplicate adjacent label on row Y~{ry:.2f}mm at X={a['x0']:.2f} and X={b['x0']:.2f}; use a single centered row label (docs/module_design.md A1)")

    # 6. C++ Widget vs SVG Label overlap + Missing RANGE/Trimpot labels
    slug = os.path.splitext(os.path.basename(filepath))[0]
    cpp_candidates = [f"src/{slug}.cpp", f"src/{slug}Module.cpp"]
    if slug.startswith("Bit"):
        cpp_candidates.append("src/BitModules.cpp")
    cpp_path = next((p for p in cpp_candidates if os.path.exists(p)), None)
    if cpp_path and glyphs:
        widgets = _parse_cpp_widgets_for_slug(slug, cpp_path)
        circles = [(kind, wx, wy, WIDGET_RADII_MM[kind]) for kind, wx, wy, _ in widgets if kind in WIDGET_RADII_MM]
        for rx, ry, rr in rings:
            circles.append(("ring", rx, ry, rr))
        for lb in labels:
            for kind, cx, cy, r in circles:
                qx = min(max(cx, lb['x0']), lb['x1'])
                qy = min(max(cy, lb['y0']), lb['y1'])
                dist = math.hypot(cx - qx, cy - qy)
                encroach = r - dist
                if encroach > 0.15:
                    errors.append(f"Obscured label at [{lb['x0']:.2f},{lb['x1']:.2f}]x[{lb['y0']:.2f},{lb['y1']:.2f}] overlaps {kind}@({cx:.2f},{cy:.2f}) by {encroach:.2f}mm")
        for kind, wx, wy, is_range in widgets:
            if is_range:
                has_lbl = any(abs(g['tx'] - wx) < 8.0 and (wy - 9.5) <= g['ty'] <= (wy - 1.5) for g in glyphs)
                if not has_lbl:
                    errors.append(f"Missing label above RANGE_PARAM button at ({wx:.2f}, {wy:.2f})")
            elif kind == 'trimpot':
                has_lbl = any((wy - 8.5) <= g['ty'] <= (wy - 1.0) for g in glyphs)
                if not has_lbl:
                    errors.append(f"Unlabeled trimpot row at Y={wy:.2f}mm")

    return errors, warnings


def check_generator_script(filepath):
    errors = []
    warnings = []
    content = open(filepath, 'r', encoding='utf-8', errors='ignore').read()
    lines = content.splitlines()
    for idx, line in enumerate(lines, start=1):
        if re.search(r'baseline_y\s*[<>]=?\s*\d', line) and not line.strip().startswith('#'):
            errors.append(f"Line {idx}: Banned 'baseline_y' threshold font-selection heuristic; specify explicit D-DINCondensed-Bold (10pt) vs D-DINCondensed (8pt) per control role")
        # Ban hardcoded placeholder palette badges (must come from palette.json via skin_generator_helper)
        if re.search(r'fill=\\?"#5[dD]5[dD]5[dD]\\?"', line) and 'badge' in content.lower() and 'width=' in line:
            errors.append(f"Line {idx}: Hardcoded #5d5d5d placeholder palette badge; use skin_generator_helper.get_palette_badge_svg(slug, panel_w)")
        # Check for redundant " CV" in trimpot label strings (literal first arg in Zone 3 / trim comments)
        ctx = line.lower()
        if ('trim' in ctx or 'atten' in ctx or 'zone 3' in ctx) and not line.strip().startswith('#'):
            # Look for quoted label text ending with ' CV'
            for q in sorted(set(re.findall(r'["\']([A-Z0-9 /+.\-]+ CV)["\']', line))):
                # Distinguish HTML comments vs render call args: ignore comment arg if it says "CV Depth" or "CV Trim"
                if f'"{q}"' in line.split('#')[0]:
                    # Check it is not the trailing comment arg of render_text(..., comment="...")
                    args_part = re.search(r'render_\w*\(([^)]+)\)', line)
                    if args_part:
                        first_qs = re.findall(r'["\']([^"\']+)["\']', args_part.group(1))
                        if first_qs and first_qs[0] == q:
                            errors.append(f"Line {idx}: Redundant 'CV' in Zone 3 trimpot label \"{q}\" (docs/module_design.md Section 7)")
    return errors, warnings

def check_plugin_json(filepath):
    errors = []
    warnings = []
    try:
        import json
        with open(filepath, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        modules = data.get("modules", [])
        for mod in modules:
            slug = mod.get("slug", "Unknown")
            tags = mod.get("tags", [])
            # Check if at least one tag is in VALID_CLASSES
            found_class = any(t in VALID_CLASSES for t in tags)
            if not found_class:
                warnings.append(f"Module '{slug}' in plugin.json is missing a primary functional class tag ({', '.join(sorted(VALID_CLASSES))}) (AGENTS.md Section 5)")
    except Exception as e:
        errors.append(f"Failed to parse plugin.json: {e}")
    return errors, warnings

def check_metamodule_synchrony():
    """Verify that all modules in plugin.json / Makefile have corresponding res/*.svg and metamodule/assets/*.png."""
    errors = []
    warnings = []
    
    # 1. Check Makefile sources exist on disk
    if os.path.exists("Makefile"):
        with open("Makefile", "r", encoding="utf-8") as f:
            for line in f:
                m = re.match(r"^SOURCES\s*\+=\s*(src/.*\.cpp)", line.strip())
                if m:
                    src_file = m.group(1).replace('\\', '/')
                    if not os.path.exists(src_file):
                        errors.append(f"Makefile references missing source file: '{src_file}'")

    # 2. Check plugin.json modules have SVG and MetaModule PNG assets
    if os.path.exists("plugin.json"):
        try:
            import json
            with open("plugin.json", "r", encoding="utf-8") as f:
                data = json.load(f)
            for mod in data.get("modules", []):
                slug = mod.get("slug")
                if not slug:
                    continue
                svg_path = f"res/{slug}.svg"
                png_path = f"metamodule/assets/{slug}.png"
                if not os.path.exists(svg_path):
                    errors.append(f"Module '{slug}' missing vector faceplate: '{svg_path}'")
                if not os.path.exists(png_path):
                    errors.append(f"Module '{slug}' missing MetaModule hardware asset: '{png_path}'. Run 'python scratch/render_metamodule_assets.py {slug}'")
        except Exception as e:
            errors.append(f"Failed to verify MetaModule asset synchrony: {e}")

    return errors, warnings

def main():
    parser = argparse.ArgumentParser(description="Verify codebase compliance with AGENTS.md rules.")
    parser.add_argument("--all", action="store_true", help="Scan all project files instead of just modified files.")
    parser.add_argument("files", nargs="*", help="Specific files to check.")
    args = parser.parse_args()

    target_files = []
    if args.files:
        target_files = args.files
    elif args.all:
        # Collect all src/*.cpp, active module SVGs (plus skins) from plugin.json, active panel generators, plugin.json
        for root, _, files in os.walk("src"):
            for f in files:
                if f.endswith(".cpp"):
                    target_files.append(os.path.join(root, f).replace('\\', '/'))
        if os.path.exists("plugin.json"):
            try:
                with open("plugin.json", "r", encoding="utf-8") as pj_f:
                    slugs = [m.get("slug") for m in json.load(pj_f).get("modules", []) if m.get("slug")]
                for sl in slugs:
                    for suffix in ("", "_Light", "_Dark"):
                        sp = f"res/{sl}{suffix}.svg"
                        if os.path.exists(sp):
                            target_files.append(sp)
                all_gens = glob.glob("scratch/generate_*panel*.py")
                mapped_gens = set()
                for sl in slugs:
                    exact = os.path.join("scratch", f"generate_{sl.lower()}_panel.py")
                    if os.path.exists(exact):
                        mapped_gens.add(exact.replace('\\', '/')); continue
                    snake = re.sub(r'(?<!^)(?=[A-Z])', '_', sl).lower()
                    sn_p = os.path.join("scratch", f"generate_{snake}_panel.py")
                    if os.path.exists(sn_p):
                        mapped_gens.add(sn_p.replace('\\', '/')); continue
                    for gp in all_gens:
                        t_gp = open(gp, encoding='utf-8', errors='ignore').read()
                        if f"{sl}.svg" in t_gp or f"'{sl}'" in t_gp or f'"{sl}"' in t_gp:
                            mapped_gens.add(gp.replace('\\', '/')); break
                target_files.extend(sorted(mapped_gens))
            except Exception:
                pass
        target_files.append("plugin.json")
    else:
        git_files = get_git_modified_files()
        for f in git_files:
            if f.startswith("src/") and f.endswith(".cpp"):
                target_files.append(f)
            elif f.startswith("res/") and f.endswith(".svg"):
                target_files.append(f)
            elif f.startswith("scratch/generate_") and f.endswith(".py"):
                target_files.append(f)
            elif f == "plugin.json":
                target_files.append(f)

    if not target_files:
        print("[OK] No modified C++, SVG, or configuration files to verify.")
        sys.exit(0)

    print(f"--- AGENTS.md Compliance Check ({len(target_files)} file(s)) ---")

    total_errors = 0
    total_warnings = 0

    for fpath in target_files:
        if not os.path.exists(fpath):
            continue
        
        errors = []
        warnings = []

        if fpath.endswith(".cpp"):
            errors, warnings = check_cpp_file(fpath)
        elif fpath.endswith(".svg"):
            errors, warnings = check_svg_file(fpath)
        elif fpath.startswith("scratch/generate_") and fpath.endswith(".py"):
            errors, warnings = check_generator_script(fpath)
        elif fpath.endswith("plugin.json"):
            errors, warnings = check_plugin_json(fpath)

        if errors or warnings:
            print(f"\n[FILE] {fpath}")
            for err in errors:
                print(f"  [ERROR] {err}")
                total_errors += 1
            for warn in warnings:
                print(f"  [WARN]  {warn}")
                total_warnings += 1

    # Always verify MetaModule asset and build synchrony
    mm_errors, mm_warnings = check_metamodule_synchrony()
    if mm_errors or mm_warnings:
        print("\n[METAMODULE SYNCHRONY]")
        for err in mm_errors:
            print(f"  [ERROR] {err}")
            total_errors += 1
        for warn in mm_warnings:
            print(f"  [WARN]  {warn}")
            total_warnings += 1

    print("\n-------------------------------------------------------")
    if total_errors > 0:
        print(f"[FAILED] {total_errors} error(s), {total_warnings} warning(s) found.")
        sys.exit(1)
    elif total_warnings > 0:
        print(f"[PASSED with WARNINGS] 0 errors, {total_warnings} warning(s).")
        sys.exit(0)
    else:
        print("[PASSED] All checked files strictly comply with AGENTS.md rules.")
        sys.exit(0)

if __name__ == "__main__":
    main()
