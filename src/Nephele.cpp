#include "plugin.hpp"
#include <cmath>
#include <algorithm>
#include <cctype>
#include <cstdlib>
#include <cstdio>
#include <cstdint>
#include <string>

// ─────────────────────────────────────────────────────────────────────
//  Nephele — Stochastic XY Probability Cloud Generator (12 HP, v1.0.0)
//  Generate class module randomly sampling XY points within a selectable
//  voltage range, shaped by:
//    - Standardized Coarse / Range / Fine timebase (Very Slow / LFO / VCO)
//    - Erratic: bipolar stochastic clock multiplication (CW) / division (CCW)
//    - Shape: continuous morph from Square (0%) to Circle (100%)
//    - X-Tilt & Y-Tilt: bipolar probability density skew along X & Y
//    - Spin: slow non-linear bipolar auto-rotation (CW / CCW)
//    - Spiral: slow non-linear bipolar Archimedean spiral drift (in / out)
//    - Context menu: 6 Generate voltage ranges (±5V default), Cloud
//      Distribution (Uniform / Gaussian / Ring), Oscillator Range, and Skin.
// ─────────────────────────────────────────────────────────────────────

#ifndef M_PI
#define M_PI 3.14159265358979323846
#endif

namespace {

inline float clampf(float v, float lo, float hi) {
	return (v < lo) ? lo : (v > hi) ? hi : v;
}

} // namespace

struct Nephele : Module {
	enum RangeMode {
		RANGE_VERY_SLOW = 0, // 600s down to 0.1s
		RANGE_LFO,           // 0.01 - 200 Hz
		RANGE_VCO            // 150 Hz - 2 kHz
	};

	enum VoltageRange {
		RANGE_UNIPOLAR_1V = 0,
		RANGE_BIPOLAR_1V,
		RANGE_UNIPOLAR_5V,
		RANGE_BIPOLAR_5V,
		RANGE_UNIPOLAR_10V,
		RANGE_BIPOLAR_10V,
		NUM_RANGES
	};

	enum DistributionMode {
		DIST_UNIFORM = 0,
		DIST_GAUSSIAN,
		DIST_RING,
		NUM_DISTRIBUTIONS
	};

	enum SkinTheme {
		THEME_MEDIUM = 0,
		THEME_LIGHT = 1,
		THEME_DARK = 2
	};

	enum ParamId {
		FREQ_PARAM,
		RANGE_PARAM,
		FINE_PARAM,

		ERRATIC_PARAM,
		SHAPE_PARAM,
		XTILT_PARAM,

		YTILT_PARAM,
		SPIN_PARAM,
		SPIRAL_PARAM,

		FREQ_TRIM_PARAM,
		FM_TRIM_PARAM,
		ERRATIC_TRIM_PARAM,
		SHAPE_TRIM_PARAM,

		XTILT_TRIM_PARAM,
		YTILT_TRIM_PARAM,
		SPIN_TRIM_PARAM,
		SPIRAL_TRIM_PARAM,

		PARAMS_LEN
	};

	enum InputId {
		FREQ_CV_INPUT,
		FM_CV_INPUT,
		ERRATIC_CV_INPUT,
		SHAPE_CV_INPUT,

		XTILT_CV_INPUT,
		YTILT_CV_INPUT,
		SPIN_CV_INPUT,
		SPIRAL_CV_INPUT,

		SYNC_INPUT,

		INPUTS_LEN
	};

	enum OutputId {
		X_OUTPUT,
		Y_OUTPUT,
		TRIG_OUTPUT,
		SYNC_OUTPUT,

		OUTPUTS_LEN
	};

	enum LightId {
		RANGE_LIGHT_YELLOW,
		RANGE_LIGHT_ORANGE,
		RANGE_LIGHT_PURPLE,

		LIGHTS_LEN
	};

	RangeMode rangeMode = RANGE_LFO;
	VoltageRange voltageRange = RANGE_BIPOLAR_5V;
	DistributionMode distributionMode = DIST_UNIFORM;
	SkinTheme skinTheme = THEME_MEDIUM;
	dsp::BooleanTrigger rangeTrigger;

	struct VoiceState {
		float basePhase = 0.f;
		float eventAccum = 0.f;
		float nextWaitCycles = 1.f;
		float spinAngle = 0.f;
		float spiralPhase = 0.f;

		// Current sampled cloud coordinates in [-1, 1] before Spin/Spiral
		float baseX = 0.f;
		float baseY = 0.f;
		bool initialized = false;

		float timeSinceSync = 0.f;
		float syncPeriod = 0.f;
		dsp::SchmittTrigger syncTrigger;
		dsp::PulseGenerator syncPulse;
		dsp::PulseGenerator trigPulse;

		uint32_t rngState = 0x9e3779b9u;

		float rand01() {
			uint32_t x = rngState;
			x ^= x << 13;
			x ^= x >> 17;
			x ^= x << 5;
			rngState = x;
			return (float)(x & 0x00ffffffu) * (1.0f / 16777216.0f);
		}
	};

	VoiceState voices[16];

	void getRangeVoltages(float& vMin, float& vMax) const {
		switch (voltageRange) {
			case RANGE_UNIPOLAR_1V:  vMin =  0.0f; vMax =  1.0f; break;
			case RANGE_BIPOLAR_1V:   vMin = -1.0f; vMax =  1.0f; break;
			case RANGE_UNIPOLAR_5V:  vMin =  0.0f; vMax =  5.0f; break;
			case RANGE_BIPOLAR_5V:   vMin = -5.0f; vMax =  5.0f; break;
			case RANGE_UNIPOLAR_10V: vMin =  0.0f; vMax = 10.0f; break;
			case RANGE_BIPOLAR_10V:
			default:                 vMin = -10.0f; vMax = 10.0f; break;
		}
	}

