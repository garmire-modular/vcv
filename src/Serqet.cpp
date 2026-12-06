#include "plugin.hpp"
#include "SerqetShared.hpp"
#include <vector>
#include <cmath>
#include <algorithm>
#include <chrono>
#ifndef METAMODULE
#include <GL/glew.h>
#include <nanovg.h>
#include <nanovg_gl.h>
#include <GLFW/glfw3.h>
#else
#include <nanovg.h>
#endif

// ─────────────────────────────────────────────────────────────────────
//  SERQET — Dual-Preview CRT Oscilloscope & Video Crossfader (28 HP)
//  Layout:
//   Top: Side-by-side Dual CRT Scopes (Cue Monitor left, Main Out right)
//   Mid: Cue buttons, status labels, and full-width Horizontal Xfade Slider
//   Bottom: 11 columns with Ch 1 / Ch 2 inputs, Xfade CV, Attenuverters, Outputs
// ─────────────────────────────────────────────────────────────────────

struct Serqet : Module {
	enum ParamIds {
		// CRT Emulation Controls (Attenuverter Knobs)
		GRATICULE_CUE_PARAM,
		GRATICULE_MAIN_PARAM,
		FOCUS_PARAM,
		BEAM_PARAM,
		DECAY_PARAM,
		BLOOM_PARAM,

		// Crossfade & Cue
		CROSSFADE_PARAM,
		CUE_CH1_PARAM,
		CUE_CH2_PARAM,
		BUMPER_CH1_PARAM,
		BUMPER_CH2_PARAM,
		PARAMS_LEN
	};

	enum InputIds {
		// Row 1 (Y = 104 mm): Ch 1 (X, Y, R, G, B)
		CH1_X_INPUT,
		CH1_Y_INPUT,
		CH1_R_INPUT,
		CH1_G_INPUT,
		CH1_B_INPUT,

		// Row 2 (Y = 117 mm): Ch 2 (X, Y, R, G, B) & Xfade CV
		CH2_X_INPUT,
		CH2_Y_INPUT,
		CH2_R_INPUT,
		CH2_G_INPUT,
		CH2_B_INPUT,
		XFADE_CV_INPUT,
		INPUTS_LEN
	};

	enum OutputIds {
		// Row 2 (Y = 117 mm): Master Outputs
		X_OUTPUT,
		Y_OUTPUT,
		R_OUTPUT,
		G_OUTPUT,
		B_OUTPUT,
		OUTPUTS_LEN
	};

	enum LightIds {
		LIGHTS_LEN
	};

	enum SkinTheme {
		THEME_MEDIUM = 0,
		THEME_LIGHT = 1,
		THEME_DARK = 2
	};

	enum XfadeCurve {
		XFADE_LINEAR = 0,
		XFADE_SMOOTHSTEP = 1,
		XFADE_FADE_OUT_IN = 2,
		XFADE_CURVES_COUNT = 3
	};

	enum GraticuleColor {
		GRAT_COLOR_GREEN = 0,
		GRAT_COLOR_AMBER = 1,
		GRAT_COLOR_NAVY = 2,
		GRAT_COLOR_RED = 3,
		GRAT_COLOR_WHITE = 4,
		GRAT_COLORS_COUNT = 5
	};

	SkinTheme skinTheme = THEME_MEDIUM;
	XfadeCurve xfadeCurve = XFADE_LINEAR;
	GraticuleColor cueGraticuleColor = GRAT_COLOR_AMBER;
	GraticuleColor mainGraticuleColor = GRAT_COLOR_GREEN;

	// Cue selection: 0 = Ch 1, 1 = Ch 2
	int cueSource = 0;
	dsp::BooleanTrigger ch1BtnTrigger;
	dsp::BooleanTrigger ch2BtnTrigger;
	dsp::BooleanTrigger bumperCh1Trigger;
	dsp::BooleanTrigger bumperCh2Trigger;
	std::atomic<float> effectiveAlpha{0.0f};

	// Decoupled CRT simulation & frame hub for scopes and expanders
#ifndef METAMODULE
	std::shared_ptr<SerqetFrameHub> frameHub;
#else
	SerqetScopeRingBuffer mmMainRing;
	SerqetScopeRingBuffer mmCueRing;
	int mmDecimateCounter = 0;
	float mmLastR[2] = {0.f, 0.f};
	float mmLastG[2] = {0.f, 0.f};
	float mmLastB[2] = {0.f, 0.f};
#endif

	Serqet() {
		printf("[Serqet] Module constructor start\n");
		config(PARAMS_LEN, INPUTS_LEN, OUTPUTS_LEN, LIGHTS_LEN);

#ifndef METAMODULE
		frameHub = std::make_shared<SerqetFrameHub>();
#endif
		leftExpander.producerMessage = new SerqetExpanderMessage;
		leftExpander.consumerMessage = new SerqetExpanderMessage;
		rightExpander.producerMessage = new SerqetExpanderMessage;
		rightExpander.consumerMessage = new SerqetExpanderMessage;

		// CRT Emulation Attenuverter Knobs
		configParam(GRATICULE_CUE_PARAM, 0.0f, 1.0f, 0.25f, "Cue graticule opacity", "%", 0.0f, 100.0f);
		configParam(GRATICULE_MAIN_PARAM, 0.0f, 1.0f, 0.0f, "Main graticule opacity", "%", 0.0f, 100.0f);
		// Focus: min = current 40%, max = current 200%, default = current 50%
		configParam(FOCUS_PARAM, 0.0f, 1.0f, 0.50f, "Focus", "%", 0.0f, 100.0f);
		// Beam Intensity: default 50%
		configParam(BEAM_PARAM, 0.0f, 1.0f, 0.50f, "Beam intensity", "%", 0.0f, 100.0f);
		// Phosphor Decay: non-linear tanh afterglow, max 75%, default 5%
		configParam(DECAY_PARAM, 0.0f, 1.0f, 0.05f, "Phosphor decay", "%", 0.0f, 100.0f);
		// Optical Bloom: dual-scale halation and glass scatter, default 25%
		configParam(BLOOM_PARAM, 0.0f, 1.0f, 0.25f, "Bloom", "%", 0.0f, 100.0f);

		// Horizontal Crossfade Slider, Cue Buttons & Bumper Buttons
		configParam(CROSSFADE_PARAM, 0.0f, 1.0f, 0.0f, "Crossfade", "%", 0.0f, 100.0f);
		configButton(CUE_CH1_PARAM, "Cue channel 1");
		configButton(CUE_CH2_PARAM, "Cue channel 2");
		configButton(BUMPER_CH1_PARAM, "Channel 1 crossfader bumper");
		configButton(BUMPER_CH2_PARAM, "Channel 2 crossfader bumper");

		// Inputs
		configInput(CH1_X_INPUT, "Ch 1 X");
		configInput(CH1_Y_INPUT, "Ch 1 Y");
		configInput(CH1_R_INPUT, "Ch 1 red");
		configInput(CH1_G_INPUT, "Ch 1 green");
		configInput(CH1_B_INPUT, "Ch 1 blue");

		configInput(CH2_X_INPUT, "Ch 2 X");
		configInput(CH2_Y_INPUT, "Ch 2 Y");
		configInput(CH2_R_INPUT, "Ch 2 red");
		configInput(CH2_G_INPUT, "Ch 2 green");
		configInput(CH2_B_INPUT, "Ch 2 blue");

		configInput(XFADE_CV_INPUT, "Crossfade CV");

		// Outputs
		configOutput(X_OUTPUT, "X");
		configOutput(Y_OUTPUT, "Y");
		configOutput(R_OUTPUT, "Red");
		configOutput(G_OUTPUT, "Green");
		configOutput(B_OUTPUT, "Blue");
	}

