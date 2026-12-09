#pragma once

#include <algorithm>
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <vector>

#ifndef METAMODULE
#include <condition_variable>
#include <memory>
#include <mutex>
#include <thread>
#include <unordered_map>
#endif

// ─────────────────────────────────────────────────────────────────────
//  SerqetShared.hpp
//  Shared constants, resolution/aspect helpers, lock-free audio->UI
//  ring buffer, pure-POD Rack expander message, and decoupled CRT
//  simulation engine + background frame hub for SERQET & SerqetOut.
// ─────────────────────────────────────────────────────────────────────

enum SerqetOutResolution {
	SERQET_RES_480P = 0,
	SERQET_RES_720P = 1,
	SERQET_RES_1080P = 2,
	SERQET_RES_COUNT = 3
};

enum SerqetOutAspect {
	SERQET_ASPECT_16_9_PADDED = 0,
	SERQET_ASPECT_1_1_SQUARE = 1,
	SERQET_ASPECT_COUNT = 2
};

enum SerqetOutFps {
	SERQET_FPS_30 = 0,
	SERQET_FPS_60 = 1,
	SERQET_FPS_COUNT = 2
};

enum SerqetOutSource {
	SERQET_SRC_MAIN = 0,
	SERQET_SRC_CUE = 1
};

inline int serqetSquareSize(SerqetOutResolution res) {
	switch (res) {
		case SERQET_RES_480P:  return 480;
		case SERQET_RES_1080P: return 1080;
		case SERQET_RES_720P:
		default:               return 720;
	}
}

inline int serqetFrameHeight(SerqetOutResolution res) {
	return serqetSquareSize(res);
}

inline int serqetFrameWidth(SerqetOutResolution res, SerqetOutAspect aspect) {
	if (aspect == SERQET_ASPECT_1_1_SQUARE) {
		return serqetSquareSize(res);
	}
	switch (res) {
		case SERQET_RES_480P:  return 854;
		case SERQET_RES_1080P: return 1920;
		case SERQET_RES_720P:
		default:               return 1280;
	}
}

inline int serqetFpsValue(SerqetOutFps fps) {
	return (fps == SERQET_FPS_60) ? 60 : 30;
}

inline float serqetClamp(float v, float lo, float hi) {
	return (v < lo) ? lo : (v > hi) ? hi : v;
}

namespace SerqetConstants {
#ifndef METAMODULE
	static constexpr size_t BUFFER_SIZE = 16384;
#else
	static constexpr size_t BUFFER_SIZE = 64;
	static constexpr size_t MM_RING_SIZE = 128;
#endif
	static constexpr uint32_t EXPANDER_MAGIC = 0x53515254u; // "SQRT"
	static constexpr uint8_t MAX_EXPANDER_HOPS = 8;
}

// Pure-POD message passed through Rack's leftExpander/rightExpander double buffer
struct SerqetExpanderMessage {
	uint32_t magic = SerqetConstants::EXPANDER_MAGIC;
	bool hostPresent = false;
	int64_t hostModuleId = -1;
	uint8_t hopCount = 0;
};

#ifdef METAMODULE
struct SerqetScopeRingBuffer {
	float bufX[SerqetConstants::MM_RING_SIZE] = {};
	float bufY[SerqetConstants::MM_RING_SIZE] = {};
	uint32_t writeHead = 0;

	inline void write(float x, float y) {
		uint32_t idx = writeHead & (SerqetConstants::MM_RING_SIZE - 1);
		bufX[idx] = x;
		bufY[idx] = y;
		writeHead++;
	}
};
#endif

struct SerqetSample {
	float x = 0.0f;
	float y = 0.0f;
	float z = 1.0f;
	float r = 0.0f;
	float g = 1.0f;
	float b = 0.0f;
};

// Single-producer (audio thread) / multi-consumer (UI + render thread) circular ring buffer
struct SerqetRingBuffer {
	SerqetSample buffer[SerqetConstants::BUFFER_SIZE];
	std::atomic<uint32_t> writeHead{0};

	inline void write(float x, float y, float z, float r, float g, float b) {
		uint32_t head = writeHead.load(std::memory_order_relaxed);
		uint32_t idx = head & (SerqetConstants::BUFFER_SIZE - 1);
		buffer[idx].x = x;
		buffer[idx].y = y;
		buffer[idx].z = z;
		buffer[idx].r = r;
		buffer[idx].g = g;
		buffer[idx].b = b;
		writeHead.store(head + 1, std::memory_order_release);
	}

	inline uint32_t getHead() const {
		return writeHead.load(std::memory_order_acquire);
	}

	inline SerqetSample readOffset(uint32_t head, size_t offsetBack) const {
		uint32_t idx = (head - 1 - (uint32_t)offsetBack) & (SerqetConstants::BUFFER_SIZE - 1);
		return buffer[idx];
	}
};

#ifndef METAMODULE

struct SerqetLut {
	static constexpr int TONE_LUT_SIZE = 2048;
	static constexpr int TANH_LUT_SIZE = 1024;
	static constexpr int EXP_LUT_SIZE = 1024;
	static constexpr int ERF_LUT_SIZE = 512;
	float toneLut[TONE_LUT_SIZE];
	float tanhLut[TANH_LUT_SIZE];
	float expLut[EXP_LUT_SIZE];
	float erfLut[ERF_LUT_SIZE];

	SerqetLut() {
		for (int i = 0; i < TONE_LUT_SIZE; i++) {
			float x = (float)i * (16.0f / (float)(TONE_LUT_SIZE - 1));
			toneLut[i] = 1.0f - std::exp(-0.18f * x);
		}
		for (int i = 0; i < TANH_LUT_SIZE; i++) {
			float x = (float)i * (10.0f / (float)(TANH_LUT_SIZE - 1));
			tanhLut[i] = std::tanh(x);
		}
		for (int i = 0; i < EXP_LUT_SIZE; i++) {
			float x = (float)i * (12.0f / (float)(EXP_LUT_SIZE - 1));
			expLut[i] = std::exp(-x);
		}
		for (int i = 0; i < ERF_LUT_SIZE; i++) {
			float x = (float)i * (4.0f / (float)(ERF_LUT_SIZE - 1));
			erfLut[i] = std::erf(x);
		}
	}