	float scaleNormToVoltage(float normBipolar) const {
		float vMin, vMax;
		getRangeVoltages(vMin, vMax);
		float u = clampf(normBipolar * 0.5f + 0.5f, 0.0f, 1.0f);
		return vMin + u * (vMax - vMin);
	}

	struct FreqParamQuantity : ParamQuantity {
		Nephele* getNephele() {
			return dynamic_cast<Nephele*>(module);
		}

		float getDisplayValue() override {
			Nephele* mod = getNephele();
			if (!mod) return ParamQuantity::getDisplayValue();

			float coarse = getValue();
			float fine = (mod->paramQuantities.size() > Nephele::FINE_PARAM) ? mod->params[Nephele::FINE_PARAM].getValue() : 0.f;

			if (mod->rangeMode == Nephele::RANGE_VERY_SLOW) {
				float tCoarse = 600.0f * std::pow(0.1f / 600.0f, coarse);
				return clampf(tCoarse * (1.0f - fine * 0.10f), 0.05f, 1000.0f);
			} else if (mod->rangeMode == Nephele::RANGE_LFO) {
				float fCoarse = 0.01f + 199.99f * coarse * coarse;
				return clampf(fCoarse + fine * 20.0f, 0.01f, 250.0f);
			} else {
				float fCoarse = 150.0f * std::pow(2000.0f / 150.0f, coarse);
				return clampf(fCoarse * (1.0f + fine * 0.10f), 100.0f, 2500.0f);
			}
		}

		std::string getDisplayValueString() override {
			Nephele* mod = getNephele();
			if (!mod) return ParamQuantity::getDisplayValueString();

			float val = getDisplayValue();
			char buf[32];
			if (mod->rangeMode == Nephele::RANGE_VERY_SLOW) {
				std::snprintf(buf, sizeof(buf), "%.1f", val);
			} else {
				std::snprintf(buf, sizeof(buf), "%.2f", val);
			}
			return std::string(buf);
		}

		void setFrequencyValue(float rawVal, bool isPeriod) {
			Nephele* mod = getNephele();
			if (!mod) return;

			float fine = (mod->paramQuantities.size() > Nephele::FINE_PARAM) ? mod->params[Nephele::FINE_PARAM].getValue() : 0.f;
			float newCoarse = getValue();

			if (mod->rangeMode == Nephele::RANGE_VERY_SLOW) {
				float targetPeriodS = isPeriod ? rawVal : (rawVal > 1e-6f ? 1.0f / rawVal : 1e6f);
				if (targetPeriodS <= 1e-5f) targetPeriodS = 1e-5f;

				float fineFactor = 1.0f - fine * 0.10f;
				if (std::abs(fineFactor) < 1e-4f) fineFactor = 1e-4f;
				float tCoarse = targetPeriodS / fineFactor;
				if (tCoarse <= 1e-6f) tCoarse = 1e-6f;

				float ratio = tCoarse / 600.0f;
				if (ratio <= 0.f) ratio = 1e-6f;
				newCoarse = std::log(ratio) / std::log(0.1f / 600.0f);
			} else if (mod->rangeMode == Nephele::RANGE_LFO) {
				float targetHz = !isPeriod ? rawVal : (rawVal > 1e-6f ? 1.0f / rawVal : 0.01f);
				float fCoarse = targetHz - fine * 20.0f;
				if (fCoarse <= 0.01f) {
					newCoarse = 0.0f;
				} else {
					newCoarse = std::sqrt((fCoarse - 0.01f) / 199.99f);
				}
			} else {
				float targetHz = !isPeriod ? rawVal : (rawVal > 1e-6f ? 1.0f / rawVal : 100.f);
				float fineFactor = 1.0f + fine * 0.10f;
				if (std::abs(fineFactor) < 1e-4f) fineFactor = 1e-4f;
				float fCoarse = targetHz / fineFactor;
				if (fCoarse <= 1.0f) fCoarse = 1.0f;

				float ratio = fCoarse / 150.0f;
				if (ratio <= 0.f) ratio = 1e-6f;
				newCoarse = std::log(ratio) / std::log(2000.0f / 150.0f);
			}

			setValue(clampf(newCoarse, 0.0f, 1.0f));
		}

		void setDisplayValue(float displayValue) override {
			Nephele* mod = getNephele();
			if (!mod) {
				ParamQuantity::setDisplayValue(displayValue);
				return;
			}
			bool isPeriod = (mod->rangeMode == Nephele::RANGE_VERY_SLOW);
			setFrequencyValue(displayValue, isPeriod);
		}

		void setDisplayValueString(std::string s) override {
			Nephele* mod = getNephele();
			if (!mod) {
				ParamQuantity::setDisplayValueString(s);
				return;
			}

			std::string str = s;
			std::string lowerStr = s;
			for (char& c : lowerStr) c = (char)std::tolower((unsigned char)c);

			enum UnitType { UNIT_NONE, UNIT_HZ, UNIT_KHZ, UNIT_MHZ, UNIT_SEC, UNIT_MS };
			UnitType unitType = UNIT_NONE;

			if (lowerStr.find("khz") != std::string::npos) unitType = UNIT_KHZ;
			else if (lowerStr.find("mhz") != std::string::npos) unitType = UNIT_MHZ;
			else if (lowerStr.find("hz") != std::string::npos) unitType = UNIT_HZ;
			else if (lowerStr.find("ms") != std::string::npos) unitType = UNIT_MS;
			else if (lowerStr.find("s") != std::string::npos || lowerStr.find("sec") != std::string::npos) unitType = UNIT_SEC;

			char* endPtr = nullptr;
			float rawVal = std::strtof(str.c_str(), &endPtr);
			if (endPtr == str.c_str()) return;

			bool isPeriod;
			float finalVal;

			if (unitType == UNIT_SEC) { isPeriod = true; finalVal = rawVal; }
			else if (unitType == UNIT_MS) { isPeriod = true; finalVal = rawVal * 0.001f; }
			else if (unitType == UNIT_HZ) { isPeriod = false; finalVal = rawVal; }
			else if (unitType == UNIT_KHZ) { isPeriod = false; finalVal = rawVal * 1000.0f; }
			else if (unitType == UNIT_MHZ) { isPeriod = false; finalVal = rawVal * 1000000.0f; }
			else { isPeriod = (mod->rangeMode == Nephele::RANGE_VERY_SLOW); finalVal = rawVal; }

			setFrequencyValue(finalVal, isPeriod);
		}

