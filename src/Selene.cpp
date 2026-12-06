#include "plugin.hpp"
#include <algorithm>
#include <cctype>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <string>

// ─────────────────────────────────────────────────────────────────────
//  SELENE — XYRGBI Step-Jump & Subpath Blanking Utility (8 HP, v1.0.0)
//  Utility class module that detects large per-sample X/Y jumps
//  (e.g. subpath traversal or discontinuities that cause spiderwebs)
//  and automatically blanks I, R, G, and B to 0 V over a phase-aligned
//  lookahead window while delaying X and Y by the exact same pre-blank
//  latency so optical extinction aligns cleanly with the jump.
// ─────────────────────────────────────────────────────────────────────

namespace {

inline float threshFromParam(float p) {
	if (p >= 0.995f) return -1.0f; // Off / bypassed
	float clamped = rack::math::clamp(p, 0.0f, 0.995f);
	return 0.01f * std::pow(2500.0f, clamped);
}

} // namespace

struct Selene : Module {
	enum SkinTheme {
		THEME_MEDIUM = 0,
		THEME_LIGHT = 1,
		THEME_DARK = 2
	};

	enum WindowMode {
		WINDOW_TIGHT = 0,       // preBlank = 1 sample, postBlank = 0 samples
		WINDOW_STANDARD = 1,    // Default: ~0.10 ms pre, ~0.05 ms post
		WINDOW_WIDE = 2,        // ~0.25 ms pre, ~0.15 ms post
		WINDOW_ZERO_LATENCY = 3 // preBlank = 0, postBlank = 0
	};

	enum MetricMode {
		METRIC_EUCLIDEAN = 0, // Default: elliptical L2 norm (dx/Tx)^2 + (dy/Ty)^2 > 1
		METRIC_PER_AXIS = 1   // |dx| > Tx || |dy| > Ty
	};

	SkinTheme skinTheme = THEME_MEDIUM;
	WindowMode windowMode = WINDOW_STANDARD;
	MetricMode metricMode = METRIC_EUCLIDEAN;

	enum ParamId {
		X_THRESH_PARAM,
		Y_THRESH_PARAM,
		LINK_PARAM,
		PARAMS_LEN
	};

	enum InputId {
		X_INPUT,
		Y_INPUT,
		I_INPUT,
		R_INPUT,
		G_INPUT,
		B_INPUT,
		INPUTS_LEN
	};

	enum OutputId {
		X_OUTPUT,
		Y_OUTPUT,
		I_OUTPUT,
		R_OUTPUT,
		G_OUTPUT,
		B_OUTPUT,
		OUTPUTS_LEN
	};

	enum LightId {
		LIGHTS_LEN
	};

	garmire::XYParamLink xyLink;

	static constexpr int MAX_CH = 16;
	static constexpr int BUF_SIZE = 64;
	static constexpr int BUF_MASK = BUF_SIZE - 1;
	static constexpr int MAX_LOOKAHEAD = BUF_SIZE - 2;

	struct ChannelState {
		float bufX[BUF_SIZE] = {};
		float bufY[BUF_SIZE] = {};
		float bufI[BUF_SIZE] = {};
		float bufR[BUF_SIZE] = {};
		float bufG[BUF_SIZE] = {};
		float bufB[BUF_SIZE] = {};
		uint8_t bufBlank[BUF_SIZE] = {};
		float prevX = 0.0f;
		float prevY = 0.0f;
		int writeIdx = 0;
		int postHold = 0;
		bool initialized = false;

		void reset() {
			for (int i = 0; i < BUF_SIZE; ++i) {
				bufX[i] = 0.0f;
				bufY[i] = 0.0f;
				bufI[i] = 0.0f;
				bufR[i] = 0.0f;
				bufG[i] = 0.0f;
				bufB[i] = 0.0f;
				bufBlank[i] = 0;
			}
			prevX = 0.0f;
			prevY = 0.0f;
			writeIdx = 0;
			postHold = 0;
			initialized = false;
		}
	};

