#include "plugin.hpp"

// ─────────────────────────────────────────────────────────────────────
//  RGB — Direct Linear Color Generator with Real-Time Preview
// ─────────────────────────────────────────────────────────────────────

struct Rgb : Module {
	enum SkinTheme {
		THEME_MEDIUM = 0,
		THEME_LIGHT,
		THEME_DARK
	};
	SkinTheme skinTheme = THEME_MEDIUM;

	enum ParamId {
		RED_PARAM,
		GREEN_PARAM,
		BLUE_PARAM,
		RED_TRIM_PARAM,
		GREEN_TRIM_PARAM,
		BLUE_TRIM_PARAM,
		PARAMS_LEN
	};

	enum InputId {
		RED_INPUT,
		GREEN_INPUT,
		BLUE_INPUT,
		INPUTS_LEN
	};

	enum OutputId {
		R_OUTPUT,
		G_OUTPUT,
		B_OUTPUT,
		OUTPUTS_LEN
	};

	enum LightId {
		LIGHTS_LEN
	};

	Rgb() {
		config(PARAMS_LEN, INPUTS_LEN, OUTPUTS_LEN, LIGHTS_LEN);

		// Main Knobs
		configParam(RED_PARAM, 0.f, 1.f, 1.f, "Red Voltage", "%", 0.f, 100.f);
		configParam(GREEN_PARAM, 0.f, 1.f, 0.f, "Green Voltage", "%", 0.f, 100.f);
		configParam(BLUE_PARAM, 0.f, 1.f, 0.f, "Blue Voltage", "%", 0.f, 100.f);

		// Attenuverters (-1 to +1, default 0.0)
		configParam(RED_TRIM_PARAM, -1.f, 1.f, 0.f, "Red CV depth", "%", 0.f, 100.f);
		configParam(GREEN_TRIM_PARAM, -1.f, 1.f, 0.f, "Green CV depth", "%", 0.f, 100.f);
		configParam(BLUE_TRIM_PARAM, -1.f, 1.f, 0.f, "Blue CV depth", "%", 0.f, 100.f);

		// Inputs
		configInput(RED_INPUT, "Red CV");
		configInput(GREEN_INPUT, "Green CV");
		configInput(BLUE_INPUT, "Blue CV");

		// Outputs
		configOutput(R_OUTPUT, "Red Signal (0-5V)");
		configOutput(G_OUTPUT, "Green Signal (0-5V)");
		configOutput(B_OUTPUT, "Blue Signal (0-5V)");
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
		int rCh = inputs[RED_INPUT].getChannels();
		int gCh = inputs[GREEN_INPUT].getChannels();
		int bCh = inputs[BLUE_INPUT].getChannels();

		int channels = std::max({rCh, gCh, bCh, 1});

		outputs[R_OUTPUT].setChannels(channels);
		outputs[G_OUTPUT].setChannels(channels);
		outputs[B_OUTPUT].setChannels(channels);

		for (int c = 0; c < channels; c++) {
			float rNorm = clamp(getModParam(RED_PARAM, RED_TRIM_PARAM, RED_INPUT, c), 0.f, 1.f);
			float gNorm = clamp(getModParam(GREEN_PARAM, GREEN_TRIM_PARAM, GREEN_INPUT, c), 0.f, 1.f);
			float bNorm = clamp(getModParam(BLUE_PARAM, BLUE_TRIM_PARAM, BLUE_INPUT, c), 0.f, 1.f);

			outputs[R_OUTPUT].setVoltage(rNorm * 5.0f, c);
			outputs[G_OUTPUT].setVoltage(gNorm * 5.0f, c);
			outputs[B_OUTPUT].setVoltage(bNorm * 5.0f, c);
		}
	}
};

struct RgbColorPreviewWidget : Widget {
	Rgb* module;

	RgbColorPreviewWidget() : module(nullptr) {}

	void draw(const DrawArgs& args) override {
		float r = 1.0f, g = 0.0f, b = 0.0f;
		if (module) {
			r = clamp(module->outputs[Rgb::R_OUTPUT].getVoltage() / 5.0f, 0.0f, 1.0f);
			g = clamp(module->outputs[Rgb::G_OUTPUT].getVoltage() / 5.0f, 0.0f, 1.0f);
			b = clamp(module->outputs[Rgb::B_OUTPUT].getVoltage() / 5.0f, 0.0f, 1.0f);
		}

		nvgBeginPath(args.vg);
		nvgRoundedRect(args.vg, 0.f, 0.f, box.size.x, box.size.y, mm2px(1.0f));
		nvgFillColor(args.vg, nvgRGBf(r, g, b));
		nvgFill(args.vg);

		nvgStrokeColor(args.vg, nvgRGB(0x2c, 0x2c, 0x2c));
		nvgStrokeWidth(args.vg, 1.0f);
		nvgStroke(args.vg);
	}
};

struct RgbWidget : ModuleWidget {
	SvgPanel* panel = nullptr;
	Rgb::SkinTheme currentTheme = Rgb::THEME_MEDIUM;