		std::string getUnit() override {
			Nephele* mod = getNephele();
			if (!mod) return "";
			return (mod->rangeMode == Nephele::RANGE_VERY_SLOW) ? " s" : " Hz";
		}
	};

	struct SlowRateParamQuantity : ParamQuantity {
		std::string getDisplayValueString() override {
			float v = getValue(); // -1.0 to +1.0
			float pct = v * 100.0f;
			float sign = (v >= 0.f) ? 1.0f : -1.0f;
			float hz = sign * 0.5f * std::pow(std::abs(v), 1.5f);
			char buf[48];
			if (std::abs(pct) < 0.5f) {
				return "0% (0.000 Hz)";
			}
			std::snprintf(buf, sizeof(buf), "%+.0f%% (%+.3f Hz)", pct, hz);
			return std::string(buf);
		}

		void setDisplayValueString(std::string s) override {
			size_t pctPos = s.find('%');
			if (pctPos != std::string::npos) s = s.substr(0, pctPos);
			char* endPtr = nullptr;
			float v = std::strtof(s.c_str(), &endPtr);
			if (endPtr != s.c_str()) {
				setValue(clampf(v / 100.0f, -1.0f, 1.0f));
			}
		}
	};

	Nephele() {
		config(PARAMS_LEN, INPUTS_LEN, OUTPUTS_LEN, LIGHTS_LEN);

		// Seed per-voice PRNGs deterministically with distinct non-zero states
		for (int c = 0; c < 16; ++c) {
			voices[c].rngState = 0x9e3779b9u ^ (uint32_t)((c + 1) * 0x85ebca6bu);
		}

		// Row 1: FREQ, RANGE, FINE (Circe standard)
		configParam<FreqParamQuantity>(FREQ_PARAM, 0.f, 1.f, 0.5477f, "Frequency", "");
		configButton(RANGE_PARAM, "Range time-scale");
		configParam(FINE_PARAM, -1.f, 1.f, 0.f, "Fine frequency", "%", 0.f, 10.f);

		// Row 2: ERRATIC, SHAPE, X-TILT
		configParam(ERRATIC_PARAM, -1.f, 1.f, 0.f, "Erratic", "%", 0.f, 100.f);
		configParam(SHAPE_PARAM, 0.f, 1.f, 0.f, "Shape", "%", 0.f, 100.f);
		configParam(XTILT_PARAM, -1.f, 1.f, 0.f, "X tilt", "%", 0.f, 100.f);

		// Row 3: Y-TILT, SPIN, SPIRAL
		configParam(YTILT_PARAM, -1.f, 1.f, 0.f, "Y tilt", "%", 0.f, 100.f);
		configParam<SlowRateParamQuantity>(SPIN_PARAM, -1.f, 1.f, 0.f, "Spin", "");
		configParam<SlowRateParamQuantity>(SPIRAL_PARAM, -1.f, 1.f, 0.f, "Spiral", "");

		// Zone 3: CV Attenuverters (Strict sentence case "<Parameter> CV depth")
		configParam(FREQ_TRIM_PARAM, -1.f, 1.f, 0.f, "Frequency CV depth", "%", 0.f, 100.f);
		configParam(FM_TRIM_PARAM, -1.f, 1.f, 0.f, "FM CV depth", "%", 0.f, 100.f);
		configParam(ERRATIC_TRIM_PARAM, -1.f, 1.f, 0.f, "Erratic CV depth", "%", 0.f, 100.f);
		configParam(SHAPE_TRIM_PARAM, -1.f, 1.f, 0.f, "Shape CV depth", "%", 0.f, 100.f);

		configParam(XTILT_TRIM_PARAM, -1.f, 1.f, 0.f, "X tilt CV depth", "%", 0.f, 100.f);
		configParam(YTILT_TRIM_PARAM, -1.f, 1.f, 0.f, "Y tilt CV depth", "%", 0.f, 100.f);
		configParam(SPIN_TRIM_PARAM, -1.f, 1.f, 0.f, "Spin CV depth", "%", 0.f, 100.f);
		configParam(SPIRAL_TRIM_PARAM, -1.f, 1.f, 0.f, "Spiral CV depth", "%", 0.f, 100.f);

		// Zone 4: Inputs (No redundant "input"/"in" words)
		configInput(FREQ_CV_INPUT, "Frequency CV");
		configInput(FM_CV_INPUT, "FM CV");
		configInput(ERRATIC_CV_INPUT, "Erratic CV");
		configInput(SHAPE_CV_INPUT, "Shape CV");

		configInput(XTILT_CV_INPUT, "X tilt CV");
		configInput(YTILT_CV_INPUT, "Y tilt CV");
		configInput(SPIN_CV_INPUT, "Spin CV");
		configInput(SPIRAL_CV_INPUT, "Spiral CV");

		configInput(SYNC_INPUT, "Sync");

		// Zone 4: Outputs (No redundant "output"/"out" words)
		configOutput(X_OUTPUT, "X");
		configOutput(Y_OUTPUT, "Y");
		configOutput(TRIG_OUTPUT, "Point trigger");
		configOutput(SYNC_OUTPUT, "Sync");
	}

