#include "plugin.hpp"
#include <cmath>
#include <algorithm>
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>
#include <deque>

#ifndef M_PI
#define M_PI 3.14159265358979323846
#endif

namespace {

inline float clampf(float v, float lo, float hi) {
	return std::max(lo, std::min(v, hi));
}

// Convert Hue (0..360), Saturation (0..1), Value (0..1) to NVGcolor with alpha
inline NVGcolor hsvToNvgColor(float h, float s, float v, float a) {
	float c = v * s;
	float x = c * (1.0f - std::abs(std::fmod(h / 60.0f, 2.0f) - 1.0f));
	float m = v - c;
	float r = 0.f, g = 0.f, b = 0.f;
	if (h >= 0.f && h < 60.f) {
		r = c; g = x; b = 0.f;
	} else if (h >= 60.f && h < 120.f) {
		r = x; g = c; b = 0.f;
	} else if (h >= 120.f && h < 180.f) {
		r = 0.f; g = c; b = x;
	} else if (h >= 180.f && h < 240.f) {
		r = 0.f; g = x; b = c;
	} else if (h >= 240.f && h < 300.f) {
		r = x; g = 0.f; b = c;
	} else {
		r = c; g = 0.f; b = x;
	}
	return nvgRGBAf(r + m, g + m, b + m, a);
}

struct SpeakerCoord {
	const char* label;
	float x;
	float y;
};

struct LayoutSpec {
	int numSpeakers;
	float scale;
	bool isBinaural;
	SpeakerCoord speakers[16];
};

static const LayoutSpec LAYOUT_SPECS[15] = {
	// 0: Stereo (2-CH)
	{
		2, 4.0f, false,
		{
			{"Left", -1.000f, 0.000f},
			{"Right", +1.000f, 0.000f}
		}
	},
	// 1: Stereo Binaural (2-CH)
	{
		2, 4.0f, true,
		{
			{"Left Ear", -1.000f, 0.000f},
			{"Right Ear", +1.000f, 0.000f}
		}
	},
	// 2: 4-CH Room
	{
		4, 5.0f, false,
		{
			{"FL", -0.750f, +0.750f},
			{"FR", +0.750f, +0.750f},
			{"RL", -0.750f, -0.750f},
			{"RR", +0.750f, -0.750f}
		}
	},
	// 3: 4-CH Circle
	{
		4, 5.0f, false,
		{
			{"FL", -0.750f, +0.750f},
			{"FR", +0.750f, +0.750f},
			{"RR", +0.750f, -0.750f},
			{"RL", -0.750f, -0.750f}
		}
	},
	// 4: 4-CH Center
	{
		4, 5.0f, false,
		{
			{"Front", 0.000f, +1.000f},
			{"Right", +1.000f, 0.000f},
			{"Back", 0.000f, -1.000f},
			{"Left", -1.000f, 0.000f}
		}
	},
	// 5: 5.0 Surround (5-CH, ITU-R BS.775 standard 5.1 minus LFE: L -30 deg, R +30 deg, C 0 deg, Ls -110 deg, Rs +110 deg)
	{
		5, 6.0f, false,
		{
			{"L",  -0.5000f, +0.8660f},
			{"R",  +0.5000f, +0.8660f},
			{"C",   0.0000f, +1.0000f},
			{"Ls", -0.9397f, -0.3420f},
			{"Rs", +0.9397f, -0.3420f}
		}
	},
	// 6: 6-CH Room
	{
		6, 7.0f, false,
		{
			{"FL", -0.750f, +0.820f},
			{"FR", +0.750f, +0.820f},
			{"SL", -0.880f, 0.000f},
			{"SR", +0.880f, 0.000f},
			{"RL", -0.750f, -0.820f},
			{"RR", +0.750f, -0.820f}
		}
	},
	// 7: 6-CH Circle
	{
		6, 7.0f, false,
		{
			{"FL", -0.750f, +0.820f},
			{"FR", +0.750f, +0.820f},
			{"SR", +0.880f, 0.000f},
			{"RR", +0.750f, -0.820f},
			{"RL", -0.750f, -0.820f},
			{"SL", -0.880f, 0.000f}
		}
	},
	// 8: 6-CH Center
	{
		6, 7.0f, false,
		{
			{"Front", 0.000f, +1.000f},
			{"FR", +0.866f, +0.500f},
			{"RR", +0.866f, -0.500f},
			{"Back", 0.000f, -1.000f},
			{"RL", -0.866f, -0.500f},
			{"FL", -0.866f, +0.500f}
		}
	},
	// 9: 8-CH Room
	{
		8, 8.0f, false,
		{
			{"FL", -0.450f, +0.880f},
			{"FR", +0.450f, +0.880f},
			{"Side-UL", -0.880f, +0.380f},
			{"Side-UR", +0.880f, +0.380f},
			{"Side-DL", -0.880f, -0.380f},
			{"Side-DR", +0.880f, -0.380f},
			{"RL", -0.450f, -0.880f},
			{"RR", +0.450f, -0.880f}
		}
	},
	// 10: 8-CH Circle
	{
		8, 8.0f, false,
		{
			{"FL", -0.450f, +0.880f},
			{"FR", +0.450f, +0.880f},
			{"Side-UR", +0.880f, +0.380f},
			{"Side-DR", +0.880f, -0.380f},
			{"RR", +0.450f, -0.880f},
			{"RL", -0.450f, -0.880f},
			{"Side-DL", -0.880f, -0.380f},
			{"Side-UL", -0.880f, +0.380f}
		}
	},
	// 11: 8-CH Center
	{
		8, 8.0f, false,
		{
			{"Front", 0.000f, +1.000f},
			{"FR", +0.707f, +0.707f},
			{"Right", +1.000f, 0.000f},
			{"RR", +0.707f, -0.707f},
			{"Back", 0.000f, -1.000f},
			{"RL", -0.707f, -0.707f},
			{"Left", -1.000f, 0.000f},
			{"FL", -0.707f, +0.707f}
		}
	},
	// 12: 16-CH Room (8 symmetric L/R pairs Front-to-Rear at +/-11.25, 33.75, 56.25, 78.75, 101.25, 123.75, 146.25, 168.75 deg)
	{
		16, 14.0f, false,
		{
			{"FL1", -0.1951f, +0.9808f},
			{"FR1", +0.1951f, +0.9808f},
			{"FL2", -0.5556f, +0.8315f},
			{"FR2", +0.5556f, +0.8315f},
			{"SL1", -0.8315f, +0.5556f},
			{"SR1", +0.8315f, +0.5556f},
			{"SL2", -0.9808f, +0.1951f},
			{"SR2", +0.9808f, +0.1951f},
			{"SL3", -0.9808f, -0.1951f},
			{"SR3", +0.9808f, -0.1951f},
			{"SL4", -0.8315f, -0.5556f},
			{"SR4", +0.8315f, -0.5556f},
			{"RL2", -0.5556f, -0.8315f},
			{"RR2", +0.5556f, -0.8315f},
			{"RL1", -0.1951f, -0.9808f},
			{"RR1", +0.1951f, -0.9808f}
		}
	},
	// 13: 16-CH Circle (Clockwise from Front-Left -11.25 deg)
	{
		16, 14.0f, false,
		{
			{"1", -0.1951f, +0.9808f},
			{"2", +0.1951f, +0.9808f},
			{"3", +0.5556f, +0.8315f},
			{"4", +0.8315f, +0.5556f},
			{"5", +0.9808f, +0.1951f},
			{"6", +0.9808f, -0.1951f},
			{"7", +0.8315f, -0.5556f},
			{"8", +0.5556f, -0.8315f},
			{"9", +0.1951f, -0.9808f},
			{"10", -0.1951f, -0.9808f},
			{"11", -0.5556f, -0.8315f},
			{"12", -0.8315f, -0.5556f},
			{"13", -0.9808f, -0.1951f},
			{"14", -0.9808f, +0.1951f},
			{"15", -0.8315f, +0.5556f},
			{"16", -0.5556f, +0.8315f}
		}
	},
	// 14: 16-CH Center (Regular 16-gon starting at Front (0, +1) clockwise every 22.5 deg)
	{
		16, 14.0f, false,
		{
			{"Front",  0.0000f, +1.0000f},
			{"2",     +0.3827f, +0.9239f},
			{"3",     +0.7071f, +0.7071f},
			{"4",     +0.9239f, +0.3827f},
			{"Right", +1.0000f,  0.0000f},
			{"6",     +0.9239f, -0.3827f},
			{"7",     +0.7071f, -0.7071f},
			{"8",     +0.3827f, -0.9239f},
			{"Back",   0.0000f, -1.0000f},
			{"10",    -0.3827f, -0.9239f},
			{"11",    -0.7071f, -0.7071f},
			{"12",    -0.9239f, -0.3827f},
			{"Left",  -1.0000f,  0.0000f},
			{"14",    -0.9239f, +0.3827f},
			{"15",    -0.7071f, +0.7071f},
			{"16",    -0.3827f, +0.9239f}
		}
	}
};

struct FirstOrderFilterState {
	float prevX = 0.0f;
	float prevY = 0.0f;

