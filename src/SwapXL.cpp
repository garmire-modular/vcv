#include "plugin.hpp"
#include <algorithm>

// ─────────────────────────────────────────────────────────────────────
//  Swap XL — 6-Channel 2×2 Crosspoint Swap Matrix (10 HP, v1.0.0)
//  Utility class module for full Laser Trajectory (X, Y), Color (R, G, B),
//  and Intensity/Z (I).
//  Passes Input 1 -> Output 1 and Input 2 -> Output 2 when unswapped,
//  and swaps Input 1 -> Output 2 and Input 2 -> Output 1 when active.
//  Switch CV supports both Gate (LOW/HIGH) and Trigger Toggle modes
//  via right-click context menu, with downward cascading normalization
//  from X down to I.
// ─────────────────────────────────────────────────────────────────────

struct SwapXLModule : Module {
	enum SkinTheme {
		THEME_MEDIUM = 0,
		THEME_LIGHT = 1,
		THEME_DARK = 2
	};

	enum SwitchMode {
		MODE_GATE = 0,
		MODE_TOGGLE = 1
	};

	SkinTheme skinTheme = THEME_MEDIUM;
	SwitchMode switchMode = MODE_GATE;

	enum ParamId {
		PARAMS_LEN
	};

	enum InputId {
		// Column 1: Input 1
		X1_INPUT,
		Y1_INPUT,
		R1_INPUT,
		G1_INPUT,
		B1_INPUT,
		I1_INPUT,
		// Column 2: Input 2
		X2_INPUT,
		Y2_INPUT,
		R2_INPUT,
		G2_INPUT,
		B2_INPUT,
		I2_INPUT,
		// Column 3: Switch CV
		SW_X_INPUT,
		SW_Y_INPUT,
		SW_R_INPUT,
		SW_G_INPUT,
		SW_B_INPUT,
		SW_I_INPUT,
		INPUTS_LEN
	};

	enum OutputId {
		// Column 4: Output 1
		X1_OUTPUT,
		Y1_OUTPUT,
		R1_OUTPUT,
		G1_OUTPUT,
		B1_OUTPUT,
		I1_OUTPUT,
		// Column 5: Output 2
		X2_OUTPUT,
		Y2_OUTPUT,
		R2_OUTPUT,
		G2_OUTPUT,
		B2_OUTPUT,
		I2_OUTPUT,
		OUTPUTS_LEN
	};

	enum LightId {
		LIGHTS_LEN
	};

	dsp::SchmittTrigger trigger[6][16];
	bool swapState[6][16] = {{false}};

	SwapXLModule() {
		config(PARAMS_LEN, INPUTS_LEN, OUTPUTS_LEN, LIGHTS_LEN);

		// Column 1: Input 1
		configInput(X1_INPUT, "X 1");
		configInput(Y1_INPUT, "Y 1");
		configInput(R1_INPUT, "R 1");
		configInput(G1_INPUT, "G 1");
		configInput(B1_INPUT, "B 1");
		configInput(I1_INPUT, "I 1");

		// Column 2: Input 2
		configInput(X2_INPUT, "X 2");
		configInput(Y2_INPUT, "Y 2");
		configInput(R2_INPUT, "R 2");
		configInput(G2_INPUT, "G 2");
		configInput(B2_INPUT, "B 2");
		configInput(I2_INPUT, "I 2");

		// Column 3: Switch CV
		configInput(SW_X_INPUT, "X switch");
		configInput(SW_Y_INPUT, "Y switch");
		configInput(SW_R_INPUT, "R switch");
		configInput(SW_G_INPUT, "G switch");
		configInput(SW_B_INPUT, "B switch");
		configInput(SW_I_INPUT, "I switch");

		// Column 4: Output 1
		configOutput(X1_OUTPUT, "X 1");
		configOutput(Y1_OUTPUT, "Y 1");
		configOutput(R1_OUTPUT, "R 1");
		configOutput(G1_OUTPUT, "G 1");
		configOutput(B1_OUTPUT, "B 1");
		configOutput(I1_OUTPUT, "I 1");

		// Column 5: Output 2
		configOutput(X2_OUTPUT, "X 2");
		configOutput(Y2_OUTPUT, "Y 2");
		configOutput(R2_OUTPUT, "R 2");
		configOutput(G2_OUTPUT, "G 2");
		configOutput(B2_OUTPUT, "B 2");
		configOutput(I2_OUTPUT, "I 2");
	}

