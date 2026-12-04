#!/usr/bin/env python3
"""
Build the standalone Before/After label & layout audit comparison website
at scratch/audit_comparison/index.html + manifest.json.
"""

import json
import html
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "scratch" / "audit_comparison"

MODULES = [
    # Group A: Obscured / Overlap (14)
    {
        "slug": "Octavia",
        "name": "OCTAVIA",
        "category": "Obscured / Overlap",
        "old_ver": "1.02",
        "new_ver": "1.12",
        "hp": "10 HP → 12 HP",
        "summary": "Expanded 10→12 HP with 3-column layout and 11.50 mm jack pitch so all 24 waveform/phase labels clear jacks cleanly in uniform 8 pt Regular."
    },
    {
        "slug": "Randi",
        "name": "RANDI",
        "category": "Obscured / Overlap",
        "old_ver": "1.02",
        "new_ver": "1.12",
        "hp": "10 HP → 12 HP",
        "summary": "Expanded 10→12 HP, raised divider to 26.50 mm, standardized all 24 jack labels at 8 pt Regular, and clarified SYNC IN on Row 0 Col 2."
    },
    {
        "slug": "SteppedSlew",
        "name": "STEPPED SLEW",
        "category": "Obscured / Overlap",
        "old_ver": "2.01",
        "new_ver": "2.11",
        "hp": "10 HP → 12 HP",
        "summary": "Expanded 10→12 HP, replaced clipped side UP/DOWN headers with explicit UP/DOWN TIME, SHAPE, STEPS across all knobs, trimpots, and CV jacks."
    },
    {
        "slug": "Ildacord",
        "name": "ILDACORD",
        "category": "Obscured / Overlap",
        "old_ver": "1.01",
        "new_ver": "1.11",
        "hp": "10 HP → 12 HP",
        "summary": "Expanded 10→12 HP with 42×27 mm top bezel, separating FRAMES/PPS/THRESH knobs and Zone 3 START/CLEAR/STOP/SAVE buttons cleanly."
    },
    {
        "slug": "HsvRgb",
        "name": "HSV / RGB",
        "category": "Obscured / Overlap",
        "old_ver": "2.03",
        "new_ver": "2.04",
        "summary": "Raised middle/bottom Zone 4 labels to 100.41/111.84 mm to clear port rims, nudged HSV/HSL labels, and standardized 10 pt Bold / 8 pt Regular (#222222)."
    },
    {
        "slug": "OklchRgb",
        "name": "OKLCH / RGB",
        "category": "Obscured / Overlap",
        "old_ver": "2.02",
        "new_ver": "2.03",
        "summary": "Raised middle/bottom Zone 4 jack labels to clear ports and standardized explicit 10 pt Bold / 8 pt Regular fonts and #222222 text fill."
    },
    {
        "slug": "Rgb",
        "name": "RGB",
        "category": "Obscured / Overlap",
        "old_ver": "2.02",
        "new_ver": "2.03",
        "summary": "Raised middle/bottom Zone 4 jack labels to 100.41/111.84 mm so R/G/B and X/Y labels no longer touch port hardware."
    },
    {
        "slug": "Instability",
        "name": "INSTABILITY",
        "category": "Obscured / Overlap",
        "old_ver": "2.01",
        "new_ver": "2.02",
        "summary": "Repositioned dividers (56.50 / 84.50 mm), trimpots (65.00 / 77.00 mm), and jacks (93.00 / 105.50 / 118.00 mm) to eliminate divider and rim collisions."
    },
    {
        "slug": "Trough",
        "name": "TROUGH",
        "category": "Obscured / Overlap",
        "old_ver": "2.01",
        "new_ver": "2.02",
        "summary": "Restored centered 'IN' label at 88.00 mm without overlap by lifting X/Y input labels to 84.00 mm, with standard #222222 fill."
    },
    {
        "slug": "Georgia",
        "name": "GEORGIA",
        "category": "Obscured / Overlap",
        "old_ver": "2.01",
        "new_ver": "2.02",
        "summary": "Tightened upper 3×5 knob matrix above divider 1 (50.30 mm) and unified all 15 primary controls to 10 pt Bold, clearing divider intersections."
    },
    {
        "slug": "Hecate",
        "name": "HECATE",
        "category": "Obscured / Overlap",
        "old_ver": "1.02",
        "new_ver": "1.03",
        "summary": "Compact 66×22 mm spectrum display and shifted knob/trimpot/jack rows down so LOW AMP / MID AMP / HIGH AMP clear the bezel and dividers."
    },
    {
        "slug": "Maude",
        "name": "MAUDE",
        "category": "Obscured / Overlap",
        "old_ver": "2.04",
        "new_ver": "2.05",
        "summary": "Unified all 12 primary knobs in 10 pt Bold above divider 1, removed redundant IN/OUT edge text colliding with jacks, and added SYNC IN / SYNC OUT."
    },
    {
        "slug": "RgbIVca",
        "name": "RGBI VCA",
        "category": "Obscured / Overlap",
        "old_ver": "2.01",
        "new_ver": "2.02",
        "summary": "Redistributed vertical spacing across Zones 2–4 so top R/G/B and output labels clear dividers, with 10 pt Bold controls and 8 pt Regular jacks."
    },
    {
        "slug": "Beatrice",
        "name": "BEATRICE",
        "category": "Obscured / Overlap",
        "old_ver": "1.04",
        "new_ver": "1.05",
        "summary": "Compact 7.75 mm LCD and 13.10 mm jack pitch clearing BPM/START/RESET (uniform 10 pt Bold) and divider, with 8 pt Regular triplets and note glyphs."
    },

    # Group B: Missing / Mislabeled (12)
    {
        "slug": "Bleed",
        "name": "BLEED",
        "category": "Missing / Mislabeled",
        "old_ver": "2.01",
        "new_ver": "2.11",
        "hp": "8 HP → 10 HP",
        "summary": "Expanded 8→10 HP and added explicit per-row labels for all trimpots and jacks including missing X BLD / Y BLD / X FDBK / Y FDBK & X1..Y2 OUT."
    },
    {
        "slug": "Ants",
        "name": "ANTS",
        "category": "Missing / Mislabeled",
        "old_ver": "2.01",
        "new_ver": "2.02",
        "summary": "Standardized Zone 4 on 13.00 mm pitch and replaced ambiguous centered 'CV' with explicit X IN/Y IN, COUNT/LENGTH, POS/VAR, X OUT/Y OUT labels."
    },
    {
        "slug": "Copycat",
        "name": "COPYCAT",
        "category": "Missing / Mislabeled",
        "old_ver": "2.02",
        "new_ver": "2.03",
        "summary": "Uniform 13.00 mm Zone 4 pitch replacing generic 'CV'/'OUT' with explicit COPIES, SCALE, SHIFT, ROTATE, X IN/Y IN, X OUT/Y OUT labels."
    },
    {
        "slug": "Smooth",
        "name": "SMOOTH",
        "category": "Missing / Mislabeled",
        "old_ver": "2.01",
        "new_ver": "2.02",
        "summary": "Added X/Y & SLOPE group headers to primary knobs and labeled Row 1/Row 2 trimpots as X SMOOTH / Y SMOOTH and X SLOPE / Y SLOPE."
    },
    {
        "slug": "Wiggle",
        "name": "WIGGLE",
        "category": "Missing / Mislabeled",
        "old_ver": "2.01",
        "new_ver": "2.02",
        "summary": "Fixed AMT./RATE vs DEPTH/RATE mismatch: unified knob headers (X DEPTH Y, RATE), jack DEPTH label, and stripped redundant CV from trimpots."
    },
    {
        "slug": "Petals",
        "name": "PETALS",
        "category": "Missing / Mislabeled",
        "old_ver": "2.01",
        "new_ver": "2.02",
        "summary": "Added missing Zone 3 trimpot labels (X PETALS / Y PETALS), PETALS primary group header, and clarified PETALS CV jack row."
    },
    {
        "slug": "ChopXL",
        "name": "CHOP XL",
        "category": "Missing / Mislabeled",
        "old_ver": "2.01",
        "new_ver": "2.02",
        "summary": "Added missing COUNT / LENGTH / POS / VAR labels above Zone 3 CV input jacks, unified 10 pt Bold knobs, and removed baseline_y heuristic."
    },
    {
        "slug": "Lisa",
        "name": "LISA",
        "category": "Missing / Mislabeled",
        "old_ver": "2.04",
        "new_ver": "2.05",
        "summary": "Added missing 10 pt Bold 'RANGE' button label above halo ring, unified knob/trim/jack typography, and labeled SYNC IN / SYNC OUT explicitly."
    },
    {
        "slug": "Daisy",
        "name": "DAISY",
        "category": "Missing / Mislabeled",
        "old_ver": "2.04",
        "new_ver": "2.05",
        "summary": "Added missing 10 pt Bold 'RANGE' button label above halo ring, standardized typography across Rows 1–3, and labeled SYNC IN / SYNC OUT."
    },
    {
        "slug": "Circe",
        "name": "CIRCE",
        "category": "Missing / Mislabeled",
        "old_ver": "2.04",
        "new_ver": "2.05",
        "summary": "Added missing 10 pt Bold 'RANGE' button label, removed baseline_y < 50 heuristic, and updated Row 3 Sync labels to SYNC IN / SYNC OUT."
    },
    {
        "slug": "Crissy",
        "name": "CRISSY",
        "category": "Missing / Mislabeled",
        "old_ver": "1.03",
        "new_ver": "1.04",
        "summary": "Added missing 10 pt Bold 'RANGE' button label, standardized knob vs trimpot/jack weights, and labeled SYNC IN / SYNC OUT explicitly."
    },
    {
        "slug": "Ziggy",
        "name": "ZIGGY",
        "category": "Missing / Mislabeled",
        "old_ver": "1.16",
        "new_ver": "1.17",
        "summary": "Added missing 10 pt Bold 'RANGE' button label, unified Row 1–3 knob sizing at 10 pt Bold (#222222), and updated SYNC IN / SYNC OUT labels."
    },

    # Group C: Typography & Consistency (11)
    {
        "slug": "Eunice",
        "name": "EUNICE",
        "category": "Typography & Consistency",
        "old_ver": "2.02",
        "new_ver": "2.03",
        "summary": "Removed baseline_y heuristic; made all 6 primary controls 10 pt Bold and switch positions / trimpots / jacks 8 pt Regular (#222222)."
    },
    {
        "slug": "Panopticon",
        "name": "PANOPTICON",
        "category": "Typography & Consistency",
        "old_ver": "1.11",
        "new_ver": "1.12",
        "summary": "Loaded D-DINCondensed-Bold and upgraded all 7 vertical primary knob labels to standard 10 pt Bold."
    },
    {
        "slug": "PanopticonXL",
        "name": "PANOPTICON XL",
        "category": "Typography & Consistency",
        "old_ver": "1.11",
        "new_ver": "1.12",
        "summary": "Upgraded all 7 vertical knob labels and 'OUT' column header from 8.5 pt Regular to standard 10 pt Bold cleanly inside column bounds."
    },
    {
        "slug": "Grainne",
        "name": "GRÁINNE",
        "category": "Typography & Consistency",
        "old_ver": "1.03",
        "new_ver": "1.04",
        "summary": "Renamed Range button SCALE→RANGE, normalized HUE/midpoint trimpots to 8 pt Regular, and updated Sync jacks to SYNC IN / SYNC OUT."
    },
    {
        "slug": "Lain",
        "name": "LAIN",
        "category": "Typography & Consistency",
        "old_ver": "1.03",
        "new_ver": "1.04",
        "summary": "Renamed SCALE→RANGE (10 pt Bold matching FREQ/FINE), standardized Row 2–4 trimpots at 8 pt Regular, and updated SYNC IN / SYNC OUT."
    },
    {
        "slug": "Salus",
        "name": "SALUS",
        "category": "Typography & Consistency",
        "old_ver": "1.08",
        "new_ver": "1.09",
        "summary": "Upgraded primary E-STOP button label to 10 pt Bold and changed LED indicators and jack row/column labels from Bold to 8 pt Regular."
    },
    {
        "slug": "Serqet",
        "name": "SERQET",
        "category": "Typography & Consistency",
        "old_ver": "1.64",
        "new_ver": "1.65",
        "summary": "Kept group/scope headers (CH 1, CUE MONITOR, CH 2, MAIN OUT) Bold while changing CRT trimpots and jack labels to 8 pt Regular."
    },
    {
        "slug": "Tripotica",
        "name": "TRIPOTICA",
        "category": "Typography & Consistency",
        "old_ver": "1.01",
        "new_ver": "1.02",
        "summary": "Standardized jack polarity symbols (+ / ±) to 8 pt Regular and aligned 3 HP title baseline to 8.00 mm."
    },
    {
        "slug": "SwapXL",
        "name": "SWAP XL",
        "category": "Typography & Consistency",
        "old_ver": "1.01",
        "new_ver": "1.02",
        "summary": "Promoted IN 1 / IN 2 / SW / OUT 1 / OUT 2 column headers to 10 pt Bold matching suite header standards."
    },
    {
        "slug": "Aionidion",
        "name": "AIONIDION",
        "category": "Typography & Consistency",
        "old_ver": "1.01",
        "new_ver": "1.02",
        "summary": "Scaled module title from 14 pt to full 16 pt D-DIN-Bold cleanly within 8 HP side margins."
    },
    {
        "slug": "Eris",
        "name": "ERIS",
        "category": "Typography & Consistency",
        "old_ver": "1.06",
        "new_ver": "1.07",
        "summary": "Removed baseline_y heuristic, unified 10 pt Bold primary controls vs 8 pt Regular trims/jacks (#222222), and clarified SYNC IN / SYNC OUT."
    },

    # Group D: Cleanup & Normalization (18)
    {
        "slug": "Crest",
        "name": "CREST",
        "category": "Cleanup & Normalization",
        "old_ver": "2.01",
        "new_ver": "2.02",
        "summary": "Removed redundant 'CV' from Zone 3 trimpots, harmonized AMT.→AMT on Zone 4 CV jack, and normalized #222222 text & Y=8.00 title."
    },
    {
        "slug": "Quake",
        "name": "QUAKE",
        "category": "Cleanup & Normalization",
        "old_ver": "2.01",
        "new_ver": "2.02",
        "summary": "Removed redundant 'CV' from Zone 3 trimpots, harmonized AMT.→AMT on Zone 4 CV jack, and normalized #222222 text & Y=8.00 title."
    },
    {
        "slug": "Vortex",
        "name": "VORTEX",
        "category": "Cleanup & Normalization",
        "old_ver": "2.01",
        "new_ver": "2.02",
        "summary": "Stripped redundant 'CV' from Zone 3 DEPTH/COUNT trimpot labels and normalized Medium text color (#222222) and Y=8.00 title."
    },
    {
        "slug": "Fold",
        "name": "FOLD",
        "category": "Cleanup & Normalization",
        "old_ver": "2.01",
        "new_ver": "2.02",
        "summary": "Stripped redundant 'CV' from Zone 3 X/Y trimpot labels and normalized Medium text fill (#222222) and Y=8.00 title."
    },
    {
        "slug": "Position",
        "name": "POSITION",
        "category": "Cleanup & Normalization",
        "old_ver": "2.01",
        "new_ver": "2.02",
        "summary": "Stripped redundant 'CV' from Zone 3 X/Y trimpot labels and normalized Medium text fill (#222222) and Y=8.00 title."
    },
    {
        "slug": "Rotate",
        "name": "ROTATE",
        "category": "Cleanup & Normalization",
        "old_ver": "2.01",
        "new_ver": "2.02",
        "summary": "Stripped redundant 'CV' from Zone 3 ROT/AUTO trimpot labels and normalized Medium text fill (#222222) and Y=8.00 title."
    },
    {
        "slug": "Scale",
        "name": "SCALE",
        "category": "Cleanup & Normalization",
        "old_ver": "2.01",
        "new_ver": "2.02",
        "summary": "Stripped redundant 'CV' from Zone 3 X/Y trimpot labels and normalized Medium text fill (#222222) and Y=8.00 title."
    },
    {
        "slug": "Shear",
        "name": "SHEAR",
        "category": "Cleanup & Normalization",
        "old_ver": "2.01",
        "new_ver": "2.02",
        "summary": "Stripped redundant 'CV' from Zone 3 X/Y trimpot labels and normalized Medium text fill (#222222) and Y=8.00 title."
    },
    {
        "slug": "Spin",
        "name": "SPIN",
        "category": "Cleanup & Normalization",
        "old_ver": "2.01",
        "new_ver": "2.02",
        "summary": "Stripped redundant 'CV' from Zone 3 X/Y trimpot labels and normalized Medium text fill (#222222) and Y=8.00 title."
    },
    {
        "slug": "Stretch",
        "name": "STRETCH",
        "category": "Cleanup & Normalization",
        "old_ver": "2.01",
        "new_ver": "2.02",
        "summary": "Stripped redundant 'CV' from Zone 3 X/Y trimpot labels and normalized Medium text fill (#222222) and Y=8.00 title."
    },
    {
        "slug": "Matrix3x3",
        "name": "MATRIX 3x3",
        "category": "Cleanup & Normalization",
        "old_ver": "2.01",
        "new_ver": "2.02",
        "summary": "Removed baseline_y heuristic, unified Zone 2 knobs & Zone 3 ATTENUATE/OUT headers at 10 pt Bold (#222222), and centered title at Y=8.00."
    },
    {
        "slug": "Switch",
        "name": "SWITCH",
        "category": "Cleanup & Normalization",
        "old_ver": "2.01",
        "new_ver": "2.02",
        "summary": "Removed banned baseline_y < 50 heuristic, unified all 8 jack labels at 8 pt Regular (#222222), and aligned title to Y=8.00."
    },
    {
        "slug": "Route",
        "name": "ROUTE",
        "category": "Cleanup & Normalization",
        "old_ver": "2.01",
        "new_ver": "2.02",
        "summary": "Removed banned baseline_y < 50 heuristic, unified all 8 jack labels at 8 pt Regular (#222222), and aligned title to Y=8.00."
    },
    {
        "slug": "SumMult",
        "name": "SUM / MULT",
        "category": "Cleanup & Normalization",
        "old_ver": "2.01",
        "new_ver": "2.02",
        "summary": "Removed banned baseline_y < 50 heuristic and standardized all 8 jack labels at uniform 8 pt Regular (#222222)."
    },
    {
        "slug": "SwitchXL",
        "name": "SWITCH XL",
        "category": "Cleanup & Normalization",
        "old_ver": "2.02",
        "new_ver": "2.03",
        "summary": "Removed baseline_y < 50 heuristic; set IN 1 / IN 2 / SW / OUT column headers at 10 pt Bold and X/Y/R/G/B/I row labels at uniform 8 pt Regular."
    },
    {
        "slug": "RouteXL",
        "name": "ROUTE XL",
        "category": "Cleanup & Normalization",
        "old_ver": "2.02",
        "new_ver": "2.03",
        "summary": "Removed baseline_y < 50 heuristic; set IN / SW / OUT 1 / OUT 2 column headers at 10 pt Bold and X/Y/R/G/B/I row labels at 8 pt Regular."
    },
    {
        "slug": "SumMixXL",
        "name": "SUM / MIX XL",
        "category": "Cleanup & Normalization",
        "old_ver": "2.02",
        "new_ver": "2.03",
        "summary": "Removed baseline_y < 50 heuristic; set IN 1 / IN 2 / SUM / MULT headers at 10 pt Bold and X/Y/R/G/B/I row labels at 8 pt Regular."
    },
    {
        "slug": "Rescale",
        "name": "RESCALE",
        "category": "Cleanup & Normalization",
        "old_ver": "2.01",
        "new_ver": "2.02",
        "summary": "Removed baseline_y < 50 heuristic; set IN / OUT section headers at 10 pt Bold and voltage jack labels (0-1V..±10V) at uniform 8 pt Regular."
    },
]

