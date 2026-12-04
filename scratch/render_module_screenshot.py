#!/usr/bin/env python3
"""
Render composite module screenshots (faceplate SVG + custom VCV Rack hardware components)
at uniform px/mm resolution for visual QA and before/after comparison.

Usage:
  python scratch/render_module_screenshot.py --out-dir scratch/audit_comparison/before --all
  python scratch/render_module_screenshot.py --out-dir scratch/audit_comparison/after HsvRgb Octavia
"""

import argparse
import glob
import io
import json
import math
import os
import re
from pathlib import Path

from PIL import Image, ImageDraw

msys_bin = r"C:\msys64\mingw64\bin"
if os.path.exists(msys_bin):
    os.environ["PATH"] = msys_bin + os.path.pathsep + os.environ.get("PATH", "")
    if hasattr(os, "add_dll_directory"):
        try:
            os.add_dll_directory(msys_bin)
        except Exception:
            pass

import cairosvg

ROOT = Path(r"G:\dupe\work\garmire")
PX_PER_MM_SVG = 75.0 / 25.4  # VCV Rack SVG px units (75 DPI)
DEFAULT_SCALE = 6.0          # Output resolution: 6.0 px/mm (771 px tall for 128.5 mm panel)


def parse_svg_mm_size(svg_path: Path):
    txt = svg_path.read_text(encoding="utf-8", errors="ignore")
    m_vb = re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', txt)
    if m_vb:
        w, h = float(m_vb.group(1)), float(m_vb.group(2))
        m_unit = re.search(r'width="[\d.]+([a-z%]+)"', txt)
        unit = m_unit.group(1) if m_unit else "mm"
        if unit == "px" or unit == "":
            return w / PX_PER_MM_SVG, h / PX_PER_MM_SVG
        return w, h
    return 10.0, 10.0


def render_component_png(svg_path: Path, px_per_mm: float, scale_factor: float = 1.0) -> Image.Image:
    w_mm, h_mm = parse_svg_mm_size(svg_path)
    out_w = max(2, int(round(w_mm * scale_factor * px_per_mm)))
    out_h = max(2, int(round(h_mm * scale_factor * px_per_mm)))
    png_bytes = cairosvg.svg2png(url=str(svg_path), output_width=out_w, output_height=out_h)
    return Image.open(io.BytesIO(png_bytes)).convert("RGBA")


class ComponentSpriteCache:
    def __init__(self, px_per_mm: float):
        self.px_per_mm = px_per_mm
        res = ROOT / "res"
        self.knob_bg = render_component_png(res / "knob_bg.svg", px_per_mm)
        self.knob_fg = render_component_png(res / "knob.svg", px_per_mm)
        self.knob = Image.alpha_composite(self.knob_bg, self.knob_fg)

        self.trim_bg = render_component_png(res / "tinyknob_bg.svg", px_per_mm)
        self.trim_fg = render_component_png(res / "tinyknob.svg", px_per_mm)
        self.trimpot = Image.alpha_composite(self.trim_bg, self.trim_fg)

        self.port = render_component_png(res / "3_5mm_jacks.svg", px_per_mm)
        self.button = render_component_png(res / "button_gray_0.svg", px_per_mm)
        self.serqet_button = render_component_png(res / "button_round_4mm_0.svg", px_per_mm)
        self.switch2 = render_component_png(res / "switch_2_0.svg", px_per_mm)
        self.small_switch2 = render_component_png(res / "switch_2_0.svg", px_per_mm, 0.5)
        self.switch3 = render_component_png(res / "switch_3_0.svg", px_per_mm)
        self.small_switch3 = render_component_png(res / "switch_3_0.svg", px_per_mm, 0.5)
        self.fader = render_component_png(res / "crossfader.svg", px_per_mm)


