# Garmire

**Modular Acousmatic Spatialisation and Vector / Laser Suite**

- **Version:** `v2.26.0`
- **License:** Proprietary — All rights reserved (see [LICENSE](LICENSE))
- **Targets:** VCV Rack v2 (Windows `x64`, macOS `x64`/`arm64`, Linux `x64`) & 4ms MetaModule (`.mmplugin`)

---

## 1. Overview

**Garmire** is a modular audio-visual and spatial-trajectory suite built for composers and performers of **electroacoustic or acousmatic sound** and **vector synthesis, oscilloscope and laser artists**. Rather than locking surround panning or vector graphics inside monolithic desktop applications, Garmire expresses geometry and multichannel speaker trajectories as patchable Eurorack control voltages across both desktop **VCV Rack v2** and standalone **4ms MetaModule** hardware.

---

## 2. Platform & Hardware Requirements

- **Desktop Software (Minimum):**
  - VCV Rack v2 (Free or Pro) on Windows 10/11 (`x64`), macOS (`x64`/`arm64`), or Linux (`x64`).
  - OpenGL-capable GPU/driver (used by `Serqet` desktop CRT rendering).
  - Stereo audio interface / headphones for audio-reactive patching (`Ampara`, `Joy`, `Hecate`) and binaural monitoring (`Panopticon`, `Panopticon XL`).
- **Standalone Hardware (Optional):**
  - **4ms MetaModule** running compatible Garmire `.mmplugin` firmware.
- **Physical Laser / Scope Output (Optional, Advanced):**
  - DC-coupled audio interface (e.g., Expert Sleepers ES-8/ES-9) or ILDA DAC, plus an analog XY oscilloscope or certified ILDA-compatible laser projector with **physical hardware safety interlocks**.

---

## 3. Installation & Build Instructions

> **Note:** Garmire is proprietary software. Pre-built VCV Rack v2 (`.vcvplugin`) and 4ms MetaModule (`.mmplugin`) binaries are available upon request.

### Option A: Pre-Built VCV Rack v2 Plugin (`.vcvplugin`)