	float calculateBaseFrequency(float coarse, float fine) const {
		if (rangeMode == RANGE_VERY_SLOW) {
			float tCoarse = 600.0f * std::pow(0.1f / 600.0f, coarse);
			float t = clampf(tCoarse * (1.0f - fine * 0.10f), 0.05f, 1000.0f);
			return 1.0f / t;
		} else if (rangeMode == RANGE_LFO) {
			float fCoarse = 0.01f + 199.99f * coarse * coarse;
			return clampf(fCoarse + fine * 20.0f, 0.01f, 250.0f);
		} else {
			float fCoarse = 150.0f * std::pow(2000.0f / 150.0f, coarse);
			return clampf(fCoarse * (1.0f + fine * 0.10f), 100.0f, 2500.0f);
		}
	}

	static inline float applyTilt(float u01, float tilt) {
		float u = clampf(u01, 0.0f, 1.0f);
		float t = std::abs(tilt);
		if (t <= 1e-4f) return u;

		// Smooth density skew across 0..90%, escalating sharply in the final 10% (90%..100%):
		// At 100%, hard floor at 0.5 eliminates the opposite sector (0% in -5V..0V)
		// and p = 24 places ~93.5% of uniform samples in the extreme 4V..5V band.
		float p = 1.0f + 5.0f * std::min(t, 0.9f);
		float lo = 0.0f;
		if (t > 0.9f) {
			float ramp = (t - 0.9f) * 10.0f; // 0..1 across final 10%
			p += 18.5f * ramp * ramp;
			lo = 0.5f * ramp;
		}

		if (tilt > 0.f) {
			float w = 1.0f - std::pow(1.0f - u, p);
			return lo + (1.0f - lo) * w;
		} else {
			float w = std::pow(u, p);
			return (1.0f - lo) * w;
		}
	}

	static inline float sampleNextWaitCycles(VoiceState& vs, float erratic) {
		if (std::abs(erratic) < 1e-3f) {
			return 1.0f;
		}
		float mag = std::abs(erratic);
		float prob = 0.85f * mag;
		float jitter = 1.0f + (vs.rand01() * 2.0f - 1.0f) * (0.22f * mag);

		if (erratic > 0.f) {
			// CW: occasional clock multiplication (more points/sec, stochastic bursts)
			if (vs.rand01() < prob) {
				float r = vs.rand01();
				float maxMult = 1.5f + 6.5f * mag * mag; // up to 8x
				float mult = 1.5f + r * (maxMult - 1.5f);
				return clampf(jitter / mult, 0.08f, 1.25f);
			}
			return clampf(jitter, 0.5f, 1.25f);
		} else {
			// CCW: occasional clock division (more scattered / sparser points)
			if (vs.rand01() < prob) {
				float r = vs.rand01();
				float maxDiv = 1.5f + 6.5f * mag * mag; // up to /8
				float div = 1.5f + r * (maxDiv - 1.5f);
				return clampf(div * jitter, 0.75f, 10.0f);
			}
			return clampf(jitter, 0.75f, 1.5f);
		}
	}

	void sampleCloudPoint(VoiceState& vs, float shape, float xTilt, float yTilt) {
		float u01, v01;
		if (distributionMode == DIST_GAUSSIAN) {
			// Bates(3) bell-curve approximation in [0, 1]
			u01 = (vs.rand01() + vs.rand01() + vs.rand01()) * (1.0f / 3.0f);
			v01 = (vs.rand01() + vs.rand01() + vs.rand01()) * (1.0f / 3.0f);
		} else {
			u01 = vs.rand01();
			v01 = vs.rand01();
		}

		// Apply X-Tilt and Y-Tilt probability skew in [0, 1]
		u01 = applyTilt(u01, xTilt);
		v01 = applyTilt(v01, yTilt);

		// Map [0, 1] -> [-1, 1] square coordinates
		float sx = 2.0f * u01 - 1.0f;
		float sy = 2.0f * v01 - 1.0f;

		if (distributionMode == DIST_RING) {
			// Push radial density toward the perimeter (nebula shell)
			float r = std::sqrt(sx * sx + sy * sy);
			if (r > 1e-5f) {
				float rNorm = clampf(r, 0.0f, 1.41421356f);
				float rPush = std::pow(rNorm / 1.41421356f, 0.35f) * 1.41421356f;
				float scale = rPush / r;
				sx = clampf(sx * scale, -1.0f, 1.0f);
				sy = clampf(sy * scale, -1.0f, 1.0f);
			}
		}

		// Elliptical-grid mapping from Square [-1, 1]^2 to Unit Circle (radius 1)
		float cx = sx * std::sqrt(std::max(0.0f, 1.0f - 0.5f * sy * sy));
		float cy = sy * std::sqrt(std::max(0.0f, 1.0f - 0.5f * sx * sx));

		// Continuous morph from Square (shape = 0) to Circle (shape = 1)
		vs.baseX = (1.0f - shape) * sx + shape * cx;
		vs.baseY = (1.0f - shape) * sy + shape * cy;
	}