	void onReset() override {
		for (int ch = 0; ch < 6; ch++) {
			for (int i = 0; i < 16; i++) {
				trigger[ch][i].reset();
				swapState[ch][i] = false;
			}
		}
	}

	void process(const ProcessArgs& args) override {
		int channels = 1;
		for (int i = 0; i < INPUTS_LEN; i++) {
			channels = std::max(channels, inputs[i].getChannels());
		}

		for (int o = 0; o < OUTPUTS_LEN; o++) {
			outputs[o].setChannels(channels);
		}

		bool swConn[6] = {
			inputs[SW_X_INPUT].isConnected(),
			inputs[SW_Y_INPUT].isConnected(),
			inputs[SW_R_INPUT].isConnected(),
			inputs[SW_G_INPUT].isConnected(),
			inputs[SW_B_INPUT].isConnected(),
			inputs[SW_I_INPUT].isConnected()
		};

		for (int c = 0; c < channels; c++) {
			// Evaluate switch state per channel with downward cascading normalization
			for (int k = 0; k < 6; k++) {
				if (swConn[k]) {
					float swVolt = inputs[SW_X_INPUT + k].getPolyVoltage(c);
					if (switchMode == MODE_GATE) {
						// Schmitt hysteresis: trips HIGH at >= 1.5V, LOW at <= 0.8V
						if (!swapState[k][c] && swVolt >= 1.5f) {
							swapState[k][c] = true;
						} else if (swapState[k][c] && swVolt <= 0.8f) {
							swapState[k][c] = false;
						}
					} else {
						// Rising-edge toggle
						if (trigger[k][c].process(swVolt, 0.8f, 1.5f)) {
							swapState[k][c] = !swapState[k][c];
						}
					}
				} else if (k > 0) {
					// Cascade state from channel above when unpatched
					swapState[k][c] = swapState[k - 1][c];
				} else if (switchMode == MODE_GATE) {
					swapState[0][c] = false;
				}
			}

			// Crosspoint swap routing:
			// false => Out 1 = In 1, Out 2 = In 2
			// true  => Out 1 = In 2, Out 2 = In 1
			for (int k = 0; k < 6; k++) {
				float in1 = clamp(inputs[X1_INPUT + k].getPolyVoltage(c), -12.f, 12.f);
				float in2 = clamp(inputs[X2_INPUT + k].getPolyVoltage(c), -12.f, 12.f);

				float out1 = swapState[k][c] ? in2 : in1;
				float out2 = swapState[k][c] ? in1 : in2;

				outputs[X1_OUTPUT + k].setVoltage(out1, c);
				outputs[X2_OUTPUT + k].setVoltage(out2, c);
			}
		}
	}

	json_t* dataToJson() override {
		json_t* rootJ = json_object();
		json_object_set_new(rootJ, "switchMode", json_integer((int)switchMode));
		json_object_set_new(rootJ, "skinTheme", json_integer((int)skinTheme));
		return rootJ;
	}

	void dataFromJson(json_t* rootJ) override {
		json_t* smJ = json_object_get(rootJ, "switchMode");
		if (smJ) switchMode = (SwitchMode)json_integer_value(smJ);

		json_t* stJ = json_object_get(rootJ, "skinTheme");
		if (stJ) skinTheme = (SkinTheme)json_integer_value(stJ);
	}
};

// ── Custom Hardware Jack Widget per docs/module_design.md Section 5 ──
struct SwapXLPort : app::SvgPort {
	SwapXLPort() { setSvg(Svg::load(asset::plugin(pluginInstance, "res/3_5mm_jacks.svg"))); }
};

struct SwapXLWidget : ModuleWidget {
	SvgPanel* panel = nullptr;
	SwapXLModule::SkinTheme currentTheme = SwapXLModule::THEME_MEDIUM;

	void setTheme(SwapXLModule::SkinTheme theme) {
		currentTheme = theme;
		if (panel) {
			std::string path;
			switch (theme) {
				case SwapXLModule::THEME_LIGHT:
					path = asset::plugin(pluginInstance, "res/SwapXL_Light.svg");
					break;
				case SwapXLModule::THEME_DARK:
					path = asset::plugin(pluginInstance, "res/SwapXL_Dark.svg");
					break;
				case SwapXLModule::THEME_MEDIUM:
				default:
					path = asset::plugin(pluginInstance, "res/SwapXL.svg");
					break;
			}
			panel->setBackground(Svg::load(path));
		}
	}