def map_slugs_to_cpp(slugs):
    cpp_files = list((ROOT / "src").glob("*.cpp"))
    mapping = {}
    for slug in slugs:
        for p in cpp_files:
            if p.stem.lower() in (slug.lower(), f"{slug.lower()}module"):
                mapping[slug] = p
                break
        if slug not in mapping:
            for p in cpp_files:
                txt = p.read_text(encoding="utf-8", errors="ignore")
                if re.search(rf'createModel\s*<[^>]+>\s*\(\s*"{re.escape(slug)}"\s*\)', txt):
                    mapping[slug] = p
                    break
    return mapping


def _split_top_level_args(s: str):
    args = []
    cur = []
    depth = 0
    for ch in s:
        if ch in "([{":
            depth += 1
            cur.append(ch)
        elif ch in ")]}":
            depth = max(0, depth - 1)
            cur.append(ch)
        elif ch == "," and depth == 0:
            args.append("".join(cur).strip())
            cur = []
        else:
            cur.append(ch)
    if cur:
        args.append("".join(cur).strip())
    return args


def _strip_comments(code: str) -> str:
    code = re.sub(r"//[^\n]*", "", code)
    code = re.sub(r"/\*.*?\*/", "", code, flags=re.S)
    return code


def _eval_num_expr(expr: str, env: dict):
    e = expr.strip()
    e = re.sub(r"(?<=\d)f\b", "", e)
    e = re.sub(r"(?<=\.)f\b", "", e)
    # Replace C++ ternary `cond ? a : b` if simple
    m_tern = re.match(r"^\(?\s*([^?]+?)\s*\?\s*([^:]+?)\s*:\s*([^)]+)\)?$", e)
    if m_tern:
        try:
            cond_v = eval(m_tern.group(1), {"__builtins__": {}}, env)
            return float(_eval_num_expr(m_tern.group(2) if cond_v else m_tern.group(3), env))
        except Exception:
            pass
    # Replace array indexing foo[idx] using env
    def repl_idx(m):
        arr_name = m.group(1)
        idx_expr = m.group(2)
        if arr_name in env and isinstance(env[arr_name], (list, tuple)):
            try:
                idx = int(eval(idx_expr, {"__builtins__": {}}, env))
                return repr(env[arr_name][idx])
            except Exception:
                return m.group(0)
        return m.group(0)

    for _ in range(3):
        e = re.sub(r"\b([A-Za-z_]\w*)\s*\[([^\]]+)\]", repl_idx, e)
    try:
        val = eval(e, {"__builtins__": {}, "math": math}, env)
        return float(val)
    except Exception:
        return None


def _find_widget_ctor_block(txt: str, slug: str):
    # Locate the Widget constructor for this slug (handles multi-module BitModules.cpp too)
    m_model = re.search(
        rf'createModel\s*<\s*([A-Za-z0-9_:<>,\s]+)\s*,\s*([A-Za-z0-9_:<>,\s]+)\s*>\s*\(\s*"{re.escape(slug)}"\s*\)',
        txt,
    )
    widget_cls = None
    if m_model:
        widget_cls = m_model.group(2).strip()
        # Handle template BitModuleWidget<BitGrayBin>
        if "<" in widget_cls:
            base_cls = widget_cls.split("<")[0].strip()
            t_arg = widget_cls.split("<")[1].rstrip(">").strip()
        else:
            base_cls = widget_cls
            t_arg = None
    else:
        base_cls = f"{slug}Widget"
        t_arg = None

    # Find constructor `base_cls(...)`
    m_ctor = re.search(rf'\b{re.escape(base_cls)}\s*\([^)]*\)\s*\{{', txt)
    if not m_ctor:
        return txt, t_arg
    start = m_ctor.end()
    depth = 1
    i = start
    while i < len(txt) and depth > 0:
        if txt[i] == "{":
            depth += 1
        elif txt[i] == "}":
            depth -= 1
        i += 1
    return txt[start:i - 1], t_arg


