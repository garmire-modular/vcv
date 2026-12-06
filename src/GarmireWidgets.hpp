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

struct XYParamLink {
	int xParamId = -1;
	int yParamId = -1;
	int linkParamId = -1;
	bool initialized = false;
	float lastX = 0.f;
	float lockedY = 0.f;
	bool prevLinked = true;

	void configure(int xId, int yId, int linkId) {
		xParamId = xId;
		yParamId = yId;
		linkParamId = linkId;
		initialized = false;
	}

	void reset() {
		initialized = false;
	}

	void onRandomize(rack::engine::Module* mod) {
		if (!mod || xParamId < 0 || yParamId < 0 || linkParamId < 0) return;
		bool linked = mod->params[linkParamId].getValue() >= 0.5f;
		float curX = mod->params[xParamId].getValue();
		if (linked) {
			mod->params[yParamId].setValue(curX);
			lastX = curX;
			lockedY = curX;
		} else {
			lastX = curX;
			lockedY = mod->params[yParamId].getValue();
		}
		prevLinked = linked;
		initialized = true;
	}

	void process(rack::engine::Module* mod) {
		if (!mod || xParamId < 0 || yParamId < 0 || linkParamId < 0) return;
		bool linked = mod->params[linkParamId].getValue() >= 0.5f;
		float curX = mod->params[xParamId].getValue();
		float curY = mod->params[yParamId].getValue();

		if (!initialized) {
			lastX = curX;
			lockedY = curY;
			prevLinked = linked;
			initialized = true;
			return;
		}

		if (linked) {
			if (!prevLinked) {
				// Down -> Up transition: wait until X is moved; lock Y at its current value.
				lastX = curX;
				lockedY = curY;
			} else if (curX != lastX) {
				// X moved while linked: physically move Y to match X's absolute value.
				lastX = curX;
				lockedY = curX;
				mod->params[yParamId].setValue(curX);
			} else if (curY != lockedY) {
				// Y moved while linked and X stationary: hold Y locked.
				mod->params[yParamId].setValue(lockedY);
			}
		} else {
			// Down (unlinked): X and Y are completely independent.
			lastX = curX;
			lockedY = curY;
		}

		prevLinked = linked;
	}
};

struct GarmireLinkedYKnob : GarmireKnob {
	int linkParamId = -1;

	GarmireLinkedYKnob* withLink(int id) {
		linkParamId = id;
		return this;
	}

	bool isLocked() const {
		return module && linkParamId >= 0 && module->params[linkParamId].getValue() >= 0.5f;
	}

#ifndef METAMODULE
	void onDragStart(const DragStartEvent& e) override {
		if (isLocked()) {
			e.consume(this);
			return;
		}
		GarmireKnob::onDragStart(e);
	}

	void onDragMove(const DragMoveEvent& e) override {
		if (isLocked()) {
			e.consume(this);
			return;
		}
		GarmireKnob::onDragMove(e);
	}

	void onDragEnd(const DragEndEvent& e) override {
		if (isLocked()) {
			e.consume(this);
			return;
		}
		GarmireKnob::onDragEnd(e);
	}

	void onDoubleClick(const DoubleClickEvent& e) override {
		if (isLocked()) {
			e.consume(this);
			return;
		}
		GarmireKnob::onDoubleClick(e);
	}

	void onHoverScroll(const HoverScrollEvent& e) override {
		if (isLocked()) {
			e.consume(this);
			return;
		}
		GarmireKnob::onHoverScroll(e);
	}

	void step() override {
		if (isLocked()) {
			if (auto* pq = getParamQuantity()) {
				float imm = module->params[paramId].getValue();
				if (pq->getValue() != imm) {
					pq->setImmediateValue(imm);
				}
			}
		}
		GarmireKnob::step();
	}
#endif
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
