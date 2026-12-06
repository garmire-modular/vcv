#include "plugin.hpp"
#include "SerqetShared.hpp"
#include "SerqetVideoTransport.hpp"

#include <atomic>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>

#ifndef METAMODULE
#include <condition_variable>
#include <memory>
#include <mutex>
#include <thread>
#endif

// ─────────────────────────────────────────────────────────────────────
//  SerqetOut — Local GPU Video Output Expander for SERQET (6 HP)
//  Utility class module providing Spout (Windows DX11) and Syphon
//  (macOS Metal) video texture sharing with 480p / 720p / 1080p
//  outputs in 16:9 pillarboxed or 1:1 square framing.
// ─────────────────────────────────────────────────────────────────────

struct SerqetOut : Module {
	enum ParamId {
		ENABLE_PARAM,
		SOURCE_PARAM,
		RES_PARAM,
		FPS_PARAM,
		PARAMS_LEN
	};

	enum InputId {
		INPUTS_LEN
	};

	enum OutputId {
		OUTPUTS_LEN
	};

	enum LightId {
		LIGHTS_LEN
	};

	enum SkinTheme {
		THEME_MEDIUM = 0,
		THEME_LIGHT = 1,
		THEME_DARK = 2
	};

	enum TransportStatus {
		STATUS_UNDOCKED = 0,
		STATUS_PAUSED = 1,
		STATUS_STREAMING = 2,
		STATUS_ERROR = 3
	};

	// Persistent configuration state
	SkinTheme skinTheme = THEME_MEDIUM;
	std::atomic<int> resolution{SERQET_RES_720P};
	std::atomic<int> aspect{SERQET_ASPECT_16_9_PADDED};
	std::atomic<int> fpsMode{SERQET_FPS_30};
	std::atomic<bool> includeGraticule{false};

	// Audio-thread -> Worker-thread atomic state
	std::atomic<int64_t> dockedHostId{-1};
	std::atomic<bool> effectiveEnabled{true};
	std::atomic<int> selectedSource{(int)SERQET_SRC_MAIN};

	// Worker-thread -> UI telemetry
	std::atomic<int> transportStatus{(int)STATUS_UNDOCKED};
	std::atomic<float> measuredFps{0.0f};
	std::atomic<bool> transportAvailable{true};

#ifndef METAMODULE
	std::mutex configMutex;
	std::string senderName; // empty => auto ("SERQET Main" / "SERQET Cue")
	std::string lastStatusText = "Undocked (place adjacent to SERQET)";
	std::string protocolLabel =
#ifdef _WIN32
		"Spout";
#elif defined(__APPLE__)
		"Syphon";
#else
		"None";
#endif

	std::mutex threadMutex;
	std::condition_variable threadCv;
	std::thread senderThread;
	bool threadRunning = false;
	bool threadStop = false;
#else
	std::string senderName;
#endif

	static std::atomic<uint64_t>& nextSubscriberIdCounter() {
		static std::atomic<uint64_t> counter{1};
		return counter;
	}
	uint64_t subscriberId = 0;

	SerqetOut() {
		subscriberId = nextSubscriberIdCounter().fetch_add(1, std::memory_order_relaxed);
		config(PARAMS_LEN, INPUTS_LEN, OUTPUTS_LEN, LIGHTS_LEN);

		configSwitch(ENABLE_PARAM, 0.0f, 1.0f, 1.0f, "Video output", {"Off", "On"});
		configSwitch(SOURCE_PARAM, 0.0f, 1.0f, 1.0f, "Video source", {"Cue monitor", "Main out"});
		configSwitch(RES_PARAM, 0.0f, 2.0f, 1.0f, "Resolution", {"480p", "720p", "1080p"});
		configSwitch(FPS_PARAM, 0.0f, 1.0f, 0.0f, "Frame rate", {"30 FPS", "60 FPS"});

		leftExpander.producerMessage = new SerqetExpanderMessage;
		leftExpander.consumerMessage = new SerqetExpanderMessage;
		rightExpander.producerMessage = new SerqetExpanderMessage;
		rightExpander.consumerMessage = new SerqetExpanderMessage;
	}

	~SerqetOut() override {
#ifndef METAMODULE
		stopSenderThread();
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
		startSenderThread();
#endif
	}

	void onRemove(const RemoveEvent& e) override {
#ifndef METAMODULE
		stopSenderThread();
#endif
		Module::onRemove(e);
	}