	inline float fastTone(float x) const {
		if (x <= 0.0f) return 0.0f;
		float idxF = x * ((float)(TONE_LUT_SIZE - 1) / 16.0f);
		int idx = (int)idxF;
		if (idx >= TONE_LUT_SIZE - 1) return 1.0f - std::exp(-0.18f * x);
		float t = idxF - (float)idx;
		return (1.0f - t) * toneLut[idx] + t * toneLut[idx + 1];
	}

	inline float fastTanh(float x) const {
		if (x <= 0.0f) return 0.0f;
		if (x >= 10.0f) return 1.0f;
		float idxF = x * ((float)(TANH_LUT_SIZE - 1) / 10.0f);
		int idx = (int)idxF;
		float t = idxF - (float)idx;
		return (1.0f - t) * tanhLut[idx] + t * tanhLut[idx + 1];
	}

	inline float fastExpNeg(float x) const {
		if (x <= 0.0f) return 1.0f;
		if (x >= 12.0f) return 0.0f;
		float idxF = x * ((float)(EXP_LUT_SIZE - 1) / 12.0f);
		int idx = (int)idxF;
		float t = idxF - (float)idx;
		return (1.0f - t) * expLut[idx] + t * expLut[idx + 1];
	}

	inline float fastErf(float x) const {
		float s = (x >= 0.0f) ? 1.0f : -1.0f;
		float ax = std::abs(x);
		if (ax >= 4.0f) return s;
		float idxF = ax * ((float)(ERF_LUT_SIZE - 1) / 4.0f);
		int idx = (int)idxF;
		float t = idxF - (float)idx;
		return s * ((1.0f - t) * erfLut[idx] + t * erfLut[idx + 1]);
	}
};

inline const SerqetLut& getSerqetLut() {
	static const SerqetLut lut;
	return lut;
}

// Atomic parameter snapshot shared from Serqet::process() to CRT render engines
struct SerqetCrtParams {
	std::atomic<float> focusNorm{0.50f};
	std::atomic<float> beamNorm{0.50f};
	std::atomic<float> decayNorm{0.05f};
	std::atomic<float> bloomNorm{0.25f};
	std::atomic<float> sampleRate{44100.0f};
	std::atomic<float> effectiveAlpha{0.0f};
	std::atomic<int> xfadeCurve{0}; // 0=Linear, 1=Smoothstep, 2=Fade Out/In
	std::atomic<int> cueSource{0};  // 0=Ch 1, 1=Ch 2
	std::atomic<bool> ch1XConn{false};
	std::atomic<bool> ch1YConn{false};
	std::atomic<bool> ch2XConn{false};
	std::atomic<bool> ch2YConn{false};
	std::atomic<float> gratCueAlpha{0.25f};
	std::atomic<float> gratMainAlpha{0.0f};
	std::atomic<int> cueGratColor{1};  // Amber
	std::atomic<int> mainGratColor{0}; // Green
};

// Decoupled CPU phosphor CRT simulator supporting dynamic square resolution (256 / 480 / 512 / 720 / 1080)
struct SerqetCrtEngine {
	int currentRes = 0;
	int blurRes1 = 0;
	int blurRes2 = 0;
	std::vector<float> accumR;
	std::vector<float> accumG;
	std::vector<float> accumB;

	std::vector<float> tightR, tightG, tightB, tightTmp;
	std::vector<float> scatterR, scatterG, scatterB, scatterTmp;
	std::vector<float> colSum;
	std::vector<float> vignetteTable;
	std::vector<uint32_t> bgRgba;
	std::vector<uint32_t> backRgba;

	struct BilinearXCoord {
		int x0;
		int x1;
		float tx;
	};
	std::vector<BilinearXCoord> tightXCoords;
	std::vector<BilinearXCoord> scatterXCoords;

	std::mutex renderMutex;
	std::mutex publishMutex;
	std::vector<uint32_t> publishedRgba;
	int publishedRes = 0;
	uint64_t frameSeq = 0;

	SerqetCrtEngine() {
		ensureResolution(256);
	}

	void ensureResolution(int res) {
		if (res < 64) res = 64;
		if (res == currentRes) return;
		currentRes = res;

		int targetBlur1 = (res <= 256) ? 128 : 256;
		int targetBlur2 = targetBlur1 / 2;
		if (targetBlur1 != blurRes1) {
			blurRes1 = targetBlur1;
			blurRes2 = targetBlur2;
			size_t b1Px = (size_t)blurRes1 * (size_t)blurRes1;
			size_t b2Px = (size_t)blurRes2 * (size_t)blurRes2;
			tightR.assign(b1Px, 0.0f);
			tightG.assign(b1Px, 0.0f);
			tightB.assign(b1Px, 0.0f);
			tightTmp.assign(b1Px, 0.0f);
			scatterR.assign(b2Px, 0.0f);
			scatterG.assign(b2Px, 0.0f);
			scatterB.assign(b2Px, 0.0f);
			scatterTmp.assign(b2Px, 0.0f);
			colSum.assign((size_t)blurRes1, 0.0f);
		}

		size_t px = (size_t)res * (size_t)res;
		accumR.assign(px, 0.0f);
		accumG.assign(px, 0.0f);
		accumB.assign(px, 0.0f);
		backRgba.assign(px, 0xff0a1208u);
		bgRgba.resize(px);
		vignetteTable.resize(px);

		float half = (float)res * 0.5f;
		float invHalf = 1.0f / half;
		for (int y = 0; y < res; y++) {
			float dy_v = ((float)y - half) * invHalf;
			for (int x = 0; x < res; x++) {
				float dx_v = ((float)x - half) * invHalf;
				float r2 = dx_v * dx_v + dy_v * dy_v;
				float vig = std::max(0.0f, std::min(1.0f, 1.0f - 0.22f * r2));
				size_t idx = (size_t)y * (size_t)res + (size_t)x;
				vignetteTable[idx] = vig;
				uint8_t bgR = (uint8_t)(0.005f * vig * 255.0f);
				uint8_t bgG = (uint8_t)(0.009f * vig * 255.0f);
				uint8_t bgB = (uint8_t)(0.006f * vig * 255.0f);
				bgRgba[idx] = ((uint32_t)bgR) | (((uint32_t)bgG) << 8) | (((uint32_t)bgB) << 16) | 0xff000000u;
			}
		}

		tightXCoords.resize((size_t)res);
		scatterXCoords.resize((size_t)res);
		float scaleTight = (res > 1) ? ((float)(blurRes1 - 1) / (float)(res - 1)) : 0.0f;
		float scaleScatter = (res > 1) ? ((float)(blurRes2 - 1) / (float)(res - 1)) : 0.0f;
		for (int x = 0; x < res; x++) {
			float fxT = serqetClamp((float)x * scaleTight, 0.0f, (float)(blurRes1 - 1));
			int x0T = (int)fxT;
			tightXCoords[x] = { x0T, std::min(blurRes1 - 1, x0T + 1), fxT - (float)x0T };

			float fxS = serqetClamp((float)x * scaleScatter, 0.0f, (float)(blurRes2 - 1));
			int x0S = (int)fxS;
			scatterXCoords[x] = { x0S, std::min(blurRes2 - 1, x0S + 1), fxS - (float)x0S };
		}
	}

