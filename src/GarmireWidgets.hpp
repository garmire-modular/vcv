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

inline void addModuleVersionMenuItem(rack::ui::Menu* menu, const char* versionStr) {
	if (!menu) return;
	menu->addChild(new rack::ui::MenuSeparator());
	menu->addChild(rack::createMenuLabel(std::string("Module version: ") + versionStr));
}

} // namespace garmire