	~Serqet() override {
#ifndef METAMODULE
		if (frameHub) {
			SerqetHubRegistry::instance().unregisterHub(id, frameHub.get());
			frameHub->shutdown();
		}
#endif
		delete static_cast<SerqetExpanderMessage*>(leftExpander.producerMessage);
		delete static_cast<SerqetExpanderMessage*>(leftExpander.consumerMessage);
		delete static_cast<SerqetExpanderMessage*>(rightExpander.producerMessage);
		delete static_cast<SerqetExpanderMessage*>(rightExpander.consumerMessage);
		leftExpander.producerMessage = nullptr;
		leftExpander.consumerMessage = nullptr;
		rightExpander.producerMessage = nullptr;
		rightExpander.consumerMessage = nullptr;
	}

	void onAdd(const AddEvent& e) override {
		Module::onAdd(e);
#ifndef METAMODULE
		if (frameHub && id >= 0) {
			SerqetHubRegistry::instance().registerHub(id, frameHub);
		}
#endif
	}

	void onRemove(const RemoveEvent& e) override {
#ifndef METAMODULE
		if (frameHub && id >= 0) {
			SerqetHubRegistry::instance().unregisterHub(id, frameHub.get());
		}
#endif
		Module::onRemove(e);
	}

	void onReset() override {
		cueSource = 0;
		xfadeCurve = XFADE_LINEAR;
		skinTheme = THEME_MEDIUM;
		cueGraticuleColor = GRAT_COLOR_AMBER;
		mainGraticuleColor = GRAT_COLOR_GREEN;
	}

	json_t* dataToJson() override {
		json_t* rootJ = json_object();
		json_object_set_new(rootJ, "skinTheme", json_integer((int)skinTheme));
		json_object_set_new(rootJ, "xfadeCurve", json_integer((int)xfadeCurve));
		json_object_set_new(rootJ, "cueSource", json_integer(cueSource));
		json_object_set_new(rootJ, "cueGraticuleColor", json_integer((int)cueGraticuleColor));
		json_object_set_new(rootJ, "mainGraticuleColor", json_integer((int)mainGraticuleColor));
		return rootJ;
	}

	void dataFromJson(json_t* rootJ) override {
		json_t* themeJ = json_object_get(rootJ, "skinTheme");
		if (!themeJ) themeJ = json_object_get(rootJ, "theme");
		if (themeJ) skinTheme = (SkinTheme)json_integer_value(themeJ);

		json_t* curveJ = json_object_get(rootJ, "xfadeCurve");
		if (curveJ) xfadeCurve = (XfadeCurve)json_integer_value(curveJ);

		json_t* cueJ = json_object_get(rootJ, "cueSource");
		if (cueJ) cueSource = json_integer_value(cueJ);

		json_t* cueColJ = json_object_get(rootJ, "cueGraticuleColor");
		if (cueColJ) cueGraticuleColor = (GraticuleColor)json_integer_value(cueColJ);

		json_t* mainColJ = json_object_get(rootJ, "mainGraticuleColor");
		if (mainColJ) mainGraticuleColor = (GraticuleColor)json_integer_value(mainColJ);
	}

	inline float computeCrossfadeRatio(float rawAlpha) const {
		float a = clamp(rawAlpha, 0.0f, 1.0f);
		if (xfadeCurve == XFADE_SMOOTHSTEP) {
			return a * a * (3.0f - 2.0f * a);
		}
		return a;
	}