	static inline float sampleBilinear(const float* buf, int w, int h, float fx, float fy) {
		fx = serqetClamp(fx, 0.0f, (float)(w - 1));
		fy = serqetClamp(fy, 0.0f, (float)(h - 1));
		int x0 = (int)fx;
		int y0 = (int)fy;
		int x1 = std::min(w - 1, x0 + 1);
		int y1 = std::min(h - 1, y0 + 1);
		float tx = fx - (float)x0;
		float ty = fy - (float)y0;
		float top = (1.0f - tx) * buf[y0 * w + x0] + tx * buf[y0 * w + x1];
		float bot = (1.0f - tx) * buf[y1 * w + x0] + tx * buf[y1 * w + x1];
		return (1.0f - ty) * top + ty * bot;
	}

	static void boxBlurH(const float* src, float* dst, int w, int h, int r) {
		float scale = 1.0f / (float)(2 * r + 1);
		for (int y = 0; y < h; y++) {
			int row = y * w;
			float val = src[row] * (float)r;
			for (int i = 0; i <= r; i++) {
				val += src[row + std::min(w - 1, i)];
			}
			for (int x = 0; x < w; x++) {
				dst[row + x] = val * scale;
				val += src[row + std::min(w - 1, x + r + 1)] - src[row + std::max(0, x - r)];
			}
		}
	}

	// Row-major vertical box blur using a rolling column sum buffer (avoids L1 cache thrashing)
	static void boxBlurV(const float* src, float* dst, float* colBuf, int w, int h, int r) {
		float scale = 1.0f / (float)(2 * r + 1);
		for (int x = 0; x < w; x++) {
			colBuf[x] = src[x] * (float)r;
		}
		for (int i = 0; i <= r; i++) {
			const float* row = src + std::min(h - 1, i) * w;
			for (int x = 0; x < w; x++) {
				colBuf[x] += row[x];
			}
		}
		for (int y = 0; y < h; y++) {
			float* dstRow = dst + y * w;
			const float* addRow = src + std::min(h - 1, y + r + 1) * w;
			const float* subRow = src + std::max(0, y - r) * w;
			for (int x = 0; x < w; x++) {
				dstRow[x] = colBuf[x] * scale;
				colBuf[x] += addRow[x] - subRow[x];
			}
		}
	}

	static void gaussianBlur(float* buf, float* tmp, float* colBuf, int w, int h, int r) {
		if (r <= 0) return;
		for (int p = 0; p < 3; p++) {
			boxBlurH(buf, tmp, w, h, r);
			boxBlurV(tmp, buf, colBuf, w, h, r);
		}
	}

	static void downsample2x(float* dst, const float* src, int w, int h) {
		int dstW = w / 2;
		int dstH = h / 2;
		for (int y = 0; y < dstH; y++) {
			int sy0 = (y * 2) * w;
			int sy1 = (y * 2 + 1) * w;
			int dy = y * dstW;
			for (int x = 0; x < dstW; x++) {
				int sx0 = x * 2;
				dst[dy + x] = 0.25f * (src[sy0 + sx0] + src[sy0 + sx0 + 1] +
				                       src[sy1 + sx0] + src[sy1 + sx0 + 1]);
			}
		}
	}

	// Generalized smooth area-averaged downsample from arbitrary square srcSize (e.g. 480/512/720/1080) to 256x256
	static void downsampleToFixed(float* dst, const float* src, int srcSize, int dstSize) {
		if (srcSize == dstSize * 2) {
			downsample2x(dst, src, srcSize, srcSize);
			return;
		}
		float ratio = (float)srcSize / (float)dstSize;
		for (int y = 0; y < dstSize; y++) {
			float fy0 = ((float)y + 0.25f) * ratio - 0.5f;
			float fy1 = ((float)y + 0.75f) * ratio - 0.5f;
			int row = y * dstSize;
			for (int x = 0; x < dstSize; x++) {
				float fx0 = ((float)x + 0.25f) * ratio - 0.5f;
				float fx1 = ((float)x + 0.75f) * ratio - 0.5f;
				float s00 = sampleBilinear(src, srcSize, srcSize, fx0, fy0);
				float s10 = sampleBilinear(src, srcSize, srcSize, fx1, fy0);
				float s01 = sampleBilinear(src, srcSize, srcSize, fx0, fy1);
				float s11 = sampleBilinear(src, srcSize, srcSize, fx1, fy1);
				dst[row + x] = 0.25f * (s00 + s10 + s01 + s11);
			}
		}
	}

	static inline float erfApprox(float x) {
		float s = (x >= 0.0f) ? 1.0f : -1.0f;
		float a = std::abs(x);
		float t = 1.0f + (0.278393f + (0.230389f + 0.078108f * (a * a)) * a) * a;
		t *= t;
		return s * (1.0f - 1.0f / (t * t));
	}