1. Copy the platform-appropriate `.vcvplugin` archive (e.g., `Garmire-2.26.0-<os>-<arch>.vcvplugin`) into your VCV Rack v2 user plugin folder (accessible inside Rack via **Help → Open user folder**):
   - **Windows (`x64`):** `%LOCALAPPDATA%\Rack2\plugins-win-x64\`
   - **macOS (Apple Silicon `arm64`):** `~/Library/Application Support/Rack2/plugins-mac-arm64/`
   - **macOS (Intel `x64`):** `~/Library/Application Support/Rack2/plugins-mac-x64/`
   - **Linux (`x64`):** `~/.local/share/Rack2/plugins-lin-x64/`
2. Launch VCV Rack v2; Rack extracts the archive automatically.
3. Right-click the rack canvas and filter by **Brand: Garmire**.

### Option B: 4ms MetaModule Firmware Plugin (`.mmplugin`)

1. Copy `Garmire-v2.26.0.mmplugin` onto your MetaModule microSD card.
2. Enable **Garmire** in the MetaModule plugin manager and load a `.yml` patch exported from VCV Rack v2.

### Option C: Build From Source

Build locally using the VCV Rack v2 SDK (desktop) or the 4ms MetaModule Plugin SDK and ARM cross-compiler toolchain (hardware). `Makefile` defaults `RACK_DIR`, `RACK_USER_DIR`, and `RACK_PLUGINS_DIR` to local Windows development paths, so pass `RACK_DIR` (and install path overrides, or copy the built `dist/*.vcvplugin` archive manually) for your environment.

- **VCV Rack v2 (Windows MSYS2 MinGW64):**

  ```powershell
  $env:PATH = "C:\msys64\mingw64\bin;C:\msys64\usr\bin;$env:PATH"
  make RACK_DIR=/path/to/Rack-SDK -j8 dist
  make RACK_DIR=/path/to/Rack-SDK RACK_USER_DIR=/path/to/Rack2/plugins-win-x64/Garmire RACK_PLUGINS_DIR=/path/to/Rack2/plugins-win-x64 install
  ```

- **VCV Rack v2 (macOS / Linux):**

  ```bash
  make RACK_DIR=/path/to/Rack-SDK -j8 dist
  # Copy dist/Garmire-2.26.0-<os>-<arch>.vcvplugin into your Rack2 plugins folder
  ```

- **4ms MetaModule (CMake + Ninja):**

  ```bash
  cmake -B metamodule/build -S metamodule -G Ninja -DMETAMODULE_SDK_DIR=/path/to/metamodule-plugin-sdk
  cmake --build metamodule/build
  # Produces metamodule/output/Garmire-v2.26.0.mmplugin
  ```

  *(You can also set `METAMODULE_SDK_DIR` as an environment variable.)*

- **Contributor Verification:**

  For development and panel compliance checks, run `python scratch/verify_compliance.py`.

---

## 4. Important Controls & Conventions

- **4-Zone Panel Layout:** Every module follows a consistent top-to-bottom hierarchy:
  - **Title**
  - **Primary Knobs**
  - **Bipolar CV Attenuverters**
  - **I/O Jacks**
- **Standard Timebase (`Freq` / `Range` / `Fine`):** Generators share a 3-state `RANGE` button with color-coded LED:
  - **Yellow** (`Very Slow`: `600 s – 0.1 s`)
  - **Orange** (`LFO`: `0.01 – 200 Hz`)
  - **Purple/Magenta** (`VCO`: `150 Hz – 2 kHz`)
- **Normalized `X → Y` CV:** On dual X/Y transform modules, patching CV into `X` automatically normalizes to `Y` unless `Y` CV is patched independently.
- **Right-Click Context Menus:**
  - **Skin:** `Medium (Default)`, `Light`, and `Dark` (persisted in patch JSON).
  - **Voltage Range (`Generate` modules):** `0 to 1V`, `±1V`, `0 to 5V`, `±5V` (default), `0 to 10V`, `±10V`.

---

## 5. Known Limitations & Safety Disclosures

1. **Software Interlock Is Not a Hardware Interlock:** The `Salus` module simulates galvanometer slew, 2nd-order inertia, stationary dwell cutoff, thermal coil throttling, and E-STOP blackout in DSP. It **never** replaces certified physical Class 3B/4 laser scan-fail electronics, keyswitches, or hardware E-stops.
2. **DC-Coupled Audio Hazard:** XY vector outputs contain DC offsets and high-frequency steps. Never patch raw `X`/`Y` signals directly to headphones or studio monitors without attenuation/AC-coupling.
3. **MetaModule Hardware Adaptations:** Under `#ifdef METAMODULE`, `Serqet` replaces its 16,384-sample OpenGL CRT framebuffer with a 128-sample NanoVG vector scope and maps its crossfade slider to a standard knob; `Silvia` and `ILDA` use `async_filebrowser.hh` instead of desktop `osdialog`.

---

## 6. Focused Module Directory

*(The repository includes 80 modules in total; the 50 modules below form the core spatialisation, vector, and laser suite.)*

### Generate (16 Modules)

Autonomous vector, audio-reactive, acousmatic, and RGB color sources.

| Module | Description |
| :--- | :--- |
| **Ampara** | Audio-reactive polygon oscilloscope / visualizer |
| **Annette** | 16-figure acousmatic spatial trajectory generator based on Annette Vande Gorne's *Figures d'espace* |
| **Circe** | Geometric circle, ellipse, and crescent generator |
| **Daisy** | Rhodonea rose curve and Limaçon generator |
| **Eris** | 18-model stochastic drift and chaotic strange attractor generator |
| **Georgia** | 3D rotating wireframe vector synthesizer and oscilloscope displacement engine |
| **Gráinne** | Cyclic 3-stop RGB gradient generator |
| **HSV / HSL to RGB** | CV-controllable color space generator |
| **ILDA** | ILDA (`.ild` Formats 0/1/2/4/5) and multi-channel WAV (up to 8 ch) laser frame/audio player |
| **Lain** | Cyclic 3-segment RGB line generator |
| **Lisa** | Lissajous curve and harmonic generator |
| **Maude** | Subharmonic ring modulator and folding orbital rosette generator |
| **Octavia** | Octature polyphase oscillator |
| **Polly** | Polygon vector synthesizer and geometric oscillator |
| **Randi** | Stochastic voltage generator |
| **Silvia** | SVG-to-XY vector trajectory generator |

### Transform (12 Modules)

Dual X/Y geometric warpers, effects and sound-to-image processors.

| Module | Description |
| :--- | :--- |
| **Ants** | Dashed line and marching ants blanking generator |
| **Bleed** | Cross-channel X/Y mix and crosstalk |
| **Copycat** | Multi-pass vector duplicator |
| **Joy** | 2D ridgeline trajectory and waterfall vector synthesizer |
| **Petals** | X/Y rotational vector unfold petal multiplier |
| **Position (X/Y)** | X/Y position offset |
| **Rotate (X/Y)** | X/Y 2D rotation |
| **Scale (X/Y)** | X/Y scaling |
| **Shear (X/Y)** | X/Y 2D affine shearing |
| **Smooth (X/Y)** | X/Y smoother and inertia filter |
| **Spin (X/Y)** | X/Y dual-axis spin transformer |
| **Steps (X/Y)** | X/Y step quantizer and resolution reducer |

### Utility (15 Modules)

Signal routers, 6-channel XYRGBI buses, surround spatializers, oscilloscope monitoring, laser recording, and end-of-chain safety.

| Module | Description |
| :--- | :--- |
| **Andxy** | Dual X/Y boolean AND / NAND router |
| **Chop XL** | 6-channel alternating segment multiplexer |
| **Hecate** | 3-band envelope follower and audio crossover CV generator |
| **ILDACord** | ILDA (`.ild`) vector and frame recorder |
| **Orxy** | Dual X/Y boolean OR / NOR router |
| **Panopticon** | Acoustic surround speaker field visualizer |
| **Panopticon XL** | 16-channel equal-power surround spatializer and field visualizer |
| **Rescale** | Precision voltage scaler, normalizer, and converter |
| **RGB/I/VCA** | RGB+Z/intensity VCA |
| **Salus** | End-of-chain laser galvanometer safety interlock, scan-fail protector, and KPPS slew limiter |
| **Serqet** | Dual-input oscilloscope monitor and crossfader |
| **Swap XL** | 2x2 crosspoint swap matrix |
| **Switch (X/Y)** | Dual X/Y A/B switch |
| **Switch XL** | Dual XYRGBI A/B switch |
| **Xorxy** | Dual X/Y boolean XOR / XNOR router |

### Control (7 Modules)

Multi-timescale envelopes, crossfade matrices, wavetable preset morphing, surround controllers, and reference voltages.

| Module | Description |
| :--- | :--- |
| **Aion** | Timed event and function generator - minutes/seconds |
| **Aiona** | Timed event and function generator - hours/minutes |
| **Aionidion** | Timed event and function generator - seconds/milliseconds |
| **Matrix 3x3** | 2D crossfade scanner |
| **Panopia** | Surround panner controller |
| **Reverie** | 16-slot multitrack wavetable preset recorder and morphing performance controller |
| **Tripotica** | Triple reference voltage knobs |