	void process(const ProcessArgs& args) override {
		// 1. Process Cue Mode Buttons
		if (ch1BtnTrigger.process(params[CUE_CH1_PARAM].getValue() > 0.5f)) {
			cueSource = 0;
		}
		if (ch2BtnTrigger.process(params[CUE_CH2_PARAM].getValue() > 0.5f)) {
			cueSource = 1;
		}

		// 1b. Process Bumper Buttons to immediately snap crossfader
		if (bumperCh1Trigger.process(params[BUMPER_CH1_PARAM].getValue() > 0.5f)) {
			params[CROSSFADE_PARAM].setValue(0.0f);
		}
		if (bumperCh2Trigger.process(params[BUMPER_CH2_PARAM].getValue() > 0.5f)) {
			params[CROSSFADE_PARAM].setValue(1.0f);
		}

		// 2. Crossfade alpha
		// Fader value 0.0 = Left (Ch 1), value 1.0 = Right (Ch 2)
		float fader = params[CROSSFADE_PARAM].getValue();
		if (inputs[XFADE_CV_INPUT].isConnected()) {
			fader += inputs[XFADE_CV_INPUT].getVoltage() * 0.1f; // Positive CV pushes towards Ch 2 (right)
		}
		float alpha = clamp(fader, 0.0f, 1.0f); // 0.0 = Ch 1, 1.0 = Ch 2
		effectiveAlpha.store(alpha, std::memory_order_relaxed);

		// Determine crossfade gains and mode
		enum FadeState { FADE_NORMAL, FADE_CH1, FADE_DARK, FADE_CH2 } fadeState = FADE_NORMAL;
		float fadeGain = 0.0f;
		float mixGain1 = 0.0f;
		float mixGain2 = 0.0f;

		if (xfadeCurve == XFADE_FADE_OUT_IN) {
			if (alpha < 0.05f) {
				fadeState = FADE_CH1;
				fadeGain = 1.0f;
			} else if (alpha < 0.49f) {
				fadeState = FADE_CH1;
				fadeGain = (0.49f - alpha) / 0.44f;
			} else if (alpha <= 0.51f) {
				fadeState = FADE_DARK;
				fadeGain = 0.0f;
			} else if (alpha <= 0.95f) {
				fadeState = FADE_CH2;
				fadeGain = (alpha - 0.51f) / 0.44f;
			} else {
				fadeState = FADE_CH2;
				fadeGain = 1.0f;
			}
		} else if (xfadeCurve == XFADE_SMOOTHSTEP) {
			mixGain2 = alpha * alpha * (3.0f - 2.0f * alpha);
			mixGain1 = 1.0f - mixGain2;
		} else { // XFADE_LINEAR
			mixGain2 = alpha;
			mixGain1 = 1.0f - mixGain2;
		}

		// Polyphony handling
		int channels = std::max({
			inputs[CH1_X_INPUT].getChannels(), inputs[CH1_Y_INPUT].getChannels(),
			inputs[CH2_X_INPUT].getChannels(), inputs[CH2_Y_INPUT].getChannels(), 1
		});

		outputs[X_OUTPUT].setChannels(channels);
		outputs[Y_OUTPUT].setChannels(channels);
		outputs[R_OUTPUT].setChannels(channels);
		outputs[G_OUTPUT].setChannels(channels);
		outputs[B_OUTPUT].setChannels(channels);

		bool ch1HasRgb = inputs[CH1_R_INPUT].isConnected() || inputs[CH1_G_INPUT].isConnected() || inputs[CH1_B_INPUT].isConnected();
		bool ch2HasRgb = inputs[CH2_R_INPUT].isConnected() || inputs[CH2_G_INPUT].isConnected() || inputs[CH2_B_INPUT].isConnected();

		for (int c = 0; c < channels; c++) {
			float x1 = inputs[CH1_X_INPUT].getPolyVoltage(c);
			float y1 = inputs[CH1_Y_INPUT].getPolyVoltage(c);
			float r1 = ch1HasRgb ? (inputs[CH1_R_INPUT].isConnected() ? inputs[CH1_R_INPUT].getPolyVoltage(c) : 0.0f) : 0.0f;
			float g1 = ch1HasRgb ? (inputs[CH1_G_INPUT].isConnected() ? inputs[CH1_G_INPUT].getPolyVoltage(c) : 0.0f) : 10.0f;
			float b1 = ch1HasRgb ? (inputs[CH1_B_INPUT].isConnected() ? inputs[CH1_B_INPUT].getPolyVoltage(c) : 0.0f) : 0.0f;

			float x2 = inputs[CH2_X_INPUT].getPolyVoltage(c);
			float y2 = inputs[CH2_Y_INPUT].getPolyVoltage(c);
			float r2 = ch2HasRgb ? (inputs[CH2_R_INPUT].isConnected() ? inputs[CH2_R_INPUT].getPolyVoltage(c) : 0.0f) : 10.0f;
			float g2 = ch2HasRgb ? (inputs[CH2_G_INPUT].isConnected() ? inputs[CH2_G_INPUT].getPolyVoltage(c) : 0.0f) : 0.5f;
			float b2 = ch2HasRgb ? (inputs[CH2_B_INPUT].isConnected() ? inputs[CH2_B_INPUT].getPolyVoltage(c) : 0.0f) : 0.0f;

			// Crossfaded Main Output
			float mx, my, mr, mg, mb;
			if (fadeState == FADE_CH1) {
				mx = x1;
				my = y1;
				mr = r1 * fadeGain;
				mg = g1 * fadeGain;
				mb = b1 * fadeGain;
			} else if (fadeState == FADE_CH2) {
				mx = x2;
				my = y2;
				mr = r2 * fadeGain;
				mg = g2 * fadeGain;
				mb = b2 * fadeGain;
			} else if (fadeState == FADE_DARK) {
				mx = 0.0f;
				my = 0.0f;
				mr = 0.0f;
				mg = 0.0f;
				mb = 0.0f;
			} else {
				// Standard Linear or Smoothstep crossfade
				mx = x1 * mixGain1 + x2 * mixGain2;
				my = y1 * mixGain1 + y2 * mixGain2;
				mr = r1 * mixGain1 + r2 * mixGain2;
				mg = g1 * mixGain1 + g2 * mixGain2;
				mb = b1 * mixGain1 + b2 * mixGain2;
			}

			outputs[X_OUTPUT].setVoltage(mx, c);
			outputs[Y_OUTPUT].setVoltage(my, c);
			outputs[R_OUTPUT].setVoltage(mr, c);
			outputs[G_OUTPUT].setVoltage(mg, c);
			outputs[B_OUTPUT].setVoltage(mb, c);

#ifndef METAMODULE
			// Write poly channel 0 to visual oscilloscopes & frame hub
			if (c == 0 && frameHub) {
				// Normalize +/-5V to +/-1.0 coordinate space for oscilloscope display
				frameHub->mainBuffer.write(mx * 0.2f, my * 0.2f, 1.0f, mr * 0.1f, mg * 0.1f, mb * 0.1f);

				if (cueSource == 0) {
					frameHub->cueBuffer.write(x1 * 0.2f, y1 * 0.2f, 1.0f, r1 * 0.1f, g1 * 0.1f, b1 * 0.1f);
				} else {
					frameHub->cueBuffer.write(x2 * 0.2f, y2 * 0.2f, 1.0f, r2 * 0.1f, g2 * 0.1f, b2 * 0.1f);
				}
			}
#else
			// Downsample to 128-point oscilloscope buffer for MetaModule live preview
			if (c == 0) {
				if (++mmDecimateCounter >= 16) {
					mmDecimateCounter = 0;
					mmMainRing.write(mx, my);
					if (cueSource == 0) {
						mmCueRing.write(x1, y1);
					} else {
						mmCueRing.write(x2, y2);
					}
					mmLastR[0] = mr; mmLastG[0] = mg; mmLastB[0] = mb;
					mmLastR[1] = (cueSource == 0 ? r1 : r2);
					mmLastG[1] = (cueSource == 0 ? g1 : g2);
					mmLastB[1] = (cueSource == 0 ? b1 : b2);
				}
			}
#endif
		}

#ifndef METAMODULE
		// 3. Publish atomic CRT parameter snapshot to decoupled frame hub (zero locks)
		if (frameHub) {
			frameHub->params.focusNorm.store(params[FOCUS_PARAM].getValue(), std::memory_order_relaxed);
			frameHub->params.beamNorm.store(params[BEAM_PARAM].getValue(), std::memory_order_relaxed);
			frameHub->params.decayNorm.store(params[DECAY_PARAM].getValue(), std::memory_order_relaxed);
			frameHub->params.bloomNorm.store(params[BLOOM_PARAM].getValue(), std::memory_order_relaxed);
			frameHub->params.sampleRate.store(args.sampleRate > 0.0f ? args.sampleRate : 44100.0f, std::memory_order_relaxed);
			frameHub->params.effectiveAlpha.store(alpha, std::memory_order_relaxed);
			frameHub->params.xfadeCurve.store((int)xfadeCurve, std::memory_order_relaxed);
			frameHub->params.cueSource.store(cueSource, std::memory_order_relaxed);
			frameHub->params.ch1XConn.store(inputs[CH1_X_INPUT].isConnected(), std::memory_order_relaxed);
			frameHub->params.ch1YConn.store(inputs[CH1_Y_INPUT].isConnected(), std::memory_order_relaxed);
			frameHub->params.ch2XConn.store(inputs[CH2_X_INPUT].isConnected(), std::memory_order_relaxed);
			frameHub->params.ch2YConn.store(inputs[CH2_Y_INPUT].isConnected(), std::memory_order_relaxed);
			frameHub->params.gratCueAlpha.store(params[GRATICULE_CUE_PARAM].getValue(), std::memory_order_relaxed);
			frameHub->params.gratMainAlpha.store(params[GRATICULE_MAIN_PARAM].getValue(), std::memory_order_relaxed);
			frameHub->params.cueGratColor.store((int)cueGraticuleColor, std::memory_order_relaxed);
			frameHub->params.mainGratColor.store((int)mainGraticuleColor, std::memory_order_relaxed);
		}
#endif

		// 4. Push pure-POD expander presence message to docked adjacent expanders
		auto pushToExpander = [this](Module* target, bool targetIsOnRight) {
			if (!target || target->model != modelSerqetOut) return;
			Expander& remoteExp = targetIsOnRight ? target->leftExpander : target->rightExpander;
			if (!remoteExp.producerMessage) return;
			auto* msg = static_cast<SerqetExpanderMessage*>(remoteExp.producerMessage);
			msg->magic = SerqetConstants::EXPANDER_MAGIC;
			msg->hostPresent = true;
			msg->hostModuleId = this->id;
			msg->hopCount = 0;
			remoteExp.requestMessageFlip();
		};
		pushToExpander(rightExpander.module, true);
		pushToExpander(leftExpander.module, false);
	}
};