	void renderFrame(const SerqetRingBuffer& rb, const SerqetCrtParams& p, bool isMainOut, int targetRes) {
		std::lock_guard<std::mutex> renderLock(renderMutex);
		ensureResolution(targetRes);

		const int res = currentRes;
		const size_t totalPx = (size_t)res * (size_t)res;
		const float resScale = (float)res / 512.0f;

		float focusNorm = p.focusNorm.load(std::memory_order_relaxed);
		float beamNorm = p.beamNorm.load(std::memory_order_relaxed);
		float decayNorm = p.decayNorm.load(std::memory_order_relaxed);
		float bloomNorm = p.bloomNorm.load(std::memory_order_relaxed);
		float effectiveAlpha = p.effectiveAlpha.load(std::memory_order_relaxed);
		int xfadeCurve = p.xfadeCurve.load(std::memory_order_relaxed);
		int cueSource = p.cueSource.load(std::memory_order_relaxed);

		// 1. Phosphor Afterglow Decay
		float effectiveDecay = decayNorm * 0.75f;
		float fadeAmount = 0.50f * std::pow(1.0f - effectiveDecay, 2.2f) + 0.015f;
		float adjustedAfterglow = (0.25f + effectiveDecay * 3.0f) * 1.5f;
		float minFade = 0.08f * (1.0f - serqetClamp(adjustedAfterglow / 10.0f, 0.0f, 1.0f));
		float invAfterglow = 1.0f / adjustedAfterglow;

		const SerqetLut& lut = getSerqetLut();

		bool isFadeDark = isMainOut && (xfadeCurve == 2) &&
		                  (effectiveAlpha >= 0.49f) && (effectiveAlpha <= 0.51f);
		if (isFadeDark) {
			std::fill(accumR.begin(), accumR.end(), 0.0f);
			std::fill(accumG.begin(), accumG.end(), 0.0f);
			std::fill(accumB.begin(), accumB.end(), 0.0f);
		} else {
			for (size_t i = 0; i < totalPx; i++) {
				float r = accumR[i];
				float g = accumG[i];
				float b = accumB[i];
				float lum = std::max(r, std::max(g, b));
				if (lum <= 1e-4f) {
					accumR[i] = 0.0f;
					accumG[i] = 0.0f;
					accumB[i] = 0.0f;
					continue;
				}
				float x = std::min(lum * invAfterglow, 10.0f);
				float fade = fadeAmount * ((1.0f - minFade) * lut.fastTanh(x) + minFade);
				fade = serqetClamp(fade, 0.0f, fadeAmount);
				float keep = std::max(0.0f, 1.0f - fade);
				accumR[i] = r * keep;
				accumG[i] = g * keep;
				accumB[i] = b * keep;
			}
		}

		// 2. Electron Beam Spot & Intensity Setup (Scale-invariant across 480/512/720/1080)
		float currentPercent = (focusNorm <= 0.5f)
			? (0.40f + focusNorm * 0.20f)
			: (0.50f + (focusNorm - 0.50f) * 3.0f);
		float sigma = (0.40f + currentPercent * 0.45f) * resScale;
		float inv2Sigma2 = 1.0f / (2.0f * sigma * sigma);
		float sqrt2Sigma = 1.41421356f * sigma;

		float beamIntensity = 0.25f + beamNorm * 1.25f;
		float baseIntensity = beamIntensity * 65.0f * resScale;

		// 3. Trajectory Fetch & Analytical Rasterization
		uint32_t head = rb.getHead();

		bool ch1XConn = p.ch1XConn.load(std::memory_order_relaxed);
		bool ch1YConn = p.ch1YConn.load(std::memory_order_relaxed);
		bool ch2XConn = p.ch2XConn.load(std::memory_order_relaxed);
		bool ch2YConn = p.ch2YConn.load(std::memory_order_relaxed);

		bool isXConnected = isMainOut ? (ch1XConn || ch2XConn) : (cueSource == 0 ? ch1XConn : ch2XConn);
		bool isYConnected = isMainOut ? (ch1YConn || ch2YConn) : (cueSource == 0 ? ch1YConn : ch2YConn);

		float sampleRate = p.sampleRate.load(std::memory_order_relaxed);
		if (sampleRate <= 0.0f) sampleRate = 44100.0f;
		size_t windowSamples = (size_t)std::round(sampleRate * 0.042666666666666665f);
		windowSamples = std::max((size_t)128, std::min(windowSamples, (size_t)SerqetConstants::BUFFER_SIZE));

		size_t triggerOffset = 0;
		if (!isXConnected && isYConnected) {
			size_t searchLimit = windowSamples / 2;
			for (size_t k = windowSamples - 1; k > searchLimit; k--) {
				float yPrev = rb.readOffset(head, k).y;
				float yCurr = rb.readOffset(head, k - 1).y;
				if (yPrev <= 0.0f && yCurr > 0.0f) {
					triggerOffset = windowSamples - 1 - k;
					break;
				}
			}
		}

		size_t effectiveWindow = windowSamples - triggerOffset;
		if (effectiveWindow < 128) effectiveWindow = 128;

		size_t numPoints = (res <= 256) ? 256 : 512;
		float ptsX[512];
		float ptsY[512];
		float sampleR[512];
		float sampleG[512];
		float sampleB[512];

		const float cx = (float)res * 0.5f;
		const float cy = (float)res * 0.5f;
		const float scaleFactor = cx * 0.88f;

		for (size_t i = 0; i < numPoints; i++) {
			size_t offsetBack = triggerOffset + effectiveWindow - 1 - (size_t)((i * (effectiveWindow - 1)) / (numPoints - 1));
			SerqetSample s = rb.readOffset(head, offsetBack);
			float px = cx;
			float py = cy;

			if (isXConnected && isYConnected) {
				px = cx + serqetClamp(s.x, -1.15f, 1.15f) * scaleFactor;
				py = cy - serqetClamp(s.y, -1.15f, 1.15f) * scaleFactor;
			} else if (!isXConnected && isYConnected) {
				float sweepNorm = -1.0f + 2.0f * ((float)i / (float)(numPoints - 1));
				px = cx + sweepNorm * scaleFactor;
				py = cy - serqetClamp(s.y, -1.15f, 1.15f) * scaleFactor;
			} else if (isXConnected && !isYConnected) {
				px = cx + serqetClamp(s.x, -1.15f, 1.15f) * scaleFactor;
				py = cy;
			}

			ptsX[i] = px;
			ptsY[i] = py;
			sampleR[i] = serqetClamp(s.r, 0.0f, 1.0f);
			sampleG[i] = serqetClamp(s.g, 0.0f, 1.0f);
			sampleB[i] = serqetClamp(s.b, 0.0f, 1.0f);
		}

		const float invSqrt2Sigma = 1.0f / sqrt2Sigma;
		const float pad = 3.0f * sigma;

		for (size_t i = 0; i < numPoints - 1; i++) {
			float p0x = ptsX[i], p0y = ptsY[i];
			float p1x = ptsX[i + 1], p1y = ptsY[i + 1];
			float dx = p1x - p0x;
			float dy = p1y - p0y;
			float L = std::sqrt(dx * dx + dy * dy);

			float intensityScale = (float)i / (float)(numPoints - 1);
			float intensityFade = 0.70f + 0.30f * intensityScale;

			float safeLen = std::max(L, 2.0f * sigma);
			float segEnergy = baseIntensity * intensityFade;

			float r = sampleR[i];
			float g = sampleG[i];
			float b = sampleB[i];

			if (r + g + b <= 1e-5f) {
				continue;
			}

			if (L < 1e-4f) {
				float invSqrt2PiSigma = 1.0f / (2.50662827f * sigma);
				int spotR = std::max(1, (int)std::ceil(pad));
				int minX = std::max(0, (int)std::floor(p0x - spotR));
				int maxX = std::min(res - 1, (int)std::ceil(p0x + spotR));
				int minY = std::max(0, (int)std::floor(p0y - spotR));
				int maxY = std::min(res - 1, (int)std::ceil(p0y + spotR));
				for (int iy = minY; iy <= maxY; iy++) {
					float distY = (float)iy - p0y;
					float dy2 = distY * distY;
					int row = iy * res;
					for (int ix = minX; ix <= maxX; ix++) {
						float distX = (float)ix - p0x;
						float d2 = dy2 + distX * distX;
						float w = lut.fastExpNeg(d2 * inv2Sigma2) * invSqrt2PiSigma;
						float e = segEnergy * w;
						accumR[row + ix] += e * r;
						accumG[row + ix] += e * g;
						accumB[row + ix] += e * b;
					}
				}
			} else {
				float invL = 1.0f / L;
				float tx = dx * invL;
				float ty = dy * invL;
				float nx = -ty;
				float ny = tx;
				float halfInvSafeLen = 0.5f / safeLen;

				int minX = std::max(0, (int)std::floor(std::min(p0x, p1x) - pad));
				int maxX = std::min(res - 1, (int)std::ceil(std::max(p0x, p1x) + pad));
				int minY = std::max(0, (int)std::floor(std::min(p0y, p1y) - pad));
				int maxY = std::min(res - 1, (int)std::ceil(std::max(p0y, p1y) + pad));

				// Tight oriented strip traversal instead of full AABB scan
				if (std::abs(dx) >= std::abs(dy)) {
					float slope = dy / dx;
					float padY = pad / std::max(0.5f, std::abs(tx));
					for (int ix = minX; ix <= maxX; ix++) {
						float px = (float)ix - p0x;
						float yCenter = p0y + px * slope;
						int yStart = std::max(minY, (int)std::floor(yCenter - padY));
						int yEnd = std::min(maxY, (int)std::ceil(yCenter + padY));
						for (int iy = yStart; iy <= yEnd; iy++) {
							float py = (float)iy - p0y;
							float u = px * tx + py * ty;
							float v = px * nx + py * ny;
							if (std::abs(v) > pad || u < -pad || u > L + pad) continue;
							float erfTerm = lut.fastErf(u * invSqrt2Sigma) - lut.fastErf((u - L) * invSqrt2Sigma);
							float wPerp = lut.fastExpNeg(v * v * inv2Sigma2);
							float e = segEnergy * halfInvSafeLen * erfTerm * wPerp;
							int idx = iy * res + ix;
							accumR[idx] += e * r;
							accumG[idx] += e * g;
							accumB[idx] += e * b;
						}
					}
				} else {
					float invSlope = dx / dy;
					float padX = pad / std::max(0.5f, std::abs(ty));
					for (int iy = minY; iy <= maxY; iy++) {
						float py = (float)iy - p0y;
						float xCenter = p0x + py * invSlope;
						int xStart = std::max(minX, (int)std::floor(xCenter - padX));
						int xEnd = std::min(maxX, (int)std::ceil(xCenter + padX));
						int row = iy * res;
						for (int ix = xStart; ix <= xEnd; ix++) {
							float px = (float)ix - p0x;
							float u = px * tx + py * ty;
							float v = px * nx + py * ny;
							if (std::abs(v) > pad || u < -pad || u > L + pad) continue;
							float erfTerm = lut.fastErf(u * invSqrt2Sigma) - lut.fastErf((u - L) * invSqrt2Sigma);
							float wPerp = lut.fastExpNeg(v * v * inv2Sigma2);
							float e = segEnergy * halfInvSafeLen * erfTerm * wPerp;
							int idx = row + ix;
							accumR[idx] += e * r;
							accumG[idx] += e * g;
							accumB[idx] += e * b;
						}
					}
				}
			}
		}

		// 4. Dual-Kernel Separable Bloom (skip completely if bloom is ~0)
		bool bloomActive = (bloomNorm > 0.005f);
		if (bloomActive) {
			int r1 = (blurRes1 <= 128) ? 1 : 2;
			int r2 = (blurRes2 <= 64) ? 3 : 5;
			downsampleToFixed(tightR.data(), accumR.data(), res, blurRes1);
			downsampleToFixed(tightG.data(), accumG.data(), res, blurRes1);
			downsampleToFixed(tightB.data(), accumB.data(), res, blurRes1);

			gaussianBlur(tightR.data(), tightTmp.data(), colSum.data(), blurRes1, blurRes1, r1);
			gaussianBlur(tightG.data(), tightTmp.data(), colSum.data(), blurRes1, blurRes1, r1);
			gaussianBlur(tightB.data(), tightTmp.data(), colSum.data(), blurRes1, blurRes1, r1);

			downsample2x(scatterR.data(), tightR.data(), blurRes1, blurRes1);
			downsample2x(scatterG.data(), tightG.data(), blurRes1, blurRes1);
			downsample2x(scatterB.data(), tightB.data(), blurRes1, blurRes1);

			gaussianBlur(scatterR.data(), scatterTmp.data(), colSum.data(), blurRes2, blurRes2, r2);
			gaussianBlur(scatterG.data(), scatterTmp.data(), colSum.data(), blurRes2, blurRes2, r2);
			gaussianBlur(scatterB.data(), scatterTmp.data(), colSum.data(), blurRes2, blurRes2, r2);
		}

		// 5. Tone Mapping, Exponential Saturation & Overexposure Whitening
		float glow = bloomActive ? (1.75f * std::pow(bloomNorm, 1.5f)) : 0.0f;
		float scaleTight = (res > 1) ? ((float)(blurRes1 - 1) / (float)(res - 1)) : 0.0f;
		float scaleScatter = (res > 1) ? ((float)(blurRes2 - 1) / (float)(res - 1)) : 0.0f;
		float uOverexposure = 0.5f * beamNorm;

		for (int y = 0; y < res; y++) {
			float fyT = serqetClamp((float)y * scaleTight, 0.0f, (float)(blurRes1 - 1));
			int y0T = (int)fyT;
			int y1T = std::min(blurRes1 - 1, y0T + 1);
			float tyT = fyT - (float)y0T;
			float invTyT = 1.0f - tyT;
			int rowT0 = y0T * blurRes1;
			int rowT1 = y1T * blurRes1;

			float fyS = serqetClamp((float)y * scaleScatter, 0.0f, (float)(blurRes2 - 1));
			int y0S = (int)fyS;
			int y1S = std::min(blurRes2 - 1, y0S + 1);
			float tyS = fyS - (float)y0S;
			float invTyS = 1.0f - tyS;
			int rowS0 = y0S * blurRes2;
			int rowS1 = y1S * blurRes2;

			int row = y * res;

			for (int x = 0; x < res; x++) {
				int idx = row + x;
				float rLine = accumR[idx];
				float gLine = accumG[idx];
				float bLine = accumB[idx];

				float rBloom = 0.0f, gBloom = 0.0f, bBloom = 0.0f;
				if (bloomActive) {
					const BilinearXCoord& xt = tightXCoords[x];
					float invTxT = 1.0f - xt.tx;
					int iT00 = rowT0 + xt.x0, iT01 = rowT0 + xt.x1;
					int iT10 = rowT1 + xt.x0, iT11 = rowT1 + xt.x1;
					float rTight = invTyT * (invTxT * tightR[iT00] + xt.tx * tightR[iT01]) + tyT * (invTxT * tightR[iT10] + xt.tx * tightR[iT11]);
					float gTight = invTyT * (invTxT * tightG[iT00] + xt.tx * tightG[iT01]) + tyT * (invTxT * tightG[iT10] + xt.tx * tightG[iT11]);
					float bTight = invTyT * (invTxT * tightB[iT00] + xt.tx * tightB[iT01]) + tyT * (invTxT * tightB[iT10] + xt.tx * tightB[iT11]);

					const BilinearXCoord& xs = scatterXCoords[x];
					float invTxS = 1.0f - xs.tx;
					int iS00 = rowS0 + xs.x0, iS01 = rowS0 + xs.x1;
					int iS10 = rowS1 + xs.x0, iS11 = rowS1 + xs.x1;
					float rScatter = invTyS * (invTxS * scatterR[iS00] + xs.tx * scatterR[iS01]) + tyS * (invTxS * scatterR[iS10] + xs.tx * scatterR[iS11]);
					float gScatter = invTyS * (invTxS * scatterG[iS00] + xs.tx * scatterG[iS01]) + tyS * (invTxS * scatterG[iS10] + xs.tx * scatterG[iS11]);
					float bScatter = invTyS * (invTxS * scatterB[iS00] + xs.tx * scatterB[iS01]) + tyS * (invTxS * scatterB[iS10] + xs.tx * scatterB[iS11]);

					rBloom = glow * (0.75f * rTight + 0.60f * rScatter);
					gBloom = glow * (0.75f * gTight + 0.60f * gScatter);
					bBloom = glow * (0.75f * bTight + 0.60f * bScatter);
				}

				float rSum = rLine + rBloom;
				float gSum = gLine + gBloom;
				float bSum = bLine + bBloom;

				if (rSum + gSum + bSum <= 1e-4f) {
					backRgba[idx] = bgRgba[idx];
					continue;
				}

				float rTone = lut.fastTone(rSum);
				float gTone = lut.fastTone(gSum);
				float bTone = lut.fastTone(bSum);

				float s = std::max(rTone, std::max(gTone, bTone));
				float s2 = s * s;
				float whiteMix = serqetClamp(s2 * s2 * uOverexposure, 0.0f, 1.0f);

				float outR = rTone * (1.0f - whiteMix) + s * whiteMix;
				float outG = gTone * (1.0f - whiteMix) + s * whiteMix;
				float outB = bTone * (1.0f - whiteMix) + s * whiteMix;

				float vignette = vignetteTable[idx];
				float crtBgR = 0.005f * vignette;
				float crtBgG = 0.009f * vignette;
				float crtBgB = 0.006f * vignette;

				uint8_t pixR = (uint8_t)serqetClamp((outR + crtBgR) * 255.0f, 0.0f, 255.0f);
				uint8_t pixG = (uint8_t)serqetClamp((outG + crtBgG) * 255.0f, 0.0f, 255.0f);
				uint8_t pixB = (uint8_t)serqetClamp((outB + crtBgB) * 255.0f, 0.0f, 255.0f);

				backRgba[idx] = ((uint32_t)pixR) | (((uint32_t)pixG) << 8) | (((uint32_t)pixB) << 16) | 0xff000000u;
			}
		}

		// Publish double-buffered frame atomically to consumers
		{
			std::lock_guard<std::mutex> lock(publishMutex);
			publishedRgba.swap(backRgba);
			if (backRgba.size() != totalPx) {
				backRgba.assign(totalPx, 0xff0a1208u);
			}
			publishedRes = res;
			frameSeq++;
		}
	}