	void reset() {
		prevX = 0.0f;
		prevY = 0.0f;
	}

	inline float processBilinearHighShelf(float x, float alpha, float beta) {
		float inv1pB = 1.0f / (1.0f + beta);
		float b0 = (1.0f + alpha * beta) * inv1pB;
		float b1 = (1.0f - alpha * beta) * inv1pB;
		float a1 = (1.0f - beta) * inv1pB;
		float y = b0 * x + b1 * prevX - a1 * prevY;
		prevX = x;
		prevY = y;
		return y;
	}
};

struct BiquadState {
	float x1 = 0.0f;
	float x2 = 0.0f;
	float y1 = 0.0f;
	float y2 = 0.0f;

	void reset() {
		x1 = 0.0f;
		x2 = 0.0f;
		y1 = 0.0f;
		y2 = 0.0f;
	}

	inline float process(float x, float b0, float b1, float b2, float a1, float a2) {
		float y = b0 * x + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2;
		x2 = x1;
		x1 = x;
		y2 = y1;
		y1 = y;
		return y;
	}
};

// Real-time audio-rate binaural panner combining:
// 1) Woodworth spherical-head ITD with 4-point cubic Hermite fractional delay
// 2) Brown-Duda (1998) bilinear head-shadow filter per ear
// 3) Front/back pinna spectral tilt + notch cues
// 4) Equal-power broadband ILD
struct BinauralPanner {
	static const int BUF_SIZE = 512;
	static const int BUF_MASK = 511;

	float buf[BUF_SIZE] = {};
	int writeIdx = 0;
	float smoothedItdSamples = 0.0f;

	FirstOrderFilterState headShadowL;
	FirstOrderFilterState headShadowR;
	FirstOrderFilterState pinnaShelfL;
	FirstOrderFilterState pinnaShelfR;
	BiquadState pinnaNotchL;
	BiquadState pinnaNotchR;

	void reset() {
		std::memset(buf, 0, sizeof(buf));
		writeIdx = 0;
		smoothedItdSamples = 0.0f;
		headShadowL.reset();
		headShadowR.reset();
		pinnaShelfL.reset();
		pinnaShelfR.reset();
		pinnaNotchL.reset();
		pinnaNotchR.reset();
	}

	inline void pushSample(float x) {
		writeIdx = (writeIdx + 1) & BUF_MASK;
		buf[writeIdx] = x;
	}

	inline float readCubic(float delay) const {
		float d = clampf(delay, 2.0f, 508.0f);
		int dInt = (int)std::floor(d);
		float frac = d - (float)dInt;

		float ym1 = buf[(writeIdx - dInt + 1) & BUF_MASK];
		float y0  = buf[(writeIdx - dInt) & BUF_MASK];
		float y1  = buf[(writeIdx - dInt - 1) & BUF_MASK];
		float y2  = buf[(writeIdx - dInt - 2) & BUF_MASK];

		float c0 = y0;
		float c1 = 0.5f * (y1 - ym1);
		float c2 = ym1 - 2.5f * y0 + 2.0f * y1 - 0.5f * y2;
		float c3 = 0.5f * (y2 - ym1) + 1.5f * (y0 - y1);
		return ((c3 * frac + c2) * frac + c1) * frac + c0;
	}

	void process(float audioIn, float x, float y, float focus, float center,
				 float sampleRate, float sampleTime, float& outL, float& outR) {
		pushSample(audioIn);

		// Localization scaling from Focus & Center
		float focusNorm = clampf(focus / 100.0f, 0.0f, 1.0f);
		float centerNorm = clampf(center / 100.0f, 0.0f, 1.0f);
		float rSq = clampf(x * x + y * y, 0.0f, 1.0f);
		float proximity = 1.0f - rSq;
		float loc = clampf((0.45f + 0.55f * std::sqrt(focusNorm)) * (1.0f - 0.35f * centerNorm * proximity), 0.20f, 1.0f);
		float lat = clampf(x * loc, -1.0f, 1.0f);
		float fb  = clampf(y * loc, -1.0f, 1.0f);

		// 1. Woodworth ITD fractional delay (a / c = 0.0875 / 343 = 0.000255102 s)
		float absLat = std::abs(lat);
		float itdSec = 0.000255102f * (std::asin(absLat) + absLat);
		float targetItdSamples = ((lat >= 0.0f) ? itdSec : -itdSec) * sampleRate;
		float itdAlpha = clampf(sampleTime / 0.002f, 0.0f, 1.0f);
		smoothedItdSamples += (targetItdSamples - smoothedItdSamples) * itdAlpha;

		float baseDelay = clampf(0.00040f * sampleRate, 2.0f, 200.0f);
		float delayL = clampf(baseDelay + 0.5f * smoothedItdSamples, 2.0f, 508.0f);
		float delayR = clampf(baseDelay - 0.5f * smoothedItdSamples, 2.0f, 508.0f);

		float sigL = readCubic(delayL);
		float sigR = readCubic(delayR);

		// 2. Brown-Duda (1998) bilinear head-shadow high-shelf (omega0 = 7840 rad/s)
		float betaHead = (2.0f * sampleRate) / 7840.0f;
		float uL = -lat;
		float uR = +lat;
		float dbHFL = 9.1f * uL - 5.9f * uL * uL;
		float dbHFR = 9.1f * uR - 5.9f * uR * uR;
		float alphaL = std::pow(10.0f, dbHFL / 20.0f);
		float alphaR = std::pow(10.0f, dbHFR / 20.0f);

		sigL = headShadowL.processBilinearHighShelf(sigL, alphaL, betaHead);
		sigR = headShadowR.processBilinearHighShelf(sigR, alphaR, betaHead);

		// 3. Front-Back Pinna Spectral Cue (first-order 2800 Hz high-shelf + RBJ pinna notch)
		float betaPinna = (2.0f * sampleRate) / (2.0f * (float)M_PI * 2800.0f);
		float dbFB = (fb >= 0.0f) ? (1.5f * fb) : (7.5f * fb);
		float alphaFB = std::pow(10.0f, dbFB / 20.0f);

		sigL = pinnaShelfL.processBilinearHighShelf(sigL, alphaFB, betaPinna);
		sigR = pinnaShelfR.processBilinearHighShelf(sigR, alphaFB, betaPinna);

		float absFB = std::abs(fb);
		float rawNotchFreq = (fb >= 0.0f) ? 7500.0f : 4000.0f;
		float notchFreq = clampf(rawNotchFreq, 100.0f, 0.42f * sampleRate);
		float notchQ = (fb >= 0.0f) ? 2.5f : 2.0f;
		float notchDb = (fb >= 0.0f) ? (-3.0f * absFB) : (-4.5f * absFB);
		float A = std::pow(10.0f, notchDb / 40.0f);
		float w0 = 2.0f * (float)M_PI * notchFreq * sampleTime;
		float cosW0 = std::cos(w0);
		float alphaQ = std::sin(w0) / (2.0f * notchQ);

		float a0Inv = 1.0f / (1.0f + alphaQ / A);
		float b0 = (1.0f + alphaQ * A) * a0Inv;
		float b1 = (-2.0f * cosW0) * a0Inv;
		float b2 = (1.0f - alphaQ * A) * a0Inv;
		float a1 = (-2.0f * cosW0) * a0Inv;
		float a2 = (1.0f - alphaQ / A) * a0Inv;

		sigL = pinnaNotchL.process(sigL, b0, b1, b2, a1, a2);
		sigR = pinnaNotchR.process(sigR, b0, b1, b2, a1, a2);

		// 4. Equal-power broadband ILD gain preserving low-frequency floor for clear ITD
		float pan = clampf(0.5f * (1.0f + lat), 0.0f, 1.0f);
		float angle = (0.18f + 0.64f * pan) * (float)(M_PI * 0.5);
		float gL = std::cos(angle);
		float gR = std::sin(angle);

		outL = sigL * gL;
		outR = sigR * gR;
	}
};

} // namespace