	void step() override {
		ModuleWidget::step();
		auto* mod = dynamic_cast<SwapXLModule*>(module);
		if (mod && mod->skinTheme != currentTheme) {
			setTheme(mod->skinTheme);
		}
	}

	void appendContextMenu(ui::Menu* menu) override {
		auto* mod = dynamic_cast<SwapXLModule*>(this->module);
		if (!mod) return;

		menu->addChild(new ui::MenuSeparator);
		menu->addChild(createMenuLabel("Switch Mode"));

		menu->addChild(createCheckMenuItem("Gate (LOW = Straight, HIGH = Swap)", "",
			[=]() { return mod->switchMode == SwapXLModule::MODE_GATE; },
			[=]() { mod->switchMode = SwapXLModule::MODE_GATE; }
		));
		menu->addChild(createCheckMenuItem("Toggle (Alternating on Trigger)", "",
			[=]() { return mod->switchMode == SwapXLModule::MODE_TOGGLE; },
			[=]() { mod->switchMode = SwapXLModule::MODE_TOGGLE; }
		));

		menu->addChild(new ui::MenuSeparator);
		menu->addChild(createMenuLabel("Skin"));

		static const char* skinLabels[] = {
			"Medium (Default)",
			"Light",
			"Dark"
		};

		for (int i = 0; i < 3; ++i) {
			SwapXLModule::SkinTheme theme = (SwapXLModule::SkinTheme)i;
			menu->addChild(createCheckMenuItem(skinLabels[i], "",
				[=]() { return mod->skinTheme == theme; },
				[=]() {
					mod->skinTheme = theme;
					setTheme(theme);
				}
			));
		}

		garmire::addModuleVersionMenuItem(menu, "1.02");
	}

	SwapXLWidget(SwapXLModule* module) {
		setModule(module);
		panel = new SvgPanel();
		SwapXLModule::SkinTheme initTheme = module ? module->skinTheme : SwapXLModule::THEME_MEDIUM;
		currentTheme = initTheme;
		std::string initPath;
		switch (initTheme) {
			case SwapXLModule::THEME_LIGHT:
				initPath = asset::plugin(pluginInstance, "res/SwapXL_Light.svg");
				break;
			case SwapXLModule::THEME_DARK:
				initPath = asset::plugin(pluginInstance, "res/SwapXL_Dark.svg");
				break;
			case SwapXLModule::THEME_MEDIUM:
			default:
				initPath = asset::plugin(pluginInstance, "res/SwapXL.svg");
				break;
		}
		panel->setBackground(Svg::load(initPath));
		setPanel(panel);

		// 5 Columns across 10 HP: [7.00, 16.20, 25.40, 34.60, 43.80] mm
		// 6 Rows: [27.00, 45.00, 63.00, 81.00, 99.00, 117.00] mm
		const double colX[5] = {7.00, 16.20, 25.40, 34.60, 43.80};
		const double rowY[6] = {27.00, 45.00, 63.00, 81.00, 99.00, 117.00};

		// Column 1: Input 1
		for (int r = 0; r < 6; r++) {
			addInput(createInputCentered<SwapXLPort>(mm2px(Vec(colX[0], rowY[r])), module, SwapXLModule::X1_INPUT + r));
		}

		// Column 2: Input 2
		for (int r = 0; r < 6; r++) {
			addInput(createInputCentered<SwapXLPort>(mm2px(Vec(colX[1], rowY[r])), module, SwapXLModule::X2_INPUT + r));
		}

		// Column 3: Switch CV
		for (int r = 0; r < 6; r++) {
			addInput(createInputCentered<SwapXLPort>(mm2px(Vec(colX[2], rowY[r])), module, SwapXLModule::SW_X_INPUT + r));
		}

		// Column 4: Output 1
		for (int r = 0; r < 6; r++) {
			addOutput(createOutputCentered<SwapXLPort>(mm2px(Vec(colX[3], rowY[r])), module, SwapXLModule::X1_OUTPUT + r));
		}

		// Column 5: Output 2
		for (int r = 0; r < 6; r++) {
			addOutput(createOutputCentered<SwapXLPort>(mm2px(Vec(colX[4], rowY[r])), module, SwapXLModule::X2_OUTPUT + r));
		}
	}
};

Model* modelSwapXL = createModel<SwapXLModule, SwapXLWidget>("SwapXL");