	bool copyLatestFrame(std::vector<uint32_t>& dst, int& outRes, uint64_t& lastSeq) {
		std::lock_guard<std::mutex> lock(publishMutex);
		if (publishedRes <= 0 || publishedRgba.empty() || frameSeq == lastSeq) {
			return false;
		}
		dst = publishedRgba;
		outRes = publishedRes;
		lastSeq = frameSeq;
		return true;
	}
};

struct SerqetSubscriberSpec {
	uint64_t id = 0;
	bool active = false;
	SerqetOutSource source = SERQET_SRC_MAIN;
	int squareRes = 720;
	int targetFps = 30;
};

struct SerqetFrameHub {
	std::atomic<bool> alive{true};
	std::atomic<bool> mainBgActive{false};
	std::atomic<bool> cueBgActive{false};

	SerqetRingBuffer mainBuffer;
	SerqetRingBuffer cueBuffer;
	SerqetCrtParams params;

	SerqetCrtEngine mainEngine;
	SerqetCrtEngine cueEngine;

	std::mutex subMutex;
	std::condition_variable subCv;
	std::vector<SerqetSubscriberSpec> subscribers;
	bool shuttingDown = false;
	std::thread bgThread;

	~SerqetFrameHub() {
		shutdown();
	}

	void shutdown() {
		alive.store(false, std::memory_order_release);
		{
			std::lock_guard<std::mutex> lock(subMutex);
			shuttingDown = true;
			subscribers.clear();
			mainBgActive.store(false, std::memory_order_relaxed);
			cueBgActive.store(false, std::memory_order_relaxed);
		}
		subCv.notify_all();
		if (bgThread.joinable()) {
			bgThread.join();
		}
	}