	void onExpanderChange(const ExpanderChangeEvent& e) override {
		Module::onExpanderChange(e);
#ifndef METAMODULE
		threadCv.notify_all();
#endif
	}

	void onReset() override {
		Module::onReset();
		skinTheme = THEME_MEDIUM;
		resolution.store((int)SERQET_RES_720P, std::memory_order_relaxed);
		aspect.store((int)SERQET_ASPECT_16_9_PADDED, std::memory_order_relaxed);
		fpsMode.store((int)SERQET_FPS_30, std::memory_order_relaxed);
		includeGraticule.store(false, std::memory_order_relaxed);
#ifndef METAMODULE
		{
			std::lock_guard<std::mutex> lock(configMutex);
			senderName.clear();
		}
		threadCv.notify_all();
#else
		senderName.clear();
#endif
	}

	std::string getEffectiveSenderName(SerqetOutSource src) {
#ifndef METAMODULE
		std::lock_guard<std::mutex> lock(configMutex);
#endif
		if (!senderName.empty()) {
			return senderName;
		}
		return (src == SERQET_SRC_CUE) ? "SERQET Cue" : "SERQET Main";
	}

	std::string getCustomSenderName() {
#ifndef METAMODULE
		std::lock_guard<std::mutex> lock(configMutex);
#endif
		return senderName;
	}

	void setCustomSenderName(const std::string& name) {
#ifndef METAMODULE
		{
			std::lock_guard<std::mutex> lock(configMutex);
			senderName = name;
		}
		threadCv.notify_all();
#else
		senderName = name;
#endif
	}

	std::string getStatusText() {
#ifndef METAMODULE
		std::lock_guard<std::mutex> lock(configMutex);
		return lastStatusText;
#else
		return "Unavailable on MetaModule";
#endif
	}

	std::string getProtocolLabel() {
#ifndef METAMODULE
		std::lock_guard<std::mutex> lock(configMutex);
		return protocolLabel;
#else
		return "None";
#endif
	}

	json_t* dataToJson() override {
		json_t* rootJ = json_object();
		json_object_set_new(rootJ, "skinTheme", json_integer((int)skinTheme));
		json_object_set_new(rootJ, "aspect", json_integer(aspect.load(std::memory_order_relaxed)));
		json_object_set_new(rootJ, "includeGraticule", json_boolean(includeGraticule.load(std::memory_order_relaxed)));
		std::string sName = getCustomSenderName();
		json_object_set_new(rootJ, "senderName", json_string(sName.c_str()));
		return rootJ;
	}

	void dataFromJson(json_t* rootJ) override {
		json_t* stJ = json_object_get(rootJ, "skinTheme");
		if (stJ) skinTheme = (SkinTheme)json_integer_value(stJ);

		json_t* resJ = json_object_get(rootJ, "resolution");
		if (resJ) {
			int v = (int)json_integer_value(resJ);
			if (v >= 0 && v < SERQET_RES_COUNT) {
				params[RES_PARAM].setValue((float)v);
				resolution.store(v, std::memory_order_relaxed);
			}
		}

		json_t* aspJ = json_object_get(rootJ, "aspect");
		if (aspJ) {
			int v = (int)json_integer_value(aspJ);
			if (v >= 0 && v < SERQET_ASPECT_COUNT) aspect.store(v, std::memory_order_relaxed);
		}

		json_t* fpsJ = json_object_get(rootJ, "fpsMode");
		if (fpsJ) {
			int v = (int)json_integer_value(fpsJ);
			if (v >= 0 && v < SERQET_FPS_COUNT) {
				params[FPS_PARAM].setValue((float)v);
				fpsMode.store(v, std::memory_order_relaxed);
			}
		}

		json_t* gratJ = json_object_get(rootJ, "includeGraticule");
		if (gratJ) includeGraticule.store(json_is_true(gratJ), std::memory_order_relaxed);

		json_t* nameJ = json_object_get(rootJ, "senderName");
		if (nameJ && json_is_string(nameJ)) {
			setCustomSenderName(json_string_value(nameJ));
		}
	}

