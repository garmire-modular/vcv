#include "plugin.hpp"
#include <cmath>
#include <cctype>
#include <cstdlib>
#include <cstdio>
#include <string>

// ─────────────────────────────────────────────────────────────────────
//  Tripotica — Triple Reference Voltage Controller (3 HP, v1.0.0)
//  Control class module with three custom knobs scaling selectable
//  internal reference voltages (1V, 5V default, 10V), each providing
//  simultaneous unipolar (+) and bipolar (±) CV outputs.
// ─────────────────────────────────────────────────────────────────────

namespace {

inline float clampf(float v, float lo, float hi) {
	return (v < lo) ? lo : (v > hi) ? hi : v;
}

} // namespace

struct Tripotica : Module {
	enum VoltageRange {
		RANGE_1V = 0,
		RANGE_5V,
		RANGE_10V,
		VOLTAGE_RANGE_LEN
	};

	enum SkinTheme {
		THEME_MEDIUM = 0,
		THEME_LIGHT = 1,
		THEME_DARK = 2
	};

	enum ParamId {
		KNOB_A_PARAM,
		KNOB_B_PARAM,
		KNOB_C_PARAM,
		PARAMS_LEN
	};

	enum InputId {
		INPUTS_LEN
	};

	enum OutputId {
		UNI_A_OUTPUT,
		BI_A_OUTPUT,
		UNI_B_OUTPUT,
		BI_B_OUTPUT,
		UNI_C_OUTPUT,
		BI_C_OUTPUT,
		OUTPUTS_LEN
	};

	enum LightId {
		LIGHTS_LEN
	};

	VoltageRange voltageRange = RANGE_5V;
	SkinTheme skinTheme = THEME_MEDIUM;

	float getRangeVolts() const {
		switch (voltageRange) {
			case RANGE_1V:  return 1.0f;
			case RANGE_10V: return 10.0f;
			case RANGE_5V:
			default:        return 5.0f;
		}
	}

	struct VoltageParamQuantity : ParamQuantity {
		Tripotica* getTripotica() {
			return dynamic_cast<Tripotica*>(module);
		}

		float getDisplayValue() override {
			Tripotica* mod = getTripotica();
			float vRef = mod ? mod->getRangeVolts() : 5.0f;
			return getValue() * vRef;
		}

		void setDisplayValue(float displayValue) override {
			Tripotica* mod = getTripotica();
			float vRef = mod ? mod->getRangeVolts() : 5.0f;
			float norm;
			if (displayValue < 0.0f) {
				// Accept negative voltage entries by mapping via the bipolar range [-vRef, +vRef]
				norm = (displayValue + vRef) / (2.0f * vRef);
			} else {
				norm = displayValue / vRef;
			}
			setValue(clampf(norm, 0.0f, 1.0f));
		}

		std::string getDisplayValueString() override {
			Tripotica* mod = getTripotica();
			float val = getDisplayValue();
			char buf[32];
			if (mod && mod->voltageRange == Tripotica::RANGE_1V) {
				std::snprintf(buf, sizeof(buf), "%.3f", val);
			} else {
				std::snprintf(buf, sizeof(buf), "%.2f", val);
			}
			return std::string(buf);
		}

		void setDisplayValueString(std::string s) override {
			std::string str = s;
			while (!str.empty() && std::isspace((unsigned char)str.front())) str.erase(str.begin());
			while (!str.empty() && std::isspace((unsigned char)str.back())) str.pop_back();
			if (str.empty()) return;

			// Strip optional trailing 'v' / 'V'
			if (!str.empty() && (str.back() == 'v' || str.back() == 'V')) {
				str.pop_back();
			}

			char* endPtr = nullptr;
			float val = std::strtof(str.c_str(), &endPtr);
			if (endPtr == str.c_str()) return;

			setDisplayValue(val);
		}

		std::string getUnit() override {
			return " V";
		}
	};

	Tripotica() {
		config(PARAMS_LEN, INPUTS_LEN, OUTPUTS_LEN, LIGHTS_LEN);

		configParam<VoltageParamQuantity>(KNOB_A_PARAM, 0.f, 1.f, 0.f, "Channel A", " V");
		configParam<VoltageParamQuantity>(KNOB_B_PARAM, 0.f, 1.f, 0.f, "Channel B", " V");
		configParam<VoltageParamQuantity>(KNOB_C_PARAM, 0.f, 1.f, 0.f, "Channel C", " V");

		configOutput(UNI_A_OUTPUT, "Channel A unipolar");
		configOutput(BI_A_OUTPUT, "Channel A bipolar");
		configOutput(UNI_B_OUTPUT, "Channel B unipolar");
		configOutput(BI_B_OUTPUT, "Channel B bipolar");
		configOutput(UNI_C_OUTPUT, "Channel C unipolar");
		configOutput(BI_C_OUTPUT, "Channel C bipolar");
	}

	void process(const ProcessArgs& args) override {
		float vRef = getRangeVolts();

		for (int i = 0; i < 3; ++i) {
			float norm = params[KNOB_A_PARAM + i].getValue();
			float uniV = norm * vRef;
			float biV  = (2.0f * norm - 1.0f) * vRef;

			outputs[UNI_A_OUTPUT + i * 2].setVoltage(uniV);
			outputs[BI_A_OUTPUT  + i * 2].setVoltage(biV);
		}
	}

	json_t* dataToJson() override {
		json_t* rootJ = json_object();
		json_object_set_new(rootJ, "voltageRange", json_integer((int)voltageRange));
		json_object_set_new(rootJ, "skinTheme", json_integer((int)skinTheme));
		return rootJ;
	}