struct PanopticonXL : Module {
	enum ParamIds {
		LAYOUT_PARAM,

		// Visual customization parameters
		PUCK_OPACITY_PARAM,    // LOCATION
		TRAIL_OPACITY_PARAM,   // TRAIL
		TRAIL_LENGTH_PARAM,    // LENGTH
		SPEAKER_OPACITY_PARAM, // SPEAKERS
		GLOW_INTENSITY_PARAM,  // SPEAKER GLOW
		FIELD_OPACITY_PARAM,   // FIELD

		PARAMS_LEN
	};

	enum InputIds {
		AUDIO_INPUT,
		X_INPUT,
		Y_INPUT,
		ROTATION_INPUT,
		FOCUS_INPUT,
		CENTER_INPUT,
		SMOOTH_INPUT,
		INPUTS_LEN
	};

	enum OutputIds {
		AUDIO_OUTPUT_1,
		AUDIO_OUTPUT_2,
		AUDIO_OUTPUT_3,
		AUDIO_OUTPUT_4,
		AUDIO_OUTPUT_5,
		AUDIO_OUTPUT_6,
		AUDIO_OUTPUT_7,
		AUDIO_OUTPUT_8,
		AUDIO_OUTPUT_9,
		AUDIO_OUTPUT_10,
		AUDIO_OUTPUT_11,
		AUDIO_OUTPUT_12,
		AUDIO_OUTPUT_13,
		AUDIO_OUTPUT_14,
		AUDIO_OUTPUT_15,
		AUDIO_OUTPUT_16,
		OUTPUTS_LEN
	};

	enum LightIds {
		LIGHTS_LEN
	};

	enum SpeakerLayoutId {
		LAYOUT_2CH = 0,
		LAYOUT_2CH_BINAURAL = 1,
		LAYOUT_4CH_ROOM = 2,
		LAYOUT_4CH_CIRCLE = 3,
		LAYOUT_4CH_CENTER = 4,
		LAYOUT_5CH_SURROUND = 5,
		LAYOUT_6CH_ROOM = 6,
		LAYOUT_6CH_CIRCLE = 7,
		LAYOUT_6CH_CENTER = 8,
		LAYOUT_8CH_ROOM = 9,
		LAYOUT_8CH_CIRCLE = 10,
		LAYOUT_8CH_CENTER = 11,
		LAYOUT_16CH_ROOM = 12,
		LAYOUT_16CH_CIRCLE = 13,
		LAYOUT_16CH_CENTER = 14,
		LAYOUTS_COUNT = 15
	};

	enum SkinTheme {
		THEME_MEDIUM = 0,
		THEME_LIGHT = 1,
		THEME_DARK = 2
	};

	SkinTheme skinTheme = THEME_MEDIUM;
	float puckHue = 210.0f;  // Location Hue default 210 deg
	float trailHue = 40.0f;  // Trail Hue default 40 deg
	float glowHue = 270.0f;  // Glow Hue default 270 deg

	struct VisualState {
		struct SpeakerVis {
			float x = 0.0f;
			float y = 0.0f;
			float gain = 0.0f;
			float dB = -60.0f;
		};
		float rotX = 0.0f;
		float rotY = 0.0f;
		float focus = 50.0f;
		float center = 50.0f;
		int layoutIndex = 2; // 4-CH Room default
		int numSpeakers = 4;
		bool isBinaural = false;
		SpeakerVis speakers[16];
	};

	VisualState visualState;

	// Audio-rate single-pole IIR smoothing filter state (from Gen~: x_rot * (1 - smoo) + x_sm * smoo)
	float smoothedRotX = 0.0f;
	float smoothedRotY = 0.0f;
	bool smoothedInit = false;

	// Per-channel smoothed equal-power spatialization gains & binaural crossfade
	float smoothedGain[16] = {};
	float binauralMix = 0.0f;
	BinauralPanner binaural;