	void setTheme(Rgb::SkinTheme theme) {
		currentTheme = theme;
		if (panel) {
			std::string path;
			switch (theme) {
				case Rgb::THEME_LIGHT:
					path = asset::plugin(pluginInstance, "res/Rgb_Light.svg");
					break;
				case Rgb::THEME_DARK:
					path = asset::plugin(pluginInstance, "res/Rgb_Dark.svg");
					break;
				case Rgb::THEME_MEDIUM:
				default:
					path = asset::plugin(pluginInstance, "res/Rgb.svg");
					break;
			}
			panel->setBackground(Svg::load(path));
		}
	}

	void step() override {
		ModuleWidget::step();
		auto* mod = dynamic_cast<Rgb*>(module);
		if (mod && mod->skinTheme != currentTheme) {
			setTheme(mod->skinTheme);
		}
	}

	RgbWidget(Rgb* module) {
		setModule(module);
				panel = new SvgPanel();
		Rgb::SkinTheme initTheme = module ? module->skinTheme : Rgb::THEME_MEDIUM;
		currentTheme = initTheme;
		std::string initPath;
		switch (initTheme) {
			case Rgb::THEME_LIGHT:
				initPath = asset::plugin(pluginInstance, "res/Rgb_Light.svg");
				break;
			case Rgb::THEME_DARK:
				initPath = asset::plugin(pluginInstance, "res/Rgb_Dark.svg");
				break;
			case Rgb::THEME_MEDIUM:
			default:
				initPath = asset::plugin(pluginInstance, "res/Rgb.svg");
				break;
		}
		panel->setBackground(Svg::load(initPath));
		setPanel(panel);

		// Main Knobs (Center X = 15.24mm)
		addParam(createParamCentered<garmire::GarmireKnob>(mm2px(Vec(15.24, 21.59)), module, Rgb::RED_PARAM));
		addParam(createParamCentered<garmire::GarmireKnob>(mm2px(Vec(15.24, 40.00)), module, Rgb::GREEN_PARAM));
		addParam(createParamCentered<garmire::GarmireKnob>(mm2px(Vec(15.24, 58.41)), module, Rgb::BLUE_PARAM));

		// Live Color Preview Rounded Rectangle (19.05mm x 3.81mm [0.15in] at center Y = 71.58mm)
		RgbColorPreviewWidget* preview = createWidget<RgbColorPreviewWidget>(mm2px(Vec(5.715, 69.675)));
		preview->box.size = mm2px(Vec(19.05, 3.81));
		preview->module = module;
		addChild(preview);

		// Trimpots (Row Y = 83.00mm)
		addParam(createParamCentered<garmire::GarmireTrimpot>(mm2px(Vec(6.00, 83.00)), module, Rgb::RED_TRIM_PARAM));
		addParam(createParamCentered<garmire::GarmireTrimpot>(mm2px(Vec(15.24, 83.00)), module, Rgb::GREEN_TRIM_PARAM));
		addParam(createParamCentered<garmire::GarmireTrimpot>(mm2px(Vec(24.48, 83.00)), module, Rgb::BLUE_TRIM_PARAM));

		// CV Inputs (Middle Jack Row Y = 105.41mm)
		addInput(createInputCentered<garmire::GarmirePort>(mm2px(Vec(6.00, 105.41)), module, Rgb::RED_INPUT));
		addInput(createInputCentered<garmire::GarmirePort>(mm2px(Vec(15.24, 105.41)), module, Rgb::GREEN_INPUT));
		addInput(createInputCentered<garmire::GarmirePort>(mm2px(Vec(24.48, 105.41)), module, Rgb::BLUE_INPUT));

		// Outputs (Bottom Jack Row Y = 116.84mm)
		addOutput(createOutputCentered<garmire::GarmirePort>(mm2px(Vec(6.00, 116.84)), module, Rgb::R_OUTPUT));
		addOutput(createOutputCentered<garmire::GarmirePort>(mm2px(Vec(15.24, 116.84)), module, Rgb::G_OUTPUT));
		addOutput(createOutputCentered<garmire::GarmirePort>(mm2px(Vec(24.48, 116.84)), module, Rgb::B_OUTPUT));
	}

	void appendContextMenu(ui::Menu* menu) override {
		Rgb* module = dynamic_cast<Rgb*>(this->module);
		if (!module) return;

		menu->addChild(new ui::MenuSeparator);
		menu->addChild(createMenuLabel("Skin"));

		static const char* skinLabels[] = {
			"Medium (Default)",
			"Light",
			"Dark"
		};

		for (int i = 0; i < 3; ++i) {
			Rgb::SkinTheme theme = (Rgb::SkinTheme)i;
			menu->addChild(createCheckMenuItem(skinLabels[i], "",
				[=]() { return module->skinTheme == theme; },
				[=]() {
					module->skinTheme = theme;
					setTheme(theme);
				}
			));
		}

		garmire::addModuleVersionMenuItem(menu, "2.01");
	}
};

Model* modelRgb = createModel<Rgb, RgbWidget>("Rgb");
