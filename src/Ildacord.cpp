#include "plugin.hpp"
#include <algorithm>
#include <array>
#include <atomic>
#include <cctype>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

#ifndef METAMODULE
#include <osdialog.h>
#else
#include "filesystem/async_filebrowser.hh"
#endif

// ─────────────────────────────────────────────────────────────────────
//  ILDACORD — ILDA (.ild) Vector & Frame Recorder Utility (10 HP, v1.0.0)
//  Utility class module capturing real-time modular X/Y/Z/R/G/B/Blank
//  signals into pre-allocated memory frames (zero malloc/locks/I/O in
//  process()) and exporting ILDA Revision 011 (.ild) files:
//    - Capture modes: Continuous, Single-Frame (1), or Fixed N-Frame loop
//    - Controls: FRAMES limit knob, PPS capture rate, THRESH blanking
//    - Transport: START, CLEAR, STOP, SAVE buttons + Start/Sync/Stop jacks
//    - Outputs: REC OUT (+10V gate while active) & DONE (frame/end pulse)
//    - Export Formats: Auto (Format 4/5), Format 4, Format 5, Format 0/1
// ─────────────────────────────────────────────────────────────────────

#ifndef M_PI
#define M_PI 3.14159265358979323846
#endif

namespace {

inline float clampf(float v, float lo, float hi) {
	return (v < lo) ? lo : (v > hi) ? hi : v;
}

inline void writeU16BE(std::vector<uint8_t>& dst, uint16_t v) {
	dst.push_back((uint8_t)((v >> 8) & 0xff));
	dst.push_back((uint8_t)(v & 0xff));
}

inline void writeI16BE(std::vector<uint8_t>& dst, int16_t v) {
	writeU16BE(dst, (uint16_t)v);
}

static bool hasIldExtension(const std::string& p) {
	if (p.size() < 4) return false;
	std::string tail = p.substr(p.size() - 4);
	for (char& c : tail) c = (char)std::tolower((unsigned char)c);
	return tail == ".ild";
}

// ILDA Spec Revision 011 Appendix A — Suggested 64-Color Default Palette (used for Format 0/1 export)
static const uint8_t ILDA_DEFAULT_PALETTE_64[64][3] = {
	{255,   0,   0}, {255,  16,   0}, {255,  32,   0}, {255,  48,   0},
	{255,  64,   0}, {255,  80,   0}, {255,  96,   0}, {255, 112,   0},
	{255, 128,   0}, {255, 144,   0}, {255, 160,   0}, {255, 176,   0},
	{255, 192,   0}, {255, 208,   0}, {255, 224,   0}, {255, 240,   0},
	{255, 255,   0}, {224, 255,   0}, {192, 255,   0}, {160, 255,   0},
	{128, 255,   0}, { 96, 255,   0}, { 64, 255,   0}, { 32, 255,   0},
	{  0, 255,   0}, {  0, 255,  36}, {  0, 255,  73}, {  0, 255, 109},
	{  0, 255, 146}, {  0, 255, 182}, {  0, 255, 219}, {  0, 255, 255},
	{  0, 227, 255}, {  0, 198, 255}, {  0, 170, 255}, {  0, 142, 255},
	{  0, 113, 255}, {  0,  85, 255}, {  0,  56, 255}, {  0,  28, 255},
	{  0,   0, 255}, { 32,   0, 255}, { 64,   0, 255}, { 96,   0, 255},
	{128,   0, 255}, {160,   0, 255}, {192,   0, 255}, {224,   0, 255},
	{255,   0, 255}, {255,  32, 255}, {255,  64, 255}, {255,  96, 255},
	{255, 128, 255}, {255, 160, 255}, {255, 192, 255}, {255, 224, 255},
	{255, 255, 255}, {255, 224, 224}, {255, 192, 192}, {255, 160, 160},
	{255, 128, 128}, {255,  96,  96}, {255,  64,  64}, {255,  32,  32}
};

static uint8_t findNearestPaletteIndex(uint8_t r, uint8_t g, uint8_t b) {
	int bestIdx = 56; // White fallback
	int bestDist = 1 << 30;
	for (int i = 0; i < 64; ++i) {
		int dr = (int)r - (int)ILDA_DEFAULT_PALETTE_64[i][0];
		int dg = (int)g - (int)ILDA_DEFAULT_PALETTE_64[i][1];
		int db = (int)b - (int)ILDA_DEFAULT_PALETTE_64[i][2];
		int d2 = dr * dr + dg * dg + db * db;
		if (d2 < bestDist) {
			bestDist = d2;
			bestIdx = i;
		}
	}
	return (uint8_t)bestIdx;
}

} // namespace

struct Ildacord : Module {
	enum SkinTheme {
		THEME_MEDIUM = 0,
		THEME_LIGHT,
		THEME_DARK
	};
	SkinTheme skinTheme = THEME_MEDIUM;

	enum RecState {
		STATE_IDLE = 0,
		STATE_ARMED = 1,     // Waiting for next SYNC IN pulse to begin Frame 1
		STATE_RECORDING = 2
	};

	enum VoltageRange {
		RANGE_UNIPOLAR_1V = 0,
		RANGE_BIPOLAR_1V,
		RANGE_UNIPOLAR_5V,
		RANGE_BIPOLAR_5V,    // Default ±5V
		RANGE_UNIPOLAR_10V,
		RANGE_BIPOLAR_10V,
		NUM_VOLTAGE_RANGES
	};
	VoltageRange voltageRange = RANGE_BIPOLAR_5V;

	enum RgbVoltageScale {
		RGB_SCALE_1V = 0,
		RGB_SCALE_5V = 1,    // Default 0..+5V
		RGB_SCALE_10V = 2
	};
	RgbVoltageScale rgbVoltageScale = RGB_SCALE_5V;

	enum TransportMode {
		TRANSPORT_TRIGGERS = 0,  // Default: Start/Stop trigger edges control recording
		TRANSPORT_GATE_HOLD = 1  // Holding Start jack high records; falling edge stops
	};
	TransportMode transportMode = TRANSPORT_TRIGGERS;

	enum ExportFormat {
		EXPORT_AUTO = 0,     // Default: Format 4 (3D) if Z patched, else Format 5 (2D)
		EXPORT_FMT4_3D = 1,
		EXPORT_FMT5_2D = 2,
		EXPORT_FMT0_IDX3D = 3,
		EXPORT_FMT1_IDX2D = 4
	};
	ExportFormat exportFormat = EXPORT_AUTO;

	enum UnsyncedMode {
		UNSYNC_24_FPS = 0,
		UNSYNC_30_FPS = 1,
		UNSYNC_60_FPS = 2,
		UNSYNC_1024_PTS = 3
	};
	UnsyncedMode unsyncedMode = UNSYNC_24_FPS;

	enum BlankGatePolarity {
		BLANK_LOW_OFF = 0,   // Default: < 1V blanks diode, >= 1V draws
		BLANK_HIGH_OFF = 1   // >= 1V blanks diode
	};
	BlankGatePolarity blankPolarity = BLANK_LOW_OFF;

	enum ParamId {
		FRAMES_PARAM,
		PPS_PARAM,
		THRESH_PARAM,

		START_BUTTON_PARAM,
		CLEAR_BUTTON_PARAM,
		STOP_BUTTON_PARAM,
		SAVE_BUTTON_PARAM,

		PARAMS_LEN
	};

	enum InputId {
		START_INPUT,
		SYNC_INPUT,
		STOP_INPUT,

		R_INPUT,
		G_INPUT,
		B_INPUT,
		BLANK_INPUT,

		X_INPUT,
		Y_INPUT,
		Z_INPUT,

		INPUTS_LEN
	};

	enum OutputId {
		REC_GATE_OUTPUT,
		DONE_OUTPUT,

		OUTPUTS_LEN
	};

	enum LightId {
		START_LIGHT_RED,
		START_LIGHT_AMBER,
		SAVE_LIGHT_GREEN,

		LIGHTS_LEN
	};

	// Pre-allocated capture capacities (bounded real-time memory model)
#ifndef METAMODULE
	static constexpr int MAX_REC_POINTS = 1048576;
	static constexpr int MAX_REC_FRAMES = 2048;
#else
	static constexpr int MAX_REC_POINTS = 131072;
	static constexpr int MAX_REC_FRAMES = 512;
#endif
	static constexpr int LIVE_SCOPE_SIZE = 512;