	PanopticonXL() {
		config(PARAMS_LEN, INPUTS_LEN, OUTPUTS_LEN, LIGHTS_LEN);

		// Layout selector knob: 15 discrete positions [0 to 14], default 2 ("4-CH Room")
		configSwitch(LAYOUT_PARAM, 0.0f, 14.0f, 2.0f, "Arrangement", {
			"Stereo (2-CH)",
			"Stereo Binaural (2-CH)",
			"4-CH Room",
			"4-CH Circle",
			"4-CH Center",
			"5.0 Surround (5-CH)",
			"6-CH Room",
			"6-CH Circle",
			"6-CH Center",
			"8-CH Room",
			"8-CH Circle",
			"8-CH Center",
			"16-CH Room",
			"16-CH Circle",
			"16-CH Center"
		});

		// Visual customization parameters (sentence case)
		configParam(PUCK_OPACITY_PARAM, 0.0f, 1.0f, 1.0f, "Location opacity", "%", 0.0f, 100.0f);
		configParam(TRAIL_OPACITY_PARAM, 0.0f, 1.0f, 1.0f, "Trail opacity", "%", 0.0f, 100.0f);
		configParam(TRAIL_LENGTH_PARAM, 0.0f, 1.0f, 0.5f, "Length", "%", 0.0f, 100.0f);
		configParam(SPEAKER_OPACITY_PARAM, 0.0f, 1.0f, 1.0f, "Speakers opacity", "%", 0.0f, 100.0f);
		configParam(GLOW_INTENSITY_PARAM, 0.0f, 1.0f, 1.0f, "Speaker glow", "%", 0.0f, 100.0f);
		configParam(FIELD_OPACITY_PARAM, 0.0f, 1.0f, 0.8f, "Field opacity", "%", 0.0f, 100.0f);

		// Audio + CV Inputs (strict sentence case, no redundant "input" word)
		configInput(AUDIO_INPUT, "Audio");
		configInput(X_INPUT, "X");
		configInput(Y_INPUT, "Y");
		configInput(ROTATION_INPUT, "Rotation");
		configInput(FOCUS_INPUT, "Focus");
		configInput(CENTER_INPUT, "Center");
		configInput(SMOOTH_INPUT, "Smooth");

		// 16 Audio Outputs (strict sentence case, no redundant "output" word)
		configOutput(AUDIO_OUTPUT_1, "Channel 1");
		configOutput(AUDIO_OUTPUT_2, "Channel 2");
		configOutput(AUDIO_OUTPUT_3, "Channel 3");
		configOutput(AUDIO_OUTPUT_4, "Channel 4");
		configOutput(AUDIO_OUTPUT_5, "Channel 5");
		configOutput(AUDIO_OUTPUT_6, "Channel 6");
		configOutput(AUDIO_OUTPUT_7, "Channel 7");
		configOutput(AUDIO_OUTPUT_8, "Channel 8");
		configOutput(AUDIO_OUTPUT_9, "Channel 9");
		configOutput(AUDIO_OUTPUT_10, "Channel 10");
		configOutput(AUDIO_OUTPUT_11, "Channel 11");
		configOutput(AUDIO_OUTPUT_12, "Channel 12");
		configOutput(AUDIO_OUTPUT_13, "Channel 13");
		configOutput(AUDIO_OUTPUT_14, "Channel 14");
		configOutput(AUDIO_OUTPUT_15, "Channel 15");
		configOutput(AUDIO_OUTPUT_16, "Channel 16");
	}

	void onReset() override {
		smoothedRotX = 0.0f;
		smoothedRotY = 0.0f;
		smoothedInit = false;
		std::memset(smoothedGain, 0, sizeof(smoothedGain));
		binauralMix = 0.0f;
		binaural.reset();
	}

	void process(const ProcessArgs& args) override {
		// Read inputs with defaults when unpatched:
		// X = 0V, Y = 0V, Rotation = 0V, Focus = 5V (50), Center = 5V (50), Smooth = 2V (20 default)
		float audioIn = inputs[AUDIO_INPUT].isConnected() ? inputs[AUDIO_INPUT].getVoltage() : 0.0f;
		float xVolt = inputs[X_INPUT].isConnected() ? inputs[X_INPUT].getVoltage() : 0.0f;
		float yVolt = inputs[Y_INPUT].isConnected() ? inputs[Y_INPUT].getVoltage() : 0.0f;
		float rotVolt = inputs[ROTATION_INPUT].isConnected() ? inputs[ROTATION_INPUT].getVoltage() : 0.0f;
		float focVolt = inputs[FOCUS_INPUT].isConnected() ? inputs[FOCUS_INPUT].getVoltage() : 5.0f;
		float ctrVolt = inputs[CENTER_INPUT].isConnected() ? inputs[CENTER_INPUT].getVoltage() : 5.0f;
		float smhVolt = inputs[SMOOTH_INPUT].isConnected() ? inputs[SMOOTH_INPUT].getVoltage() : 2.0f;

		float normX = clampf(xVolt / 5.0f, -1.0f, 1.0f);
		float normY = clampf(yVolt / 5.0f, -1.0f, 1.0f);
		float rotationDeg = clampf(rotVolt / 5.0f * 180.0f, -180.0f, 180.0f);
		float focus = clampf(focVolt / 10.0f * 100.0f, 0.0f, 100.0f);
		float center = clampf(ctrVolt / 10.0f * 100.0f, 0.0f, 100.0f);
		float smoothDial = clampf(smhVolt / 10.0f * 100.0f, 0.0f, 100.0f);

		// Apply rotation to incoming X/Y before gain calc and display
		float radR = rotationDeg * (float)M_PI / 180.0f;
		float cosR = std::cos(radR);
		float sinR = std::sin(radR);
		float rotX = normX * cosR - normY * sinR;
		float rotY = normX * sinR + normY * cosR;

		// Audio-rate single-pole IIR lowpass filter with Max for Live parameter mapping
		float u_sm = smoothDial / 100.0f;
		float smoothingVal = (u_sm <= 0.0f)
			? 1000.0f
			: (1000.0f + (0.5f - 1000.0f) * std::pow(u_sm, 0.05f));

		if (!smoothedInit) {
			smoothedRotX = rotX;
			smoothedRotY = rotY;
			smoothedInit = true;
		} else if (smoothDial <= 0.001f) {
			smoothedRotX = rotX;
			smoothedRotY = rotY;
		} else {
			float smoo = clampf(smoothingVal * args.sampleTime, 0.0f, 1.0f);
			smoothedRotX = smoothedRotX * (1.0f - smoo) + rotX * smoo;
			smoothedRotY = smoothedRotY * (1.0f - smoo) + rotY * smoo;
		}

		int layout = (int)clampf(std::round(params[LAYOUT_PARAM].getValue()), 0.0f, (float)(LAYOUTS_COUNT - 1));
		const LayoutSpec& spec = LAYOUT_SPECS[layout];
		int nSpeakers = spec.numSpeakers;
		float scale = spec.scale;
		bool isBinaural = spec.isBinaural;

		// Focus & Center source-verified Gen~ formulas
		float focus_gen = 1.0f + (focus / 100.0f) * 3.0f; // [1.0 .. 4.0]
		float center_gen = center / 100.0f;               // [0.0 .. 1.0]
		float distFromCenterSq = smoothedRotX * smoothedRotX + smoothedRotY * smoothedRotY;
		float proximity = clampf(1.0f - distFromCenterSq, 0.0f, 1.0f);
		float centerx = std::sqrt(center_gen * std::sqrt(focus_gen) * proximity);
		float focusx = 0.525f * (1.0f - centerx) + centerx * 0.25f;
		float size = focusx * scale;

		float sumSq = 0.0f;
		float weights[16] = {};
		for (int i = 0; i < nSpeakers; i++) {
			float sx = spec.speakers[i].x;
			float sy = spec.speakers[i].y;
			float dist = std::sqrt((smoothedRotX - sx) * (smoothedRotX - sx) + (smoothedRotY - sy) * (smoothedRotY - sy));
			float term = dist * size;
			float dbAtten = -std::pow(std::max(0.0f, term), focus_gen);
			float gain = std::pow(10.0f, dbAtten / 20.0f);
			weights[i] = gain;
			sumSq += gain * gain;
		}

		float normFactor = (sumSq > 1e-6f) ? std::sqrt(sumSq) : 1.0f;

		// Equal-power target gains + visual state (L2 normalized across active speakers)
		visualState.rotX = smoothedRotX;
		visualState.rotY = smoothedRotY;
		visualState.focus = focus;
		visualState.center = center;
		visualState.layoutIndex = layout;
		visualState.numSpeakers = nSpeakers;
		visualState.isBinaural = isBinaural;

		float targetGain[16] = {};
		for (int i = 0; i < nSpeakers; i++) {
			float gain = weights[i] / normFactor;
			targetGain[i] = gain;
			float db = (gain > 0.001f) ? (20.0f * std::log10(gain)) : -60.0f;
			if (db < -60.0f) db = -60.0f;
			visualState.speakers[i].x = spec.speakers[i].x;
			visualState.speakers[i].y = spec.speakers[i].y;
			visualState.speakers[i].gain = gain;
			visualState.speakers[i].dB = db;
		}

		// Apply 1.5 ms de-click gain smoothing to all 16 channels
		float gainAlpha = clampf(args.sampleTime / 0.0015f, 0.0f, 1.0f);
		for (int i = 0; i < 16; i++) {
			smoothedGain[i] += (targetGain[i] - smoothedGain[i]) * gainAlpha;
		}

		// Always keep binaural delay buffer warm so switching into Binaural mode has zero gap
		float binL = 0.0f;
		float binR = 0.0f;
		binaural.process(audioIn, smoothedRotX, smoothedRotY, focus, center,
						 args.sampleRate, args.sampleTime, binL, binR);

		// 4 ms crossfade between standard equal-power stereo and binaural processing
		float targetMix = isBinaural ? 1.0f : 0.0f;
		float mixAlpha = clampf(args.sampleTime / 0.004f, 0.0f, 1.0f);
		binauralMix += (targetMix - binauralMix) * mixAlpha;

		if (isBinaural) {
			// Show equal-power ear ILD balance in the 2 visual speaker icons
			float pan = clampf(0.5f * (1.0f + smoothedRotX), 0.0f, 1.0f);
			float angle = (0.18f + 0.64f * pan) * (float)(M_PI * 0.5);
			visualState.speakers[0].gain = std::cos(angle);
			visualState.speakers[1].gain = std::sin(angle);
		}

		float eqOut0 = audioIn * smoothedGain[0];
		float eqOut1 = audioIn * smoothedGain[1];
		outputs[AUDIO_OUTPUT_1].setVoltage(eqOut0 * (1.0f - binauralMix) + binL * binauralMix);
		outputs[AUDIO_OUTPUT_2].setVoltage(eqOut1 * (1.0f - binauralMix) + binR * binauralMix);

		for (int i = 2; i < 16; i++) {
			outputs[AUDIO_OUTPUT_1 + i].setVoltage(audioIn * smoothedGain[i]);
		}
	}