	void process(const ProcessArgs& args) override {
		// 1. Evaluate 2x2 Panel Switches (Enable, Source, Resolution, FPS)
		bool enabled = (params[ENABLE_PARAM].getValue() >= 0.5f);
		effectiveEnabled.store(enabled, std::memory_order_relaxed);

		SerqetOutSource src = (params[SOURCE_PARAM].getValue() >= 0.5f) ? SERQET_SRC_MAIN : SERQET_SRC_CUE;
		selectedSource.store((int)src, std::memory_order_relaxed);

		int resIdx = (int)std::round(params[RES_PARAM].getValue());
		resIdx = std::max(0, std::min(SERQET_RES_COUNT - 1, resIdx));
		resolution.store(resIdx, std::memory_order_relaxed);

		int fpsIdx = (params[FPS_PARAM].getValue() >= 0.5f) ? (int)SERQET_FPS_60 : (int)SERQET_FPS_30;
		fpsMode.store(fpsIdx, std::memory_order_relaxed);

		// 3. Read Expander Messages from Left and Right (zero allocations, zero locks)
		bool leftValid = false;
		int64_t leftHostId = -1;
		uint8_t leftHops = 255;
		if (leftExpander.module &&
		    (leftExpander.module->model == modelSerqet || leftExpander.module->model == modelSerqetOut) &&
		    leftExpander.consumerMessage) {
			const auto* msg = static_cast<const SerqetExpanderMessage*>(leftExpander.consumerMessage);
			if (msg->magic == SerqetConstants::EXPANDER_MAGIC && msg->hostPresent && msg->hostModuleId >= 0) {
				leftValid = true;
				leftHostId = msg->hostModuleId;
				leftHops = msg->hopCount;
			}
		}

		bool rightValid = false;
		int64_t rightHostId = -1;
		uint8_t rightHops = 255;
		if (rightExpander.module &&
		    (rightExpander.module->model == modelSerqet || rightExpander.module->model == modelSerqetOut) &&
		    rightExpander.consumerMessage) {
			const auto* msg = static_cast<const SerqetExpanderMessage*>(rightExpander.consumerMessage);
			if (msg->magic == SerqetConstants::EXPANDER_MAGIC && msg->hostPresent && msg->hostModuleId >= 0) {
				rightValid = true;
				rightHostId = msg->hostModuleId;
				rightHops = msg->hopCount;
			}
		}

		int64_t chosenHostId = -1;
		uint8_t chosenHops = 255;
		bool fromLeft = false;
		bool fromRight = false;

		if (leftValid && (!rightValid || leftHops <= rightHops)) {
			chosenHostId = leftHostId;
			chosenHops = leftHops;
			fromLeft = true;
		} else if (rightValid) {
			chosenHostId = rightHostId;
			chosenHops = rightHops;
			fromRight = true;
		}

		dockedHostId.store(chosenHostId, std::memory_order_relaxed);

		// 4. Relay expander message away from source side to support multi-expander chains
		auto relayTo = [](Module* target, bool targetIsOnRight, bool present, int64_t hostId, uint8_t hops) {
			if (!target || target->model != modelSerqetOut) return;
			Expander& remoteExp = targetIsOnRight ? target->leftExpander : target->rightExpander;
			if (!remoteExp.producerMessage) return;
			auto* outMsg = static_cast<SerqetExpanderMessage*>(remoteExp.producerMessage);
			outMsg->magic = SerqetConstants::EXPANDER_MAGIC;
			outMsg->hostPresent = present;
			outMsg->hostModuleId = hostId;
			outMsg->hopCount = hops;
			remoteExp.requestMessageFlip();
		};

		if (fromLeft) {
			bool canRelay = (chosenHops < SerqetConstants::MAX_EXPANDER_HOPS);
			relayTo(rightExpander.module, true, canRelay, canRelay ? chosenHostId : -1, (uint8_t)(chosenHops + 1));
		} else if (fromRight) {
			bool canRelay = (chosenHops < SerqetConstants::MAX_EXPANDER_HOPS);
			relayTo(leftExpander.module, false, canRelay, canRelay ? chosenHostId : -1, (uint8_t)(chosenHops + 1));
		} else {
			relayTo(rightExpander.module, true, false, -1, 0);
			relayTo(leftExpander.module, false, false, -1, 0);
		}
	}

#ifndef METAMODULE
	void startSenderThread() {
		std::lock_guard<std::mutex> lock(threadMutex);
		if (threadRunning) return;
		threadStop = false;
		threadRunning = true;
		senderThread = std::thread(&SerqetOut::senderLoop, this);
	}

