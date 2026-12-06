#include "plugin.hpp"
#include <cmath>

struct Stretch : Module {
	enum SkinTheme {
		THEME_MEDIUM = 0,
		THEME_LIGHT,
		THEME_DARK
	};
	SkinTheme skinTheme = THEME_MEDIUM;

	enum ParamId {
		X_STRETCH_PARAM,
		X_CV_ATTEN_PARAM,
		Y_STRETCH_PARAM,
		Y_CV_ATTEN_PARAM,
		LINK_PARAM,
		PARAMS_LEN
	};
	enum InputId {
		X_INPUT,
		Y_INPUT,
		X_CV_INPUT,
		Y_CV_INPUT,
		INPUTS_LEN
	};
	enum OutputId {
		X_OUTPUT,
		Y_OUTPUT,
		OUTPUTS_LEN
	};
	enum LightId {
		LIGHTS_LEN
	};

	garmire::XYParamLink xyLink;

	Stretch() {
		config(PARAMS_LEN, INPUTS_LEN, OUTPUTS_LEN, LIGHTS_LEN);

		// Parameters (cubic x^3 coefficient -2.0 to +2.0)
		configParam(X_STRETCH_PARAM, -2.f, 2.f, 0.f, "X cubic stretch coefficient", "x");
		configParam(X_CV_ATTEN_PARAM, -1.f, 1.f, 0.f, "X stretch CV depth", "%", 0.f, 100.f);
		configParam(Y_STRETCH_PARAM, -2.f, 2.f, 0.f, "Y cubic stretch coefficient", "x");
		configParam(Y_CV_ATTEN_PARAM, -1.f, 1.f, 0.f, "Y stretch CV depth", "%", 0.f, 100.f);
		configSwitch(LINK_PARAM, 0.f, 1.f, 1.f, "Link X to Y", {"Independent", "Linked"});
		paramQuantities[LINK_PARAM]->randomizeEnabled = false;
		xyLink.configure(X_STRETCH_PARAM, Y_STRETCH_PARAM, LINK_PARAM);

		// Inputs
		configInput(X_INPUT, "X");
		configInput(Y_INPUT, "Y");
		configInput(X_CV_INPUT, "X stretch CV");
		configInput(Y_CV_INPUT, "Y stretch CV");

		// Outputs
		configOutput(X_OUTPUT, "X");
		configOutput(Y_OUTPUT, "Y");
	}

	json_t* dataToJson() override {
		json_t* rootJ = json_object();
		json_object_set_new(rootJ, "skinTheme", json_integer((int)skinTheme));
		return rootJ;
	}

	void dataFromJson(json_t* rootJ) override {
		json_t* stJ = json_object_get(rootJ, "skinTheme");
		if (stJ) skinTheme = (SkinTheme)json_integer_value(stJ);
		xyLink.reset();
	}

	void onReset(const ResetEvent& e) override {
		Module::onReset(e);
		xyLink.reset();
	}

	void onRandomize(const RandomizeEvent& e) override {
		Module::onRandomize(e);
		xyLink.onRandomize(this);
	}

	void process(const ProcessArgs& args) override {
		xyLink.process(this);
		int channels = std::max({inputs[X_INPUT].getChannels(), inputs[Y_INPUT].getChannels(), inputs[X_CV_INPUT].getChannels(), inputs[Y_CV_INPUT].getChannels()});
		if (channels == 0) {
			channels = 1;
		}

		for (int c = 0; c < channels; c++) {
			// Normalisation: Y input normalises to X input if unpatched
			float xIn = inputs[X_INPUT].getPolyVoltage(c);
			float yIn = inputs[Y_INPUT].isConnected() ? inputs[Y_INPUT].getPolyVoltage(c) : xIn;

			// Normalisation: Y CV normalises to X CV if unpatched (switching jack logic)
			float xCv = inputs[X_CV_INPUT].getPolyVoltage(c);
			float yCv = inputs[Y_CV_INPUT].isConnected() ? inputs[Y_CV_INPUT].getPolyVoltage(c) : xCv;

			// Normalized voltage signals (-1.0 to +1.0 for 5V range, 0.2 scaling factor)
			float xNorm = xIn * 0.2f;
			float yNorm = yIn * 0.2f;

			// Stretch coefficients (cubic polynomial a coefficient)
			float kX = params[X_STRETCH_PARAM].getValue() + (xCv / 5.f) * params[X_CV_ATTEN_PARAM].getValue();
			float kY = params[Y_STRETCH_PARAM].getValue() + (yCv / 5.f) * params[Y_CV_ATTEN_PARAM].getValue();

			// Cubic polynomial transformation: y = x + a * x^3
			float xCube = xNorm * xNorm * xNorm;
			float yCube = yNorm * yNorm * yNorm;

			float xStretched = (xNorm + kX * xCube) * 5.f;
			float yStretched = (yNorm + kY * yCube) * 5.f;

			// Laser trajectory signal output (-12V to +12V galvo safety clamp)
			float xOut = clamp(xStretched, -12.f, 12.f);
			float yOut = clamp(yStretched, -12.f, 12.f);

			outputs[X_OUTPUT].setVoltage(xOut, c);
			outputs[Y_OUTPUT].setVoltage(yOut, c);
		}

		outputs[X_OUTPUT].setChannels(channels);
		outputs[Y_OUTPUT].setChannels(channels);
	}
};