	json_t* dataToJson() override {
		json_t* rootJ = json_object();
		json_object_set_new(rootJ, "skinTheme", json_integer((int)skinTheme));
		json_object_set_new(rootJ, "puckHue", json_real(puckHue));
		json_object_set_new(rootJ, "trailHue", json_real(trailHue));
		json_object_set_new(rootJ, "glowHue", json_real(glowHue));
		return rootJ;
	}

	void dataFromJson(json_t* rootJ) override {
		json_t* stJ = json_object_get(rootJ, "skinTheme");
		if (stJ) {
			skinTheme = (SkinTheme)json_integer_value(stJ);
		}
		json_t* phJ = json_object_get(rootJ, "puckHue");
		if (phJ) {
			puckHue = (float)json_number_value(phJ);
		}
		json_t* thJ = json_object_get(rootJ, "trailHue");
		if (thJ) {
			trailHue = (float)json_number_value(thJ);
		}
		json_t* ghJ = json_object_get(rootJ, "glowHue");
		if (ghJ) {
			glowHue = (float)json_number_value(ghJ);
		}
	}
};

// Custom Hardware Widgets (Full-Size Custom Knobs + Eurorack Jacks)
struct PanopticonXLCustomLayoutKnob : RoundKnob {
	PanopticonXLCustomLayoutKnob() {
		setSvg(Svg::load(asset::plugin(pluginInstance, "res/knob.svg")));
		bg->setSvg(Svg::load(asset::plugin(pluginInstance, "res/knob_bg.svg")));
		snap = true;
	}
};

struct PanopticonXLCustomKnob : RoundKnob {
	PanopticonXLCustomKnob() {
		setSvg(Svg::load(asset::plugin(pluginInstance, "res/knob.svg")));
		bg->setSvg(Svg::load(asset::plugin(pluginInstance, "res/knob_bg.svg")));
	}
};

struct PanopticonXLPort : app::SvgPort {
	PanopticonXLPort() {
		setSvg(Svg::load(asset::plugin(pluginInstance, "res/3_5mm_jacks.svg")));
	}
};

// Square Field Canvas Display Widget
struct PanopticonXLDisplayWidget : TransparentWidget {
	PanopticonXL* module = nullptr;
	std::deque<std::pair<float, float>> trail;
	const size_t maxTrail = 2000;

	float calcDispersionRadius(float focus, float center, float rotX, float rotY, float radiusPx) {
		const float scale = 9.1f;

		float focus_gen = 1.0f + (clampf(focus, 0.0f, 100.0f) / 100.0f) * 3.0f;
		float center_gen = clampf(center, 0.0f, 100.0f) / 100.0f;

		float distFromCenterSq = clampf(rotX * rotX + rotY * rotY, 0.0f, 1.0f);
		float proximity = clampf(1.0f - distFromCenterSq, 0.0f, 1.0f);
		float centerx = std::sqrt(center_gen * std::sqrt(focus_gen) * proximity);
		float focusx = 0.525f * (1.0f - centerx) + centerx * 0.25f;
		float size = focusx * scale;

		float frac = (200.0f / (size * focus_gen)) / 61.0f;
		return frac * radiusPx;
	}