	void recomputeBgFlagsLocked() {
		bool needMain = false;
		bool needCue = false;
		for (size_t i = 0; i < subscribers.size(); i++) {
			if (!subscribers[i].active) continue;
			if (subscribers[i].source == SERQET_SRC_MAIN) needMain = true;
			else needCue = true;
		}
		mainBgActive.store(needMain, std::memory_order_relaxed);
		cueBgActive.store(needCue, std::memory_order_relaxed);
	}

	void upsertSubscriber(const SerqetSubscriberSpec& spec) {
		std::lock_guard<std::mutex> lock(subMutex);
		if (shuttingDown) return;
		bool found = false;
		for (size_t i = 0; i < subscribers.size(); i++) {
			if (subscribers[i].id == spec.id) {
				subscribers[i] = spec;
				found = true;
				break;
			}
		}
		if (!found) {
			subscribers.push_back(spec);
		}
		recomputeBgFlagsLocked();
		if (spec.active && !bgThread.joinable()) {
			bgThread = std::thread(&SerqetFrameHub::renderLoop, this);
		}
		subCv.notify_all();
	}

	void removeSubscriber(uint64_t id) {
		std::lock_guard<std::mutex> lock(subMutex);
		for (size_t i = 0; i < subscribers.size(); i++) {
			if (subscribers[i].id == id) {
				subscribers.erase(subscribers.begin() + i);
				break;
			}
		}
		recomputeBgFlagsLocked();
		subCv.notify_all();
	}