	struct RecPoint {
		int16_t x = 0;
		int16_t y = 0;
		int16_t z = 0;
		uint8_t r = 0;
		uint8_t g = 0;
		uint8_t b = 0;
		uint8_t blank = 0;
	};

	struct RecFrame {
		int startIdx = 0;
		int count = 0;
	};

	// Pre-allocated buffers (resized ONCE in constructor; never reallocated during process())
	std::vector<RecPoint> recPoints;
	std::vector<RecFrame> recFrames;

	// Live oscilloscope ring for real-time preview while Idle or Recording
	std::array<RecPoint, LIVE_SCOPE_SIZE> liveRing;
	std::atomic<int> liveRingHead{0};

	// Atomic capture telemetry & cross-thread handoff
	std::atomic<int> recState{STATE_IDLE};
	std::atomic<int> committedPoints{0};
	std::atomic<int> committedFrames{0};
	std::atomic<bool> usedZInTake{false};
	std::atomic<bool> saveBusy{false};
	std::atomic<bool> saveDialogRequested{false};
	std::atomic<int> previewFrameIdx{0};
	std::atomic<bool> previewAutoPlay{true};

	// Right-click configurable behaviors (audio thread reads)
	bool waitForSyncOnStart = true;
	bool appendOnStart = false;
	bool skipDuplicatePts = false;
	bool includePaletteInIdx = true;

	// Last saved filename telemetry
	std::string lastSavedName;

	// Audio-thread internal state (no locks / no malloc)
	int currentFrameStart = 0;
	int takeFramesCount = 0;
	float sampleAccum = 0.f;
	float unsyncFrameTimer = 0.f;
	float liveRingAccum = 0.f;
	float saveFlashTimer = 0.f;
	int clearPending = 0;
	RecPoint lastCapturedPt;
	bool haveLastCaptured = false;

	dsp::BooleanTrigger startBtnTrigger;
	dsp::BooleanTrigger clearBtnTrigger;
	dsp::BooleanTrigger stopBtnTrigger;
	dsp::BooleanTrigger saveBtnTrigger;

	dsp::SchmittTrigger startInTrigger;
	dsp::SchmittTrigger syncInTrigger;
	dsp::SchmittTrigger stopInTrigger;
	bool prevStartGateHigh = false;
	dsp::PulseGenerator donePulse;

	// Custom ParamQuantity for FRAMES knob (0 = Continuous, 1 = Single Frame, 2..120 = Fixed N Frames)
	struct FramesParamQuantity : ParamQuantity {
		std::string getDisplayValueString() override {
			int v = (int)std::round(getValue());
			if (v <= 0) return "Continuous";
			if (v == 1) return "1 frame";
			return std::to_string(v) + " frames";
		}

		void setDisplayValueString(std::string s) override {
			std::string low = s;
			for (char& c : low) c = (char)std::tolower((unsigned char)c);
			if (low.find("cont") != std::string::npos || low == "inf") {
				setValue(0.f);
				return;
			}
			char* endP = nullptr;
			float fv = std::strtof(s.c_str(), &endP);
			if (endP != s.c_str()) {
				setValue(clampf(std::round(fv), 0.f, 120.f));
			}
		}
	};

	Ildacord() {
		config(PARAMS_LEN, INPUTS_LEN, OUTPUTS_LEN, LIGHTS_LEN);

		configParam<FramesParamQuantity>(FRAMES_PARAM, 0.f, 120.f, 0.f, "Capture length");
		if (paramQuantities.size() > FRAMES_PARAM) {
			paramQuantities[FRAMES_PARAM]->snapEnabled = true;
		}
		configParam(PPS_PARAM, 1000.f, 48000.f, 30000.f, "Sample rate", " pps");
		configParam(THRESH_PARAM, 0.f, 1.f, 0.05f, "Blank threshold", " V");

		configButton(START_BUTTON_PARAM, "Start recording");
		configButton(CLEAR_BUTTON_PARAM, "Clear buffer");
		configButton(STOP_BUTTON_PARAM, "Stop recording");
		configButton(SAVE_BUTTON_PARAM, "Save .ild file");

		configInput(START_INPUT, "Start");
		configInput(SYNC_INPUT, "Sync");
		configInput(STOP_INPUT, "Stop");

		configInput(R_INPUT, "Red color");
		configInput(G_INPUT, "Green color");
		configInput(B_INPUT, "Blue color");
		configInput(BLANK_INPUT, "Blanking gate");

		configInput(X_INPUT, "X coordinate");
		configInput(Y_INPUT, "Y coordinate");
		configInput(Z_INPUT, "Z coordinate");

		configOutput(REC_GATE_OUTPUT, "Recording gate");
		configOutput(DONE_OUTPUT, "Done trigger");

		// Pre-allocate once at construction for strict real-time safety in process()
		recPoints.resize(MAX_REC_POINTS);
		recFrames.resize(MAX_REC_FRAMES);
	}

	void getRangeVoltages(float& vMin, float& vMax) const {
		switch (voltageRange) {
			case RANGE_UNIPOLAR_1V:  vMin = 0.f;   vMax = 1.f;  break;
			case RANGE_BIPOLAR_1V:   vMin = -1.f;  vMax = 1.f;  break;
			case RANGE_UNIPOLAR_5V:  vMin = 0.f;   vMax = 5.f;  break;
			case RANGE_UNIPOLAR_10V: vMin = 0.f;   vMax = 10.f; break;
			case RANGE_BIPOLAR_10V:  vMin = -10.f; vMax = 10.f; break;
			case RANGE_BIPOLAR_5V:
			default:                 vMin = -5.f;  vMax = 5.f;  break;
		}
	}

	float getRgbScaleVoltage() const {
		switch (rgbVoltageScale) {
			case RGB_SCALE_1V:  return 1.f;
			case RGB_SCALE_10V: return 10.f;
			case RGB_SCALE_5V:
			default:            return 5.f;
		}
	}

	void requestClearFromUi() {
		clearPending = 1;
	}

	void finishAndSealCurrentFrame() {
		int ptsNow = committedPoints.load(std::memory_order_relaxed);
		int fCount = committedFrames.load(std::memory_order_relaxed);
		int curLen = ptsNow - currentFrameStart;

		if (curLen >= 2 && fCount < MAX_REC_FRAMES) {
			// ILDA limit is 65535 records per frame header
			if (curLen > 65535) curLen = 65535;
			recFrames[fCount].startIdx = currentFrameStart;
			recFrames[fCount].count = curLen;
			committedFrames.store(fCount + 1, std::memory_order_release);
			takeFramesCount++;
			currentFrameStart = ptsNow;
		} else if (curLen > 0) {
			// Rewind tiny 1-point stub so no empty stub frame pollutes buffer
			committedPoints.store(currentFrameStart, std::memory_order_release);
		}
		unsyncFrameTimer = 0.f;
	}

	void beginCaptureTake(bool forceImmediate) {
		if (!appendOnStart) {
			committedPoints.store(0, std::memory_order_release);
			committedFrames.store(0, std::memory_order_release);
			usedZInTake.store(false, std::memory_order_relaxed);
			previewFrameIdx.store(0, std::memory_order_relaxed);
		}
		currentFrameStart = committedPoints.load(std::memory_order_relaxed);
		takeFramesCount = 0;
		sampleAccum = 1.f; // Capture initial sample cleanly
		unsyncFrameTimer = 0.f;
		haveLastCaptured = false;

		bool syncPatched = inputs[SYNC_INPUT].isConnected();
		if (!forceImmediate && waitForSyncOnStart && syncPatched) {
			recState.store(STATE_ARMED, std::memory_order_release);
		} else {
			recState.store(STATE_RECORDING, std::memory_order_release);
		}
	}

	void stopCaptureTake() {
		int st = recState.load(std::memory_order_relaxed);
		if (st == STATE_RECORDING) {
			finishAndSealCurrentFrame();
			donePulse.trigger(1e-3f);
		}
		recState.store(STATE_IDLE, std::memory_order_release);
	}