	void draw(const DrawArgs& args) override {
		if (!args.vg || args.clipBox.size.x <= 0.0f || args.clipBox.size.y <= 0.0f ||
		    !args.clipBox.intersects(Rect(Vec(0.0f, 0.0f), box.size))) {
			return;
		}
		PanopticonXL::VisualState state;
		float puckOpacity = 1.0f;
		float trailOpacity = 1.0f;
		float trailParam = 0.5f;
		float glowInt = 1.0f;
		float spkOpacity = 1.0f;
		float fieldOpacityParam = 0.8f;
		float puckHue = 210.0f;
		float trailHue = 40.0f;
		float glowHue = 270.0f;

		if (module) {
			state = module->visualState;
			puckOpacity = module->params[PanopticonXL::PUCK_OPACITY_PARAM].getValue();
			trailOpacity = module->params[PanopticonXL::TRAIL_OPACITY_PARAM].getValue();
			trailParam = module->params[PanopticonXL::TRAIL_LENGTH_PARAM].getValue();
			spkOpacity = module->params[PanopticonXL::SPEAKER_OPACITY_PARAM].getValue();
			glowInt = module->params[PanopticonXL::GLOW_INTENSITY_PARAM].getValue();
			fieldOpacityParam = module->params[PanopticonXL::FIELD_OPACITY_PARAM].getValue();
			puckHue = module->puckHue;
			trailHue = module->trailHue;
			glowHue = module->glowHue;
		} else {
			// Browser preview default state (4-CH Room)
			state.layoutIndex = PanopticonXL::LAYOUT_4CH_ROOM;
			state.numSpeakers = 4;
			state.isBinaural = false;
			for (int i = 0; i < 4; i++) {
				state.speakers[i].x = LAYOUT_SPECS[PanopticonXL::LAYOUT_4CH_ROOM].speakers[i].x;
				state.speakers[i].y = LAYOUT_SPECS[PanopticonXL::LAYOUT_4CH_ROOM].speakers[i].y;
				state.speakers[i].gain = 0.5f;
			}
		}

		float w = box.size.x;
		float h = box.size.y;
		float radiusPx = (std::min(w, h) / 2.0f) * 0.88f;
		float centerX_px = w / 2.0f;
		float centerY_px = h / 2.0f;

		nvgSave(args.vg);
		nvgScissor(args.vg, 0.f, 0.f, w, h);

		// 1. Dark background canvas (strict square corners)
		nvgBeginPath(args.vg);
		nvgRect(args.vg, 0.f, 0.f, w, h);
		nvgFillColor(args.vg, nvgRGBA(0x12, 0x12, 0x14, 0xff));
		nvgFill(args.vg);

		// 2. Field rings and radial axes
		float fieldAlphaScale = fieldOpacityParam * 1.25f;
		if (fieldAlphaScale > 0.001f) {
			const float ringFracs[] = {0.25f, 0.50f, 0.75f};
			for (float f : ringFracs) {
				nvgBeginPath(args.vg);
				nvgCircle(args.vg, centerX_px, centerY_px, radiusPx * f);
				nvgStrokeColor(args.vg, nvgRGBAf(0.21f, 0.21f, 0.24f, clampf(0.53f * fieldAlphaScale, 0.f, 1.f)));
				nvgStrokeWidth(args.vg, 1.0f);
				nvgStroke(args.vg);
			}

			nvgBeginPath(args.vg);
			nvgCircle(args.vg, centerX_px, centerY_px, radiusPx);
			nvgStrokeColor(args.vg, nvgRGBAf(0.38f, 0.38f, 0.44f, clampf(0.80f * fieldAlphaScale, 0.f, 1.f)));
			nvgStrokeWidth(args.vg, 1.5f);
			nvgStroke(args.vg);

			nvgBeginPath(args.vg);
			nvgMoveTo(args.vg, centerX_px - radiusPx, centerY_px);
			nvgLineTo(args.vg, centerX_px + radiusPx, centerY_px);
			nvgMoveTo(args.vg, centerX_px, centerY_px - radiusPx);
			nvgLineTo(args.vg, centerX_px, centerY_px + radiusPx);
			nvgStrokeColor(args.vg, nvgRGBAf(0.25f, 0.25f, 0.29f, clampf(0.53f * fieldAlphaScale, 0.f, 1.f)));
			nvgStrokeWidth(args.vg, 1.0f);
			nvgStroke(args.vg);

			nvgBeginPath(args.vg);
			nvgMoveTo(args.vg, centerX_px - 7.0f, centerY_px);
			nvgLineTo(args.vg, centerX_px + 7.0f, centerY_px);
			nvgMoveTo(args.vg, centerX_px, centerY_px - 7.0f);
			nvgLineTo(args.vg, centerX_px, centerY_px + 7.0f);
			nvgStrokeColor(args.vg, nvgRGBAf(0.53f, 0.53f, 0.60f, clampf(0.66f * fieldAlphaScale, 0.f, 1.f)));
			nvgStrokeWidth(args.vg, 1.2f);
			nvgStroke(args.vg);
		}

		// Subtle top-down listener head silhouette in center when Stereo Binaural mode is active
		if (state.isBinaural && spkOpacity > 0.005f) {
			float headR = 12.0f;
			float alphaHead = 0.65f * spkOpacity;
			NVGcolor headStroke = nvgRGBAf(0.65f, 0.68f, 0.74f, alphaHead);
			NVGcolor headFill = nvgRGBAf(0.18f, 0.19f, 0.22f, 0.45f * spkOpacity);

			// Ear arcs (Left & Right)
			nvgBeginPath(args.vg);
			nvgEllipse(args.vg, centerX_px - headR - 1.5f, centerY_px, 2.5f, 4.5f);
			nvgEllipse(args.vg, centerX_px + headR + 1.5f, centerY_px, 2.5f, 4.5f);
			nvgFillColor(args.vg, headFill);
			nvgFill(args.vg);
			nvgStrokeColor(args.vg, headStroke);
			nvgStrokeWidth(args.vg, 1.1f);
			nvgStroke(args.vg);

			// Nose indicator pointing up/front
			nvgBeginPath(args.vg);
			nvgMoveTo(args.vg, centerX_px - 3.2f, centerY_px - headR + 1.0f);
			nvgLineTo(args.vg, centerX_px, centerY_px - headR - 4.5f);
			nvgLineTo(args.vg, centerX_px + 3.2f, centerY_px - headR + 1.0f);
			nvgClosePath(args.vg);
			nvgFillColor(args.vg, headFill);
			nvgFill(args.vg);
			nvgStrokeColor(args.vg, headStroke);
			nvgStrokeWidth(args.vg, 1.1f);
			nvgStroke(args.vg);

			// Head circle
			nvgBeginPath(args.vg);
			nvgCircle(args.vg, centerX_px, centerY_px, headR);
			nvgFillColor(args.vg, headFill);
			nvgFill(args.vg);
			nvgStrokeColor(args.vg, headStroke);
			nvgStrokeWidth(args.vg, 1.2f);
			nvgStroke(args.vg);
		}

		// 3. Puck Position & Trail
		float screenPuckX = centerX_px + state.rotX * radiusPx;
		float screenPuckY = centerY_px - state.rotY * radiusPx;

		if (trailParam <= 0.005f) {
			trail.clear();
		} else {
			if (trail.empty()) {
				trail.push_back({screenPuckX, screenPuckY});
			} else {
				float dx = screenPuckX - trail.back().first;
				float dy = screenPuckY - trail.back().second;
				if (dx * dx + dy * dy >= 0.09f) {
					trail.push_back({screenPuckX, screenPuckY});
				}
			}

			size_t targetCap;
			if (trailParam < 0.75f) {
				float u = trailParam / 0.75f;
				targetCap = std::max((size_t)2, (size_t)(u * 200.0f));
			} else {
				float u = (trailParam - 0.75f) / 0.25f;
				targetCap = (size_t)(200.0f + u * ((float)maxTrail - 200.0f));
			}

			while (trail.size() > targetCap) {
				trail.pop_front();
			}

			// Draw Trail polyline batched into 16 opacity/width buckets
			if (trail.size() > 1 && trailOpacity > 0.005f) {
				bool isInfinite = (trailParam >= 0.995f);
				static constexpr size_t NUM_BUCKETS = 16;
				size_t totalSegs = trail.size() - 1;
				size_t buckets = std::min(NUM_BUCKETS, totalSegs);
				for (size_t b = 0; b < buckets; b++) {
					size_t segStart = (b * totalSegs) / buckets;
					size_t segEnd = ((b + 1) * totalSegs) / buckets;
					if (segEnd <= segStart) continue;
					float frac = ((float)segStart + (float)segEnd) * 0.5f / (float)trail.size();
					float tAlpha = isInfinite ? (0.75f * trailOpacity) : (frac * 0.75f * trailOpacity);
					NVGcolor trailCol = hsvToNvgColor(trailHue, 0.75f, 1.0f, tAlpha);
					nvgBeginPath(args.vg);
					nvgMoveTo(args.vg, trail[segStart].first, trail[segStart].second);
					for (size_t t = segStart + 1; t <= segEnd; t++) {
						nvgLineTo(args.vg, trail[t].first, trail[t].second);
					}
					nvgStrokeColor(args.vg, trailCol);
					nvgStrokeWidth(args.vg, 1.0f + frac * 2.5f);
					nvgStroke(args.vg);
				}
			}
		}

		// 4. Dispersion Disc around Puck
		if (puckOpacity > 0.005f) {
			float dispR = calcDispersionRadius(state.focus, state.center, state.rotX, state.rotY, radiusPx);

			NVGcolor discInner = hsvToNvgColor(puckHue, 0.80f, 1.0f, 0.40f * puckOpacity);
			NVGcolor discOuter = hsvToNvgColor(puckHue, 0.90f, 0.8f, 0.03f * puckOpacity);
			NVGpaint discPaint = nvgRadialGradient(args.vg, screenPuckX, screenPuckY, 0.0f, dispR, discInner, discOuter);
			nvgBeginPath(args.vg);
			nvgCircle(args.vg, screenPuckX, screenPuckY, dispR);
			nvgFillPaint(args.vg, discPaint);
			nvgFill(args.vg);

			nvgBeginPath(args.vg);
			nvgCircle(args.vg, screenPuckX, screenPuckY, dispR);
			nvgStrokeColor(args.vg, hsvToNvgColor(puckHue, 0.75f, 1.0f, 0.53f * puckOpacity));
			nvgStrokeWidth(args.vg, 1.2f);
			nvgStroke(args.vg);

			nvgBeginPath(args.vg);
			nvgCircle(args.vg, screenPuckX, screenPuckY, 7.0f);
			nvgFillColor(args.vg, hsvToNvgColor(puckHue, 0.15f, 1.0f, puckOpacity));
			nvgFill(args.vg);

			nvgBeginPath(args.vg);
			nvgCircle(args.vg, screenPuckX, screenPuckY, 8.5f);
			nvgStrokeColor(args.vg, hsvToNvgColor(puckHue, 0.90f, 0.8f, puckOpacity));
			nvgStrokeWidth(args.vg, 1.5f);
			nvgStroke(args.vg);

			nvgBeginPath(args.vg);
			nvgMoveTo(args.vg, screenPuckX - 4.0f, screenPuckY);
			nvgLineTo(args.vg, screenPuckX + 4.0f, screenPuckY);
			nvgMoveTo(args.vg, screenPuckX, screenPuckY - 4.0f);
			nvgLineTo(args.vg, screenPuckX, screenPuckY + 4.0f);
			nvgStrokeColor(args.vg, nvgRGBAf(0.08f, 0.12f, 0.20f, puckOpacity));
			nvgStrokeWidth(args.vg, 1.0f);
			nvgStroke(args.vg);
		}

		// 5. Speaker Icons + Gain Halo Glow
		for (int i = 0; i < state.numSpeakers; i++) {
			float spkScreenX = centerX_px + state.speakers[i].x * radiusPx;
			float spkScreenY = centerY_px - state.speakers[i].y * radiusPx;
			float gain = state.speakers[i].gain;

			if (glowInt > 0.005f) {
				float haloR = 16.0f + (gain * 36.0f * glowInt);
				float haloAlpha = clampf(gain * 0.85f * glowInt, 0.0f, 0.85f);
				NVGcolor glowInner = hsvToNvgColor(glowHue, 0.75f, 0.95f, haloAlpha);
				NVGcolor glowOuter = hsvToNvgColor(glowHue, 0.85f, 0.80f, 0.0f);
				NVGpaint haloPaint = nvgRadialGradient(args.vg, spkScreenX, spkScreenY, 8.0f, haloR, glowInner, glowOuter);
				nvgBeginPath(args.vg);
				nvgCircle(args.vg, spkScreenX, spkScreenY, haloR);
				nvgFillPaint(args.vg, haloPaint);
				nvgFill(args.vg);
			}

			if (spkOpacity > 0.005f) {
				nvgBeginPath(args.vg);
				nvgCircle(args.vg, spkScreenX, spkScreenY, 13.0f);
				nvgFillColor(args.vg, nvgRGBAf(0.14f, 0.14f, 0.16f, spkOpacity));
				nvgFill(args.vg);
				nvgStrokeColor(args.vg, nvgRGBAf(0.29f, 0.29f, 0.33f, spkOpacity));
				nvgStrokeWidth(args.vg, 1.5f);
				nvgStroke(args.vg);

				nvgBeginPath(args.vg);
				nvgCircle(args.vg, spkScreenX, spkScreenY, 7.0f);
				if (gain > 0.10f) {
					float cBri = clampf(gain, 0.2f, 1.0f);
					nvgFillColor(args.vg, hsvToNvgColor(glowHue, 0.70f, cBri, 0.95f * spkOpacity));
				} else {
					nvgFillColor(args.vg, nvgRGBAf(0.22f, 0.22f, 0.25f, spkOpacity));
				}
				nvgFill(args.vg);

				char numBuf[8];
				std::snprintf(numBuf, sizeof(numBuf), "%d", i + 1);
				nvgFontSize(args.vg, (i + 1 >= 10) ? 8.5f : 10.0f);
				nvgTextAlign(args.vg, NVG_ALIGN_CENTER | NVG_ALIGN_MIDDLE);
				nvgFillColor(args.vg, (gain > 0.35f) ? nvgRGBAf(0.06f, 0.12f, 0.06f, spkOpacity) : nvgRGBAf(1.f, 1.f, 1.f, 0.93f * spkOpacity));
				nvgText(args.vg, spkScreenX, spkScreenY, numBuf, nullptr);
			}
		}

		nvgResetScissor(args.vg);
		nvgRestore(args.vg);
	}
};