	void stopSenderThread() {
		{
			std::lock_guard<std::mutex> lock(threadMutex);
			if (!threadRunning) return;
			threadStop = true;
		}
		threadCv.notify_all();
		if (senderThread.joinable()) {
			senderThread.join();
		}
		{
			std::lock_guard<std::mutex> lock(threadMutex);
			threadRunning = false;
		}
	}

	void setStatusText(const std::string& text) {
		std::lock_guard<std::mutex> lock(configMutex);
		lastStatusText = text;
	}

	void senderLoop() {
		std::string pluginDir = pluginInstance ? asset::plugin(pluginInstance, "") : "";
		std::unique_ptr<SerqetVideoTransport> transport = createSerqetVideoTransport(pluginDir);

		{
			std::lock_guard<std::mutex> lock(configMutex);
			protocolLabel = transport ? transport->protocolName() : "None";
		}
		transportAvailable.store(transport && transport->isAvailable(), std::memory_order_relaxed);

		std::shared_ptr<SerqetFrameHub> activeHub;
		int64_t activeHubId = -1;

		std::vector<uint32_t> rgbaFrame;
		std::vector<uint8_t> bgraFrame;
		uint64_t lastSeq = 0;
		SerqetOutSource lastSrc = SERQET_SRC_MAIN;
		bool lastWithGrat = false;
		SerqetOutAspect lastAspect = SERQET_ASPECT_16_9_PADDED;

		bool transportStarted = false;
		std::string activeSenderName;
		int activeW = 0;
		int activeH = 0;

		int fpsFrames = 0;
		auto fpsWindowStart = std::chrono::steady_clock::now();
		auto nextTick = std::chrono::steady_clock::now();

		auto detachHub = [&]() {
			if (activeHub) {
				activeHub->removeSubscriber(subscriberId);
				activeHub.reset();
			}
			activeHubId = -1;
			lastSeq = 0;
		};

		auto stopTransport = [&]() {
			if (transportStarted && transport) {
				transport->stop();
			}
			transportStarted = false;
			activeSenderName.clear();
			activeW = 0;
			activeH = 0;
			measuredFps.store(0.0f, std::memory_order_relaxed);
		};

		while (true) {
			{
				std::unique_lock<std::mutex> lock(threadMutex);
				if (threadStop) break;
			}

			int64_t hostId = dockedHostId.load(std::memory_order_relaxed);
			bool enabled = effectiveEnabled.load(std::memory_order_relaxed);
			SerqetOutSource src = (SerqetOutSource)selectedSource.load(std::memory_order_relaxed);
			SerqetOutResolution resEnum = (SerqetOutResolution)resolution.load(std::memory_order_relaxed);
			SerqetOutAspect aspEnum = (SerqetOutAspect)aspect.load(std::memory_order_relaxed);
			SerqetOutFps fpsEnum = (SerqetOutFps)fpsMode.load(std::memory_order_relaxed);
			bool withGrat = includeGraticule.load(std::memory_order_relaxed);

			if (hostId < 0) {
				detachHub();
				stopTransport();
				transportStatus.store((int)STATUS_UNDOCKED, std::memory_order_relaxed);
				setStatusText("Undocked (place adjacent to SERQET)");

				std::unique_lock<std::mutex> lock(threadMutex);
				threadCv.wait_for(lock, std::chrono::milliseconds(100), [&]() { return threadStop; });
				nextTick = std::chrono::steady_clock::now();
				continue;
			}

			// Resolve or refresh host hub
			if (!activeHub || activeHubId != hostId || !activeHub->alive.load(std::memory_order_acquire)) {
				detachHub();
				activeHub = SerqetHubRegistry::instance().lookup(hostId);
				activeHubId = activeHub ? hostId : -1;
			}

			if (!activeHub || !activeHub->alive.load(std::memory_order_acquire)) {
				stopTransport();
				transportStatus.store((int)STATUS_UNDOCKED, std::memory_order_relaxed);
				setStatusText("Waiting for SERQET host...");

				std::unique_lock<std::mutex> lock(threadMutex);
				threadCv.wait_for(lock, std::chrono::milliseconds(100), [&]() { return threadStop; });
				nextTick = std::chrono::steady_clock::now();
				continue;
			}

			const int squareRes = serqetSquareSize(resEnum);
			const int targetW = serqetFrameWidth(resEnum, aspEnum);
			const int targetH = serqetFrameHeight(resEnum);
			const int targetFps = serqetFpsValue(fpsEnum);

			if (!enabled) {
				SerqetSubscriberSpec spec;
				spec.id = subscriberId;
				spec.active = false;
				spec.source = src;
				spec.squareRes = squareRes;
				spec.targetFps = targetFps;
				activeHub->upsertSubscriber(spec);

				stopTransport();
				transportStatus.store((int)STATUS_PAUSED, std::memory_order_relaxed);
				setStatusText("Docked (output paused)");

				std::unique_lock<std::mutex> lock(threadMutex);
				threadCv.wait_for(lock, std::chrono::milliseconds(60), [&]() { return threadStop; });
				nextTick = std::chrono::steady_clock::now();
				continue;
			}

			if (!transport || !transport->isAvailable()) {
				SerqetSubscriberSpec spec;
				spec.id = subscriberId;
				spec.active = false;
				spec.source = src;
				spec.squareRes = squareRes;
				spec.targetFps = targetFps;
				activeHub->upsertSubscriber(spec);

				stopTransport();
				transportStatus.store((int)STATUS_ERROR, std::memory_order_relaxed);
				transportAvailable.store(false, std::memory_order_relaxed);
				setStatusText(transport ? transport->statusMessage() : "Video transport unavailable");

				std::unique_lock<std::mutex> lock(threadMutex);
				threadCv.wait_for(lock, std::chrono::milliseconds(200), [&]() { return threadStop; });
				nextTick = std::chrono::steady_clock::now();
				continue;
			}

			// Register active subscription on host SERQET
			SerqetSubscriberSpec spec;
			spec.id = subscriberId;
			spec.active = true;
			spec.source = src;
			spec.squareRes = squareRes;
			spec.targetFps = targetFps;
			activeHub->upsertSubscriber(spec);

			std::string desiredName = getEffectiveSenderName(src);
			if (!transportStarted || activeSenderName != desiredName || activeW != targetW || activeH != targetH) {
				if (transport->start(desiredName, targetW, targetH)) {
					transportStarted = true;
					activeSenderName = desiredName;
					activeW = targetW;
					activeH = targetH;
				} else {
					transportStarted = false;
					transportStatus.store((int)STATUS_ERROR, std::memory_order_relaxed);
					setStatusText(transport->statusMessage());
					std::unique_lock<std::mutex> lock(threadMutex);
					threadCv.wait_for(lock, std::chrono::milliseconds(200), [&]() { return threadStop; });
					nextTick = std::chrono::steady_clock::now();
					continue;
				}
			}

			SerqetCrtEngine& eng = (src == SERQET_SRC_MAIN) ? activeHub->mainEngine : activeHub->cueEngine;
			if (src != lastSrc || withGrat != lastWithGrat || aspEnum != lastAspect) {
				lastSeq = 0;
				lastSrc = src;
				lastWithGrat = withGrat;
				lastAspect = aspEnum;
			}
			int frameRes = 0;
			bool gotNew = eng.copyLatestFrame(rgbaFrame, frameRes, lastSeq);
			if ((gotNew || !bgraFrame.empty()) && frameRes > 0 && !rgbaFrame.empty()) {
				if (gotNew || (int)bgraFrame.size() != targetW * targetH * 4) {
					float gratAlpha = (src == SERQET_SRC_MAIN)
						? activeHub->params.gratMainAlpha.load(std::memory_order_relaxed)
						: activeHub->params.gratCueAlpha.load(std::memory_order_relaxed);
					int gratColor = (src == SERQET_SRC_MAIN)
						? activeHub->params.mainGratColor.load(std::memory_order_relaxed)
						: activeHub->params.cueGratColor.load(std::memory_order_relaxed);

					// Only pack directly if engine matches requested resolution; otherwise await next background frame
					if (frameRes == squareRes || gotNew) {
						if (frameRes == squareRes) {
							packSerqetFrameBGRA(rgbaFrame.data(), frameRes, targetW, targetH, bgraFrame,
							                    withGrat, gratAlpha, gratColor);
						}
					}
				}

				if ((int)bgraFrame.size() == targetW * targetH * 4) {
					if (transport->sendFrameBGRA(bgraFrame.data(), targetW, targetH)) {
						transportStatus.store((int)STATUS_STREAMING, std::memory_order_relaxed);
						fpsFrames++;
						auto now = std::chrono::steady_clock::now();
						float dt = std::chrono::duration<float>(now - fpsWindowStart).count();
						if (dt >= 0.5f) {
							float curFps = (float)fpsFrames / dt;
							measuredFps.store(curFps, std::memory_order_relaxed);
							fpsFrames = 0;
							fpsWindowStart = now;

							char buf[128];
							std::snprintf(buf, sizeof(buf), "%s: %s (%dx%d @ %.1f fps)",
							              transport->protocolName(), activeSenderName.c_str(), targetW, targetH, curFps);
							setStatusText(buf);
						} else if (activeSenderName == desiredName) {
							float curFps = measuredFps.load(std::memory_order_relaxed);
							if (curFps <= 0.1f) {
								char buf[128];
								std::snprintf(buf, sizeof(buf), "%s: %s (%dx%d)",
								              transport->protocolName(), activeSenderName.c_str(), targetW, targetH);
								setStatusText(buf);
							}
						}
					} else {
						transportStatus.store((int)STATUS_ERROR, std::memory_order_relaxed);
						setStatusText(transport->statusMessage());
					}
				}
			}

			auto framePeriod = std::chrono::microseconds(1000000 / std::max(1, targetFps));
			nextTick += framePeriod;
			auto now = std::chrono::steady_clock::now();
			if (nextTick < now - std::chrono::milliseconds(100)) {
				nextTick = now + framePeriod;
			}
			{
				std::unique_lock<std::mutex> lock(threadMutex);
				threadCv.wait_until(lock, nextTick, [&]() { return threadStop; });
				if (threadStop) break;
			}
		}

		detachHub();
		stopTransport();
		transportStatus.store((int)STATUS_UNDOCKED, std::memory_order_relaxed);
	}
#endif // !METAMODULE
};