	RecPoint sampleCurrentInputs() {
		float vMin, vMax;
		getRangeVoltages(vMin, vMax);
		float vMid = 0.5f * (vMin + vMax);
		float vHalf = std::max(1e-4f, 0.5f * (vMax - vMin));

		float xv = inputs[X_INPUT].getVoltage();
		float yv = inputs[Y_INPUT].getVoltage();
		float zv = inputs[Z_INPUT].isConnected() ? inputs[Z_INPUT].getVoltage() : vMid;

		float nx = clampf((xv - vMid) / vHalf, -1.f, 1.f);
		float ny = clampf((yv - vMid) / vHalf, -1.f, 1.f);
		float nz = clampf((zv - vMid) / vHalf, -1.f, 1.f);

		bool rConn = inputs[R_INPUT].isConnected();
		bool gConn = inputs[G_INPUT].isConnected();
		bool bConn = inputs[B_INPUT].isConnected();
		float rgbMax = getRgbScaleVoltage();

		float rn = 1.f, gn = 1.f, bn = 1.f;
		if (rConn || gConn || bConn) {
			rn = rConn ? clampf(inputs[R_INPUT].getVoltage() / rgbMax, 0.f, 1.f) : 0.f;
			gn = gConn ? clampf(inputs[G_INPUT].getVoltage() / rgbMax, 0.f, 1.f) : 0.f;
			bn = bConn ? clampf(inputs[B_INPUT].getVoltage() / rgbMax, 0.f, 1.f) : 0.f;
		}

		// Blanking checks: optional BLANK gate + luminance threshold
		bool blanked = false;
		if (inputs[BLANK_INPUT].isConnected()) {
			float bv = inputs[BLANK_INPUT].getVoltage();
			if (blankPolarity == BLANK_LOW_OFF) {
				if (bv < 1.f) blanked = true;
			} else {
				if (bv >= 1.f) blanked = true;
			}
		}

		float threshV = params[THRESH_PARAM].getValue();
		if (threshV > 0.001f && (rConn || gConn || bConn)) {
			float maxRgbV = std::max({inputs[R_INPUT].getVoltage(),
									  inputs[G_INPUT].getVoltage(),
									  inputs[B_INPUT].getVoltage()});
			if (maxRgbV < threshV) blanked = true;
		}

		RecPoint pt;
		pt.x = (int16_t)clampf(nx * 32767.f, -32768.f, 32767.f);
		pt.y = (int16_t)clampf(ny * 32767.f, -32768.f, 32767.f);
		pt.z = (int16_t)clampf(nz * 32767.f, -32768.f, 32767.f);
		pt.blank = blanked ? 1 : 0;
		if (blanked) {
			pt.r = 0;
			pt.g = 0;
			pt.b = 0;
		} else {
			pt.r = (uint8_t)clampf(rn * 255.f, 0.f, 255.f);
			pt.g = (uint8_t)clampf(gn * 255.f, 0.f, 255.f);
			pt.b = (uint8_t)clampf(bn * 255.f, 0.f, 255.f);
		}
		return pt;
	}

	void process(const ProcessArgs& args) override {
		if (saveFlashTimer > 0.f) {
			saveFlashTimer = std::max(0.f, saveFlashTimer - args.sampleTime);
		}

		// Push live incoming signal to display ring at ~12 kHz for smooth real-time monitoring
		liveRingAccum += 12000.f * args.sampleTime;
		if (liveRingAccum >= 1.f) {
			liveRingAccum -= std::floor(liveRingAccum);
			int h = liveRingHead.load(std::memory_order_relaxed);
			liveRing[h] = sampleCurrentInputs();
			liveRingHead.store((h + 1) % LIVE_SCOPE_SIZE, std::memory_order_release);
		}

		// Handle deferred Clear request safely on owning audio thread
		bool clearTrig = clearBtnTrigger.process(params[CLEAR_BUTTON_PARAM].getValue() > 0.5f);
		if (clearPending != 0 || clearTrig) {
			clearPending = 0;
			if (!saveBusy.load(std::memory_order_acquire)) {
				recState.store(STATE_IDLE, std::memory_order_release);
				committedPoints.store(0, std::memory_order_release);
				committedFrames.store(0, std::memory_order_release);
				currentFrameStart = 0;
				takeFramesCount = 0;
				usedZInTake.store(false, std::memory_order_relaxed);
				previewFrameIdx.store(0, std::memory_order_relaxed);
				haveLastCaptured = false;
			}
		}

		// Save button trigger (stops recording if needed and triggers UI file dialog)
		if (saveBtnTrigger.process(params[SAVE_BUTTON_PARAM].getValue() > 0.5f)) {
			if (recState.load(std::memory_order_relaxed) != STATE_IDLE) {
				stopCaptureTake();
			}
			if (committedFrames.load(std::memory_order_acquire) > 0) {
				saveDialogRequested.store(true, std::memory_order_release);
			}
		}

		// Transport triggers & gates
		bool startBtn = startBtnTrigger.process(params[START_BUTTON_PARAM].getValue() > 0.5f);
		bool stopBtn = stopBtnTrigger.process(params[STOP_BUTTON_PARAM].getValue() > 0.5f);
		bool stopJack = inputs[STOP_INPUT].isConnected() &&
						stopInTrigger.process(inputs[STOP_INPUT].getVoltage(), 0.1f, 2.0f);

		bool startJackEdge = false;
		bool startJackFalling = false;
		if (inputs[START_INPUT].isConnected()) {
			float sv = inputs[START_INPUT].getVoltage();
			startJackEdge = startInTrigger.process(sv, 0.1f, 2.0f);
			bool highNow = startInTrigger.isHigh();
			if (prevStartGateHigh && !highNow) {
				startJackFalling = true;
			}
			prevStartGateHigh = highNow;
		} else {
			prevStartGateHigh = false;
		}

		bool syncEdge = inputs[SYNC_INPUT].isConnected() &&
						syncInTrigger.process(inputs[SYNC_INPUT].getVoltage(), 0.1f, 2.0f);

		// Stop requests always take precedence
		if (stopBtn || stopJack || (transportMode == TRANSPORT_GATE_HOLD && startJackFalling)) {
			stopCaptureTake();
		} else if (!saveBusy.load(std::memory_order_acquire) && (startBtn || startJackEdge)) {
			bool immediate = (transportMode == TRANSPORT_GATE_HOLD && startJackEdge);
			beginCaptureTake(immediate);
		}

		int state = recState.load(std::memory_order_relaxed);
		int frameLimit = (int)std::round(params[FRAMES_PARAM].getValue());

		// Handle Armed -> Recording transition on SYNC IN pulse
		if (state == STATE_ARMED && syncEdge) {
			recState.store(STATE_RECORDING, std::memory_order_release);
			state = STATE_RECORDING;
			syncEdge = false; // This edge marks start of Frame 1, don't immediately close empty frame
			sampleAccum = 1.f;
			unsyncFrameTimer = 0.f;
		}

		// Active point capture
		if (state == STATE_RECORDING && !saveBusy.load(std::memory_order_acquire)) {
			if (inputs[Z_INPUT].isConnected()) {
				usedZInTake.store(true, std::memory_order_relaxed);
			}

			// Frame closing trigger: external SYNC IN, or fallback timer when SYNC IN unpatched
			bool closeFrameNow = false;
			if (inputs[SYNC_INPUT].isConnected()) {
				if (syncEdge) closeFrameNow = true;
			} else {
				int ptsInCur = committedPoints.load(std::memory_order_relaxed) - currentFrameStart;
				if (unsyncedMode == UNSYNC_1024_PTS) {
					if (ptsInCur >= 1024) closeFrameNow = true;
				} else {
					float fps = (unsyncedMode == UNSYNC_30_FPS) ? 30.f : (unsyncedMode == UNSYNC_60_FPS ? 60.f : 24.f);
					unsyncFrameTimer += args.sampleTime;
					if (unsyncFrameTimer >= (1.f / fps) && ptsInCur >= 2) {
						unsyncFrameTimer -= (1.f / fps);
						closeFrameNow = true;
					}
				}
			}

			if (closeFrameNow) {
				finishAndSealCurrentFrame();
				donePulse.trigger(1e-3f);
				if (frameLimit > 0 && takeFramesCount >= frameLimit) {
					recState.store(STATE_IDLE, std::memory_order_release);
					state = STATE_IDLE;
				}
			}

			// Sample at target PPS into pre-allocated recPoints buffer
			if (state == STATE_RECORDING) {
				float targetPps = clampf(params[PPS_PARAM].getValue(), 1000.f, 48000.f);
				sampleAccum += targetPps * args.sampleTime;
				while (sampleAccum >= 1.f) {
					sampleAccum -= 1.f;
					int ptsNow = committedPoints.load(std::memory_order_relaxed);
					if (ptsNow >= MAX_REC_POINTS) {
						stopCaptureTake();
						state = STATE_IDLE;
						break;
					}

					// ILDA spec allows max 65534/65535 records in a single frame
					if (ptsNow - currentFrameStart >= 65530) {
						finishAndSealCurrentFrame();
						donePulse.trigger(1e-3f);
						if (frameLimit > 0 && takeFramesCount >= frameLimit) {
							recState.store(STATE_IDLE, std::memory_order_release);
							state = STATE_IDLE;
							break;
						}
					}

					RecPoint pt = sampleCurrentInputs();
					if (skipDuplicatePts && haveLastCaptured &&
						(ptsNow - currentFrameStart) > 2 &&
						std::abs(pt.x - lastCapturedPt.x) < 12 &&
						std::abs(pt.y - lastCapturedPt.y) < 12 &&
						std::abs(pt.z - lastCapturedPt.z) < 12 &&
						pt.r == lastCapturedPt.r && pt.g == lastCapturedPt.g && pt.b == lastCapturedPt.b &&
						pt.blank == lastCapturedPt.blank) {
						continue;
					}

					recPoints[ptsNow] = pt;
					committedPoints.store(ptsNow + 1, std::memory_order_release);
					lastCapturedPt = pt;
					haveLastCaptured = true;
				}
			}
		}

		// Update transport & readiness LEDs
		lights[START_LIGHT_RED].setBrightness(state == STATE_RECORDING ? 1.f : 0.f);
		lights[START_LIGHT_AMBER].setBrightness(state == STATE_ARMED ? 1.f : 0.f);
		bool hasData = (committedFrames.load(std::memory_order_relaxed) > 0);
		float saveBright = (saveFlashTimer > 0.f) ? 1.f : (hasData ? 0.35f : 0.f);
		lights[SAVE_LIGHT_GREEN].setBrightness(saveBright);

		// Outputs
		outputs[REC_GATE_OUTPUT].setVoltage((state == STATE_RECORDING) ? 10.f : 0.f);
		outputs[DONE_OUTPUT].setVoltage(donePulse.process(args.sampleTime) ? 10.f : 0.f);
	}