struct PanopticonXLWidget : ModuleWidget {
	SvgPanel* panel = nullptr;
	PanopticonXL::SkinTheme currentTheme = PanopticonXL::THEME_MEDIUM;
	PanopticonXLDisplayWidget* displayWidget = nullptr;

	void setTheme(PanopticonXL::SkinTheme theme) {
		currentTheme = theme;
		if (panel) {
			std::string path;
			switch (theme) {
				case PanopticonXL::THEME_LIGHT:
					path = asset::plugin(pluginInstance, "res/PanopticonXL_Light.svg");
					break;
				case PanopticonXL::THEME_DARK:
					path = asset::plugin(pluginInstance, "res/PanopticonXL_Dark.svg");
					break;
				case PanopticonXL::THEME_MEDIUM:
				default:
					path = asset::plugin(pluginInstance, "res/PanopticonXL.svg");
					break;
			}
			panel->setBackground(Svg::load(path));
		}
	}

	void step() override {
		ModuleWidget::step();
		PanopticonXL* module = dynamic_cast<PanopticonXL*>(this->module);
		if (module && module->skinTheme != currentTheme) {
			setTheme(module->skinTheme);
		}
	}

	PanopticonXLWidget(PanopticonXL* module) {
		setModule(module);
		panel = new SvgPanel();
		PanopticonXL::SkinTheme initTheme = module ? module->skinTheme : PanopticonXL::THEME_MEDIUM;
		currentTheme = initTheme;
		std::string initPath;
		switch (initTheme) {
			case PanopticonXL::THEME_LIGHT:
				initPath = asset::plugin(pluginInstance, "res/PanopticonXL_Light.svg");
				break;
			case PanopticonXL::THEME_DARK:
				initPath = asset::plugin(pluginInstance, "res/PanopticonXL_Dark.svg");
				break;
			case PanopticonXL::THEME_MEDIUM:
			default:
				initPath = asset::plugin(pluginInstance, "res/PanopticonXL.svg");
				break;
		}
		panel->setBackground(Svg::load(initPath));
		setPanel(panel);

		// Display canvas widget: 92mm x 92mm frame at (7.00, 15.50) mm
		displayWidget = new PanopticonXLDisplayWidget();
		displayWidget->module = module;
		displayWidget->box.pos = mm2px(Vec(7.00f, 15.50f));
		displayWidget->box.size = mm2px(Vec(92.00f, 92.00f));
		addChild(displayWidget);

		// 7 Full-Size Knobs in vertical column at X = 109.50 mm
		const float ctrl_x = 109.50f;
		const float knob_y[7] = { 19.00f, 35.00f, 51.00f, 67.00f, 83.00f, 99.00f, 115.00f };

		addParam(createParamCentered<PanopticonXLCustomLayoutKnob>(mm2px(Vec(ctrl_x, knob_y[0])), module, PanopticonXL::LAYOUT_PARAM));
		addParam(createParamCentered<PanopticonXLCustomKnob>(mm2px(Vec(ctrl_x, knob_y[1])), module, PanopticonXL::PUCK_OPACITY_PARAM));
		addParam(createParamCentered<PanopticonXLCustomKnob>(mm2px(Vec(ctrl_x, knob_y[2])), module, PanopticonXL::TRAIL_OPACITY_PARAM));
		addParam(createParamCentered<PanopticonXLCustomKnob>(mm2px(Vec(ctrl_x, knob_y[3])), module, PanopticonXL::TRAIL_LENGTH_PARAM));
		addParam(createParamCentered<PanopticonXLCustomKnob>(mm2px(Vec(ctrl_x, knob_y[4])), module, PanopticonXL::SPEAKER_OPACITY_PARAM));
		addParam(createParamCentered<PanopticonXLCustomKnob>(mm2px(Vec(ctrl_x, knob_y[5])), module, PanopticonXL::GLOW_INTENSITY_PARAM));
		addParam(createParamCentered<PanopticonXLCustomKnob>(mm2px(Vec(ctrl_x, knob_y[6])), module, PanopticonXL::FIELD_OPACITY_PARAM));

		// 7 Input Jacks Row beneath display canvas at Y = 117.00 mm
		const float jack_x[7] = { 14.00f, 27.00f, 40.00f, 53.00f, 66.00f, 79.00f, 92.00f };
		addInput(createInputCentered<PanopticonXLPort>(mm2px(Vec(jack_x[0], 117.00f)), module, PanopticonXL::AUDIO_INPUT));
		addInput(createInputCentered<PanopticonXLPort>(mm2px(Vec(jack_x[1], 117.00f)), module, PanopticonXL::X_INPUT));
		addInput(createInputCentered<PanopticonXLPort>(mm2px(Vec(jack_x[2], 117.00f)), module, PanopticonXL::Y_INPUT));
		addInput(createInputCentered<PanopticonXLPort>(mm2px(Vec(jack_x[3], 117.00f)), module, PanopticonXL::ROTATION_INPUT));
		addInput(createInputCentered<PanopticonXLPort>(mm2px(Vec(jack_x[4], 117.00f)), module, PanopticonXL::FOCUS_INPUT));
		addInput(createInputCentered<PanopticonXLPort>(mm2px(Vec(jack_x[5], 117.00f)), module, PanopticonXL::CENTER_INPUT));
		addInput(createInputCentered<PanopticonXLPort>(mm2px(Vec(jack_x[6], 117.00f)), module, PanopticonXL::SMOOTH_INPUT));

		// 16 Audio Output Jacks in two 8-jack vertical columns on right: X = 124.24 mm (1-8) and 135.24 mm (9-16)
		const float out_x1 = 124.24f;
		const float out_x2 = 135.24f;
		const float out_y[8] = { 26.00f, 39.00f, 52.00f, 65.00f, 78.00f, 91.00f, 104.00f, 117.00f };
		for (int i = 0; i < 8; i++) {
			addOutput(createOutputCentered<PanopticonXLPort>(mm2px(Vec(out_x1, out_y[i])), module, PanopticonXL::AUDIO_OUTPUT_1 + i));
			addOutput(createOutputCentered<PanopticonXLPort>(mm2px(Vec(out_x2, out_y[i])), module, PanopticonXL::AUDIO_OUTPUT_9 + i));
		}
	}