#ifndef METAMODULE
// ─────────────────────────────────────────────────────────────────────
//  SerqetCrtWidget — Authentic Real-Time CRT Oscilloscope Display
// ─────────────────────────────────────────────────────────────────────

struct SerqetCrtWidget : widget::TransparentWidget {
	Serqet* module = nullptr;
	bool isMainOut = true; // true = Main Out, false = Cue

	std::vector<uint32_t> localRgba;
	int localRes = 512;
	int texRes = 0;
	int nvgTexRes = 0;
	uint64_t lastFrameSeq = 0;

	GLuint glTexId = 0;
	int nvgImageId = -1;
	NVGcontext* boundVg = nullptr;

	std::chrono::steady_clock::time_point lastRenderTime;
	bool hasRenderedFirstFrame = false;

	SerqetCrtWidget(Serqet* m, bool mainOut) : module(m), isMainOut(mainOut) {
		box.size = mm2px(Vec(66.0f, 66.0f));
		// Interleave initial timestamps so Cue Monitor and Main Out rasterize on alternating frames
		lastRenderTime = std::chrono::steady_clock::now() - (mainOut ? std::chrono::milliseconds(16) : std::chrono::milliseconds(0));
	}

	~SerqetCrtWidget() {
		if (glTexId != 0) {
			if (glfwGetCurrentContext()) {
				glDeleteTextures(1, &glTexId);
			}
			glTexId = 0;
		}
		nvgImageId = -1;
		boundVg = nullptr;
	}

	void onContextDestroy(const ContextDestroyEvent& e) override {
		if (glTexId != 0) {
			glDeleteTextures(1, &glTexId);
			glTexId = 0;
		}
		if (nvgImageId >= 0 && boundVg == e.vg && e.vg) {
			nvgDeleteImage(e.vg, nvgImageId);
		}
		nvgImageId = -1;
		boundVg = nullptr;
		texRes = 0;
		nvgTexRes = 0;
		TransparentWidget::onContextDestroy(e);
	}