def _extract_vec_xy(stmt: str, env: dict):
    # Look for mm2px(Vec(x, y)) or mm2px(math::Vec(x, y))
    m = re.search(r"mm2px\s*\(\s*(?:math::)?Vec\s*\(([^;]+)\)\s*\)", stmt)
    if not m:
        return None
    # Grab balanced parens inside Vec(...)
    idx = stmt.find("Vec(") + 4
    depth = 1
    j = idx
    while j < len(stmt) and depth > 0:
        if stmt[j] == "(":
            depth += 1
        elif stmt[j] == ")":
            depth -= 1
        j += 1
    inner = stmt[idx:j - 1]
    parts = _split_top_level_args(inner)
    if len(parts) != 2:
        return None
    xv = _eval_num_expr(parts[0], env)
    yv = _eval_num_expr(parts[1], env)
    if xv is None or yv is None:
        return None
    return xv, yv


def _extract_widget_type(stmt: str):
    m = re.search(r"create(?:Param|Input|Output|Light|Widget)(?:Centered)?\s*<\s*([^>]+?)\s*>", stmt)
    if m:
        return m.group(1).strip()
    m2 = re.search(r"new\s+([A-Za-z_]\w*(?:<[^>]+>)?)", stmt)
    if m2:
        return m2.group(1).strip()
    return ""


def _classify_widget(wtype: str, stmt: str):
    wl = wtype.lower()
    if "screw" in wl:
        return None
    if "serqetfader" in wl or ("fader" in wl and "bumper" not in wl):
        return "fader"
    if "smallswitch2" in wl:
        return "small_switch2"
    if "smallswitch3" in wl:
        return "small_switch3"
    if "switch2" in wl:
        return "switch2"
    if "switch3" in wl:
        return "switch3"
    if "trimpot" in wl:
        return "trimpot"
    if "port" in wl:
        return "port"
    if "lightring" in wl or "light" in wl or "led" in wl:
        if "huelightring" in wl:
            return "hue_ring"
        if "rangelightring" in wl:
            return "range_ring"
        if "freezelightring" in wl:
            return "freeze_ring"
        if "startlightring" in wl:
            return "start_ring"
        if "savelightring" in wl:
            return "save_ring"
        if "largesimplelight" in wl:
            return "large_led"
        if "mediumlight" in wl or "salus" in wl:
            return "med_led"
        return "small_led"
    if "button" in wl or "bumper" in wl:
        if "salusestopbutton" in wl:
            return "estop_button"
        if "serqetbumper" in wl:
            return "bumper_button"
        if "serqetbutton" in wl:
            return "serqet_button"
        return "button"
    if "knob" in wl:
        return "knob"
    return None