	void appendContextMenu(Menu* menu) override {
		PanopticonXL* module = dynamic_cast<PanopticonXL*>(this->module);
		if (!module) return;

		menu->addChild(new MenuSeparator());
		menu->addChild(createMenuLabel("Skin"));

		const char* skinLabels[] = {
			"Medium (Default)",
			"Light",
			"Dark"
		};

		for (int i = 0; i < 3; i++) {
			PanopticonXL::SkinTheme theme = (PanopticonXL::SkinTheme)i;
			menu->addChild(createCheckMenuItem(skinLabels[i], "",
				[=]() { return module->skinTheme == theme; },
				[=]() {
					module->skinTheme = theme;
					setTheme(theme);
				}
			));
		}

		struct HuePreset {
			const char* label;
			float hue;
		};

		static const HuePreset huePresets[] = {
			{"Red (0°)", 0.0f},
			{"Orange (30°)", 30.0f},
			{"Warm Amber (40°)", 40.0f},
			{"Gold (50°)", 50.0f},
			{"Yellow (60°)", 60.0f},
			{"Lime (90°)", 90.0f},
			{"Green (120°)", 120.0f},
			{"Emerald (150°)", 150.0f},
			{"Teal (180°)", 180.0f},
			{"Cyan (210°)", 210.0f},
			{"Cobalt (230°)", 230.0f},
			{"Blue (240°)", 240.0f},
			{"Violet (270°)", 270.0f},
			{"Purple (280°)", 280.0f},
			{"Magenta (300°)", 300.0f},
			{"Hot Pink (330°)", 330.0f}
		};

		menu->addChild(new MenuSeparator());
		menu->addChild(createMenuLabel("Colors"));

		menu->addChild(createSubmenuItem("Location Hue", "", [=](Menu* subMenu) {
			for (const auto& opt : huePresets) {
				std::string lbl = opt.label;
				if (opt.hue == 210.0f) lbl += " (Default)";
				subMenu->addChild(createCheckMenuItem(lbl, "",
					[=]() { return std::abs(module->puckHue - opt.hue) < 1.0f; },
					[=]() { module->puckHue = opt.hue; }
				));
			}
		}));

		menu->addChild(createSubmenuItem("Trail Hue", "", [=](Menu* subMenu) {
			for (const auto& opt : huePresets) {
				std::string lbl = opt.label;
				if (opt.hue == 40.0f) lbl += " (Default)";
				subMenu->addChild(createCheckMenuItem(lbl, "",
					[=]() { return std::abs(module->trailHue - opt.hue) < 1.0f; },
					[=]() { module->trailHue = opt.hue; }
				));
			}
		}));

		menu->addChild(createSubmenuItem("Speaker Glow Hue", "", [=](Menu* subMenu) {
			for (const auto& opt : huePresets) {
				std::string lbl = opt.label;
				if (opt.hue == 270.0f) lbl += " (Default)";
				subMenu->addChild(createCheckMenuItem(lbl, "",
					[=]() { return std::abs(module->glowHue - opt.hue) < 1.0f; },
					[=]() { module->glowHue = opt.hue; }
				));
			}
		}));

		garmire::addModuleVersionMenuItem(menu, "1.13");
	}
};

Model* modelPanopticonXL = createModel<PanopticonXL, PanopticonXLWidget>("PanopticonXL");