	void draw(const DrawArgs& args) override {
		nvgSave(args.vg);

		float w = box.size.x;
		float h = box.size.y;
		float cx = w * 0.5f;
		float cy = h * 0.5f;

		// Dual Graticule opacities
		float gratAlpha = 0.0f;
		if (module) {
			gratAlpha = isMainOut ? module->params[Serqet::GRATICULE_MAIN_PARAM].getValue()
			                      : module->params[Serqet::GRATICULE_CUE_PARAM].getValue();
		} else {
			gratAlpha = isMainOut ? 0.0f : 0.25f;
		}

		// 1. Scissor clip & obsidian glass base (ensures clean browser preview when module == nullptr)
		nvgIntersectScissor(args.vg, 0.0f, 0.0f, w, h);
		nvgBeginPath(args.vg);
		nvgRoundedRect(args.vg, 0.0f, 0.0f, w, h, mm2px(1.5f));
		nvgFillColor(args.vg, nvgRGBA(0x08, 0x12, 0x0a, 0xff));
		nvgFill(args.vg);

		// 2. Render locally at 512x512 (~30 Hz interleaved) only if no background expander thread is driving this scope
		if (module && module->frameHub) {
			SerqetCrtEngine& eng = isMainOut ? module->frameHub->mainEngine : module->frameHub->cueEngine;
			if (!module->frameHub->isBackgroundActive(isMainOut)) {
				auto now = std::chrono::steady_clock::now();
				float elapsedMs = std::chrono::duration<float, std::milli>(now - lastRenderTime).count();
				if (!hasRenderedFirstFrame || (elapsedMs >= 32.0f)) {
					lastRenderTime = now;
					hasRenderedFirstFrame = true;
					const SerqetRingBuffer& rb = isMainOut ? module->frameHub->mainBuffer : module->frameHub->cueBuffer;
					eng.renderFrame(rb, module->frameHub->params, isMainOut, 512);
				}
			}

			// 3. Pull latest published frame & upload to OpenGL texture if sequence changed
			if (eng.copyLatestFrame(localRgba, localRes, lastFrameSeq) && localRes > 0 && !localRgba.empty()) {
				if (glTexId == 0) {
					glGenTextures(1, &glTexId);
					glBindTexture(GL_TEXTURE_2D, glTexId);
					glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR);
					glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
					glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
					glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
					glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, localRes, localRes, 0, GL_RGBA, GL_UNSIGNED_BYTE, localRgba.data());
					glBindTexture(GL_TEXTURE_2D, 0);
					texRes = localRes;
				} else if (texRes != localRes) {
					glBindTexture(GL_TEXTURE_2D, glTexId);
					glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, localRes, localRes, 0, GL_RGBA, GL_UNSIGNED_BYTE, localRgba.data());
					glBindTexture(GL_TEXTURE_2D, 0);
					texRes = localRes;
				} else {
					glBindTexture(GL_TEXTURE_2D, glTexId);
					glTexSubImage2D(GL_TEXTURE_2D, 0, 0, 0, localRes, localRes, GL_RGBA, GL_UNSIGNED_BYTE, localRgba.data());
					glBindTexture(GL_TEXTURE_2D, 0);
				}
			}
		}

		// 4. Wrap dedicated OpenGL texture into NanoVG image handle (handles context & resolution changes)
		if (glTexId != 0 && texRes > 0) {
			if (nvgImageId < 0 || boundVg != args.vg || nvgTexRes != texRes) {
				if (nvgImageId >= 0 && boundVg == args.vg) {
					nvgDeleteImage(args.vg, nvgImageId);
				}
				boundVg = args.vg;
				nvgTexRes = texRes;
				nvgImageId = nvglCreateImageFromHandleGL2(args.vg, glTexId, texRes, texRes, NVG_IMAGE_NODELETE);
			}
		}

		if (nvgImageId >= 0) {
			NVGpaint imgPaint = nvgImagePattern(args.vg, 0.0f, 0.0f, w, h, 0.0f, nvgImageId, 1.0f);
			nvgBeginPath(args.vg);
			nvgRoundedRect(args.vg, 0.0f, 0.0f, w, h, mm2px(1.5f));
			nvgFillPaint(args.vg, imgPaint);
			nvgFill(args.vg);
		}

		// 4. Draw Vector Graticule Grid (if opacity > 0)
		if (gratAlpha > 0.005f) {
			Serqet::GraticuleColor gCol = isMainOut ? (module ? module->mainGraticuleColor : Serqet::GRAT_COLOR_GREEN)
			                                       : (module ? module->cueGraticuleColor : Serqet::GRAT_COLOR_AMBER);
			float rBase = 0.00f, gBase = 0.93f, bBase = 0.40f;
			switch (gCol) {
				case Serqet::GRAT_COLOR_AMBER:
					rBase = 1.00f; gBase = 0.72f; bBase = 0.15f;
					break;
				case Serqet::GRAT_COLOR_NAVY:
					rBase = 0.22f; gBase = 0.60f; bBase = 1.00f;
					break;
				case Serqet::GRAT_COLOR_RED:
					rBase = 1.00f; gBase = 0.22f; bBase = 0.22f;
					break;
				case Serqet::GRAT_COLOR_WHITE:
					rBase = 0.95f; gBase = 0.95f; bBase = 0.95f;
					break;
				case Serqet::GRAT_COLOR_GREEN:
				default:
					rBase = 0.00f; gBase = 0.93f; bBase = 0.40f;
					break;
			}

			NVGcolor gridCol = nvgRGBAf(rBase, gBase, bBase, 0.22f * gratAlpha);
			NVGcolor crosshairCol = nvgRGBAf(rBase, gBase, bBase, 0.48f * gratAlpha);
			NVGcolor tickCol = nvgRGBAf(rBase, gBase, bBase, 0.66f * gratAlpha);

			nvgBeginPath(args.vg);
			nvgStrokeColor(args.vg, gridCol);
			nvgStrokeWidth(args.vg, 0.6f);

			for (int i = 1; i < 4; i++) {
				float offset = cx * (i / 4.0f);
				nvgMoveTo(args.vg, cx - offset, 0.0f);
				nvgLineTo(args.vg, cx - offset, h);
				nvgMoveTo(args.vg, cx + offset, 0.0f);
				nvgLineTo(args.vg, cx + offset, h);

				nvgMoveTo(args.vg, 0.0f, cy - offset);
				nvgLineTo(args.vg, w, cy - offset);
				nvgMoveTo(args.vg, 0.0f, cy + offset);
				nvgLineTo(args.vg, w, cy + offset);
			}
			nvgStroke(args.vg);

			// Major axes crosshair
			nvgBeginPath(args.vg);
			nvgStrokeColor(args.vg, crosshairCol);
			nvgStrokeWidth(args.vg, 0.8f);
			nvgMoveTo(args.vg, 0.0f, cy);
			nvgLineTo(args.vg, w, cy);
			nvgMoveTo(args.vg, cx, 0.0f);
			nvgLineTo(args.vg, cx, h);
			nvgStroke(args.vg);

			// Reticle sub-division ticks on center crosshair
			nvgBeginPath(args.vg);
			nvgStrokeColor(args.vg, tickCol);
			nvgStrokeWidth(args.vg, 0.8f);
			for (int i = 1; i <= 8; i++) {
				float d = cx * (i / 8.0f);
				nvgMoveTo(args.vg, cx - d, cy - 2.5f); nvgLineTo(args.vg, cx - d, cy + 2.5f);
				nvgMoveTo(args.vg, cx + d, cy - 2.5f); nvgLineTo(args.vg, cx + d, cy + 2.5f);
				nvgMoveTo(args.vg, cx - 2.5f, cy - d); nvgLineTo(args.vg, cx + 2.5f, cy - d);
				nvgMoveTo(args.vg, cx - 2.5f, cy + d); nvgLineTo(args.vg, cx + 2.5f, cy + d);
			}
			nvgStroke(args.vg);
		}

		// 5. CRT Glass Vignette Inner Shadow & Bezel Rim
		nvgBeginPath(args.vg);
		nvgRoundedRect(args.vg, 0.5f, 0.5f, w - 1.0f, h - 1.0f, mm2px(1.5f));
		nvgStrokeColor(args.vg, nvgRGBA(0x00, 0x00, 0x00, 0x88));
		nvgStrokeWidth(args.vg, 1.5f);
		nvgStroke(args.vg);

		nvgRestore(args.vg);
	}
};
#endif // !METAMODULE

#ifdef METAMODULE
// ─────────────────────────────────────────────────────────────────────
//  SerqetMetaModuleScopeWidget — Live Vector CRT Scope for MetaModule
// ─────────────────────────────────────────────────────────────────────

struct SerqetMetaModuleScopeWidget : widget::TransparentWidget {
	Serqet* module = nullptr;
	bool isMainOut = true;

	SerqetMetaModuleScopeWidget(Serqet* m, bool mainOut) : module(m), isMainOut(mainOut) {
		box.size = mm2px(math::Vec(66.0f, 66.0f));
	}