def parse_cpp_widgets(slug: str, cpp_path: Path):
    full_txt = _strip_comments(cpp_path.read_text(encoding="utf-8", errors="ignore"))
    # Strip #ifdef METAMODULE ... #else ... #endif -> keep non-METAMODULE branch!
    # Wait: pattern is usually #ifndef METAMODULE ... #else ... #endif
    def _keep_rack_branch(m):
        body = m.group(0)
        parts = re.split(r"#\s*else\b", body, maxsplit=1)
        return parts[0] if len(parts) > 1 else body

    ctor_txt, t_arg = _find_widget_ctor_block(full_txt, slug)
    # Remove any #else ... #endif inside #ifndef METAMODULE
    ctor_txt = re.sub(r"#\s*ifndef\s+METAMODULE\b(.*?)#\s*endif", _keep_rack_branch, ctor_txt, flags=re.S)

    # Extract custom display sizes from structs in full_txt (mm2px(Vec(w, h)) inside constructor)
    display_sizes = {}
    for m_disp in re.finditer(r"struct\s+([A-Za-z_]\w*(?:Display|Screen|Preview|Swatch|CrtWidget|CountdownWidget)\w*)\s*:[^{]*\{", full_txt):
        dname = m_disp.group(1)
        dstart = m_disp.end()
        # look within next 25 lines
        chunk = full_txt[dstart:dstart + 900]
        m_sz = re.search(r"box\.size\s*=\s*mm2px\s*\(\s*(?:math::)?Vec\s*\(([^,]+),\s*([^)]+)\)\s*\)", chunk)
        if m_sz:
            wv = _eval_num_expr(m_sz.group(1), {})
            hv = _eval_num_expr(m_sz.group(2), {})
            if wv and hv:
                display_sizes[dname] = (wv, hv)

    env = {"PANEL_WIDTH": 30.48}
    # Add template arg constants for BitModules.cpp if present
    if t_arg:
        m_hp = re.search(rf"struct\s+{re.escape(t_arg)}\b[^{{]*\{{(.*?)\n\}};", full_txt, flags=re.S)
        if m_hp:
            for km in re.finditer(r"static\s+constexpr\s+(?:float|int)\s+(\w+)\s*=\s*([^;]+);", m_hp.group(1)):
                v = _eval_num_expr(km.group(2), env)
                if v is not None:
                    env[km.group(1)] = v

    widgets = []

    def process_block(block_txt: str, local_env: dict):
        # Scan statements & for-loops sequentially while tracking simple assignments and display placements
        i = 0
        n = len(block_txt)
        while i < n:
            # Skip whitespace & preprocessor lines
            if block_txt[i].isspace():
                i += 1
                continue
            if block_txt[i] == "#":
                nl = block_txt.find("\n", i)
                i = n if nl < 0 else nl + 1
                continue

            # Check for `for (...) { ... }`
            m_for = re.match(
                r"for\s*\(\s*(?:int|size_t)\s+(\w+)\s*=\s*([^;]+);\s*\w+\s*<\s*([^;]+);\s*(?:\+\+\w+|\w+\+\+|\w+\s*\+=\s*1)\s*\)\s*\{",
                block_txt[i:],
            )
            if m_for:
                var = m_for.group(1)
                vstart = _eval_num_expr(m_for.group(2), local_env)
                vend = _eval_num_expr(m_for.group(3), local_env)
                bstart = i + m_for.end()
                depth = 1
                j = bstart
                while j < n and depth > 0:
                    if block_txt[j] == "{":
                        depth += 1
                    elif block_txt[j] == "}":
                        depth -= 1
                    j += 1
                body = block_txt[bstart:j - 1]
                if vstart is not None and vend is not None and 0 <= int(vend) - int(vstart) <= 64:
                    sub_env = dict(local_env)
                    for k_val in range(int(vstart), int(vend)):
                        sub_env[var] = k_val
                        process_block(body, sub_env)
                i = j
                continue

            # Read up to next `;` (keeping brace depth if struct/if/etc.)
            j = i
            pdepth = 0
            bdepth = 0
            while j < n:
                ch = block_txt[j]
                if ch == "(":
                    pdepth += 1
                elif ch == ")":
                    pdepth = max(0, pdepth - 1)
                elif ch == "{":
                    bdepth += 1
                elif ch == "}":
                    if bdepth == 0:
                        j += 1
                        break
                    bdepth -= 1
                elif ch == ";" and pdepth == 0 and bdepth == 0:
                    j += 1
                    break
                j += 1
            stmt = block_txt[i:j].strip()
            i = j

            if not stmt:
                continue

            # If statement contains braces (e.g. `if (...) { ... }`), still check assignments & widgets inside sequentially
            # 1) Array declaration: float arr[N] = { ... }; or static const float arr[] = { ... };
            m_arr = re.match(
                r"(?:static\s+)?(?:const(?:expr)?\s+)?(?:float|double|int)\s+(\w+)\s*\[\s*\d*\s*\]\s*=\s*\{([^}]+)\}\s*;$",
                stmt,
                flags=re.S,
            )
            if m_arr:
                vals = []
                for item in _split_top_level_args(m_arr.group(2)):
                    v = _eval_num_expr(item, local_env)
                    vals.append(v if v is not None else 0.0)
                local_env[m_arr.group(1)] = vals
                continue

            # Array declaration without initializer: float jackRows[8];
            m_arr_decl = re.match(r"(?:float|double|int)\s+(\w+)\s*\[(\d+)\]\s*;$", stmt)
            if m_arr_decl:
                local_env[m_arr_decl.group(1)] = [0.0] * int(m_arr_decl.group(2))
                continue

            # Array element assignment: jackRows[i] = ...;
            m_arr_set = re.match(r"(\w+)\s*\[([^\]]+)\]\s*=\s*([^;]+);$", stmt)
            if m_arr_set and m_arr_set.group(1) in local_env:
                idx = _eval_num_expr(m_arr_set.group(2), local_env)
                val = _eval_num_expr(m_arr_set.group(3), local_env)
                if idx is not None and val is not None and 0 <= int(idx) < len(local_env[m_arr_set.group(1)]):
                    local_env[m_arr_set.group(1)][int(idx)] = val
                continue

            # Scalar assignment: [static] [const/constexpr] float/double/int name = expr;
            m_var = re.match(
                r"(?:static\s+)?(?:const(?:expr)?\s+)?(?:(?:float|double|int)\s+)?(\w+)\s*=\s*([^;]+);$",
                stmt,
            )
            if m_var and "addParam" not in stmt and "addInput" not in stmt and "addOutput" not in stmt and "addChild" not in stmt and "->" not in stmt:
                val = _eval_num_expr(m_var.group(2), local_env)
                if val is not None:
                    local_env[m_var.group(1)] = val
                continue

            # Track `auto* disp = new FooDisplay(...);` and `disp->box.pos = ...`
            m_new_var = re.search(r"(?:auto\s*\*|[A-Za-z_]\w*\s*\*)\s*(\w+)\s*=\s*new\s+([A-Za-z_]\w*)", stmt)
            if m_new_var:
                local_env[f"__type_{m_new_var.group(1)}"] = m_new_var.group(2)
            m_box_pos = re.search(r"(\w+)->box\.pos\s*=\s*(.+?);", stmt)
            if m_box_pos:
                vname = m_box_pos.group(1)
                xy = _extract_vec_xy(m_box_pos.group(2), local_env)
                if xy:
                    # Wait: check for `Vec(x, y).minus(...)` (centered!)
                    is_centered = ".minus(" in m_box_pos.group(2)
                    dtype = local_env.get(f"__type_{vname}", "")
                    if "huering" in dtype.lower():
                        # centered hue ring
                        widgets.append(("hue_ring", xy[0], xy[1], None))
                    elif "led" in dtype.lower() or "salus" in dtype.lower():
                        widgets.append(("med_led", xy[0], xy[1], None))
                    elif dtype in display_sizes or any(k in dtype.lower() for k in ["display", "preview", "swatch", "crt"]):
                        w_mm, h_mm = display_sizes.get(dtype, (30.0, 15.0))
                        # Check optional display->box.size = mm2px(Vec(...)) earlier/later by scanning block
                        cx = xy[0] if is_centered else xy[0] + w_mm * 0.5
                        cy = xy[1] if is_centered else xy[1] + h_mm * 0.5
                        widgets.append(("display", cx, cy, (dtype, xy[0], xy[1], w_mm, h_mm)))
                continue

            # Direct addParam / addInput / addOutput / addChild
            if any(k in stmt for k in ["addParam(", "addInput(", "addOutput(", "addChild("]):
                wtype = _extract_widget_type(stmt)
                kind = _classify_widget(wtype, stmt)
                xy = _extract_vec_xy(stmt, local_env)
                if kind and xy:
                    extra = None
                    if kind == "bumper_button":
                        extra = stmt
                    widgets.append((kind, xy[0], xy[1], (wtype, stmt)))

    process_block(ctor_txt, env)
    return widgets