// ─────────────────────────────────────────────────────────────────────
//  Hardware & Status Widgets
// ─────────────────────────────────────────────────────────────────────

struct SerqetOutSwitch3BottomUp : app::SvgSwitch {
	SerqetOutSwitch3BottomUp() {
		addFrame(Svg::load(asset::plugin(pluginInstance, "res/switch_3_0.svg")));
		addFrame(Svg::load(asset::plugin(pluginInstance, "res/switch_3_1.svg")));
		addFrame(Svg::load(asset::plugin(pluginInstance, "res/switch_3_2.svg")));
	}
};

struct SerqetOutStatusLed : Widget {
	SerqetOut* module = nullptr;
	bool isLiveLed = false; // false = LINK LED, true = LIVE LED

	int imgGreen = 0;
	int imgAmber = 0;
	int imgRed = 0;
	int imgOff = 0;
	std::shared_ptr<Svg> svgGreen;
	std::shared_ptr<Svg> svgAmber;
	std::shared_ptr<Svg> svgRed;

	SerqetOutStatusLed(SerqetOut* mod, bool liveLed) : module(mod), isLiveLed(liveLed) {
		box.size = mm2px(Vec(4.0f, 4.0f));
		svgGreen = Svg::load(asset::plugin(pluginInstance, "res/led_4mm_green.svg"));
		svgAmber = Svg::load(asset::plugin(pluginInstance, "res/led_4mm_amber.svg"));
		svgRed = Svg::load(asset::plugin(pluginInstance, "res/led_4mm_red.svg"));
	}