	ChannelState chState[MAX_CH];
	int prevChannels = 0;

	struct ThreshParamQuantity : ParamQuantity {
		std::string getUnit() override {
			if (getValue() >= 0.995f) return "";
			return " V";
		}

		std::string getDisplayValueString() override {
			float p = getValue();
			if (p >= 0.995f) return "Off";
			float v = threshFromParam(p);
			char buf[32];
			if (v < 0.1f) {
				std::snprintf(buf, sizeof(buf), "%.3f", v);
			} else {
				std::snprintf(buf, sizeof(buf), "%.2f", v);
			}
			return std::string(buf);
		}

		void setDisplayValueString(std::string s) override {
			std::string low = s;
			for (char& ch : low) ch = (char)std::tolower((unsigned char)ch);
			if (low.find("off") != std::string::npos) {
				setValue(1.0f);
				return;
			}
			char* endP = nullptr;
			float v = std::strtof(s.c_str(), &endP);
			if (endP != s.c_str()) {
				v = rack::math::clamp(v, 0.01f, 24.0f);
				float p = std::log(v / 0.01f) / std::log(2500.0f);
				setValue(rack::math::clamp(p, 0.0f, 0.9949f));
			}
		}
	};

	Selene() {
		config(PARAMS_LEN, INPUTS_LEN, OUTPUTS_LEN, LIGHTS_LEN);

		configParam<ThreshParamQuantity>(X_THRESH_PARAM, 0.0f, 1.0f, 0.5f, "X jump threshold");
		configParam<ThreshParamQuantity>(Y_THRESH_PARAM, 0.0f, 1.0f, 0.5f, "Y jump threshold");
		configSwitch(LINK_PARAM, 0.0f, 1.0f, 1.0f, "Link X to Y", {"Independent", "Linked"});
		paramQuantities[LINK_PARAM]->randomizeEnabled = false;
		xyLink.configure(X_THRESH_PARAM, Y_THRESH_PARAM, LINK_PARAM);

		// Inputs: Row 1 (X, Y, I), Row 2 (R, G, B)
		configInput(X_INPUT, "X");
		configInput(Y_INPUT, "Y");
		configInput(I_INPUT, "Intensity");
		configInput(R_INPUT, "Red");
		configInput(G_INPUT, "Green");
		configInput(B_INPUT, "Blue");

		// Outputs: Row 3 (X, Y, I), Row 4 (R, G, B)
		configOutput(X_OUTPUT, "X");
		configOutput(Y_OUTPUT, "Y");
		configOutput(I_OUTPUT, "Intensity");
		configOutput(R_OUTPUT, "Red");
		configOutput(G_OUTPUT, "Green");
		configOutput(B_OUTPUT, "Blue");
	}

	void onReset(const ResetEvent& e) override {
		Module::onReset(e);
		windowMode = WINDOW_STANDARD;
		metricMode = METRIC_EUCLIDEAN;
		for (int c = 0; c < MAX_CH; ++c) {
			chState[c].reset();
		}
		prevChannels = 0;
		xyLink.reset();
	}

	void onRandomize(const RandomizeEvent& e) override {
		Module::onRandomize(e);
		xyLink.onRandomize(this);
	}

	json_t* dataToJson() override {
		json_t* rootJ = json_object();
		json_object_set_new(rootJ, "skinTheme", json_integer((int)skinTheme));
		json_object_set_new(rootJ, "windowMode", json_integer((int)windowMode));
		json_object_set_new(rootJ, "metricMode", json_integer((int)metricMode));
		return rootJ;
	}