	// Build ILDA Spec Rev 011 binary & write cleanly on UI thread (never called from process())
	bool exportBufferToIldFile(const std::string& rawPath) {
		if (recState.load(std::memory_order_acquire) != STATE_IDLE) {
			return false;
		}
		int nFrames = committedFrames.load(std::memory_order_acquire);
		int nPts = committedPoints.load(std::memory_order_acquire);
		if (nFrames <= 0 || nPts <= 0) return false;

		saveBusy.store(true, std::memory_order_release);

		// Resolve effective ILDA format code (0, 1, 4, or 5)
		uint8_t fmtCode = 5;
		switch (exportFormat) {
			case EXPORT_FMT4_3D:    fmtCode = 4; break;
			case EXPORT_FMT5_2D:    fmtCode = 5; break;
			case EXPORT_FMT0_IDX3D: fmtCode = 0; break;
			case EXPORT_FMT1_IDX2D: fmtCode = 1; break;
			case EXPORT_AUTO:
			default:
				fmtCode = usedZInTake.load(std::memory_order_relaxed) ? 4 : 5;
				break;
		}

		std::vector<uint8_t> bin;
		bin.reserve((size_t)nFrames * 32 + (size_t)nPts * 10 + 256);

		auto appendHeader = [&](uint8_t fmt, const char* secName8, uint16_t numRec, uint16_t secIdx, uint16_t totalFr) {
			bin.push_back('I'); bin.push_back('L'); bin.push_back('D'); bin.push_back('A');
			bin.push_back(0); bin.push_back(0); bin.push_back(0);
			bin.push_back(fmt);
			for (int i = 0; i < 8; ++i) bin.push_back((uint8_t)secName8[i]);
			const char comp[9] = "GARMIRE ";
			for (int i = 0; i < 8; ++i) bin.push_back((uint8_t)comp[i]);
			writeU16BE(bin, numRec);
			writeU16BE(bin, secIdx);
			writeU16BE(bin, totalFr);
			bin.push_back(0); // Projector 0
			bin.push_back(0); // Reserved
		};

		// Optional Format 2 color palette header for Indexed Formats 0 & 1
		if ((fmtCode == 0 || fmtCode == 1) && includePaletteInIdx) {
			appendHeader(2, "PALETTE ", 64, 0, 0);
			for (int i = 0; i < 64; ++i) {
				bin.push_back(ILDA_DEFAULT_PALETTE_64[i][0]);
				bin.push_back(ILDA_DEFAULT_PALETTE_64[i][1]);
				bin.push_back(ILDA_DEFAULT_PALETTE_64[i][2]);
			}
		}

		uint16_t totalFrU16 = (uint16_t)std::min(nFrames, 65535);
		for (int f = 0; f < nFrames; ++f) {
			const RecFrame& rf = recFrames[f];
			if (rf.count <= 0 || rf.startIdx + rf.count > (int)recPoints.size()) continue;
			uint16_t numRec = (uint16_t)std::min(rf.count, 65535);

			char name8[9];
			std::snprintf(name8, sizeof(name8), "REC%05d", (f + 1) % 100000);
			appendHeader(fmtCode, name8, numRec, (uint16_t)f, totalFrU16);

			for (int i = 0; i < (int)numRec; ++i) {
				const RecPoint& p = recPoints[rf.startIdx + i];
				uint8_t status = (uint8_t)((p.blank ? 0x40 : 0x00) | ((i + 1 == (int)numRec) ? 0x80 : 0x00));

				writeI16BE(bin, p.x);
				writeI16BE(bin, p.y);
				if (fmtCode == 0 || fmtCode == 4) {
					writeI16BE(bin, p.z);
				}
				bin.push_back(status);
				if (fmtCode == 0 || fmtCode == 1) {
					bin.push_back(findNearestPaletteIndex(p.r, p.g, p.b));
				} else {
					// Spec Rev 011 Fig 6/7 True Color byte order: Status, Blue, Green, Red
					bin.push_back(p.b);
					bin.push_back(p.g);
					bin.push_back(p.r);
				}
			}
		}

		// Final EOF section header (Number of Records = 0 per ILDA Spec §3.1 & §4.2.6)
		appendHeader(fmtCode, "EOF     ", 0, 0, totalFrU16);

		saveBusy.store(false, std::memory_order_release);

		std::string outPath = hasIldExtension(rawPath) ? rawPath : (rawPath + ".ild");
		std::FILE* fp = std::fopen(outPath.c_str(), "wb");
		if (!fp) return false;
		size_t written = std::fwrite(bin.data(), 1, bin.size(), fp);
		std::fclose(fp);
		if (written != bin.size()) return false;

		size_t slash = outPath.find_last_of("/\\");
		lastSavedName = (slash == std::string::npos) ? outPath : outPath.substr(slash + 1);
		saveFlashTimer = 1.0f;
		return true;
	}

	json_t* dataToJson() override {
		json_t* rootJ = json_object();
		json_object_set_new(rootJ, "skinTheme", json_integer((int)skinTheme));
		json_object_set_new(rootJ, "voltageRange", json_integer((int)voltageRange));
		json_object_set_new(rootJ, "rgbVoltageScale", json_integer((int)rgbVoltageScale));
		json_object_set_new(rootJ, "transportMode", json_integer((int)transportMode));
		json_object_set_new(rootJ, "exportFormat", json_integer((int)exportFormat));
		json_object_set_new(rootJ, "unsyncedMode", json_integer((int)unsyncedMode));
		json_object_set_new(rootJ, "blankPolarity", json_integer((int)blankPolarity));
		json_object_set_new(rootJ, "waitForSyncOnStart", json_boolean(waitForSyncOnStart));
		json_object_set_new(rootJ, "appendOnStart", json_boolean(appendOnStart));
		json_object_set_new(rootJ, "skipDuplicatePts", json_boolean(skipDuplicatePts));
		json_object_set_new(rootJ, "previewAutoPlay", json_boolean(previewAutoPlay.load()));
		return rootJ;
	}