	void dataFromJson(json_t* rootJ) override {
		json_t* vrJ = json_object_get(rootJ, "voltageRange");
		if (vrJ) {
			int vr = (int)json_integer_value(vrJ);
			if (vr >= 0 && vr < VOLTAGE_RANGE_LEN) {
				voltageRange = (VoltageRange)vr;
			}
		}

		json_t* stJ = json_object_get(rootJ, "skinTheme");
		if (stJ) skinTheme = (SkinTheme)json_integer_value(stJ);
	}
};

// ── Custom Hardware Widgets per docs/module_design.md Section 5 ──
struct TripoticaPort : app::SvgPort {
	TripoticaPort() { setSvg(Svg::load(asset::plugin(pluginInstance, "res/3_5mm_jacks.svg"))); }
};

struct TripoticaKnob : RoundKnob {
	TripoticaKnob() {
		setSvg(Svg::load(asset::plugin(pluginInstance, "res/knob.svg")));
		bg->setSvg(Svg::load(asset::plugin(pluginInstance, "res/knob_bg.svg")));
	}
};

struct TripoticaWidget : ModuleWidget {
	SvgPanel* panel = nullptr;
	Tripotica::SkinTheme currentTheme = Tripotica::THEME_MEDIUM;

	void setTheme(Tripotica::SkinTheme theme) {
		currentTheme = theme;
		if (panel) {
			std::string path;
			switch (theme) {
				case Tripotica::THEME_LIGHT:
					path = asset::plugin(pluginInstance, "res/Tripotica_Light.svg");
					break;
				case Tripotica::THEME_DARK:
					path = asset::plugin(pluginInstance, "res/Tripotica_Dark.svg");
					break;
				case Tripotica::THEME_MEDIUM:
				default:
					path = asset::plugin(pluginInstance, "res/Tripotica.svg");
					break;
			}
			panel->setBackground(Svg::load(path));
		}
	}

	void step() override {
		ModuleWidget::step();
		auto* mod = dynamic_cast<Tripotica*>(module);
		if (mod && mod->skinTheme != currentTheme) {
			setTheme(mod->skinTheme);
		}
	}

	void appendContextMenu(ui::Menu* menu) override {
		auto* mod = dynamic_cast<Tripotica*>(module);
		if (!mod) return;

		menu->addChild(new MenuSeparator());
		menu->addChild(createMenuLabel("Voltage Range"));

		static const char* rangeLabels[] = {
			"1V (0..1V / ±1V)",
			"5V (0..5V / ±5V, Default)",
			"10V (0..10V / ±10V)"
		};

		for (int i = 0; i < Tripotica::VOLTAGE_RANGE_LEN; ++i) {
			Tripotica::VoltageRange vr = (Tripotica::VoltageRange)i;
			menu->addChild(createCheckMenuItem(rangeLabels[i], "",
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
			Tripotica::SkinTheme theme = (Tripotica::SkinTheme)i;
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

	TripoticaWidget(Tripotica* module) {
		setModule(module);
		panel = new SvgPanel();
		Tripotica::SkinTheme initTheme = module ? module->skinTheme : Tripotica::THEME_MEDIUM;
		currentTheme = initTheme;
		std::string initPath;
		switch (initTheme) {
			case Tripotica::THEME_LIGHT:
				initPath = asset::plugin(pluginInstance, "res/Tripotica_Light.svg");
				break;
			case Tripotica::THEME_DARK:
				initPath = asset::plugin(pluginInstance, "res/Tripotica_Dark.svg");
				break;
			case Tripotica::THEME_MEDIUM:
			default:
				initPath = asset::plugin(pluginInstance, "res/Tripotica.svg");
				break;
		}
		panel->setBackground(Svg::load(initPath));
		setPanel(panel);

		// 3 HP center column X = 7.62 mm
		const float cx = 7.62f;

		// Channel A
		addParam(createParamCentered<TripoticaKnob>(mm2px(Vec(cx, 15.50f)), module, Tripotica::KNOB_A_PARAM));
		addOutput(createOutputCentered<TripoticaPort>(mm2px(Vec(cx, 28.00f)), module, Tripotica::UNI_A_OUTPUT));
		addOutput(createOutputCentered<TripoticaPort>(mm2px(Vec(cx, 40.00f)), module, Tripotica::BI_A_OUTPUT));

		// Channel B
		addParam(createParamCentered<TripoticaKnob>(mm2px(Vec(cx, 54.00f)), module, Tripotica::KNOB_B_PARAM));
		addOutput(createOutputCentered<TripoticaPort>(mm2px(Vec(cx, 66.50f)), module, Tripotica::UNI_B_OUTPUT));
		addOutput(createOutputCentered<TripoticaPort>(mm2px(Vec(cx, 78.50f)), module, Tripotica::BI_B_OUTPUT));

		// Channel C
		addParam(createParamCentered<TripoticaKnob>(mm2px(Vec(cx, 92.50f)), module, Tripotica::KNOB_C_PARAM));
		addOutput(createOutputCentered<TripoticaPort>(mm2px(Vec(cx, 105.00f)), module, Tripotica::UNI_C_OUTPUT));
		addOutput(createOutputCentered<TripoticaPort>(mm2px(Vec(cx, 117.00f)), module, Tripotica::BI_C_OUTPUT));
	}
};

Model* modelTripotica = createModel<Tripotica, TripoticaWidget>("Tripotica");