	void dataFromJson(json_t* rootJ) override {
		json_t* stJ = json_object_get(rootJ, "skinTheme");
		if (stJ) {
			int v = json_integer_value(stJ);
			if (v >= 0 && v <= 2) skinTheme = (SkinTheme)v;
		}
		json_t* wmJ = json_object_get(rootJ, "windowMode");
		if (wmJ) {
			int v = json_integer_value(wmJ);
			if (v >= 0 && v <= 3) windowMode = (WindowMode)v;
		}
		json_t* mmJ = json_object_get(rootJ, "metricMode");
		if (mmJ) {
			int v = json_integer_value(mmJ);
			if (v >= 0 && v <= 1) metricMode = (MetricMode)v;
		}
		xyLink.reset();
	}

	void process(const ProcessArgs& args) override {
		xyLink.process(this);

		int channels = 1;
		for (int i = 0; i < INPUTS_LEN; ++i) {
			channels = std::max(channels, inputs[i].getChannels());
		}
		channels = rack::math::clamp(channels, 1, MAX_CH);

		if (channels < prevChannels) {
			for (int c = channels; c < prevChannels; ++c) {
				chState[c].initialized = false;
			}
		}
		prevChannels = channels;

		for (int o = 0; o < OUTPUTS_LEN; ++o) {
			outputs[o].setChannels(channels);
		}

		int preBlank = 0;
		int postBlank = 0;
		switch (windowMode) {
			case WINDOW_TIGHT:
				preBlank = 1;
				postBlank = 0;
				break;
			case WINDOW_WIDE:
				preBlank = rack::math::clamp((int)std::lround(0.00025f * args.sampleRate), 1, MAX_LOOKAHEAD);
				postBlank = rack::math::clamp((int)std::lround(0.00015f * args.sampleRate), 1, MAX_LOOKAHEAD);
				break;
			case WINDOW_ZERO_LATENCY:
				preBlank = 0;
				postBlank = 0;
				break;
			case WINDOW_STANDARD:
			default:
				preBlank = rack::math::clamp((int)std::lround(0.00010f * args.sampleRate), 1, MAX_LOOKAHEAD);
				postBlank = rack::math::clamp((int)std::lround(0.00005f * args.sampleRate), 1, MAX_LOOKAHEAD);
				break;
		}

		float threshX = threshFromParam(params[X_THRESH_PARAM].getValue());
		float threshY = threshFromParam(params[Y_THRESH_PARAM].getValue());
		float invTx = (threshX > 0.0f) ? (1.0f / threshX) : 0.0f;
		float invTy = (threshY > 0.0f) ? (1.0f / threshY) : 0.0f;

		bool iConnected = inputs[I_INPUT].isConnected();

		for (int c = 0; c < channels; ++c) {
			float inX = inputs[X_INPUT].getPolyVoltage(c);
			float inY = inputs[Y_INPUT].getPolyVoltage(c);
			float inI = iConnected ? inputs[I_INPUT].getPolyVoltage(c) : 5.0f;
			float inR = inputs[R_INPUT].getPolyVoltage(c);
			float inG = inputs[G_INPUT].getPolyVoltage(c);
			float inB = inputs[B_INPUT].getPolyVoltage(c);

			ChannelState& st = chState[c];
			if (!st.initialized) {
				for (int i = 0; i < BUF_SIZE; ++i) {
					st.bufX[i] = inX;
					st.bufY[i] = inY;
					st.bufI[i] = inI;
					st.bufR[i] = inR;
					st.bufG[i] = inG;
					st.bufB[i] = inB;
					st.bufBlank[i] = 0;
				}
				st.prevX = inX;
				st.prevY = inY;
				st.writeIdx = 0;
				st.postHold = 0;
				st.initialized = true;
			}

			float dx = std::fabs(inX - st.prevX);
			float dy = std::fabs(inY - st.prevY);
			st.prevX = inX;
			st.prevY = inY;

			bool isJump = false;
			if (metricMode == METRIC_EUCLIDEAN) {
				float nx = dx * invTx;
				float ny = dy * invTy;
				isJump = (nx * nx + ny * ny) > 1.0f;
			} else {
				isJump = (dx * invTx > 1.0f) || (dy * invTy > 1.0f);
			}

			int w = st.writeIdx;
			st.bufX[w] = inX;
			st.bufY[w] = inY;
			st.bufI[w] = inI;
			st.bufR[w] = inR;
			st.bufG[w] = inG;
			st.bufB[w] = inB;

			if (isJump) {
				st.bufBlank[w] = 1;
				for (int k = 1; k <= preBlank; ++k) {
					st.bufBlank[(w - k) & BUF_MASK] = 1;
				}
				st.postHold = postBlank;
			} else if (st.postHold > 0) {
				st.bufBlank[w] = 1;
				st.postHold--;
			} else {
				st.bufBlank[w] = 0;
			}

			int r = (w - preBlank) & BUF_MASK;
			bool blanked = (st.bufBlank[r] != 0);

			outputs[X_OUTPUT].setVoltage(st.bufX[r], c);
			outputs[Y_OUTPUT].setVoltage(st.bufY[r], c);
			outputs[I_OUTPUT].setVoltage(blanked ? 0.0f : st.bufI[r], c);
			outputs[R_OUTPUT].setVoltage(blanked ? 0.0f : st.bufR[r], c);
			outputs[G_OUTPUT].setVoltage(blanked ? 0.0f : st.bufG[r], c);
			outputs[B_OUTPUT].setVoltage(blanked ? 0.0f : st.bufB[r], c);

			st.writeIdx = (w + 1) & BUF_MASK;
		}
	}
};