	bool isBackgroundActive(bool isMainOut) const {
		return isMainOut ? mainBgActive.load(std::memory_order_relaxed)
		                 : cueBgActive.load(std::memory_order_relaxed);
	}

	void renderLoop() {
		using clock = std::chrono::steady_clock;
		auto nextTick = clock::now();

		while (true) {
			bool needMain = false;
			bool needCue = false;
			int mainRes = 512;
			int cueRes = 512;
			int maxFps = 30;

			{
				std::unique_lock<std::mutex> lock(subMutex);
				subCv.wait(lock, [&]() {
					if (shuttingDown) return true;
					for (size_t i = 0; i < subscribers.size(); i++) {
						if (subscribers[i].active) return true;
					}
					return false;
				});
				if (shuttingDown) break;

				int maxMainReq = 0;
				int maxCueReq = 0;
				for (size_t i = 0; i < subscribers.size(); i++) {
					const SerqetSubscriberSpec& s = subscribers[i];
					if (!s.active) continue;
					if (s.targetFps > maxFps) maxFps = s.targetFps;
					if (s.source == SERQET_SRC_MAIN) {
						needMain = true;
						if (s.squareRes > maxMainReq) maxMainReq = s.squareRes;
					} else {
						needCue = true;
						if (s.squareRes > maxCueReq) maxCueReq = s.squareRes;
					}
				}
				if (maxMainReq > 0) mainRes = maxMainReq;
				if (maxCueReq > 0) cueRes = maxCueReq;
			}

			if (needMain) {
				mainEngine.renderFrame(mainBuffer, params, true, mainRes);
			}
			if (needCue) {
				cueEngine.renderFrame(cueBuffer, params, false, cueRes);
			}

			auto framePeriod = std::chrono::microseconds(1000000 / std::max(1, maxFps));
			nextTick += framePeriod;
			auto now = clock::now();
			if (nextTick < now - std::chrono::milliseconds(100)) {
				nextTick = now + framePeriod;
			}
			{
				std::unique_lock<std::mutex> lock(subMutex);
				if (shuttingDown) break;
				subCv.wait_until(lock, nextTick, [&]() { return shuttingDown; });
				if (shuttingDown) break;
			}
		}
	}
};

// Thread-safe registry mapping Rack Module::id -> weak_ptr<SerqetFrameHub>
struct SerqetHubRegistry {
	std::mutex mutex;
	std::unordered_map<int64_t, std::weak_ptr<SerqetFrameHub>> hubs;

	static SerqetHubRegistry& instance() {
		static SerqetHubRegistry reg;
		return reg;
	}

	void registerHub(int64_t moduleId, const std::shared_ptr<SerqetFrameHub>& hub) {
		if (moduleId < 0 || !hub) return;
		std::lock_guard<std::mutex> lock(mutex);
		hubs[moduleId] = hub;
	}

	void unregisterHub(int64_t moduleId, const SerqetFrameHub* hubPtr) {
		if (moduleId < 0) return;
		std::lock_guard<std::mutex> lock(mutex);
		auto it = hubs.find(moduleId);
		if (it != hubs.end()) {
			std::shared_ptr<SerqetFrameHub> locked = it->second.lock();
			if (!locked || locked.get() == hubPtr) {
				hubs.erase(it);
			}
		}
	}