	void draw(const DrawArgs& args) override {
		if (!args.vg) return;

		if (imgGreen <= 0) {
			imgGreen = nvgCreateImage(args.vg, asset::plugin(pluginInstance, "res/led_4mm_green.png").c_str(), 0);
			imgAmber = nvgCreateImage(args.vg, asset::plugin(pluginInstance, "res/led_4mm_amber.png").c_str(), 0);
			imgRed = nvgCreateImage(args.vg, asset::plugin(pluginInstance, "res/led_4mm_red.png").c_str(), 0);
			imgOff = nvgCreateImage(args.vg, asset::plugin(pluginInstance, "res/led_4mm_0.png").c_str(), 0);
		}

		int activeImg = imgOff;
		std::shared_ptr<Svg> activeSvg = nullptr;

		if (module) {
			bool docked = (module->dockedHostId.load(std::memory_order_relaxed) >= 0);
			if (!isLiveLed) {
				if (docked) {
					activeImg = imgGreen;
					activeSvg = svgGreen;
				}
			} else {
				int st = module->transportStatus.load(std::memory_order_relaxed);
				switch (st) {
					case SerqetOut::STATUS_STREAMING:
						activeImg = imgGreen;
						activeSvg = svgGreen;
						break;
					case SerqetOut::STATUS_PAUSED:
						activeImg = imgAmber;
						activeSvg = svgAmber;
						break;
					case SerqetOut::STATUS_ERROR:
						activeImg = imgRed;
						activeSvg = svgRed;
						break;
					case SerqetOut::STATUS_UNDOCKED:
					default:
						activeImg = imgOff;
						activeSvg = nullptr;
						break;
				}
			}
		} else {
			// Module browser preview: show lit green LINK & LIVE indicators
			activeImg = imgGreen;
			activeSvg = svgGreen;
		}

		if (activeImg > 0) {
			nvgSave(args.vg);
			NVGpaint imgPaint = nvgImagePattern(args.vg, 0.0f, 0.0f, box.size.x, box.size.y, 0.0f, activeImg, 1.0f);
			nvgBeginPath(args.vg);
			nvgRect(args.vg, 0.0f, 0.0f, box.size.x, box.size.y);
			nvgFillPaint(args.vg, imgPaint);
			nvgFill(args.vg);
			nvgRestore(args.vg);
#ifndef METAMODULE
		} else if (activeSvg && activeSvg->handle) {
			nvgSave(args.vg);
			float sx = box.size.x / activeSvg->handle->width;
			float sy = box.size.y / activeSvg->handle->height;
			nvgScale(args.vg, sx, sy);
			svgDraw(args.vg, activeSvg->handle);
			nvgRestore(args.vg);
#endif
		}
	}
};

