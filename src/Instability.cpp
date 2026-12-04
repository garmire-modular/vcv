#include "plugin.hpp"
#include "dsp/Instability.hpp"

// ─────────────────────────────────────────────────────────────────────
//  Instability — Standalone 3-Axis Organic Drift Generator
// ─────────────────────────────────────────────────────────────────────

struct Instability : Module {
	enum SkinTheme {
		THEME_MEDIUM = 0,
		THEME_LIGHT,
		THEME_DARK
	};
	SkinTheme skinTheme = THEME_MEDIUM;

	enum ParamId {
		FREQ_DRIFT_PARAM,
		PHASE_DRIFT_PARAM,
		AMP_DRIFT_PARAM,
		FREQ_TRIM_PARAM,
		PHASE_TRIM_PARAM,
		AMP_TRIM_PARAM,
		PARAMS_LEN
	};

	enum InputId {
		FREQ_INPUT,
		PHASE_INPUT,
		AMP_INPUT,
		SIGNAL_INPUT,
		INPUTS_LEN
	};

	enum OutputId {
		SIGNAL_OUTPUT,
		OUTPUTS_LEN
	};

	enum LightId {
		LIGHTS_LEN
	};

	struct ChannelState {
		garmire::DriftGenerator driftFreq;
		garmire::DriftGenerator driftPhase;
		garmire::DriftGenerator driftAmp;
	};

	ChannelState state[16];

	Instability() {
		config(PARAMS_LEN, INPUTS_LEN, OUTPUTS_LEN, LIGHTS_LEN);

		// Main Knobs
		configParam(FREQ_DRIFT_PARAM, 0.f, 1.f, 0.2f, "Frequency drift rate", "%", 0.f, 100.f);
		configParam(PHASE_DRIFT_PARAM, 0.f, 1.f, 0.2f, "Phase drift rate", "%", 0.f, 100.f);
		configParam(AMP_DRIFT_PARAM, 0.f, 1.f, 0.2f, "Amplitude drift rate", "%", 0.f, 100.f);

		// Attenuverters (-1 to +1, default 0.0)
		configParam(FREQ_TRIM_PARAM, -1.f, 1.f, 0.f, "Frequency drift rate CV depth", "%", 0.f, 100.f);
		configParam(PHASE_TRIM_PARAM, -1.f, 1.f, 0.f, "Phase drift rate CV depth", "%", 0.f, 100.f);
		configParam(AMP_TRIM_PARAM, -1.f, 1.f, 0.f, "Amplitude drift rate CV depth", "%", 0.f, 100.f);

		// CV Rate Inputs
		configInput(FREQ_INPUT, "Frequency drift rate CV");
		configInput(PHASE_INPUT, "Phase drift rate CV");
		configInput(AMP_INPUT, "Amplitude drift rate CV");

		// Signal I/O
		configInput(SIGNAL_INPUT, "Signal");
		configOutput(SIGNAL_OUTPUT, "Signal / drift CV");

		for (int i = 0; i < 16; i++) {
			state[i].driftFreq.init(1001u + i * 333u);
			state[i].driftPhase.init(2002u + i * 444u);
			state[i].driftAmp.init(3003u + i * 555u);
		}
	}

	float getModParam(int paramId, int attvId, int inputId, int channel) {
		float val = params[paramId].getValue();
		if (inputs[inputId].isConnected()) {
			val += (inputs[inputId].getPolyVoltage(channel) / 5.f) * params[attvId].getValue();
		}
		return val;
	}

	json_t* dataToJson() override {
		json_t* rootJ = json_object();
		json_object_set_new(rootJ, "skinTheme", json_integer((int)skinTheme));
		return rootJ;
	}

	void dataFromJson(json_t* rootJ) override {
		json_t* stJ = json_object_get(rootJ, "skinTheme");
		if (stJ) skinTheme = (SkinTheme)json_integer_value(stJ);
	}



	void process(const ProcessArgs& args) override {
		int freqCh  = inputs[FREQ_INPUT].getChannels();
		int phaseCh = inputs[PHASE_INPUT].getChannels();
		int ampCh   = inputs[AMP_INPUT].getChannels();
		int sigCh   = inputs[SIGNAL_INPUT].getChannels();

		int channels = std::max({freqCh, phaseCh, ampCh, sigCh, 1});

		outputs[SIGNAL_OUTPUT].setChannels(channels);

		for (int c = 0; c < channels; c++) {
			float rateFreq  = clamp(getModParam(FREQ_DRIFT_PARAM, FREQ_TRIM_PARAM, FREQ_INPUT, c), 0.f, 1.f);
			float ratePhase = clamp(getModParam(PHASE_DRIFT_PARAM, PHASE_TRIM_PARAM, PHASE_INPUT, c), 0.f, 1.f);
			float rateAmp   = clamp(getModParam(AMP_DRIFT_PARAM, AMP_TRIM_PARAM, AMP_INPUT, c), 0.f, 1.f);

			float valFreq  = state[c].driftFreq.process(args.sampleTime, rateFreq);
			float valPhase = state[c].driftPhase.process(args.sampleTime, ratePhase);
			float valAmp   = state[c].driftAmp.process(args.sampleTime, rateAmp);

			// Multi-axis organic drift combination
			float driftCombined = valAmp + 0.2f * valPhase + 0.1f * valFreq;

			if (inputs[SIGNAL_INPUT].isConnected()) {
				float inVolt = inputs[SIGNAL_INPUT].getPolyVoltage(c);
				float outVolt = inVolt * (1.0f + driftCombined * 0.5f);
				outputs[SIGNAL_OUTPUT].setVoltage(outVolt, c);
			} else {
				// Standalone drift CV (+/-5V) when signal input is unpatched
				outputs[SIGNAL_OUTPUT].setVoltage(clamp(driftCombined, -1.f, 1.f) * 5.0f, c);
			}
		}
	}
};