def draw_ring(draw: ImageDraw.ImageDraw, cx: float, cy: float, r_mm: float, stroke_mm: float, color, px_per_mm: float):
    r_px = r_mm * px_per_mm
    st_px = max(1, int(round(stroke_mm * px_per_mm)))
    bbox = [cx - r_px, cy - r_px, cx + r_px, cy + r_px]
    draw.ellipse(bbox, outline=color, width=st_px)


def draw_led(draw: ImageDraw.ImageDraw, cx: float, cy: float, r_mm: float, fill, px_per_mm: float):
    r_px = r_mm * px_per_mm
    draw.ellipse([cx - r_px, cy - r_px, cx + r_px, cy + r_px], fill=(35, 35, 38, 255), outline=(18, 18, 20, 255), width=max(1, int(0.2 * px_per_mm)))
    ir = max(1.0, r_px * 0.72)
    draw.ellipse([cx - ir, cy - ir, cx + ir, cy + ir], fill=fill)


def draw_display_overlay(canvas: Image.Image, dtype: str, x_mm: float, y_mm: float, w_mm: float, h_mm: float, px_per_mm: float):
    draw = ImageDraw.Draw(canvas, "RGBA")
    x0 = x_mm * px_per_mm
    y0 = y_mm * px_per_mm
    x1 = (x_mm + w_mm) * px_per_mm
    y1 = (y_mm + h_mm) * px_per_mm
    rad = max(2.0, 1.0 * px_per_mm)
    dl = dtype.lower()

    if "beatrice" in dl:
        draw.rounded_rectangle([x0, y0, x1, y1], radius=rad, fill=(16, 20, 18, 240), outline=(44, 53, 48, 255), width=max(1, int(0.3 * px_per_mm)))
        # Faint 120.00 readout bars
        mid_y = (y0 + y1) * 0.5
        mid_x = (x0 + x1) * 0.5
        col = (56, 248, 112, 220)
        dw, dh = 2.6 * px_per_mm, 4.4 * px_per_mm
        pitch = 3.4 * px_per_mm
        sx = mid_x - 2.3 * pitch
        for k in range(5):
            bx = sx + k * pitch + (1.2 * px_per_mm if k >= 3 else 0)
            draw.rounded_rectangle([bx, mid_y - dh * 0.5, bx + dw, mid_y + dh * 0.5], radius=1, outline=col, width=max(1, int(0.45 * px_per_mm)))
    elif "hecate" in dl:
        draw.rounded_rectangle([x0, y0, x1, y1], radius=rad, fill=(18, 18, 24, 245), outline=(60, 62, 72, 255), width=max(1, int(0.3 * px_per_mm)))
        mid_y = (y0 + y1) * 0.5
        # Full-height 3-band tint preview aligned with default 1/3 divisions
        w_tot = x1 - x0
        for b, col in enumerate([(165, 80, 240, 80), (26, 195, 165, 80), (255, 170, 25, 80)]):
            bx0 = x0 + b * (w_tot / 3.0) + (1 if b > 0 else 2)
            bx1 = x0 + (b + 1) * (w_tot / 3.0) - (1 if b < 2 else 2)
            draw.rectangle([bx0, y0 + 2, bx1, y1 - 2], fill=col)
        for div_x in (x0 + w_tot / 3.0, x0 + 2.0 * w_tot / 3.0):
            draw.line([div_x, y0 + 2, div_x, y1 - 2], fill=(236, 240, 241, 200), width=1)
        draw.line([x0 + 3, mid_y, x1 - 3, mid_y], fill=(120, 125, 140, 160), width=1)
    elif "ildacord" in dl or "ilda" in dl:
        draw.rounded_rectangle([x0, y0, x1, y1], radius=rad, fill=(16, 16, 20, 245), outline=(58, 58, 66, 255), width=max(1, int(0.3 * px_per_mm)))
        cx = (x0 + x1) * 0.5
        cy = (y0 + y1) * 0.5
        rr = min(x1 - x0, y1 - y0) * 0.34
        draw.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=(64, 176, 166, 200), width=max(1, int(0.4 * px_per_mm)))
    elif "serqet" in dl:
        draw.rounded_rectangle([x0, y0, x1, y1], radius=2.0 * px_per_mm, fill=(10, 18, 12, 245), outline=(45, 58, 48, 255), width=max(1, int(0.35 * px_per_mm)))
        cx, cy = (x0 + x1) * 0.5, (y0 + y1) * 0.5
        draw.line([x0 + 4, cy, x1 - 4, cy], fill=(40, 120, 60, 120), width=1)
        draw.line([cx, y0 + 4, cx, y1 - 4], fill=(40, 120, 60, 120), width=1)
    elif "preview" in dl or "swatch" in dl:
        # Leave SVG preview visible (it's already drawn in panel SVG!)
        pass
    elif "panopticon" in dl:
        draw.rounded_rectangle([x0, y0, x1, y1], radius=rad, fill=(14, 16, 20, 240), outline=(55, 60, 70, 255), width=max(1, int(0.3 * px_per_mm)))