	void process(const ProcessArgs& args) override {
		// Handle Range Button cycling (Very Slow -> LFO -> VCO)
		if (rangeTrigger.process(params[RANGE_PARAM].getValue() > 0.5f)) {
			rangeMode = (RangeMode)((rangeMode + 1) % 3);
		}

		// Update 3-Color Range Halo LED
		lights[RANGE_LIGHT_YELLOW].setBrightness(rangeMode == RANGE_VERY_SLOW ? 1.f : 0.f);
		lights[RANGE_LIGHT_ORANGE].setBrightness(rangeMode == RANGE_LFO ? 1.f : 0.f);
		lights[RANGE_LIGHT_PURPLE].setBrightness(rangeMode == RANGE_VCO ? 1.f : 0.f);

		// Polyphony channel count across all inputs
		int numChannels = 1;
		for (int i = 0; i < INPUTS_LEN; ++i) {
			numChannels = std::max(numChannels, inputs[i].getChannels());
		}

		outputs[X_OUTPUT].setChannels(numChannels);
		outputs[Y_OUTPUT].setChannels(numChannels);
		outputs[TRIG_OUTPUT].setChannels(numChannels);
		outputs[SYNC_OUTPUT].setChannels(numChannels);

		float coarseParam  = params[FREQ_PARAM].getValue();
		float fineParam    = params[FINE_PARAM].getValue();
		float defaultF0    = calculateBaseFrequency(coarseParam, fineParam);

		float erraticParam = params[ERRATIC_PARAM].getValue();
		float shapeParam   = params[SHAPE_PARAM].getValue();
		float xTiltParam   = params[XTILT_PARAM].getValue();
		float yTiltParam   = params[YTILT_PARAM].getValue();
		float spinParam    = params[SPIN_PARAM].getValue();
		float spiralParam  = params[SPIRAL_PARAM].getValue();

		float fTrim       = params[FREQ_TRIM_PARAM].getValue();
		float fmTrim      = params[FM_TRIM_PARAM].getValue();
		float erraticTrim = params[ERRATIC_TRIM_PARAM].getValue();
		float shapeTrim   = params[SHAPE_TRIM_PARAM].getValue();
		float xTiltTrim   = params[XTILT_TRIM_PARAM].getValue();
		float yTiltTrim   = params[YTILT_TRIM_PARAM].getValue();
		float spinTrim    = params[SPIN_TRIM_PARAM].getValue();
		float spiralTrim  = params[SPIRAL_TRIM_PARAM].getValue();

		bool fmConnected   = inputs[FM_CV_INPUT].isConnected();
		bool syncConnected = inputs[SYNC_INPUT].isConnected();

		const float twoPi = (float)(2.0 * M_PI);

		for (int c = 0; c < numChannels; ++c) {
			VoiceState& vs = voices[c];

			// External Hard Frequency Sync
			bool syncTriggered = false;
			if (syncConnected) {
				vs.timeSinceSync += args.sampleTime;
				if (vs.syncTrigger.process(inputs[SYNC_INPUT].getPolyVoltage(c), 0.1f, 2.0f)) {
					if (vs.timeSinceSync > 0.0005f) {
						vs.syncPeriod = vs.timeSinceSync;
					}
					vs.timeSinceSync = 0.f;
					vs.basePhase = 0.f;
					syncTriggered = true;
					vs.syncPulse.trigger(1e-4f);
				}
			} else {
				vs.syncPeriod = 0.f;
			}

			float f0 = (syncConnected && vs.syncPeriod > 0.f) ? (1.f / vs.syncPeriod) : defaultF0;

			// Frequency 1V/Oct modulation
			float freqCv = inputs[FREQ_CV_INPUT].getPolyVoltage(c);
			float fCarrier = f0 * std::pow(2.f, freqCv * fTrim);

			// External Linear FM (only applied when FM CV input is connected)
			float fActual = fCarrier;
			if (fmConnected) {
				float extFmCv = inputs[FM_CV_INPUT].getPolyVoltage(c);
				float scaleHz = (rangeMode == RANGE_VERY_SLOW) ? (fCarrier * 2.f) : (rangeMode == RANGE_LFO ? 100.f : 500.f);
				float deltaF = (extFmCv / 5.f) * fmTrim * scaleHz;
				fActual = std::max(0.0001f, fCarrier + deltaF);
			}

			// Modulated Cloud Parameters
			float erratic = clampf(erraticParam + (inputs[ERRATIC_CV_INPUT].getPolyVoltage(c) / 5.f) * erraticTrim, -1.f, 1.f);
			float shape   = clampf(shapeParam   + (inputs[SHAPE_CV_INPUT].getPolyVoltage(c)   / 5.f) * shapeTrim,    0.f, 1.f);
			float xTilt   = clampf(xTiltParam   + (inputs[XTILT_CV_INPUT].getPolyVoltage(c)   / 5.f) * xTiltTrim,   -1.f, 1.f);
			float yTilt   = clampf(yTiltParam   + (inputs[YTILT_CV_INPUT].getPolyVoltage(c)   / 5.f) * yTiltTrim,   -1.f, 1.f);
			float spin    = clampf(spinParam    + (inputs[SPIN_CV_INPUT].getPolyVoltage(c)    / 5.f) * spinTrim,    -1.f, 1.f);
			float spiral  = clampf(spiralParam  + (inputs[SPIRAL_CV_INPUT].getPolyVoltage(c)  / 5.f) * spiralTrim,  -1.f, 1.f);

			// Advance master phase & stochastic event accumulator
			float dPhase = fActual * args.sampleTime;
			vs.basePhase += dPhase;
			if (vs.basePhase >= 1.f) {
				vs.basePhase -= std::floor(vs.basePhase);
				if (!syncTriggered) {
					vs.syncPulse.trigger(1e-4f);
				}
			}

			vs.eventAccum += dPhase;
			if (!vs.initialized || vs.eventAccum >= vs.nextWaitCycles || syncTriggered) {
				if (!vs.initialized) {
					vs.initialized = true;
					vs.eventAccum = 0.f;
				} else if (syncTriggered) {
					vs.eventAccum = 0.f;
				} else {
					vs.eventAccum -= vs.nextWaitCycles;
					if (vs.eventAccum < 0.f || vs.eventAccum > 2.f) vs.eventAccum = 0.f;
				}
				sampleCloudPoint(vs, shape, xTilt, yTilt);
				vs.nextWaitCycles = sampleNextWaitCycles(vs, erratic);
				vs.trigPulse.trigger(1e-3f);
			}

			// Integrate slow non-linear Spin (CW = positive CW rotation, CCW = negative)
			float spinHz = ((spin >= 0.f) ? 1.f : -1.f) * 0.5f * std::pow(std::abs(spin), 1.5f);
			vs.spinAngle += twoPi * spinHz * args.sampleTime;
			vs.spinAngle = std::fmod(vs.spinAngle, twoPi);

			// Integrate slow non-linear Archimedean Spiral (CW = inwards, CCW = outwards)
			float spiralHz = ((spiral >= 0.f) ? 1.f : -1.f) * 0.5f * std::pow(std::abs(spiral), 1.5f);
			vs.spiralPhase += spiralHz * args.sampleTime;
			vs.spiralPhase -= std::floor(vs.spiralPhase);

			float px = vs.baseX;
			float py = vs.baseY;

			// Apply Archimedean Spiral drift when Spiral != 0
			if (std::abs(spiral) > 1e-4f) {
				float rBase = std::sqrt(px * px + py * py);
				float thetaBase = std::atan2(py, px);
				float maxR = (shape > 0.5f) ? 1.0f : std::max(rBase, 1.0f);
				float rNorm = (maxR > 1e-5f) ? clampf(rBase / maxR, 0.0f, 1.0f) : 0.0f;

				// CW (spiral > 0): spiralPhase increases [0..1) -> r decreases (spirals inwards)
				// CCW (spiral < 0): spiralPhase decreases -> -spiralPhase increases -> r increases (spirals outwards)
				float rShifted = rNorm - vs.spiralPhase;
				rShifted -= std::floor(rShifted);

				// Archimedean angular coupling: Δθ proportional to Δr (2 turns across full radius)
				float dR = rShifted - rNorm;
				float thetaSpiral = thetaBase + twoPi * 2.0f * dR;
				float rFinal = rShifted * maxR;
				px = clampf(rFinal * std::cos(thetaSpiral), -1.0f, 1.0f);
				py = clampf(rFinal * std::sin(thetaSpiral), -1.0f, 1.0f);
			}

			// Apply Spin rotation (CW for spinAngle > 0 in standard +X right, +Y up XY plane)
			if (std::abs(vs.spinAngle) > 1e-5f) {
				float cA = std::cos(vs.spinAngle);
				float sA = std::sin(vs.spinAngle);
				float rx = px * cA + py * sA;
				float ry = -px * sA + py * cA;
				px = clampf(rx, -1.0f, 1.0f);
				py = clampf(ry, -1.0f, 1.0f);
			}

			outputs[X_OUTPUT].setVoltage(scaleNormToVoltage(px), c);
			outputs[Y_OUTPUT].setVoltage(scaleNormToVoltage(py), c);
			outputs[TRIG_OUTPUT].setVoltage(vs.trigPulse.process(args.sampleTime) ? 10.f : 0.f, c);
			outputs[SYNC_OUTPUT].setVoltage(vs.syncPulse.process(args.sampleTime) ? 10.f : 0.f, c);
		}
	}