struct SerqetOutSenderField : ui::TextField {
	SerqetOut* module = nullptr;

	explicit SerqetOutSenderField(SerqetOut* mod) : module(mod) {
		box.size.x = 180.0f;
		placeholder = "Auto (SERQET Main / Cue)";
		if (module) {
			setText(module->getCustomSenderName());
		}
	}

	void onChange(const ChangeEvent& e) override {
		ui::TextField::onChange(e);
		if (module) {
			module->setCustomSenderName(text);
		}
	}
};

struct SerqetOutWidget : ModuleWidget {
	SvgPanel* panel = nullptr;
	SerqetOut::SkinTheme currentTheme = SerqetOut::THEME_MEDIUM;

	void setTheme(SerqetOut::SkinTheme theme) {
		currentTheme = theme;
		if (panel) {
			std::string path;
			switch (theme) {
				case SerqetOut::THEME_LIGHT:
					path = asset::plugin(pluginInstance, "res/SerqetOut_Light.svg");
					break;
				case SerqetOut::THEME_DARK:
					path = asset::plugin(pluginInstance, "res/SerqetOut_Dark.svg");
					break;
				case SerqetOut::THEME_MEDIUM:
				default:
					path = asset::plugin(pluginInstance, "res/SerqetOut.svg");
					break;
			}
			panel->setBackground(Svg::load(path));
		}
	}

	void step() override {
		ModuleWidget::step();
		auto* mod = dynamic_cast<SerqetOut*>(module);
		if (mod && mod->skinTheme != currentTheme) {
			setTheme(mod->skinTheme);
		}
	}