def composite_paste(canvas: Image.Image, sprite: Image.Image, cx_mm: float, cy_mm: float, px_per_mm: float):
    sw, sh = sprite.size
    x = int(round(cx_mm * px_per_mm - sw * 0.5))
    y = int(round(cy_mm * px_per_mm - sh * 0.5))
    canvas.alpha_composite(sprite, dest=(x, y))


def render_module(slug: str, cpp_path: Path, out_path: Path, cache: ComponentSpriteCache, px_per_mm: float):
    svg_path = ROOT / "res" / f"{slug}.svg"
    w_mm, h_mm = parse_svg_mm_size(svg_path)
    out_w = int(round(w_mm * px_per_mm))
    out_h = int(round(h_mm * px_per_mm))

    panel_png = cairosvg.svg2png(url=str(svg_path), output_width=out_w, output_height=out_h)
    canvas = Image.open(io.BytesIO(panel_png)).convert("RGBA")

    widgets = parse_cpp_widgets(slug, cpp_path)

    # Layer 1: custom displays (under widgets)
    for kind, x_mm, y_mm, extra in widgets:
        if kind == "display" and extra:
            dtype, x0, y0, w_d, h_d = extra
            draw_display_overlay(canvas, dtype, x0, y0, w_d, h_d, px_per_mm)

    draw = ImageDraw.Draw(canvas, "RGBA")
    hue_idx = 0

    # Layer 2: light rings & LEDs
    for kind, x_mm, y_mm, extra in widgets:
        cx, cy = x_mm * px_per_mm, y_mm * px_per_mm
        if kind == "range_ring":
            draw_ring(draw, cx, cy, 4.12, 1.35, (235, 165, 50, 235), px_per_mm)
        elif kind == "hue_ring":
            cols = [(230, 55, 55, 235), (50, 210, 90, 235), (55, 125, 240, 235)]
            draw_ring(draw, cx, cy, 4.12, 1.35, cols[hue_idx % 3], px_per_mm)
            hue_idx += 1
        elif kind == "freeze_ring":
            draw_ring(draw, cx, cy, 3.20, 0.85, (75, 180, 235, 220), px_per_mm)
        elif kind == "start_ring":
            draw_ring(draw, cx, cy, 3.20, 0.85, (230, 65, 65, 220), px_per_mm)
        elif kind == "save_ring":
            draw_ring(draw, cx, cy, 3.20, 0.85, (60, 200, 120, 220), px_per_mm)
        elif kind == "small_led":
            draw_led(draw, cx, cy, 1.10, (220, 55, 55, 220), px_per_mm)
        elif kind == "med_led":
            draw_led(draw, cx, cy, 1.65, (60, 215, 110, 235), px_per_mm)
        elif kind == "large_led":
            draw_led(draw, cx, cy, 2.50, (70, 220, 120, 235), px_per_mm)

    # Layer 3: physical knobs, trimpots, ports, buttons, switches, faders
    for kind, x_mm, y_mm, extra in widgets:
        if kind == "knob":
            composite_paste(canvas, cache.knob, x_mm, y_mm, px_per_mm)
        elif kind == "trimpot":
            composite_paste(canvas, cache.trimpot, x_mm, y_mm, px_per_mm)
        elif kind == "port":
            composite_paste(canvas, cache.port, x_mm, y_mm, px_per_mm)
        elif kind == "button":
            composite_paste(canvas, cache.button, x_mm, y_mm, px_per_mm)
        elif kind == "serqet_button":
            composite_paste(canvas, cache.serqet_button, x_mm, y_mm, px_per_mm)
        elif kind == "estop_button":
            # 6.5mm red/silver E-stop button
            r_px = 3.2 * px_per_mm
            cx, cy = x_mm * px_per_mm, y_mm * px_per_mm
            draw.ellipse([cx - r_px, cy - r_px, cx + r_px, cy + r_px], fill=(185, 35, 35, 255), outline=(40, 40, 40, 255), width=max(1, int(0.4 * px_per_mm)))
            ir = 2.0 * px_per_mm
            draw.ellipse([cx - ir, cy - ir, cx + ir, cy + ir], fill=(225, 55, 55, 255))
        elif kind == "bumper_button":
            half = 3.2 * px_per_mm
            cx, cy = x_mm * px_per_mm, y_mm * px_per_mm
            draw.rounded_rectangle([cx - half, cy - half, cx + half, cy + half], radius=max(2, int(0.8 * px_per_mm)), fill=(85, 85, 92, 255), outline=(35, 35, 38, 255), width=max(1, int(0.35 * px_per_mm)))
        elif kind == "switch2":
            composite_paste(canvas, cache.switch2, x_mm, y_mm, px_per_mm)
        elif kind == "small_switch2":
            composite_paste(canvas, cache.small_switch2, x_mm, y_mm, px_per_mm)
        elif kind == "switch3":
            composite_paste(canvas, cache.switch3, x_mm, y_mm, px_per_mm)
        elif kind == "small_switch3":
            composite_paste(canvas, cache.small_switch3, x_mm, y_mm, px_per_mm)
        elif kind == "fader":
            # Draw Serqet track groove then crossfader cap
            track_hw = 54.12 * px_per_mm
            cx, cy = x_mm * px_per_mm, y_mm * px_per_mm
            draw.rounded_rectangle([cx - track_hw, cy - 1.2 * px_per_mm, cx + track_hw, cy + 1.2 * px_per_mm], radius=3, fill=(28, 28, 30, 255), outline=(65, 65, 68, 255), width=1)
            composite_paste(canvas, cache.fader, x_mm, y_mm, px_per_mm)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, "PNG")
    return len(widgets)


