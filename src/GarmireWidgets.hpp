#pragma once
#include <rack.hpp>
#include <string>

namespace garmire {

struct GarmirePort : rack::app::SvgPort {
	GarmirePort() {
		setSvg(rack::Svg::load(rack::asset::plugin(pluginInstance, "res/3_5mm_jacks.svg")));
	}
};

struct GarmireKnob : rack::componentlibrary::RoundKnob {
	GarmireKnob() {
		setSvg(rack::Svg::load(rack::asset::plugin(pluginInstance, "res/knob.svg")));
		bg->setSvg(rack::Svg::load(rack::asset::plugin(pluginInstance, "res/knob_bg.svg")));
	}
};

struct GarmireTrimpot : rack::componentlibrary::RoundKnob {
	GarmireTrimpot() {
		setSvg(rack::Svg::load(rack::asset::plugin(pluginInstance, "res/tinyknob.svg")));
		bg->setSvg(rack::Svg::load(rack::asset::plugin(pluginInstance, "res/tinyknob_bg.svg")));
	}
};

struct GarmireButton : rack::app::SvgSwitch {
	GarmireButton() {
		momentary = true;
		addFrame(rack::Svg::load(rack::asset::plugin(pluginInstance, "res/button_gray_0.svg")));
		addFrame(rack::Svg::load(rack::asset::plugin(pluginInstance, "res/button_gray_1.svg")));
	}
};

struct GarmireSwitch2 : rack::app::SvgSwitch {
	GarmireSwitch2() {
		addFrame(rack::Svg::load(rack::asset::plugin(pluginInstance, "res/switch_2_0.svg")));
		addFrame(rack::Svg::load(rack::asset::plugin(pluginInstance, "res/switch_2_1.svg")));
	}
};

struct GarmireSmallSwitch2 : GarmireSwitch2 {
	void draw(const DrawArgs& args) override {
		nvgSave(args.vg);
		nvgTranslate(args.vg, box.size.x * 0.25f, box.size.y * 0.25f);
		nvgScale(args.vg, 0.5f, 0.5f);
		GarmireSwitch2::draw(args);
		nvgRestore(args.vg);
	}
};

struct GarmireSwitch3TopDown : rack::app::SvgSwitch {
	GarmireSwitch3TopDown() {
		addFrame(rack::Svg::load(rack::asset::plugin(pluginInstance, "res/switch_3_2.svg")));
		addFrame(rack::Svg::load(rack::asset::plugin(pluginInstance, "res/switch_3_1.svg")));
		addFrame(rack::Svg::load(rack::asset::plugin(pluginInstance, "res/switch_3_0.svg")));
	}
};

struct GarmireSmallSwitch3TopDown : GarmireSwitch3TopDown {
	void draw(const DrawArgs& args) override {
		nvgSave(args.vg);
		nvgTranslate(args.vg, box.size.x * 0.25f, box.size.y * 0.25f);
		nvgScale(args.vg, 0.5f, 0.5f);
		GarmireSwitch3TopDown::draw(args);
		nvgRestore(args.vg);
	}
};

inline void addModuleVersionMenuItem(rack::ui::Menu* menu, const char* versionStr) {
	if (!menu) return;
	menu->addChild(new rack::ui::MenuSeparator());
	menu->addChild(rack::createMenuLabel(std::string("Module version: ") + versionStr));
}

} // namespace garmire