def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    missing = []
    for item in MODULES:
        b = OUT_DIR / "before" / f"{item['slug']}.png"
        a = OUT_DIR / "after" / f"{item['slug']}.png"
        if not b.exists():
            missing.append(str(b))
        if not a.exists():
            missing.append(str(a))
        item["before"] = f"before/{item['slug']}.png"
        item["after"] = f"after/{item['slug']}.png"

    if missing:
        raise RuntimeError(f"Missing screenshot files:\n" + "\n".join(missing))

    manifest_path = OUT_DIR / "manifest.json"
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(MODULES, f, indent=2)

    counts = {}
    for m in MODULES:
        counts[m["category"]] = counts.get(m["category"], 0) + 1

    rows_html = []
    for idx, m in enumerate(MODULES, 1):
        hp_badge = f'<span class="badge badge-hp">{html.escape(m["hp"])}</span>' if "hp" in m else ""
        ver_badge = f'<span class="badge badge-ver">v{html.escape(m["old_ver"])} → v{html.escape(m["new_ver"])}</span>'
        cat_cls = {
            "Obscured / Overlap": "cat-a",
            "Missing / Mislabeled": "cat-b",
            "Typography & Consistency": "cat-c",
            "Cleanup & Normalization": "cat-d",
        }[m["category"]]
        rows_html.append(f"""
        <article class="module-row" data-category="{html.escape(m['category'])}" data-search="{html.escape((m['name'] + ' ' + m['slug'] + ' ' + m['summary']).lower())}">
          <header class="row-head">
            <div class="row-title-wrap">
              <span class="row-idx">#{idx:02d}</span>
              <h2>{html.escape(m['name'])}</h2>
              <span class="slug">{html.escape(m['slug'])}</span>
              <span class="badge {cat_cls}">{html.escape(m['category'])}</span>
              {ver_badge}
              {hp_badge}
            </div>
            <p class="row-summary">{html.escape(m['summary'])}</p>
          </header>
          <div class="compare-grid">
            <figure class="shot-card" onclick="openModal('{html.escape(m['before'])}', '{html.escape(m['name'])} — BEFORE (v{html.escape(m['old_ver'])})')">
              <figcaption>BEFORE <span>v{html.escape(m['old_ver'])}</span></figcaption>
              <div class="img-stage"><img src="{html.escape(m['before'])}" loading="lazy" alt="{html.escape(m['name'])} before"></div>
            </figure>
            <figure class="shot-card shot-after" onclick="openModal('{html.escape(m['after'])}', '{html.escape(m['name'])} — AFTER (v{html.escape(m['new_ver'])})')">
              <figcaption>AFTER <span>v{html.escape(m['new_ver'])}</span></figcaption>
              <div class="img-stage"><img src="{html.escape(m['after'])}" loading="lazy" alt="{html.escape(m['name'])} after"></div>
            </figure>
          </div>
        </article>""")

    html_doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Garmire Panel &amp; Label Audit — Before / After Comparison</title>
  <style>
    :root {{
      --bg: #141518;
      --surface: #1d1f24;
      --surface-2: #252830;
      --border: #343844;
      --text: #eef0f4;
      --muted: #9aa2b1;
      --accent: #56b4e9;
      --a-bg: #5c2734; --a-fg: #ffd0db;
      --b-bg: #543e16; --b-fg: #ffe3a3;
      --c-bg: #1b4353; --c-fg: #b8ebff;
      --d-bg: #26422c; --d-fg: #c2f0cb;
      --hp-bg: #3e285c; --hp-fg: #e4ccff;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.45;
    }}
    .topbar {{
      position: sticky;
      top: 0;
      z-index: 20;
      background: rgba(20, 21, 24, 0.94);
      backdrop-filter: blur(8px);
      border-bottom: 1px solid var(--border);
      padding: 14px 24px;
    }}
    .topbar-inner {{
      max-width: 1480px;
      margin: 0 auto;
      display: flex;
      flex-wrap: wrap;
      gap: 12px 20px;
      align-items: center;
      justify-content: space-between;
    }}
    h1 {{
      margin: 0;
      font-size: 1.15rem;
      letter-spacing: 0.02em;
    }}
    .subtitle {{
      color: var(--muted);
      font-size: 0.85rem;
      margin-top: 2px;
    }}
    .controls {{
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      align-items: center;
    }}
    .filter-btn {{
      background: var(--surface-2);
      color: var(--text);
      border: 1px solid var(--border);
      border-radius: 6px;
      padding: 6px 11px;
      font-size: 0.82rem;
      cursor: pointer;
    }}
    .filter-btn.active {{
      background: var(--accent);
      color: #0b1116;
      border-color: var(--accent);
      font-weight: 600;
    }}
    .search-box {{
      background: var(--surface);
      color: var(--text);
      border: 1px solid var(--border);
      border-radius: 6px;
      padding: 6px 10px;
      font-size: 0.85rem;
      min-width: 220px;
    }}
    .container {{
      max-width: 1480px;
      margin: 20px auto 64px;
      padding: 0 24px;
      display: flex;
      flex-direction: column;
      gap: 20px;
    }}
    .module-row {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 16px 20px;
    }}
    .module-row.hidden {{ display: none; }}
    .row-head {{ margin-bottom: 14px; }}
    .row-title-wrap {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 8px;
      margin-bottom: 6px;
    }}
    .row-idx {{
      color: var(--muted);
      font-size: 0.8rem;
      font-family: ui-monospace, Consolas, monospace;
    }}
    .row-title-wrap h2 {{
      margin: 0;
      font-size: 1.05rem;
      letter-spacing: 0.03em;
    }}
    .slug {{
      color: var(--muted);
      font-size: 0.8rem;
      font-family: ui-monospace, Consolas, monospace;
    }}
    .badge {{
      display: inline-block;
      padding: 2px 8px;
      border-radius: 999px;
      font-size: 0.74rem;
      font-weight: 600;
    }}
    .badge-ver {{ background: #2c313d; color: #d5dbe6; font-family: ui-monospace, Consolas, monospace; }}
    .badge-hp {{ background: var(--hp-bg); color: var(--hp-fg); }}
    .cat-a {{ background: var(--a-bg); color: var(--a-fg); }}
    .cat-b {{ background: var(--b-bg); color: var(--b-fg); }}
    .cat-c {{ background: var(--c-bg); color: var(--c-fg); }}
    .cat-d {{ background: var(--d-bg); color: var(--d-fg); }}
    .row-summary {{
      margin: 0;
      color: #d6dce6;
      font-size: 0.9rem;
    }}
    .compare-grid {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 16px;
      align-items: start;
    }}
    .shot-card {{
      margin: 0;
      background: #101114;
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 10px 12px 14px;
      cursor: zoom-in;
      transition: border-color 0.15s;
    }}
    .shot-card:hover {{ border-color: var(--accent); }}
    .shot-card figcaption {{
      display: flex;
      justify-content: space-between;
      font-size: 0.75rem;
      font-weight: 700;
      letter-spacing: 0.06em;
      color: var(--muted);
      margin-bottom: 10px;
    }}
    .shot-after figcaption {{ color: #8de0b0; }}
    .img-stage {{
      display: flex;
      justify-content: center;
      align-items: center;
      min-height: 520px;
      overflow-x: auto;
    }}
    .img-stage img {{
      height: 520px;
      width: auto;
      display: block;
      image-rendering: auto;
      box-shadow: 0 6px 22px rgba(0,0,0,0.6);
    }}
    .modal {{
      display: none;
      position: fixed;
      inset: 0;
      z-index: 100;
      background: rgba(8, 9, 12, 0.92);
      flex-direction: column;
      align-items: center;
      justify-content: center;
      padding: 24px;
    }}
    .modal.open {{ display: flex; }}
    .modal-cap {{
      color: var(--text);
      font-weight: 600;
      margin-bottom: 12px;
    }}
    .modal img {{
      max-width: 95vw;
      max-height: 85vh;
      width: auto;
      height: auto;
      box-shadow: 0 12px 40px rgba(0,0,0,0.85);
    }}
    @media (max-width: 900px) {{
      .compare-grid {{ grid-template-columns: 1fr; }}
      .img-stage {{ min-height: 380px; }}
      .img-stage img {{ height: 380px; }}
    }}
  </style>
</head>
<body>
  <header class="topbar">
    <div class="topbar-inner">
      <div>
        <h1>Garmire Panel &amp; Label Audit — Before / After</h1>
        <div class="subtitle">{len(MODULES)} updated modules (composite 3U hardware renders at uniform scale height; click any image to zoom)</div>
      </div>
      <div class="controls">
        <button class="filter-btn active" onclick="setCat('ALL', this)">All ({len(MODULES)})</button>
        <button class="filter-btn" onclick="setCat('Obscured / Overlap', this)">Obscured / Overlap ({counts.get('Obscured / Overlap', 0)})</button>
        <button class="filter-btn" onclick="setCat('Missing / Mislabeled', this)">Missing / Mislabeled ({counts.get('Missing / Mislabeled', 0)})</button>
        <button class="filter-btn" onclick="setCat('Typography & Consistency', this)">Typography ({counts.get('Typography & Consistency', 0)})</button>
        <button class="filter-btn" onclick="setCat('Cleanup & Normalization', this)">Cleanup ({counts.get('Cleanup & Normalization', 0)})</button>
        <input class="search-box" id="searchBox" type="search" placeholder="Filter by name or fix..." oninput="applyFilters()">
      </div>
    </div>
  </header>

  <main class="container" id="moduleList">
    {"".join(rows_html)}
  </main>

  <div class="modal" id="zoomModal" onclick="closeModal()">
    <div class="modal-cap" id="modalCaption"></div>
    <img id="modalImg" src="" alt="Zoomed panel">
  </div>

  <script>
    let activeCat = 'ALL';
    function setCat(cat, btn) {{
      activeCat = cat;
      document.querySelectorAll('.filter-btn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      applyFilters();
    }}
    function applyFilters() {{
      const q = document.getElementById('searchBox').value.trim().toLowerCase();
      document.querySelectorAll('.module-row').forEach(row => {{
        const catOk = activeCat === 'ALL' || row.dataset.category === activeCat;
        const textOk = !q || row.dataset.search.includes(q);
        row.classList.toggle('hidden', !(catOk && textOk));
      }});
    }}
    function openModal(src, title) {{
      document.getElementById('modalImg').src = src;
      document.getElementById('modalCaption').textContent = title;
      document.getElementById('zoomModal').classList.add('open');
    }}
    function closeModal() {{
      document.getElementById('zoomModal').classList.remove('open');
    }}
    document.addEventListener('keydown', e => {{
      if (e.key === 'Escape') closeModal();
    }});
  </script>
</body>
</html>
"""

    index_path = OUT_DIR / "index.html"
    with open(index_path, "w", encoding="utf-8") as f:
        f.write(html_doc)

    print(f"Verified {len(MODULES)}/{len(MODULES)} before & after image pairs on disk.")
    print(f"Wrote {manifest_path}")
    print(f"Wrote {index_path}")

if __name__ == "__main__":
    main()
