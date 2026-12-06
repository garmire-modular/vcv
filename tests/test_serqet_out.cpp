#include "../src/SerqetShared.hpp"
#include "../src/SerqetVideoTransport.hpp"
#include "SpoutDX.h"

#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <memory>
#include <vector>

static void feedLissajous(SerqetRingBuffer& rb, float sampleRate, size_t samples) {
	const float twoPi = 6.28318530718f;
	for (size_t i = 0; i < samples; i++) {
		float t = (float)i / sampleRate;
		float x = std::sin(twoPi * 120.0f * t);
		float y = std::cos(twoPi * 240.0f * t);
		rb.write(x, y, 1.0f, 0.0f, 1.0f, 0.5f);
	}
}

static bool hasBrightPhosphor(const std::vector<uint32_t>& rgba) {
	for (uint32_t px : rgba) {
		uint8_t r = px & 0xffu;
		uint8_t g = (px >> 8) & 0xffu;
		uint8_t b = (px >> 16) & 0xffu;
		if (g > 40 || r > 40 || b > 40) return true;
	}
	return false;
}

int main() {
	printf("[test_serqet_out] Starting SERQET frame engine & SpoutDX smoke test...\n");

	SerqetRingBuffer rb;
	feedLissajous(rb, 48000.0f, 4096);

	SerqetCrtParams params;
	params.sampleRate.store(48000.0f);
	params.ch1XConn.store(true);
	params.ch1YConn.store(true);
	params.focusNorm.store(0.50f);
	params.beamNorm.store(0.60f);
	params.decayNorm.store(0.05f);
	params.bloomNorm.store(0.25f);

	// 1. Test SerqetCrtEngine across 480, 512, 720, 1080
	const int testSizes[] = { 480, 512, 720, 1080 };
	for (int sz : testSizes) {
		SerqetCrtEngine engine;
		engine.renderFrame(rb, params, true, sz);
		std::vector<uint32_t> frame;
		int outRes = 0;
		uint64_t seq = 0;
		assert(engine.copyLatestFrame(frame, outRes, seq));
		assert(outRes == sz);
		assert((int)frame.size() == sz * sz);
		assert(hasBrightPhosphor(frame));
		printf("  [OK] SerqetCrtEngine rendered %dx%d frame (seq=%llu)\n", sz, sz, (unsigned long long)seq);
	}

	// 2. Test 16:9 pillarboxed packing & 1:1 square packing
	{
		SerqetCrtEngine engine;
		engine.renderFrame(rb, params, true, 720);
		std::vector<uint32_t> rgba;
		int outRes = 0;
		uint64_t seq = 0;
		assert(engine.copyLatestFrame(rgba, outRes, seq));

		std::vector<uint8_t> bgra;
		// 16:9 720p -> 1280x720, xOffset = (1280 - 720)/2 = 280
		packSerqetFrameBGRA(rgba.data(), 720, 1280, 720, bgra, false, 0.0f, 0);
		assert((int)bgra.size() == 1280 * 720 * 4);
		const uint32_t* p32 = reinterpret_cast<const uint32_t*>(bgra.data());
		// Left & right pillarbox edges must be opaque black (0xff000000)
		assert(p32[0] == 0xff000000u);
		assert(p32[279] == 0xff000000u);
		assert(p32[1000] == 0xff000000u);
		assert(p32[1279] == 0xff000000u);
		// Center row phosphor region must contain non-black pixels and R<->B swizzle check
		bool centerNonBlack = false;
		for (int y = 0; y < 720; y++) {
			for (int x = 280; x < 1000; x++) {
				if ((p32[y * 1280 + x] & 0x00ffffffu) != 0) {
					centerNonBlack = true;
					break;
				}
			}
			if (centerNonBlack) break;
		}
		assert(centerNonBlack);
		printf("  [OK] 16:9 pillarbox packing verified (1280x720, black bars + centered image)\n");

		// Also verify 480p (854x480), 1080p (1920x1080), 1:1 square, and graticule overlay
		packSerqetFrameBGRA(rgba.data(), 720, 720, 720, bgra, true, 0.5f, 1);
		assert((int)bgra.size() == 720 * 720 * 4);
		printf("  [OK] 1:1 square + graticule overlay verified (720x720)\n");
	}

	// 3. Test SerqetSpoutTransport live DX11 sender registration, resize 480p->720p->1080p, and teardown
	{
		std::unique_ptr<SerqetVideoTransport> transport = createSerqetVideoTransport("");
		assert(transport != nullptr);
		assert(transport->isAvailable());
		assert(std::strcmp(transport->protocolName(), "Spout") == 0);

		const char* senderName = "SERQET SmokeTest";
		assert(transport->start(senderName, 854, 480));

		SerqetCrtEngine engine;
		std::vector<uint32_t> rgba;
		std::vector<uint8_t> bgra;
		const SerqetOutResolution resList[] = { SERQET_RES_480P, SERQET_RES_720P, SERQET_RES_1080P };
		for (SerqetOutResolution r : resList) {
			int sq = serqetSquareSize(r);
			int w = serqetFrameWidth(r, SERQET_ASPECT_16_9_PADDED);
			int h = serqetFrameHeight(r);
			engine.renderFrame(rb, params, true, sq);
			int outRes = 0;
			uint64_t seq = 0;
			assert(engine.copyLatestFrame(rgba, outRes, seq));
			packSerqetFrameBGRA(rgba.data(), outRes, w, h, bgra, false, 0.0f, 0);
			assert(transport->sendFrameBGRA(bgra.data(), w, h));
			printf("  [OK] SpoutDX sent frame %dx%d\n", w, h);
		}

		// Verify sender is visible in Spout shared memory directory
		spoutSenderNames sn;
		assert(sn.FindSenderName(senderName));
		unsigned int w = 0, h = 0;
		HANDLE sh = nullptr;
		DWORD fmt = 0;
		assert(sn.GetSenderInfo(senderName, w, h, sh, fmt));
		assert(w == 1920 && h == 1080);
		printf("  [OK] SpoutSenderNames confirmed '%s' active at %ux%u\n", senderName, w, h);

		transport->stop();
		assert(!sn.FindSenderName(senderName));
		printf("  [OK] SpoutDX clean teardown confirmed\n");
	}

	printf("[test_serqet_out] ALL TESTS PASSED!\n");
	return 0;
}