	std::shared_ptr<SerqetFrameHub> lookup(int64_t moduleId) {
		if (moduleId < 0) return nullptr;
		std::lock_guard<std::mutex> lock(mutex);
		auto it = hubs.find(moduleId);
		if (it == hubs.end()) return nullptr;
		std::shared_ptr<SerqetFrameHub> locked = it->second.lock();
		if (!locked) {
			hubs.erase(it);
			return nullptr;
		}
		return locked;
	}
};

inline void serqetBlendPixelBGRA(uint32_t& dstPx, uint8_t gr, uint8_t gg, uint8_t gb, float alpha) {
	float a = serqetClamp(alpha, 0.0f, 1.0f);
	float invA = 1.0f - a;
	uint8_t db = (uint8_t)(dstPx & 0xffu);
	uint8_t dg = (uint8_t)((dstPx >> 8) & 0xffu);
	uint8_t dr = (uint8_t)((dstPx >> 16) & 0xffu);
	uint8_t outB = (uint8_t)serqetClamp((float)db * invA + (float)gb * a, 0.0f, 255.0f);
	uint8_t outG = (uint8_t)serqetClamp((float)dg * invA + (float)gg * a, 0.0f, 255.0f);
	uint8_t outR = (uint8_t)serqetClamp((float)dr * invA + (float)gr * a, 0.0f, 255.0f);
	dstPx = ((uint32_t)outB) | (((uint32_t)outG) << 8) | (((uint32_t)outR) << 16) | 0xff000000u;
}

// Packs square RGBA8 frame (srcSize x srcSize) into BGRA8 buffer (dstW x dstH),
// centering with opaque black pillarbox bars when dstW > srcSize.
inline void packSerqetFrameBGRA(const uint32_t* srcRgba, int srcSize,
                                int dstW, int dstH,
                                std::vector<uint8_t>& dstBgra,
                                bool includeGraticule = false,
                                float gratAlpha = 0.0f,
                                int gratColorIdx = 0) {
	if (!srcRgba || srcSize <= 0 || dstW <= 0 || dstH <= 0) return;

	const size_t totalBytes = (size_t)dstW * (size_t)dstH * 4;
	if (dstBgra.size() != totalBytes) {
		dstBgra.resize(totalBytes);
	}

	uint32_t* dst32 = reinterpret_cast<uint32_t*>(dstBgra.data());
	const int copyW = std::min(srcSize, dstW);
	const int copyH = std::min(srcSize, dstH);
	const int xOffset = std::max(0, (dstW - copyW) / 2);
	const int yOffset = std::max(0, (dstH - copyH) / 2);

	if (copyW < dstW || copyH < dstH) {
		std::fill(dst32, dst32 + (size_t)dstW * (size_t)dstH, 0xff000000u);
	}

	for (int y = 0; y < copyH; y++) {
		const uint32_t* srcRow = srcRgba + (size_t)y * (size_t)srcSize;
		uint32_t* dstRow = dst32 + (size_t)(y + yOffset) * (size_t)dstW + (size_t)xOffset;
		for (int x = 0; x < copyW; x++) {
			uint32_t px = srcRow[x];
			uint32_t r = px & 0xffu;
			uint32_t g = (px >> 8) & 0xffu;
			uint32_t b = (px >> 16) & 0xffu;
			dstRow[x] = b | (g << 8) | (r << 16) | 0xff000000u;
		}
	}

	if (includeGraticule && gratAlpha > 0.005f) {
		float rBase = 0.00f, gBase = 0.93f, bBase = 0.40f;
		switch (gratColorIdx) {
			case 1: rBase = 1.00f; gBase = 0.72f; bBase = 0.15f; break; // Amber
			case 2: rBase = 0.22f; gBase = 0.60f; bBase = 1.00f; break; // Navy
			case 3: rBase = 1.00f; gBase = 0.22f; bBase = 0.22f; break; // Red
			case 4: rBase = 0.95f; gBase = 0.95f; bBase = 0.95f; break; // White
			default: rBase = 0.00f; gBase = 0.93f; bBase = 0.40f; break; // Green
		}
		uint8_t gr = (uint8_t)(rBase * 255.0f);
		uint8_t gg = (uint8_t)(gBase * 255.0f);
		uint8_t gb = (uint8_t)(bBase * 255.0f);

		const int cx = copyW / 2;
		const int cy = copyH / 2;
		const float gridA = 0.22f * gratAlpha;
		const float crossA = 0.48f * gratAlpha;
		const float tickA = 0.66f * gratAlpha;

		auto blendAt = [&](int lx, int ly, float a) {
			if (lx < 0 || lx >= copyW || ly < 0 || ly >= copyH) return;
			serqetBlendPixelBGRA(dst32[(size_t)(ly + yOffset) * (size_t)dstW + (size_t)(lx + xOffset)], gr, gg, gb, a);
		};

		for (int i = 1; i < 4; i++) {
			int offX = (int)std::round((float)cx * (i / 4.0f));
			int offY = (int)std::round((float)cy * (i / 4.0f));
			for (int ly = 0; ly < copyH; ly++) {
				blendAt(cx - offX, ly, gridA);
				blendAt(cx + offX, ly, gridA);
			}
			for (int lx = 0; lx < copyW; lx++) {
				blendAt(lx, cy - offY, gridA);
				blendAt(lx, cy + offY, gridA);
			}
		}

		for (int ly = 0; ly < copyH; ly++) blendAt(cx, ly, crossA);
		for (int lx = 0; lx < copyW; lx++) blendAt(lx, cy, crossA);

		int tickHalf = std::max(2, copyW / 128);
		for (int i = 1; i <= 8; i++) {
			int dx = (int)std::round((float)cx * (i / 8.0f));
			int dy = (int)std::round((float)cy * (i / 8.0f));
			for (int t = -tickHalf; t <= tickHalf; t++) {
				if (t == 0) continue;
				blendAt(cx - dx, cy + t, tickA);
				blendAt(cx + dx, cy + t, tickA);
				blendAt(cx + t, cy - dy, tickA);
				blendAt(cx + t, cy + dy, tickA);
			}
		}
	}
}

#endif // !METAMODULE