def main():
    parser = argparse.ArgumentParser(description="Render module screenshots with components.")
    parser.add_argument("--out-dir", required=True, help="Directory for output PNGs.")
    parser.add_argument("--scale", type=float, default=DEFAULT_SCALE, help="Pixels per mm (default 6.0).")
    parser.add_argument("--all", action="store_true", help="Render all 80 modules from plugin.json.")
    parser.add_argument("slugs", nargs="*", help="Specific module slugs to render.")
    args = parser.parse_args()

    with open(ROOT / "plugin.json", encoding="utf-8") as f:
        all_slugs = [m["slug"] for m in json.load(f)["modules"]]

    target_slugs = all_slugs if args.all else args.slugs
    if not target_slugs:
        parser.error("Provide module slugs or --all")

    cpp_map = map_slugs_to_cpp(all_slugs)
    cache = ComponentSpriteCache(args.scale)
    out_dir = Path(args.out_dir)

    for slug in target_slugs:
        cpp_p = cpp_map.get(slug)
        if not cpp_p:
            print(f"[WARN] No C++ file found for {slug}")
            continue
        n_w = render_module(slug, cpp_p, out_dir / f"{slug}.png", cache, args.scale)
        print(f"Rendered {slug:16s} ({n_w:2d} widgets) -> {out_dir / f'{slug}.png'}")


if __name__ == "__main__":
    main()