struct SeleneWidget : ModuleWidget {
	SvgPanel* panel = nullptr;
	Selene::SkinTheme currentTheme = Selene::THEME_MEDIUM;

	void setTheme(Selene::SkinTheme theme) {
		currentTheme = theme;
		if (panel) {
			std::string path;
			switch (theme) {
				case Selene::THEME_LIGHT:
					path = asset::plugin(pluginInstance, "res/Selene_Light.svg");
					break;
				case Selene::THEME_DARK:
					path = asset::plugin(pluginInstance, "res/Selene_Dark.svg");
					break;
				case Selene::THEME_MEDIUM:
				default:
					path = asset::plugin(pluginInstance, "res/Selene.svg");
					break;
			}
			panel->setBackground(Svg::load(path));
		}
	}

	void step() override {
		ModuleWidget::step();
		auto* mod = dynamic_cast<Selene*>(module);
		if (mod && mod->skinTheme != currentTheme) {
			setTheme(mod->skinTheme);
		}
	}

	SeleneWidget(Selene* module) {
		setModule(module);
		panel = new SvgPanel();
		Selene::SkinTheme initTheme = module ? module->skinTheme : Selene::THEME_MEDIUM;
		currentTheme = initTheme;
		std::string initPath;
		switch (initTheme) {
			case Selene::THEME_LIGHT:
				initPath = asset::plugin(pluginInstance, "res/Selene_Light.svg");
				break;
			case Selene::THEME_DARK:
				initPath = asset::plugin(pluginInstance, "res/Selene_Dark.svg");
				break;
			case Selene::THEME_MEDIUM:
			default:
				initPath = asset::plugin(pluginInstance, "res/Selene.svg");
				break;
		}
		panel->setBackground(Svg::load(initPath));
		setPanel(panel);

		// Zone 2: Threshold Knobs + X -> Y Link Switch
		addParam(createParamCentered<garmire::GarmireKnob>(mm2px(Vec(10.16, 21.59)), module, Selene::X_THRESH_PARAM));
		addParam(createParamCentered<garmire::GarmireSmallSwitch2>(mm2px(Vec(20.32, 21.59)), module, Selene::LINK_PARAM));
		addParam(createParamCentered<garmire::GarmireLinkedYKnob>(mm2px(Vec(30.48, 21.59)), module, Selene::Y_THRESH_PARAM)->withLink(Selene::LINK_PARAM));

		// Zone 4A: IN Section (X, Y, I / R, G, B)
		addInput(createInputCentered<garmire::GarmirePort>(mm2px(Vec(7.00, 67.50)), module, Selene::X_INPUT));
		addInput(createInputCentered<garmire::GarmirePort>(mm2px(Vec(20.32, 67.50)), module, Selene::Y_INPUT));
		addInput(createInputCentered<garmire::GarmirePort>(mm2px(Vec(33.64, 67.50)), module, Selene::I_INPUT));

		addInput(createInputCentered<garmire::GarmirePort>(mm2px(Vec(7.00, 80.50)), module, Selene::R_INPUT));
		addInput(createInputCentered<garmire::GarmirePort>(mm2px(Vec(20.32, 80.50)), module, Selene::G_INPUT));
		addInput(createInputCentered<garmire::GarmirePort>(mm2px(Vec(33.64, 80.50)), module, Selene::B_INPUT));

		// Zone 4B: OUT Section (X, Y, I / R, G, B)
		addOutput(createOutputCentered<garmire::GarmirePort>(mm2px(Vec(7.00, 104.00)), module, Selene::X_OUTPUT));
		addOutput(createOutputCentered<garmire::GarmirePort>(mm2px(Vec(20.32, 104.00)), module, Selene::Y_OUTPUT));
		addOutput(createOutputCentered<garmire::GarmirePort>(mm2px(Vec(33.64, 104.00)), module, Selene::I_OUTPUT));

		addOutput(createOutputCentered<garmire::GarmirePort>(mm2px(Vec(7.00, 117.00)), module, Selene::R_OUTPUT));
		addOutput(createOutputCentered<garmire::GarmirePort>(mm2px(Vec(20.32, 117.00)), module, Selene::G_OUTPUT));
		addOutput(createOutputCentered<garmire::GarmirePort>(mm2px(Vec(33.64, 117.00)), module, Selene::B_OUTPUT));
	}