	json_t* dataToJson() override {
		json_t* rootJ = json_object();
		json_object_set_new(rootJ, "rangeMode", json_integer((int)rangeMode));
		json_object_set_new(rootJ, "voltageRange", json_integer((int)voltageRange));
		json_object_set_new(rootJ, "distributionMode", json_integer((int)distributionMode));
		json_object_set_new(rootJ, "skinTheme", json_integer((int)skinTheme));
		return rootJ;
	}

	void dataFromJson(json_t* rootJ) override {
		json_t* rmJ = json_object_get(rootJ, "rangeMode");
		if (rmJ) rangeMode = (RangeMode)json_integer_value(rmJ);

		json_t* vrJ = json_object_get(rootJ, "voltageRange");
		if (vrJ) voltageRange = (VoltageRange)json_integer_value(vrJ);

		json_t* dmJ = json_object_get(rootJ, "distributionMode");
		if (dmJ) distributionMode = (DistributionMode)json_integer_value(dmJ);

		json_t* stJ = json_object_get(rootJ, "skinTheme");
		if (stJ) skinTheme = (SkinTheme)json_integer_value(stJ);
	}
};

// ── Custom Hardware Widgets per docs/module_design.md Section 5 ──
struct NephelePort : app::SvgPort {
	NephelePort() { setSvg(Svg::load(asset::plugin(pluginInstance, "res/3_5mm_jacks.svg"))); }
};

struct NepheleKnob : RoundKnob {
	NepheleKnob() {
		setSvg(Svg::load(asset::plugin(pluginInstance, "res/knob.svg")));
		bg->setSvg(Svg::load(asset::plugin(pluginInstance, "res/knob_bg.svg")));
	}
};

struct NepheleTrimpot : RoundKnob {
	NepheleTrimpot() {
		setSvg(Svg::load(asset::plugin(pluginInstance, "res/tinyknob.svg")));
		bg->setSvg(Svg::load(asset::plugin(pluginInstance, "res/tinyknob_bg.svg")));
	}
};

struct NepheleButton : app::SvgSwitch {
	NepheleButton() {
		momentary = true;
		addFrame(Svg::load(asset::plugin(pluginInstance, "res/button_gray_0.svg")));
		addFrame(Svg::load(asset::plugin(pluginInstance, "res/button_gray_1.svg")));
	}
};

struct NepheleRangeLightRing : ModuleLightWidget {
	NepheleRangeLightRing() {
		box.size = mm2px(Vec(11.0f, 11.0f));
		addBaseColor(nvgRGBA(0xe1, 0xbe, 0x6a, 0xff)); // State 0: Warm Gold (Very Slow)
		addBaseColor(nvgRGBA(0x40, 0xb0, 0xa6, 0xff)); // State 1: Teal (LFO)
		addBaseColor(nvgRGBA(0xd3, 0x5f, 0xb7, 0xff)); // State 2: Magenta (VCO)
	}

	void drawBackground(const DrawArgs& args) override {
		Vec c = box.size.div(2.f);
		float r = mm2px(4.12f);
		float w = mm2px(1.40f);
		nvgBeginPath(args.vg);
		nvgCircle(args.vg, c.x, c.y, r);
		nvgStrokeColor(args.vg, nvgRGBA(0x22, 0x22, 0x22, 0x99));
		nvgStrokeWidth(args.vg, w);
		nvgStroke(args.vg);
	}