	void draw(const DrawArgs& args) override {
		if (!args.vg) return;
		float w = box.size.x;
		float h = box.size.y;
		if (w <= 0.0f || h <= 0.0f) return;

		nvgSave(args.vg);

		// 1. Dark CRT Faceplate
		nvgBeginPath(args.vg);
		nvgRoundedRect(args.vg, 0.0f, 0.0f, w, h, mm2px(1.5f));
		nvgFillColor(args.vg, nvgRGBA(0x0a, 0x12, 0x08, 0xff));
		nvgFill(args.vg);

		// 2. Graticule Reticle & Border
		float cx = w * 0.5f;
		float cy = h * 0.5f;
		nvgBeginPath(args.vg);
		nvgMoveTo(args.vg, mm2px(2.0f), cy);
		nvgLineTo(args.vg, w - mm2px(2.0f), cy);
		nvgMoveTo(args.vg, cx, mm2px(2.0f));
		nvgLineTo(args.vg, cx, h - mm2px(2.0f));
		nvgRoundedRect(args.vg, 0.5f, 0.5f, w - 1.0f, h - 1.0f, mm2px(1.5f));
		nvgStrokeWidth(args.vg, 1.0f);
		if (isMainOut) {
			nvgStrokeColor(args.vg, nvgRGBA(0x00, 0x66, 0x33, 0xff));
		} else {
			nvgStrokeColor(args.vg, nvgRGBA(0x66, 0x44, 0x00, 0xff));
		}
		nvgStroke(args.vg);

		// 3. Live Waveform / Lissajous Vector Plot
		if (module) {
			const auto& ring = isMainOut ? module->mmMainRing : module->mmCueRing;
			uint32_t head = ring.writeHead;
			static constexpr size_t N = SerqetConstants::MM_RING_SIZE;

			bool ch1X = module->inputs[Serqet::CH1_X_INPUT].isConnected();
			bool ch1Y = module->inputs[Serqet::CH1_Y_INPUT].isConnected();
			bool ch2X = module->inputs[Serqet::CH2_X_INPUT].isConnected();
			bool ch2Y = module->inputs[Serqet::CH2_Y_INPUT].isConnected();

			bool isXConn = isMainOut ? (ch1X || ch2X) : (module->cueSource == 0 ? ch1X : ch2X);
			bool isYConn = isMainOut ? (ch1Y || ch2Y) : (module->cueSource == 0 ? ch1Y : ch2Y);

			if (!isXConn && !isYConn) {
				// Idle resting phosphor spot at center
				nvgBeginPath(args.vg);
				nvgCircle(args.vg, cx, cy, 1.5f);
				nvgFillColor(args.vg, isMainOut ? nvgRGBA(0x00, 0xbb, 0x44, 0x88) : nvgRGBA(0xcc, 0x88, 0x00, 0x88));
				nvgFill(args.vg);
			} else {
				NVGcolor traceColor;
				float r = module->mmLastR[isMainOut ? 0 : 1];
				float g = module->mmLastG[isMainOut ? 0 : 1];
				float b = module->mmLastB[isMainOut ? 0 : 1];
				float maxRgb = std::max(r, std::max(g, b));
				if (maxRgb > 0.05f) {
					float invMax = 1.0f / maxRgb;
					uint8_t cr = (uint8_t)clamp(r * invMax * 255.0f, 40.0f, 255.0f);
					uint8_t cg = (uint8_t)clamp(g * invMax * 255.0f, 40.0f, 255.0f);
					uint8_t cb = (uint8_t)clamp(b * invMax * 255.0f, 40.0f, 255.0f);
					traceColor = nvgRGBA(cr, cg, cb, 0xff);
				} else {
					traceColor = isMainOut ? nvgRGBA(0x00, 0xff, 0x66, 0xff) : nvgRGBA(0xff, 0xb0, 0x00, 0xff);
				}

				nvgBeginPath(args.vg);
				nvgLineCap(args.vg, NVG_ROUND);
				nvgLineJoin(args.vg, NVG_ROUND);
				bool first = true;
				float margin = mm2px(3.0f);
				float plotW = w - 2.0f * margin;
				float plotH = h - 2.0f * margin;

				for (size_t i = 0; i < N; ++i) {
					size_t idx = (head - N + i) & (N - 1);
					float sampleX = ring.bufX[idx];
					float sampleY = ring.bufY[idx];

					float px, py;
					if (isXConn || !isYConn) {
						// XY Lissajous mode (+/-5V full scale)
						px = margin + (sampleX * 0.1f + 0.5f) * plotW;
						py = margin + (-sampleY * 0.1f + 0.5f) * plotH;
					} else {
						// Y-T oscilloscope sweep mode (when only Y is connected)
						px = margin + ((float)i / (float)(N - 1)) * plotW;
						py = margin + (-sampleY * 0.1f + 0.5f) * plotH;
					}

					px = clamp(px, margin, w - margin);
					py = clamp(py, margin, h - margin);

					if (first) {
						nvgMoveTo(args.vg, px, py);
						first = false;
					} else {
						nvgLineTo(args.vg, px, py);
					}
				}

				nvgStrokeColor(args.vg, traceColor);
				nvgStrokeWidth(args.vg, 1.5f);
				nvgStroke(args.vg);
			}
		}

		nvgRestore(args.vg);
	}
};
#endif // METAMODULE

// ─────────────────────────────────────────────────────────────────────
//  Hardware Widgets
// ─────────────────────────────────────────────────────────────────────

struct GarmirePort : app::SvgPort {
	GarmirePort() { setSvg(Svg::load(asset::plugin(pluginInstance, "res/3_5mm_jacks.svg"))); }
};

struct GarmireTrimpot : RoundKnob {
	GarmireTrimpot() {
		setSvg(Svg::load(asset::plugin(pluginInstance, "res/tinyknob.svg")));
		if (bg) {
			bg->setSvg(Svg::load(asset::plugin(pluginInstance, "res/tinyknob_bg.svg")));
		}
	}
};

struct SerqetButton : app::SvgSwitch {
	SerqetButton() {
		momentary = true;
		addFrame(Svg::load(asset::plugin(pluginInstance, "res/button_round_4mm_0.svg")));
		addFrame(Svg::load(asset::plugin(pluginInstance, "res/button_round_4mm_1.svg")));
	}
};

struct SerqetBumperButton : app::SvgSwitch {
	SerqetBumperButton() {
		momentary = true;
		addFrame(Svg::load(asset::plugin(pluginInstance, "res/btn_bumper_0.svg")));
		addFrame(Svg::load(asset::plugin(pluginInstance, "res/btn_bumper_1.svg")));
	}
};

struct SerqetFader : app::SvgSlider {
	float lastDrawnNorm = -1.f;