	void appendContextMenu(ui::Menu* menu) override {
		Selene* mod = dynamic_cast<Selene*>(this->module);
		if (!mod) return;

		menu->addChild(new ui::MenuSeparator());
		menu->addChild(createMenuLabel("Blanking Window"));
		const char* windowLabels[] = {
			"Tight (1 samp)",
			"Standard (0.10 ms)",
			"Wide (0.25 ms)",
			"Zero Latency"
		};
		for (int i = 0; i < 4; ++i) {
			Selene::WindowMode wm = (Selene::WindowMode)i;
			menu->addChild(createCheckMenuItem(windowLabels[i], "",
				[=]() { return mod->windowMode == wm; },
				[=]() { mod->windowMode = wm; }
			));
		}

		menu->addChild(new ui::MenuSeparator());
		menu->addChild(createMenuLabel("Detection Metric"));
		const char* metricLabels[] = {
			"Euclidean (Elliptical)",
			"Per-Axis (X or Y)"
		};
		for (int i = 0; i < 2; ++i) {
			Selene::MetricMode mm = (Selene::MetricMode)i;
			menu->addChild(createCheckMenuItem(metricLabels[i], "",
				[=]() { return mod->metricMode == mm; },
				[=]() { mod->metricMode = mm; }
			));
		}

		menu->addChild(new ui::MenuSeparator());
		menu->addChild(createMenuLabel("Skin"));
		const char* skinLabels[] = {
			"Medium (Default)",
			"Light",
			"Dark"
		};
		for (int i = 0; i < 3; ++i) {
			Selene::SkinTheme theme = (Selene::SkinTheme)i;
			menu->addChild(createCheckMenuItem(skinLabels[i], "",
				[=]() { return mod->skinTheme == theme; },
				[=]() {
					mod->skinTheme = theme;
					setTheme(theme);
				}
			));
		}

		garmire::addModuleVersionMenuItem(menu, "1.00");
	}
};

Model* modelSelene = createModel<Selene, SeleneWidget>("Selene");