	void drawLight(const DrawArgs& args) override {
		if (color.a <= 0.0f) return;
		Vec c = box.size.div(2.f);
		float r = mm2px(4.12f);
		float w = mm2px(1.40f);
		nvgBeginPath(args.vg);
		nvgCircle(args.vg, c.x, c.y, r);
		nvgStrokeColor(args.vg, color);
		nvgStrokeWidth(args.vg, w);
		nvgStroke(args.vg);
	}

	void drawHalo(const DrawArgs& args) override {
		if (color.a <= 0.0f) return;
		Vec c = box.size.div(2.f);
		float r = mm2px(4.12f);
		float haloW = mm2px(1.00f);
		NVGcolor haloColor = color;
		haloColor.a *= 0.175f;
		nvgBeginPath(args.vg);
		nvgCircle(args.vg, c.x, c.y, r);
		nvgStrokeColor(args.vg, haloColor);
		nvgStrokeWidth(args.vg, mm2px(1.40f) + haloW);
		nvgStroke(args.vg);
	}
};

struct NepheleWidget : ModuleWidget {
	SvgPanel* panel = nullptr;
	Nephele::SkinTheme currentTheme = Nephele::THEME_MEDIUM;

	void setTheme(Nephele::SkinTheme theme) {
		currentTheme = theme;
		if (panel) {
			std::string path;
			switch (theme) {
				case Nephele::THEME_LIGHT:
					path = asset::plugin(pluginInstance, "res/Nephele_Light.svg");
					break;
				case Nephele::THEME_DARK:
					path = asset::plugin(pluginInstance, "res/Nephele_Dark.svg");
					break;
				case Nephele::THEME_MEDIUM:
				default:
					path = asset::plugin(pluginInstance, "res/Nephele.svg");
					break;
			}
			panel->setBackground(Svg::load(path));
		}
	}

	void step() override {
		ModuleWidget::step();
		auto* mod = dynamic_cast<Nephele*>(module);
		if (mod && mod->skinTheme != currentTheme) {
			setTheme(mod->skinTheme);
		}
	}

	void appendContextMenu(ui::Menu* menu) override {
		auto* mod = dynamic_cast<Nephele*>(this->module);
		if (!mod) return;

		menu->addChild(new MenuSeparator());
		menu->addChild(createMenuLabel("Oscillator Range"));

		const char* oscRangeLabels[] = {
			"Very Slow (600s - 0.1s)",
			"LFO (0.01 - 200 Hz)",
			"VCO (150 Hz - 2 kHz)"
		};

		for (int i = 0; i < 3; ++i) {
			Nephele::RangeMode mode = (Nephele::RangeMode)i;
			menu->addChild(createCheckMenuItem(oscRangeLabels[i], "",
				[=]() { return mod->rangeMode == mode; },
				[=]() { mod->rangeMode = mode; }
			));
		}

		menu->addChild(new MenuSeparator());
		menu->addChild(createMenuLabel("Cloud Distribution"));

		static const char* distLabels[] = {
			"Uniform (Default)",
			"Gaussian (Center-Weighted)",
			"Ring (Edge-Weighted)"
		};

		for (int i = 0; i < Nephele::NUM_DISTRIBUTIONS; ++i) {
			Nephele::DistributionMode dm = (Nephele::DistributionMode)i;
			menu->addChild(createCheckMenuItem(distLabels[i], "",
				[=]() { return mod->distributionMode == dm; },
				[=]() { mod->distributionMode = dm; }
			));
		}

		menu->addChild(new MenuSeparator());
		menu->addChild(createMenuLabel("Voltage Range"));

		static const char* voltRangeLabels[] = {
			"0 to 1V",
			"±1V",
			"0 to 5V",
			"±5V (Default)",
			"0 to 10V",
			"±10V"
		};

		for (int i = 0; i < Nephele::NUM_RANGES; ++i) {
			Nephele::VoltageRange vr = (Nephele::VoltageRange)i;
			menu->addChild(createCheckMenuItem(voltRangeLabels[i], "",
				[=]() { return mod->voltageRange == vr; },
				[=]() { mod->voltageRange = vr; }
			));
		}

		menu->addChild(new MenuSeparator());
		menu->addChild(createMenuLabel("Skin"));

		static const char* skinLabels[] = {
			"Medium (Default)",
			"Light",
			"Dark"
		};

		for (int i = 0; i < 3; ++i) {
			Nephele::SkinTheme theme = (Nephele::SkinTheme)i;
			menu->addChild(createCheckMenuItem(skinLabels[i], "",
				[=]() { return mod->skinTheme == theme; },
				[=]() {
					mod->skinTheme = theme;
					setTheme(theme);
				}
			));
		}
	}