	void dataFromJson(json_t* rootJ) override {
		json_t* stJ = json_object_get(rootJ, "skinTheme");
		if (stJ) skinTheme = (SkinTheme)clampf((float)json_integer_value(stJ), 0.f, 2.f);

		json_t* vrJ = json_object_get(rootJ, "voltageRange");
		if (vrJ) voltageRange = (VoltageRange)clampf((float)json_integer_value(vrJ), 0.f, (float)(NUM_VOLTAGE_RANGES - 1));

		json_t* rgbJ = json_object_get(rootJ, "rgbVoltageScale");
		if (rgbJ) rgbVoltageScale = (RgbVoltageScale)clampf((float)json_integer_value(rgbJ), 0.f, 2.f);

		json_t* tmJ = json_object_get(rootJ, "transportMode");
		if (tmJ) transportMode = (TransportMode)clampf((float)json_integer_value(tmJ), 0.f, 1.f);

		json_t* efJ = json_object_get(rootJ, "exportFormat");
		if (efJ) exportFormat = (ExportFormat)clampf((float)json_integer_value(efJ), 0.f, 4.f);

		json_t* umJ = json_object_get(rootJ, "unsyncedMode");
		if (umJ) unsyncedMode = (UnsyncedMode)clampf((float)json_integer_value(umJ), 0.f, 3.f);

		json_t* bpJ = json_object_get(rootJ, "blankPolarity");
		if (bpJ) blankPolarity = (BlankGatePolarity)clampf((float)json_integer_value(bpJ), 0.f, 1.f);

		json_t* wsJ = json_object_get(rootJ, "waitForSyncOnStart");
		if (wsJ) waitForSyncOnStart = json_boolean_value(wsJ);

		json_t* apJ = json_object_get(rootJ, "appendOnStart");
		if (apJ) appendOnStart = json_boolean_value(apJ);

		json_t* sdJ = json_object_get(rootJ, "skipDuplicatePts");
		if (sdJ) skipDuplicatePts = json_boolean_value(sdJ);

		json_t* paJ = json_object_get(rootJ, "previewAutoPlay");
		if (paJ) previewAutoPlay.store(json_boolean_value(paJ));
	}
};

// ── Custom Hardware Widgets per docs/module_design.md ──
struct IldacordPort : app::SvgPort {
	IldacordPort() { setSvg(Svg::load(asset::plugin(pluginInstance, "res/3_5mm_jacks.svg"))); }
};

struct IldacordKnob : RoundKnob {
	IldacordKnob() {
		setSvg(Svg::load(asset::plugin(pluginInstance, "res/knob.svg")));
		bg->setSvg(Svg::load(asset::plugin(pluginInstance, "res/knob_bg.svg")));
	}
};

struct IldacordButton : app::SvgSwitch {
	IldacordButton() {
		momentary = true;
		addFrame(Svg::load(asset::plugin(pluginInstance, "res/button_gray_0.svg")));
		addFrame(Svg::load(asset::plugin(pluginInstance, "res/button_gray_1.svg")));
	}
};

// ── Custom Illuminated Rings for Start (Red/Amber) & Save (Green) Buttons ──
struct IldacordStartLightRing : ModuleLightWidget {
	IldacordStartLightRing() {
		box.size = mm2px(Vec(9.0f, 9.0f));
		this->addBaseColor(nvgRGBA(0xe6, 0x3b, 0x3b, 0xff)); // Recording: Laser Red
		this->addBaseColor(nvgRGBA(0xe1, 0xbe, 0x6a, 0xff)); // Armed: Warm Gold
	}

	void drawBackground(const DrawArgs& args) override {
		Vec c = box.size.div(2.f);
		float r = mm2px(3.20f);
		float w = mm2px(0.85f);
		nvgBeginPath(args.vg);
		nvgCircle(args.vg, c.x, c.y, r);
		nvgStrokeColor(args.vg, nvgRGBA(0x22, 0x22, 0x22, 0x99));
		nvgStrokeWidth(args.vg, w);
		nvgStroke(args.vg);
	}

	void drawLight(const DrawArgs& args) override {
		if (color.a <= 0.0f) return;
		Vec c = box.size.div(2.f);
		float r = mm2px(3.20f);
		float w = mm2px(0.85f);
		nvgBeginPath(args.vg);
		nvgCircle(args.vg, c.x, c.y, r);
		nvgStrokeColor(args.vg, color);
		nvgStrokeWidth(args.vg, w);
		nvgStroke(args.vg);
	}

	void drawHalo(const DrawArgs& args) override {
		if (color.a <= 0.0f) return;
		Vec c = box.size.div(2.f);
		float r = mm2px(3.20f);
		NVGcolor haloColor = color;
		haloColor.a *= 0.20f;
		nvgBeginPath(args.vg);
		nvgCircle(args.vg, c.x, c.y, r);
		nvgStrokeColor(args.vg, haloColor);
		nvgStrokeWidth(args.vg, mm2px(1.65f));
		nvgStroke(args.vg);
	}
};

struct IldacordSaveLightRing : ModuleLightWidget {
	IldacordSaveLightRing() {
		box.size = mm2px(Vec(9.0f, 9.0f));
		this->addBaseColor(nvgRGBA(0x40, 0xb0, 0xa6, 0xff)); // Ready / Saved: Teal-Green
	}

	void drawBackground(const DrawArgs& args) override {
		Vec c = box.size.div(2.f);
		float r = mm2px(3.20f);
		float w = mm2px(0.85f);
		nvgBeginPath(args.vg);
		nvgCircle(args.vg, c.x, c.y, r);
		nvgStrokeColor(args.vg, nvgRGBA(0x22, 0x22, 0x22, 0x99));
		nvgStrokeWidth(args.vg, w);
		nvgStroke(args.vg);
	}

	void drawLight(const DrawArgs& args) override {
		if (color.a <= 0.0f) return;
		Vec c = box.size.div(2.f);
		float r = mm2px(3.20f);
		float w = mm2px(0.85f);
		nvgBeginPath(args.vg);
		nvgCircle(args.vg, c.x, c.y, r);
		nvgStrokeColor(args.vg, color);
		nvgStrokeWidth(args.vg, w);
		nvgStroke(args.vg);
	}

	void drawHalo(const DrawArgs& args) override {
		if (color.a <= 0.0f) return;
		Vec c = box.size.div(2.f);
		float r = mm2px(3.20f);
		NVGcolor haloColor = color;
		haloColor.a *= 0.20f;
		nvgBeginPath(args.vg);
		nvgCircle(args.vg, c.x, c.y, r);
		nvgStrokeColor(args.vg, haloColor);
		nvgStrokeWidth(args.vg, mm2px(1.65f));
		nvgStroke(args.vg);
	}
};

// ── Live Capture Preview & Buffer Telemetry Display ──
struct IldacordDisplayWidget : widget::TransparentWidget {
	Ildacord* module = nullptr;
	float playbackTimer = 0.f;

	IldacordDisplayWidget(Ildacord* m) : module(m) {
		// Box: X = 9.480..51.480 mm (42.000 mm), Y = 11.000..38.000 mm (27.000 mm)
		box.size = mm2px(Vec(42.000f, 27.000f));
	}

	void step() override {
		TransparentWidget::step();
		if (module && module->recState.load(std::memory_order_relaxed) == Ildacord::STATE_IDLE &&
			module->previewAutoPlay.load(std::memory_order_relaxed)) {
			int nf = module->committedFrames.load(std::memory_order_relaxed);
			if (nf > 1) {
				playbackTimer += APP->window->getLastFrameDuration();
				if (playbackTimer >= (1.f / 24.f)) {
					playbackTimer -= (1.f / 24.f);
					int cur = module->previewFrameIdx.load(std::memory_order_relaxed);
					module->previewFrameIdx.store((cur + 1) % nf, std::memory_order_relaxed);
				}
			}
		}
	}