struct StretchWidget : ModuleWidget {
	SvgPanel* panel = nullptr;
	Stretch::SkinTheme currentTheme = Stretch::THEME_MEDIUM;

	void setTheme(Stretch::SkinTheme theme) {
		currentTheme = theme;
		if (panel) {
			std::string path;
			switch (theme) {
				case Stretch::THEME_LIGHT:
					path = asset::plugin(pluginInstance, "res/Stretch_Light.svg");
					break;
				case Stretch::THEME_DARK:
					path = asset::plugin(pluginInstance, "res/Stretch_Dark.svg");
					break;
				case Stretch::THEME_MEDIUM:
				default:
					path = asset::plugin(pluginInstance, "res/Stretch.svg");
					break;
			}
			panel->setBackground(Svg::load(path));
		}
	}

	void step() override {
		ModuleWidget::step();
		auto* mod = dynamic_cast<Stretch*>(module);
		if (mod && mod->skinTheme != currentTheme) {
			setTheme(mod->skinTheme);
		}
	}

	StretchWidget(Stretch* module) {
		setModule(module);
				panel = new SvgPanel();
		Stretch::SkinTheme initTheme = module ? module->skinTheme : Stretch::THEME_MEDIUM;
		currentTheme = initTheme;
		std::string initPath;
		switch (initTheme) {
			case Stretch::THEME_LIGHT:
				initPath = asset::plugin(pluginInstance, "res/Stretch_Light.svg");
				break;
			case Stretch::THEME_DARK:
				initPath = asset::plugin(pluginInstance, "res/Stretch_Dark.svg");
				break;
			case Stretch::THEME_MEDIUM:
			default:
				initPath = asset::plugin(pluginInstance, "res/Stretch.svg");
				break;
		}
		panel->setBackground(Svg::load(initPath));
		setPanel(panel);

		// Top 2/3: Main Controls & Attenuverters
		// Row 1: X & Y Stretch Depth Knobs (Center Y = 0.85 in = 21.59 mm)
		addParam(createParamCentered<garmire::GarmireKnob>(mm2px(Vec(7.62, 21.59)), module, Stretch::X_STRETCH_PARAM));
		addParam(createParamCentered<garmire::GarmireSmallSwitch2>(mm2px(Vec(15.24, 21.59)), module, Stretch::LINK_PARAM));
		addParam(createParamCentered<garmire::GarmireLinkedYKnob>(mm2px(Vec(22.86, 21.59)), module, Stretch::Y_STRETCH_PARAM)->withLink(Stretch::LINK_PARAM));

		// Row 2: CV Depth Trimpots (Center Y = 3.15 in = 80.01 mm)
		addParam(createParamCentered<garmire::GarmireTrimpot>(mm2px(Vec(7.62, 80.01)), module, Stretch::X_CV_ATTEN_PARAM));
		addParam(createParamCentered<garmire::GarmireTrimpot>(mm2px(Vec(22.86, 80.01)), module, Stretch::Y_CV_ATTEN_PARAM));

		// Bottom 1/3: I/O Jacks
		// Row 1: Signal Inputs (Center Y = 3.70 in = 93.98 mm)
		addInput(createInputCentered<garmire::GarmirePort>(mm2px(Vec(7.62, 93.98)), module, Stretch::X_INPUT));
		addInput(createInputCentered<garmire::GarmirePort>(mm2px(Vec(22.86, 93.98)), module, Stretch::Y_INPUT));

		// Row 2: CV Inputs (Center Y = 4.15 in = 105.41 mm)
		addInput(createInputCentered<garmire::GarmirePort>(mm2px(Vec(7.62, 105.41)), module, Stretch::X_CV_INPUT));
		addInput(createInputCentered<garmire::GarmirePort>(mm2px(Vec(22.86, 105.41)), module, Stretch::Y_CV_INPUT));

		// Row 3: Signal Outputs (Center Y = 4.60 in = 116.84 mm)
		addOutput(createOutputCentered<garmire::GarmirePort>(mm2px(Vec(7.62, 116.84)), module, Stretch::X_OUTPUT));
		addOutput(createOutputCentered<garmire::GarmirePort>(mm2px(Vec(22.86, 116.84)), module, Stretch::Y_OUTPUT));
	}

	void appendContextMenu(ui::Menu* menu) override {
		Stretch* module = dynamic_cast<Stretch*>(this->module);
		if (!module) return;

		menu->addChild(new ui::MenuSeparator);
		menu->addChild(createMenuLabel("Skin"));

		static const char* skinLabels[] = {
			"Medium (Default)",
			"Light",
			"Dark"
		};

		for (int i = 0; i < 3; ++i) {
			Stretch::SkinTheme theme = (Stretch::SkinTheme)i;
			menu->addChild(createCheckMenuItem(skinLabels[i], "",
				[=]() { return module->skinTheme == theme; },
				[=]() {
					module->skinTheme = theme;
					setTheme(theme);
				}
			));
		}

		garmire::addModuleVersionMenuItem(menu, "2.03");
	}
};

Model* modelStretch = createModel<Stretch, StretchWidget>("Stretch");