struct InstabilityWidget : ModuleWidget {
	SvgPanel* panel = nullptr;
	Instability::SkinTheme currentTheme = Instability::THEME_MEDIUM;

	void setTheme(Instability::SkinTheme theme) {
		currentTheme = theme;
		if (panel) {
			std::string path;
			switch (theme) {
				case Instability::THEME_LIGHT:
					path = asset::plugin(pluginInstance, "res/Instability_Light.svg");
					break;
				case Instability::THEME_DARK:
					path = asset::plugin(pluginInstance, "res/Instability_Dark.svg");
					break;
				case Instability::THEME_MEDIUM:
				default:
					path = asset::plugin(pluginInstance, "res/Instability.svg");
					break;
			}
			panel->setBackground(Svg::load(path));
		}
	}

	void step() override {
		ModuleWidget::step();
		auto* mod = dynamic_cast<Instability*>(module);
		if (mod && mod->skinTheme != currentTheme) {
			setTheme(mod->skinTheme);
		}
	}

	InstabilityWidget(Instability* module) {
		setModule(module);
				panel = new SvgPanel();
		Instability::SkinTheme initTheme = module ? module->skinTheme : Instability::THEME_MEDIUM;
		currentTheme = initTheme;
		std::string initPath;
		switch (initTheme) {
			case Instability::THEME_LIGHT:
				initPath = asset::plugin(pluginInstance, "res/Instability_Light.svg");
				break;
			case Instability::THEME_DARK:
				initPath = asset::plugin(pluginInstance, "res/Instability_Dark.svg");
				break;
			case Instability::THEME_MEDIUM:
			default:
				initPath = asset::plugin(pluginInstance, "res/Instability.svg");
				break;
		}
		panel->setBackground(Svg::load(initPath));
		setPanel(panel);

		// Main Controls
		// Row 1: FREQ (7.62 mm) & PHASE (22.86 mm) (Center Y = 21.59 mm)
		addParam(createParamCentered<garmire::GarmireKnob>(mm2px(Vec(7.62, 21.59)), module, Instability::FREQ_DRIFT_PARAM));
		addParam(createParamCentered<garmire::GarmireKnob>(mm2px(Vec(22.86, 21.59)), module, Instability::PHASE_DRIFT_PARAM));

		// Row 2: AMP (15.24 mm) (Center Y = 43.00 mm)
		addParam(createParamCentered<garmire::GarmireKnob>(mm2px(Vec(15.24, 43.00)), module, Instability::AMP_DRIFT_PARAM));

		// Attenuverter Trimpots
		// Trimpot Row 1: FREQ (7.62 mm) & PHASE (22.86 mm) (Center Y = 65.00 mm)
		addParam(createParamCentered<garmire::GarmireTrimpot>(mm2px(Vec(7.62, 65.00)), module, Instability::FREQ_TRIM_PARAM));
		addParam(createParamCentered<garmire::GarmireTrimpot>(mm2px(Vec(22.86, 65.00)), module, Instability::PHASE_TRIM_PARAM));

		// Trimpot Row 2: AMP (15.24 mm) (Center Y = 77.00 mm)
		addParam(createParamCentered<garmire::GarmireTrimpot>(mm2px(Vec(15.24, 77.00)), module, Instability::AMP_TRIM_PARAM));

		// Bottom I/O Jacks (12.50 mm pitch)
		// Row 1: FREQ CV (7.62 mm) & PHASE CV (22.86 mm) (Center Y = 93.00 mm)
		addInput(createInputCentered<garmire::GarmirePort>(mm2px(Vec(7.62, 93.00)), module, Instability::FREQ_INPUT));
		addInput(createInputCentered<garmire::GarmirePort>(mm2px(Vec(22.86, 93.00)), module, Instability::PHASE_INPUT));

		// Row 2: AMP CV (15.24 mm) (Center Y = 105.50 mm)
		addInput(createInputCentered<garmire::GarmirePort>(mm2px(Vec(15.24, 105.50)), module, Instability::AMP_INPUT));

		// Row 3: Signal I/O (Center Y = 118.00 mm): Signal IN (7.62), Signal OUT (22.86)
		addInput(createInputCentered<garmire::GarmirePort>(mm2px(Vec(7.62, 118.00)), module, Instability::SIGNAL_INPUT));
		addOutput(createOutputCentered<garmire::GarmirePort>(mm2px(Vec(22.86, 118.00)), module, Instability::SIGNAL_OUTPUT));
	}

	void appendContextMenu(ui::Menu* menu) override {
		Instability* module = dynamic_cast<Instability*>(this->module);
		if (!module) return;

		menu->addChild(new ui::MenuSeparator);
		menu->addChild(createMenuLabel("Skin"));

		static const char* skinLabels[] = {
			"Medium (Default)",
			"Light",
			"Dark"
		};

		for (int i = 0; i < 3; ++i) {
			Instability::SkinTheme theme = (Instability::SkinTheme)i;
			menu->addChild(createCheckMenuItem(skinLabels[i], "",
				[=]() { return module->skinTheme == theme; },
				[=]() {
					module->skinTheme = theme;
					setTheme(theme);
				}
			));
		}

		garmire::addModuleVersionMenuItem(menu, "2.02");
	}
};

Model* modelInstability = createModel<Instability, InstabilityWidget>("Instability");