	SerqetFader() {
		horizontal = true;
		forceLinear = true;
		speed = 2.0f;
		box.size = mm2px(math::Vec(108.24f, 10.00f));
		if (fb) {
			fb->box.size = box.size;
		}
		setHandleSvg(Svg::load(asset::plugin(pluginInstance, "res/crossfader.svg")));
		float halfHandleX = (handle && handle->box.size.x > 0.0f) ? (handle->box.size.x / 2.0f) : mm2px(4.0f);
		float cy = box.size.y / 2.0f;
		setHandlePosCentered(
			math::Vec(halfHandleX, cy),                  // minValue (0.0, Ch 1) at LEFT
			math::Vec(box.size.x - halfHandleX, cy)     // maxValue (1.0, Ch 2) at RIGHT
		);
	}

	void step() override {
		SvgSlider::step();
		auto* mod = dynamic_cast<Serqet*>(module);
		if (mod && handle) {
			float norm = clamp(mod->effectiveAlpha.load(std::memory_order_relaxed), 0.f, 1.f);
			if (std::fabs(norm - lastDrawnNorm) > 1e-4f) {
				lastDrawnNorm = norm;
				handle->box.pos = minHandlePos.plus(maxHandlePos.minus(minHandlePos).mult(norm));
				if (fb) {
					fb->setDirty();
				}
			}
		}
	}
};

// ─────────────────────────────────────────────────────────────────────
//  SerqetWidget — Panel & UI Layout (28 HP)
// ─────────────────────────────────────────────────────────────────────

struct SerqetWidget : ModuleWidget {
	SvgPanel* panel = nullptr;
	Serqet::SkinTheme currentTheme = Serqet::THEME_MEDIUM;

	void setTheme(Serqet::SkinTheme theme) {
		currentTheme = theme;
		if (panel) {
			std::string path;
			switch (theme) {
				case Serqet::THEME_LIGHT:
					path = asset::plugin(pluginInstance, "res/Serqet_Light.svg");
					break;
				case Serqet::THEME_DARK:
					path = asset::plugin(pluginInstance, "res/Serqet_Dark.svg");
					break;
				case Serqet::THEME_MEDIUM:
				default:
					path = asset::plugin(pluginInstance, "res/Serqet.svg");
					break;
			}
			panel->setBackground(Svg::load(path));
		}
	}

	void step() override {
		ModuleWidget::step();
		auto* mod = dynamic_cast<Serqet*>(module);
		if (mod && mod->skinTheme != currentTheme) {
			setTheme(mod->skinTheme);
		}
	}

	void appendContextMenu(Menu* menu) override {
		ModuleWidget::appendContextMenu(menu);
		auto* mod = dynamic_cast<Serqet*>(module);
		if (!mod) return;

		menu->addChild(new MenuSeparator());

		// Crossfade Curve Selection Menu
		menu->addChild(createMenuLabel("Crossfade Response"));
		const char* curveLabels[] = { "Linear", "Smoothstep", "Fade Out/In" };
		for (int i = 0; i < Serqet::XFADE_CURVES_COUNT; i++) {
			Serqet::XfadeCurve selected = (Serqet::XfadeCurve)i;
			menu->addChild(createCheckMenuItem(curveLabels[i], "",
				[=]() { return mod->xfadeCurve == selected; },
				[=]() { mod->xfadeCurve = selected; }
			));
		}

		// Cue Monitor Graticule Color
		menu->addChild(new MenuSeparator());
		menu->addChild(createMenuLabel("Cue Monitor Graticule"));
		const char* gratColorNames[] = { "Green", "Amber", "Navy", "Red", "White" };
		for (int i = 0; i < Serqet::GRAT_COLORS_COUNT; i++) {
			Serqet::GraticuleColor col = (Serqet::GraticuleColor)i;
			menu->addChild(createCheckMenuItem(gratColorNames[i], "",
				[=]() { return mod->cueGraticuleColor == col; },
				[=]() { mod->cueGraticuleColor = col; }
			));
		}

		// Main Out Graticule Color
		menu->addChild(new MenuSeparator());
		menu->addChild(createMenuLabel("Main Out Graticule"));
		for (int i = 0; i < Serqet::GRAT_COLORS_COUNT; i++) {
			Serqet::GraticuleColor col = (Serqet::GraticuleColor)i;
			menu->addChild(createCheckMenuItem(gratColorNames[i], "",
				[=]() { return mod->mainGraticuleColor == col; },
				[=]() { mod->mainGraticuleColor = col; }
			));
		}

		// Theme Selection Menu
		menu->addChild(new MenuSeparator());
		menu->addChild(createMenuLabel("Skin"));
		const char* skinLabels[] = { "Medium (Default)", "Light", "Dark" };
		for (int t = 0; t < 3; t++) {
			Serqet::SkinTheme selectedTheme = (Serqet::SkinTheme)t;
			menu->addChild(createCheckMenuItem(skinLabels[t], "",
				[=]() { return mod->skinTheme == selectedTheme; },
				[=]() {
					mod->skinTheme = selectedTheme;
					setTheme(selectedTheme);
				}
			));
		}

		garmire::addModuleVersionMenuItem(menu, "1.67");
	}