	NepheleWidget(Nephele* module) {
		setModule(module);
		panel = new SvgPanel();
		Nephele::SkinTheme initTheme = module ? module->skinTheme : Nephele::THEME_MEDIUM;
		currentTheme = initTheme;
		std::string initPath;
		switch (initTheme) {
			case Nephele::THEME_LIGHT:
				initPath = asset::plugin(pluginInstance, "res/Nephele_Light.svg");
				break;
			case Nephele::THEME_DARK:
				initPath = asset::plugin(pluginInstance, "res/Nephele_Dark.svg");
				break;
			case Nephele::THEME_MEDIUM:
			default:
				initPath = asset::plugin(pluginInstance, "res/Nephele.svg");
				break;
		}
		panel->setBackground(Svg::load(initPath));
		setPanel(panel);

		// Main Knob 3-Column Grid
		const float knobX[3] = {12.00f, 30.48f, 48.96f};
		// CV 4-Column Grid
		const float cvX[4] = {7.00f, 22.653f, 38.307f, 53.96f};
		// Bottom 5-Column I/O Grid
		const float botX[5] = {7.00f, 18.74f, 30.48f, 42.22f, 53.96f};

		// Row 1 (Y = 18.00 mm): FREQ, RANGE, FINE
		addParam(createParamCentered<NepheleKnob>(mm2px(Vec(knobX[0], 18.00f)), module, Nephele::FREQ_PARAM));
		addChild(createLightCentered<NepheleRangeLightRing>(mm2px(Vec(knobX[1], 18.00f)), module, Nephele::RANGE_LIGHT_YELLOW));
		addParam(createParamCentered<NepheleButton>(mm2px(Vec(knobX[1], 18.00f)), module, Nephele::RANGE_PARAM));
		addParam(createParamCentered<NepheleKnob>(mm2px(Vec(knobX[2], 18.00f)), module, Nephele::FINE_PARAM));

		// Row 2 (Y = 34.00 mm): ERRATIC, SHAPE, X-TILT
		addParam(createParamCentered<NepheleKnob>(mm2px(Vec(knobX[0], 34.00f)), module, Nephele::ERRATIC_PARAM));
		addParam(createParamCentered<NepheleKnob>(mm2px(Vec(knobX[1], 34.00f)), module, Nephele::SHAPE_PARAM));
		addParam(createParamCentered<NepheleKnob>(mm2px(Vec(knobX[2], 34.00f)), module, Nephele::XTILT_PARAM));

		// Row 3 (Y = 50.00 mm): Y-TILT, SPIN, SPIRAL
		addParam(createParamCentered<NepheleKnob>(mm2px(Vec(knobX[0], 50.00f)), module, Nephele::YTILT_PARAM));
		addParam(createParamCentered<NepheleKnob>(mm2px(Vec(knobX[1], 50.00f)), module, Nephele::SPIN_PARAM));
		addParam(createParamCentered<NepheleKnob>(mm2px(Vec(knobX[2], 50.00f)), module, Nephele::SPIRAL_PARAM));

		// Zone 3: CV Attenuverters
		// Row 1 (Y = 65.50 mm): FREQ, FM, ERRATIC, SHAPE
		addParam(createParamCentered<NepheleTrimpot>(mm2px(Vec(cvX[0], 65.50f)), module, Nephele::FREQ_TRIM_PARAM));
		addParam(createParamCentered<NepheleTrimpot>(mm2px(Vec(cvX[1], 65.50f)), module, Nephele::FM_TRIM_PARAM));
		addParam(createParamCentered<NepheleTrimpot>(mm2px(Vec(cvX[2], 65.50f)), module, Nephele::ERRATIC_TRIM_PARAM));
		addParam(createParamCentered<NepheleTrimpot>(mm2px(Vec(cvX[3], 65.50f)), module, Nephele::SHAPE_TRIM_PARAM));

		// Row 2 (Y = 76.00 mm): X-TILT, Y-TILT, SPIN, SPIRAL
		addParam(createParamCentered<NepheleTrimpot>(mm2px(Vec(cvX[0], 76.00f)), module, Nephele::XTILT_TRIM_PARAM));
		addParam(createParamCentered<NepheleTrimpot>(mm2px(Vec(cvX[1], 76.00f)), module, Nephele::YTILT_TRIM_PARAM));
		addParam(createParamCentered<NepheleTrimpot>(mm2px(Vec(cvX[2], 76.00f)), module, Nephele::SPIN_TRIM_PARAM));
		addParam(createParamCentered<NepheleTrimpot>(mm2px(Vec(cvX[3], 76.00f)), module, Nephele::SPIRAL_TRIM_PARAM));

		// Zone 4: I/O Jacks
		// Row 1 (Y = 91.00 mm): FREQ, FM, ERRATIC, SHAPE
		addInput(createInputCentered<NephelePort>(mm2px(Vec(cvX[0], 91.00f)), module, Nephele::FREQ_CV_INPUT));
		addInput(createInputCentered<NephelePort>(mm2px(Vec(cvX[1], 91.00f)), module, Nephele::FM_CV_INPUT));
		addInput(createInputCentered<NephelePort>(mm2px(Vec(cvX[2], 91.00f)), module, Nephele::ERRATIC_CV_INPUT));
		addInput(createInputCentered<NephelePort>(mm2px(Vec(cvX[3], 91.00f)), module, Nephele::SHAPE_CV_INPUT));

		// Row 2 (Y = 104.00 mm): X-TILT, Y-TILT, SPIN, SPIRAL
		addInput(createInputCentered<NephelePort>(mm2px(Vec(cvX[0], 104.00f)), module, Nephele::XTILT_CV_INPUT));
		addInput(createInputCentered<NephelePort>(mm2px(Vec(cvX[1], 104.00f)), module, Nephele::YTILT_CV_INPUT));
		addInput(createInputCentered<NephelePort>(mm2px(Vec(cvX[2], 104.00f)), module, Nephele::SPIN_CV_INPUT));
		addInput(createInputCentered<NephelePort>(mm2px(Vec(cvX[3], 104.00f)), module, Nephele::SPIRAL_CV_INPUT));

		// Row 3 (Y = 117.00 mm): SYNC IN, X, Y, TRIG, SYNC OUT
		addInput(createInputCentered<NephelePort>(mm2px(Vec(botX[0], 117.00f)), module, Nephele::SYNC_INPUT));
		addOutput(createOutputCentered<NephelePort>(mm2px(Vec(botX[1], 117.00f)), module, Nephele::X_OUTPUT));
		addOutput(createOutputCentered<NephelePort>(mm2px(Vec(botX[2], 117.00f)), module, Nephele::Y_OUTPUT));
		addOutput(createOutputCentered<NephelePort>(mm2px(Vec(botX[3], 117.00f)), module, Nephele::TRIG_OUTPUT));
		addOutput(createOutputCentered<NephelePort>(mm2px(Vec(botX[4], 117.00f)), module, Nephele::SYNC_OUTPUT));
	}
};

Model* modelNephele = createModel<Nephele, NepheleWidget>("Nephele");