	void appendContextMenu(ui::Menu* menu) override {
		auto* mod = dynamic_cast<SerqetOut*>(this->module);
		if (!mod) return;

		menu->addChild(new MenuSeparator());
		menu->addChild(createMenuLabel("Status: " + mod->getStatusText()));

		menu->addChild(new MenuSeparator());
		menu->addChild(createMenuLabel("Resolution"));
		const char* resLabels[] = { "480p", "720p (Default)", "1080p" };
		for (int i = 0; i < SERQET_RES_COUNT; i++) {
			menu->addChild(createCheckMenuItem(resLabels[i], "",
				[=]() { return (int)std::round(mod->params[SerqetOut::RES_PARAM].getValue()) == i; },
				[=]() {
					mod->params[SerqetOut::RES_PARAM].setValue((float)i);
					mod->resolution.store(i, std::memory_order_relaxed);
				}
			));
		}

		menu->addChild(new MenuSeparator());
		menu->addChild(createMenuLabel("Framing"));
		const char* aspLabels[] = { "16:9 Pillarboxed (Default)", "1:1 Square" };
		for (int i = 0; i < SERQET_ASPECT_COUNT; i++) {
			menu->addChild(createCheckMenuItem(aspLabels[i], "",
				[=]() { return mod->aspect.load(std::memory_order_relaxed) == i; },
				[=]() { mod->aspect.store(i, std::memory_order_relaxed); }
			));
		}

		menu->addChild(new MenuSeparator());
		menu->addChild(createMenuLabel("Frame Rate"));
		const char* fpsLabels[] = { "30 FPS (Default)", "60 FPS" };
		for (int i = 0; i < SERQET_FPS_COUNT; i++) {
			menu->addChild(createCheckMenuItem(fpsLabels[i], "",
				[=]() { return ((mod->params[SerqetOut::FPS_PARAM].getValue() >= 0.5f) ? 1 : 0) == i; },
				[=]() {
					mod->params[SerqetOut::FPS_PARAM].setValue((float)i);
					mod->fpsMode.store(i, std::memory_order_relaxed);
				}
			));
		}

		menu->addChild(new MenuSeparator());
		menu->addChild(createCheckMenuItem("Include Graticule Overlay", "",
			[=]() { return mod->includeGraticule.load(std::memory_order_relaxed); },
			[=]() {
				bool cur = mod->includeGraticule.load(std::memory_order_relaxed);
				mod->includeGraticule.store(!cur, std::memory_order_relaxed);
			}
		));

		menu->addChild(new MenuSeparator());
		menu->addChild(createMenuLabel("Sender Name (" + mod->getProtocolLabel() + ")"));
		menu->addChild(new SerqetOutSenderField(mod));

		menu->addChild(new MenuSeparator());
		menu->addChild(createMenuLabel("Skin"));
		const char* skinLabels[] = { "Medium (Default)", "Light", "Dark" };
		for (int t = 0; t < 3; t++) {
			SerqetOut::SkinTheme selectedTheme = (SerqetOut::SkinTheme)t;
			menu->addChild(createCheckMenuItem(skinLabels[t], "",
				[=]() { return mod->skinTheme == selectedTheme; },
				[=]() {
					mod->skinTheme = selectedTheme;
					setTheme(selectedTheme);
				}
			));
		}

		garmire::addModuleVersionMenuItem(menu, "1.01");
	}

	explicit SerqetOutWidget(SerqetOut* module) {
		setModule(module);
		panel = new SvgPanel();
		SerqetOut::SkinTheme initTheme = module ? module->skinTheme : SerqetOut::THEME_MEDIUM;
		currentTheme = initTheme;
		std::string path;
		switch (initTheme) {
			case SerqetOut::THEME_LIGHT:
				path = asset::plugin(pluginInstance, "res/SerqetOut_Light.svg");
				break;
			case SerqetOut::THEME_DARK:
				path = asset::plugin(pluginInstance, "res/SerqetOut_Dark.svg");
				break;
			case SerqetOut::THEME_MEDIUM:
			default:
				path = asset::plugin(pluginInstance, "res/SerqetOut.svg");
				break;
		}
		panel->setBackground(Svg::load(path));
		setPanel(panel);

		const float colL = 8.240f;
		const float colR = 22.240f;

		// ── Status LEDs (4mm, LINK left / LIVE right at Y = 22.00 mm) ──
		auto* linkLed = new SerqetOutStatusLed(module, false);
		linkLed->box.pos = mm2px(Vec(colL - 2.00f, 22.00f - 2.00f));
		addChild(linkLed);

		auto* liveLed = new SerqetOutStatusLed(module, true);
		liveLed->box.pos = mm2px(Vec(colR - 2.00f, 22.00f - 2.00f));
		addChild(liveLed);

		// ── SETTINGS Row 1 Switches (Y = 55.00 mm): ON/OFF & MAIN/CUE ──
		addParam(createParamCentered<garmire::GarmireSwitch2>(mm2px(Vec(colL, 55.00f)), module, SerqetOut::ENABLE_PARAM));
		addParam(createParamCentered<garmire::GarmireSwitch2>(mm2px(Vec(colR, 55.00f)), module, SerqetOut::SOURCE_PARAM));

		// ── SETTINGS Row 2 Switches (Y = 85.00 mm): 1080P/720P/480P & 60 FPS/30 FPS ──
		addParam(createParamCentered<SerqetOutSwitch3BottomUp>(mm2px(Vec(colL, 85.00f)), module, SerqetOut::RES_PARAM));
		addParam(createParamCentered<garmire::GarmireSwitch2>(mm2px(Vec(colR, 85.00f)), module, SerqetOut::FPS_PARAM));
	}
};

Model* modelSerqetOut = createModel<SerqetOut, SerqetOutWidget>("SerqetOut");