	SerqetWidget(Serqet* module) {
		printf("[SerqetWidget] Constructor start\n");
		setModule(module);
		panel = new SvgPanel();
		Serqet::SkinTheme initTheme = module ? module->skinTheme : Serqet::THEME_MEDIUM;
		currentTheme = initTheme;
		std::string path;
		switch (initTheme) {
			case Serqet::THEME_LIGHT:
				path = asset::plugin(pluginInstance, "res/Serqet_Light.svg");
				break;
			case Serqet::THEME_DARK:
				path = asset::plugin(pluginInstance, "res/Serqet_Dark.svg");
				break;
			case Serqet::THEME_MEDIUM:
			default:
				path = asset::plugin(pluginInstance, "res/Serqet.svg");
				break;
		}
		panel->setBackground(Svg::load(path));
		printf("[SerqetWidget] Background loaded\n");
		setPanel(panel);
		printf("[SerqetWidget] Panel set\n");

		// ── Column Coordinates (mm) ──
		const float col_x[11] = {
			7.000f, 19.824f, 32.648f, 45.472f, 58.296f,
			71.120f,
			83.944f, 96.768f, 109.592f, 122.416f, 135.240f
		};

#ifndef METAMODULE
		// ── Dual CRT Scopes (66 x 66 mm, Y center = 43.50 mm) ──
		// Scope 1: CUE MONITOR (Center X = 37.00 mm, Center Y = 43.50 mm)
		auto* scopeCue = new SerqetCrtWidget(module, false);
		scopeCue->box.pos = mm2px(Vec(37.00f - 33.00f, 43.50f - 33.00f));
		addChild(scopeCue);

		// Scope 2: MAIN OUT (Center X = 105.24 mm, Center Y = 43.50 mm)
		auto* scopeMain = new SerqetCrtWidget(module, true);
		scopeMain->box.pos = mm2px(Vec(105.24f - 33.00f, 43.50f - 33.00f));
		addChild(scopeMain);
#else
		// ── Dual CRT Scopes for MetaModule (Vector NanoVG) ──
		auto* scopeCue = new SerqetMetaModuleScopeWidget(module, false);
		scopeCue->box.pos = mm2px(Vec(37.00f - 33.00f, 43.50f - 33.00f));
		addChild(scopeCue);

		auto* scopeMain = new SerqetMetaModuleScopeWidget(module, true);
		scopeMain->box.pos = mm2px(Vec(105.24f - 33.00f, 43.50f - 33.00f));
		addChild(scopeMain);
#endif

		// ── Cue Buttons (Center Y = 80.00 mm) ──
		// CH 1 button at Center X = 7.00 mm, CH 2 button at Center X = 67.00 mm
		addParam(createParamCentered<SerqetButton>(mm2px(Vec(7.00f, 80.00f)), module, Serqet::CUE_CH1_PARAM));
		addParam(createParamCentered<SerqetButton>(mm2px(Vec(67.00f, 80.00f)), module, Serqet::CUE_CH2_PARAM));
		printf("[SerqetWidget] Cue buttons added\n");

#ifndef METAMODULE
		// ── Horizontal Crossfader Slider (Center X = 71.12 mm, Center Y = 88.50 mm, Travel = 108.24 mm) ──
		addParam(createParamCentered<SerqetFader>(mm2px(Vec(71.12f, 88.50f)), module, Serqet::CROSSFADE_PARAM));
#else
		addParam(createParamCentered<GarmireTrimpot>(mm2px(Vec(71.12f, 88.50f)), module, Serqet::CROSSFADE_PARAM));
#endif
		printf("[SerqetWidget] Crossfader added\n");

		// ── Crossfader Bumper Buttons (8x8mm, Center Y = 88.50 mm) ──
		// Ch 1 bumper at Center X = 9.00 mm, Ch 2 bumper at Center X = 133.24 mm
		addParam(createParamCentered<SerqetBumperButton>(mm2px(Vec(9.00f, 88.50f)), module, Serqet::BUMPER_CH1_PARAM));
		addParam(createParamCentered<SerqetBumperButton>(mm2px(Vec(133.24f, 88.50f)), module, Serqet::BUMPER_CH2_PARAM));
		printf("[SerqetWidget] Bumper buttons added\n");

		// ── Row 1 (Center Y = 104.00 mm) ──
		// CH 1 Inputs (X, Y, R, G, B)
		addInput(createInputCentered<GarmirePort>(mm2px(Vec(col_x[0], 104.00f)), module, Serqet::CH1_X_INPUT));
		addInput(createInputCentered<GarmirePort>(mm2px(Vec(col_x[1], 104.00f)), module, Serqet::CH1_Y_INPUT));
		addInput(createInputCentered<GarmirePort>(mm2px(Vec(col_x[2], 104.00f)), module, Serqet::CH1_R_INPUT));
		addInput(createInputCentered<GarmirePort>(mm2px(Vec(col_x[3], 104.00f)), module, Serqet::CH1_G_INPUT));
		addInput(createInputCentered<GarmirePort>(mm2px(Vec(col_x[4], 104.00f)), module, Serqet::CH1_B_INPUT));

		// Attenuverter Knobs
		addParam(createParamCentered<GarmireTrimpot>(mm2px(Vec(col_x[5], 104.00f)), module, Serqet::GRATICULE_CUE_PARAM));
		addParam(createParamCentered<GarmireTrimpot>(mm2px(Vec(col_x[6], 104.00f)), module, Serqet::GRATICULE_MAIN_PARAM));
		addParam(createParamCentered<GarmireTrimpot>(mm2px(Vec(col_x[7], 104.00f)), module, Serqet::FOCUS_PARAM));
		addParam(createParamCentered<GarmireTrimpot>(mm2px(Vec(col_x[8], 104.00f)), module, Serqet::BEAM_PARAM));
		addParam(createParamCentered<GarmireTrimpot>(mm2px(Vec(col_x[9], 104.00f)), module, Serqet::DECAY_PARAM));
		addParam(createParamCentered<GarmireTrimpot>(mm2px(Vec(col_x[10], 104.00f)), module, Serqet::BLOOM_PARAM));
		printf("[SerqetWidget] Row 1 added\n");

		// ── Row 2 (Center Y = 117.00 mm) ──
		// CH 2 Inputs (X, Y, R, G, B)
		addInput(createInputCentered<GarmirePort>(mm2px(Vec(col_x[0], 117.00f)), module, Serqet::CH2_X_INPUT));
		addInput(createInputCentered<GarmirePort>(mm2px(Vec(col_x[1], 117.00f)), module, Serqet::CH2_Y_INPUT));
		addInput(createInputCentered<GarmirePort>(mm2px(Vec(col_x[2], 117.00f)), module, Serqet::CH2_R_INPUT));
		addInput(createInputCentered<GarmirePort>(mm2px(Vec(col_x[3], 117.00f)), module, Serqet::CH2_G_INPUT));
		addInput(createInputCentered<GarmirePort>(mm2px(Vec(col_x[4], 117.00f)), module, Serqet::CH2_B_INPUT));

		// XFADE CV Input (Center X = 71.12 mm)
		addInput(createInputCentered<GarmirePort>(mm2px(Vec(col_x[5], 117.00f)), module, Serqet::XFADE_CV_INPUT));

		// Master Outputs (X, Y, R, G, B)
		addOutput(createOutputCentered<GarmirePort>(mm2px(Vec(col_x[6], 117.00f)), module, Serqet::X_OUTPUT));
		addOutput(createOutputCentered<GarmirePort>(mm2px(Vec(col_x[7], 117.00f)), module, Serqet::Y_OUTPUT));
		addOutput(createOutputCentered<GarmirePort>(mm2px(Vec(col_x[8], 117.00f)), module, Serqet::R_OUTPUT));
		addOutput(createOutputCentered<GarmirePort>(mm2px(Vec(col_x[9], 117.00f)), module, Serqet::G_OUTPUT));
		addOutput(createOutputCentered<GarmirePort>(mm2px(Vec(col_x[10], 117.00f)), module, Serqet::B_OUTPUT));
		printf("[SerqetWidget] Row 2 added\n");
		printf("[SerqetWidget] Constructor end\n");
	}
};

Model* modelSerqet = createModel<Serqet, SerqetWidget>("Serqet");