	void draw(const DrawArgs& args) override {
		if (!args.vg || args.clipBox.size.x <= 0.0f || args.clipBox.size.y <= 0.0f ||
		    !args.clipBox.intersects(Rect(Vec(0.0f, 0.0f), box.size))) {
			return;
		}
		float w = box.size.x;
		float h = box.size.y;
		float cx = w * 0.5f;
		float cy = h * 0.52f;
		float radius = std::min(w, h) * 0.37f;

		int state = Ildacord::STATE_IDLE;
		int nFrames = 0;
		int nPts = 0;
		int pFrame = 0;
		int frameLim = 0;
		bool hasModule = (module != nullptr);

		if (hasModule) {
			state = module->recState.load(std::memory_order_acquire);
			nFrames = module->committedFrames.load(std::memory_order_acquire);
			nPts = module->committedPoints.load(std::memory_order_acquire);
			pFrame = module->previewFrameIdx.load(std::memory_order_relaxed);
			frameLim = (int)std::round(module->params[Ildacord::FRAMES_PARAM].getValue());
		}

		nvgSave(args.vg);
		nvgScissor(args.vg, 0.f, 0.f, w, h);

		// Deep OLED chamber background
		nvgBeginPath(args.vg);
		nvgRoundedRect(args.vg, 0.f, 0.f, w, h, mm2px(1.5f));
		nvgFillColor(args.vg, nvgRGBA(0x10, 0x10, 0x14, 0xff));
		nvgFill(args.vg);

		// Subtle center crosshair
		nvgStrokeColor(args.vg, nvgRGBA(0xff, 0xff, 0xff, 0x16));
		nvgStrokeWidth(args.vg, 0.75f);
		nvgBeginPath(args.vg);
		nvgMoveTo(args.vg, cx, 11.f);
		nvgLineTo(args.vg, cx, h - 7.f);
		nvgMoveTo(args.vg, 4.f, cy);
		nvgLineTo(args.vg, w - 4.f, cy);
		nvgStroke(args.vg);

		// Draw either captured frames (when Idle & buffer non-empty) OR live input ring
		if (hasModule && state == Ildacord::STATE_IDLE && nFrames > 0) {
			int fIdx = pFrame % nFrames;
			if (fIdx < 0) fIdx = 0;
			const Ildacord::RecFrame& rf = module->recFrames[fIdx];
			if (rf.count > 1 && rf.startIdx + rf.count <= (int)module->recPoints.size()) {
				int step = std::max(1, rf.count / 512);
				float prevX = 0.f, prevY = 0.f;
				bool havePrev = false;
				bool pathOpen = false;
				uint32_t activeColKey = 0;
				uint8_t activeR = 0, activeG = 0, activeB = 0;
				auto flushRun = [&]() {
					if (pathOpen) {
						nvgStrokeColor(args.vg, nvgRGBA(activeR, activeG, activeB, 0xee));
						nvgStrokeWidth(args.vg, 1.35f);
						nvgStroke(args.vg);
						pathOpen = false;
					}
				};
				for (int i = 0; i < rf.count; i += step) {
					const auto& pt = module->recPoints[rf.startIdx + i];
					float sx = cx + ((float)pt.x / 32768.f) * radius;
					float sy = cy - ((float)pt.y / 32768.f) * radius;
					if (havePrev && !pt.blank && (pt.r + pt.g + pt.b) > 4) {
						uint32_t key = ((uint32_t)(pt.r & 0xf8u) << 16) | ((uint32_t)(pt.g & 0xf8u) << 8) | (uint32_t)(pt.b & 0xf8u);
						if (!pathOpen || key != activeColKey) {
							flushRun();
							nvgBeginPath(args.vg);
							nvgMoveTo(args.vg, prevX, prevY);
							activeColKey = key;
							activeR = pt.r;
							activeG = pt.g;
							activeB = pt.b;
							pathOpen = true;
						}
						nvgLineTo(args.vg, sx, sy);
					} else {
						flushRun();
					}
					prevX = sx;
					prevY = sy;
					havePrev = true;
				}
				flushRun();
			}
		} else if (hasModule) {
			int head = module->liveRingHead.load(std::memory_order_acquire);
			float prevX = 0.f, prevY = 0.f;
			bool havePrev = false;
			bool pathOpen = false;
			uint32_t activeKey = 0;
			uint8_t activeR = 0, activeG = 0, activeB = 0, activeA = 0;
			auto flushRun = [&]() {
				if (pathOpen) {
					nvgStrokeColor(args.vg, nvgRGBA(activeR, activeG, activeB, activeA));
					nvgStrokeWidth(args.vg, 1.25f);
					nvgStroke(args.vg);
					pathOpen = false;
				}
			};
			for (int k = 0; k < Ildacord::LIVE_SCOPE_SIZE; ++k) {
				int idx = (head + k) % Ildacord::LIVE_SCOPE_SIZE;
				const auto& pt = module->liveRing[idx];
				float sx = cx + ((float)pt.x / 32768.f) * radius;
				float sy = cy - ((float)pt.y / 32768.f) * radius;
				if (havePrev && !pt.blank && (pt.r + pt.g + pt.b) > 4) {
					int bucket = (k * 8) / Ildacord::LIVE_SCOPE_SIZE;
					float ageAlpha = 0.25f + 0.70f * ((float)bucket + 0.5f) / 8.0f;
					uint8_t aByte = (uint8_t)(ageAlpha * 255.f);
					uint32_t key = ((uint32_t)(pt.r & 0xf8u) << 24) | ((uint32_t)(pt.g & 0xf8u) << 16) | ((uint32_t)(pt.b & 0xf8u) << 8) | (uint32_t)bucket;
					if (!pathOpen || key != activeKey) {
						flushRun();
						nvgBeginPath(args.vg);
						nvgMoveTo(args.vg, prevX, prevY);
						activeKey = key;
						activeR = pt.r;
						activeG = pt.g;
						activeB = pt.b;
						activeA = aByte;
						pathOpen = true;
					}
					nvgLineTo(args.vg, sx, sy);
				} else {
					flushRun();
				}
				prevX = sx;
				prevY = sy;
				havePrev = true;
			}
			flushRun();
		} else {
			// Module Browser preview emblem
			nvgBeginPath(args.vg);
			nvgCircle(args.vg, cx, cy, radius * 0.72f);
			nvgStrokeColor(args.vg, nvgRGBA(0x40, 0xb0, 0xa6, 0xdd));
			nvgStrokeWidth(args.vg, 1.4f);
			nvgStroke(args.vg);
			nvgBeginPath(args.vg);
			nvgCircle(args.vg, cx + radius * 0.4f, cy - radius * 0.4f, 2.5f);
			nvgFillColor(args.vg, nvgRGBA(0xe6, 0x3b, 0x3b, 0xff));
			nvgFill(args.vg);
		}

		// Top Status Strip: Record Indicator Dot + Status + Capture Count
		NVGcolor dotCol = (state == Ildacord::STATE_RECORDING) ? nvgRGBA(0xe6, 0x3b, 0x3b, 0xff)
						: (state == Ildacord::STATE_ARMED)     ? nvgRGBA(0xe1, 0xbe, 0x6a, 0xff)
															   : nvgRGBA(0x70, 0x74, 0x80, 0xff);
		const char* stStr = (state == Ildacord::STATE_RECORDING) ? "REC"
						  : (state == Ildacord::STATE_ARMED)     ? "ARM"
																 : (nFrames > 0 ? "RDY" : "IDLE");

		nvgBeginPath(args.vg);
		nvgCircle(args.vg, 7.f, 7.f, 2.5f);
		nvgFillColor(args.vg, dotCol);
		nvgFill(args.vg);

		nvgFontSize(args.vg, 8.2f);
		nvgFontFaceId(args.vg, APP->window->uiFont->handle);
		nvgFillColor(args.vg, nvgRGBA(0xdc, 0xdc, 0xe4, 0xdd));
		nvgTextAlign(args.vg, NVG_ALIGN_LEFT | NVG_ALIGN_MIDDLE);
		nvgText(args.vg, 12.f, 7.2f, stStr, nullptr);

		char topRight[32];
		if (hasModule && frameLim > 0) {
			std::snprintf(topRight, sizeof(topRight), "F %d/%d", nFrames, frameLim);
		} else {
			std::snprintf(topRight, sizeof(topRight), "F %d", nFrames);
		}
		nvgTextAlign(args.vg, NVG_ALIGN_RIGHT | NVG_ALIGN_MIDDLE);
		nvgText(args.vg, w - 4.5f, 7.2f, topRight, nullptr);

		// Bottom Buffer Fill Bar & Telemetry
		float fillFrac = hasModule ? clampf((float)nPts / (float)Ildacord::MAX_REC_POINTS, 0.f, 1.f) : 0.f;
		nvgBeginPath(args.vg);
		nvgRoundedRect(args.vg, 4.f, h - 4.5f, w - 8.f, 2.2f, 1.f);
		nvgFillColor(args.vg, nvgRGBA(0x28, 0x28, 0x32, 0xff));
		nvgFill(args.vg);

		if (fillFrac > 0.f) {
			nvgBeginPath(args.vg);
			nvgRoundedRect(args.vg, 4.f, h - 4.5f, std::max(2.f, (w - 8.f) * fillFrac), 2.2f, 1.f);
			nvgFillColor(args.vg, (state == Ildacord::STATE_RECORDING)
									  ? nvgRGBA(0xe6, 0x3b, 0x3b, 0xff)
									  : nvgRGBA(0x40, 0xb0, 0xa6, 0xff));
			nvgFill(args.vg);
		}

		char ptBuf[32];
		if (hasModule && state == Ildacord::STATE_IDLE && nFrames > 0) {
			std::snprintf(ptBuf, sizeof(ptBuf), "SHOW %d/%d", (pFrame % nFrames) + 1, nFrames);
		} else if (hasModule) {
			std::snprintf(ptBuf, sizeof(ptBuf), "%d PTS", nPts);
		} else {
			std::snprintf(ptBuf, sizeof(ptBuf), "0 PTS");
		}
		nvgFontSize(args.vg, 7.5f);
		nvgFillColor(args.vg, nvgRGBA(0xb0, 0xb4, 0xc0, 0xcc));
		nvgTextAlign(args.vg, NVG_ALIGN_LEFT | NVG_ALIGN_BOTTOM);
		nvgText(args.vg, 4.5f, h - 6.0f, ptBuf, nullptr);

		nvgRestore(args.vg);
	}
};

struct IldacordWidget : ModuleWidget {
	SvgPanel* panel = nullptr;
	Ildacord::SkinTheme currentTheme = Ildacord::THEME_MEDIUM;

	void setTheme(Ildacord::SkinTheme theme) {
		currentTheme = theme;
		if (panel) {
			std::string path;
			switch (theme) {
				case Ildacord::THEME_LIGHT:  path = asset::plugin(pluginInstance, "res/Ildacord_Light.svg"); break;
				case Ildacord::THEME_DARK:   path = asset::plugin(pluginInstance, "res/Ildacord_Dark.svg"); break;
				case Ildacord::THEME_MEDIUM:
				default:                     path = asset::plugin(pluginInstance, "res/Ildacord.svg"); break;
			}
			panel->setBackground(Svg::load(path));
		}
	}

	void openSaveDialog(Ildacord* mod) {
		if (!mod) return;
		if (mod->recState.load(std::memory_order_acquire) != Ildacord::STATE_IDLE) {
			mod->stopCaptureTake();
		}
		if (mod->committedFrames.load(std::memory_order_acquire) <= 0) {
			return;
		}
#ifndef METAMODULE
		osdialog_filters* filters = osdialog_filters_parse("ILDA Files:ild");
		char* pathC = osdialog_file(OSDIALOG_SAVE, nullptr, "capture.ild", filters);
		if (pathC) {
			std::string chosen(pathC);
			std::free(pathC);
			mod->exportBufferToIldFile(chosen);
		}
		osdialog_filters_free(filters);
#else
		async_save_file("", "capture.ild", "ild", [mod](char* pathC) {
			if (pathC) {
				std::string chosen(pathC);
				std::free(pathC);
				mod->exportBufferToIldFile(chosen);
			}
		});
#endif
	}

	void step() override {
		ModuleWidget::step();
		auto* mod = dynamic_cast<Ildacord*>(module);
		if (!mod) return;
		if (mod->skinTheme != currentTheme) {
			setTheme(mod->skinTheme);
		}
		if (mod->saveDialogRequested.exchange(false, std::memory_order_acq_rel)) {
			openSaveDialog(mod);
		}
	}

	IldacordWidget(Ildacord* module) {
		setModule(module);

		panel = new SvgPanel();
		Ildacord::SkinTheme initTheme = module ? module->skinTheme : Ildacord::THEME_MEDIUM;
		currentTheme = initTheme;
		std::string initPath;
		switch (initTheme) {
			case Ildacord::THEME_LIGHT:  initPath = asset::plugin(pluginInstance, "res/Ildacord_Light.svg"); break;
			case Ildacord::THEME_DARK:   initPath = asset::plugin(pluginInstance, "res/Ildacord_Dark.svg"); break;
			case Ildacord::THEME_MEDIUM:
			default:                     initPath = asset::plugin(pluginInstance, "res/Ildacord.svg"); break;
		}
		panel->setBackground(Svg::load(initPath));
		setPanel(panel);

		// 3-Column Knobs & 4-Column Buttons/Jacks on 12 HP (60.96 mm)
		const float col3_x[3] = {10.480f, 30.480f, 50.480f};
		const float col4_x[4] = {9.480f, 23.480f, 37.480f, 51.480f};

		// ── Top Capture Preview & Buffer Monitor Display ──
		auto* display = new IldacordDisplayWidget(module);
		display->box.pos = mm2px(Vec(9.480f, 11.000f));
		addChild(display);

		// ── Zone 2: Primary Knobs (Center Y = 49.500 mm) ──
		addParam(createParamCentered<IldacordKnob>(mm2px(Vec(col3_x[0], 49.500f)), module, Ildacord::FRAMES_PARAM));
		addParam(createParamCentered<IldacordKnob>(mm2px(Vec(col3_x[1], 49.500f)), module, Ildacord::PPS_PARAM));
		addParam(createParamCentered<IldacordKnob>(mm2px(Vec(col3_x[2], 49.500f)), module, Ildacord::THRESH_PARAM));

		// ── Zone 3: Transport & Save Buttons (Center Y = 71.000 mm) ──
		addChild(createLightCentered<IldacordStartLightRing>(mm2px(Vec(col4_x[0], 71.000f)), module, Ildacord::START_LIGHT_RED));
		addParam(createParamCentered<IldacordButton>(mm2px(Vec(col4_x[0], 71.000f)), module, Ildacord::START_BUTTON_PARAM));
		addParam(createParamCentered<IldacordButton>(mm2px(Vec(col4_x[1], 71.000f)), module, Ildacord::CLEAR_BUTTON_PARAM));
		addParam(createParamCentered<IldacordButton>(mm2px(Vec(col4_x[2], 71.000f)), module, Ildacord::STOP_BUTTON_PARAM));
		addChild(createLightCentered<IldacordSaveLightRing>(mm2px(Vec(col4_x[3], 71.000f)), module, Ildacord::SAVE_LIGHT_GREEN));
		addParam(createParamCentered<IldacordButton>(mm2px(Vec(col4_x[3], 71.000f)), module, Ildacord::SAVE_BUTTON_PARAM));

		// ── Zone 4: 3x4 I/O Jack Grid ──
		// Row 1 (Transport & Sync, Center Y = 91.000 mm)
		addInput(createInputCentered<IldacordPort>(mm2px(Vec(col4_x[0], 91.000f)), module, Ildacord::START_INPUT));
		addInput(createInputCentered<IldacordPort>(mm2px(Vec(col4_x[1], 91.000f)), module, Ildacord::SYNC_INPUT));
		addInput(createInputCentered<IldacordPort>(mm2px(Vec(col4_x[2], 91.000f)), module, Ildacord::STOP_INPUT));
		addOutput(createOutputCentered<IldacordPort>(mm2px(Vec(col4_x[3], 91.000f)), module, Ildacord::REC_GATE_OUTPUT));

		// Row 2 (Color & Blanking, Center Y = 104.000 mm)
		addInput(createInputCentered<IldacordPort>(mm2px(Vec(col4_x[0], 104.000f)), module, Ildacord::R_INPUT));
		addInput(createInputCentered<IldacordPort>(mm2px(Vec(col4_x[1], 104.000f)), module, Ildacord::G_INPUT));
		addInput(createInputCentered<IldacordPort>(mm2px(Vec(col4_x[2], 104.000f)), module, Ildacord::B_INPUT));
		addInput(createInputCentered<IldacordPort>(mm2px(Vec(col4_x[3], 104.000f)), module, Ildacord::BLANK_INPUT));

		// Row 3 (XYZ Coordinates & Done Out, Center Y = 117.000 mm)
		addInput(createInputCentered<IldacordPort>(mm2px(Vec(col4_x[0], 117.000f)), module, Ildacord::X_INPUT));
		addInput(createInputCentered<IldacordPort>(mm2px(Vec(col4_x[1], 117.000f)), module, Ildacord::Y_INPUT));
		addInput(createInputCentered<IldacordPort>(mm2px(Vec(col4_x[2], 117.000f)), module, Ildacord::Z_INPUT));
		addOutput(createOutputCentered<IldacordPort>(mm2px(Vec(col4_x[3], 117.000f)), module, Ildacord::DONE_OUTPUT));
	}

	void appendContextMenu(Menu* menu) override {
		auto* mod = dynamic_cast<Ildacord*>(this->module);
		if (!mod) return;

		int nf = mod->committedFrames.load(std::memory_order_acquire);
		int np = mod->committedPoints.load(std::memory_order_acquire);
		char statusBuf[64];
		std::snprintf(statusBuf, sizeof(statusBuf), "Buffer: %d frame%s, %d pts",
					  nf, nf == 1 ? "" : "s", np);

		// ── Export & Buffer Actions ──
		menu->addChild(new MenuSeparator());
		menu->addChild(createMenuLabel(statusBuf));

		menu->addChild(createMenuItem("Export .ild File...", "", [=]() {
			openSaveDialog(mod);
		}, nf <= 0));

		menu->addChild(createMenuItem("Clear Captured Buffer", "", [=]() {
			mod->requestClearFromUi();
		}, np <= 0));

		// ── Capture Length Presets ──
		menu->addChild(new MenuSeparator());
		menu->addChild(createMenuLabel("Capture & Transport"));

		menu->addChild(createSubmenuItem("Capture Length Preset", "", [=](Menu* sub) {
			const int presets[] = {0, 1, 4, 8, 12, 16, 24, 32, 36, 64};
			for (int p : presets) {
				std::string lbl = (p == 0) ? "Continuous (Until Stop)"
								: (p == 1) ? "1 Frame (Single Shot)"
										   : (std::to_string(p) + " Frames Loop");
				sub->addChild(createCheckMenuItem(lbl, "",
					[=]() { return (int)std::round(mod->params[Ildacord::FRAMES_PARAM].getValue()) == p; },
					[=]() { mod->params[Ildacord::FRAMES_PARAM].setValue((float)p); }
				));
			}
		}));

		menu->addChild(createSubmenuItem("Transport Input Mode", "", [=](Menu* sub) {
			sub->addChild(createCheckMenuItem("Triggers (Start / Stop Jacks)", "",
				[=]() { return mod->transportMode == Ildacord::TRANSPORT_TRIGGERS; },
				[=]() { mod->transportMode = Ildacord::TRANSPORT_TRIGGERS; }
			));
			sub->addChild(createCheckMenuItem("Gate Hold (Start High = Rec)", "",
				[=]() { return mod->transportMode == Ildacord::TRANSPORT_GATE_HOLD; },
				[=]() { mod->transportMode = Ildacord::TRANSPORT_GATE_HOLD; }
			));
		}));

		menu->addChild(createCheckMenuItem("Wait for Next SYNC on Start", "",
			[=]() { return mod->waitForSyncOnStart; },
			[=]() { mod->waitForSyncOnStart = !mod->waitForSyncOnStart; }
		));

		menu->addChild(createCheckMenuItem("Append Frames on Start (vs Overwrite)", "",
			[=]() { return mod->appendOnStart; },
			[=]() { mod->appendOnStart = !mod->appendOnStart; }
		));

		menu->addChild(createCheckMenuItem("Skip Stationary Duplicate Points", "",
			[=]() { return mod->skipDuplicatePts; },
			[=]() { mod->skipDuplicatePts = !mod->skipDuplicatePts; }
		));

		menu->addChild(createSubmenuItem("Un-synced Frame Boundary", "", [=](Menu* sub) {
			const char* labels[] = {"24 fps", "30 fps", "60 fps", "1024 points / frame"};
			for (int i = 0; i < 4; ++i) {
				Ildacord::UnsyncedMode um = (Ildacord::UnsyncedMode)i;
				sub->addChild(createCheckMenuItem(labels[i], "",
					[=]() { return mod->unsyncedMode == um; },
					[=]() { mod->unsyncedMode = um; }
				));
			}
		}));

		// ── ILDA Export & Preview ──
		menu->addChild(new MenuSeparator());
		menu->addChild(createMenuLabel("ILDA Export & Preview"));

		menu->addChild(createSubmenuItem("Export ILDA Format", "", [=](Menu* sub) {
			const char* fmtLabels[] = {
				"Auto (Format 4 3D if Z Patched, else Format 5)",
				"Format 4 (3D True Color)",
				"Format 5 (2D True Color)",
				"Format 0 (3D Indexed + Palette)",
				"Format 1 (2D Indexed + Palette)"
			};
			for (int i = 0; i < 5; ++i) {
				Ildacord::ExportFormat ef = (Ildacord::ExportFormat)i;
				sub->addChild(createCheckMenuItem(fmtLabels[i], "",
					[=]() { return mod->exportFormat == ef; },
					[=]() { mod->exportFormat = ef; }
				));
			}
		}));

		if (nf > 0) {
			menu->addChild(createSubmenuItem("Preview Captured Frames", "", [=](Menu* sub) {
				sub->addChild(createCheckMenuItem("Auto Loop Captured Frames", "",
					[=]() { return mod->previewAutoPlay.load(); },
					[=]() { mod->previewAutoPlay.store(!mod->previewAutoPlay.load()); }
				));
				sub->addChild(createMenuItem("Previous Captured Frame", "", [=]() {
					mod->previewAutoPlay.store(false);
					int cur = mod->previewFrameIdx.load();
					mod->previewFrameIdx.store((cur + nf - 1) % nf);
				}));
				sub->addChild(createMenuItem("Next Captured Frame", "", [=]() {
					mod->previewAutoPlay.store(false);
					int cur = mod->previewFrameIdx.load();
					mod->previewFrameIdx.store((cur + 1) % nf);
				}));
			}));
		}

		// ── Input Calibration ──
		menu->addChild(new MenuSeparator());
		menu->addChild(createMenuLabel("Input Calibration"));

		menu->addChild(createSubmenuItem("XYZ Input Voltage Range", "", [=](Menu* sub) {
			const char* voltageLabels[] = {"0 to 1V", "±1V", "0 to 5V", "±5V (Default)", "0 to 10V", "±10V"};
			for (int i = 0; i < Ildacord::NUM_VOLTAGE_RANGES; ++i) {
				Ildacord::VoltageRange vr = (Ildacord::VoltageRange)i;
				sub->addChild(createCheckMenuItem(voltageLabels[i], "",
					[=]() { return mod->voltageRange == vr; },
					[=]() { mod->voltageRange = vr; }
				));
			}
		}));

		menu->addChild(createSubmenuItem("RGB Input Voltage Range", "", [=](Menu* sub) {
			const char* rgbLabels[] = {"0 to 1V", "0 to 5V (Default)", "0 to 10V"};
			for (int i = 0; i < 3; ++i) {
				Ildacord::RgbVoltageScale rs = (Ildacord::RgbVoltageScale)i;
				sub->addChild(createCheckMenuItem(rgbLabels[i], "",
					[=]() { return mod->rgbVoltageScale == rs; },
					[=]() { mod->rgbVoltageScale = rs; }
				));
			}
		}));

		menu->addChild(createSubmenuItem("Blanking Gate Polarity", "", [=](Menu* sub) {
			sub->addChild(createCheckMenuItem("Low Blanks (< 1V = Off, Default)", "",
				[=]() { return mod->blankPolarity == Ildacord::BLANK_LOW_OFF; },
				[=]() { mod->blankPolarity = Ildacord::BLANK_LOW_OFF; }
			));
			sub->addChild(createCheckMenuItem("High Blanks (>= 1V = Off)", "",
				[=]() { return mod->blankPolarity == Ildacord::BLANK_HIGH_OFF; },
				[=]() { mod->blankPolarity = Ildacord::BLANK_HIGH_OFF; }
			));
		}));

		// ── Skin Theme ──
		menu->addChild(new MenuSeparator());
		menu->addChild(createMenuLabel("Skin"));
		const char* skinLabels[] = {"Medium (Default)", "Light", "Dark"};
		for (int i = 0; i < 3; ++i) {
			Ildacord::SkinTheme theme = (Ildacord::SkinTheme)i;
			menu->addChild(createCheckMenuItem(skinLabels[i], "",
				[=]() { return mod->skinTheme == theme; },
				[=]() {
					mod->skinTheme = theme;
					setTheme(theme);
				}
			));
		}

		garmire::addModuleVersionMenuItem(menu, "1.13");
	}
};

Model* modelIldacord = createModel<Ildacord, IldacordWidget>("Ildacord");
