#if !defined(METAMODULE) && defined(_WIN32)

#include "SerqetVideoTransport.hpp"
#include "SpoutDX.h"
#include <algorithm>
#include <cstring>

// ─────────────────────────────────────────────────────────────────────
//  SerqetSpoutTransport.cpp
//  Windows DirectX 11 Spout2 sender backend for SerqetOut.
//  All calls (start, sendFrameBGRA, stop) are executed exclusively on
//  SerqetOut's dedicated sender worker thread.
// ─────────────────────────────────────────────────────────────────────

struct SerqetSpoutTransport : SerqetVideoTransport {
	spoutDX sender;
	bool deviceOpen = false;
	bool active = false;
	std::string currentName;
	int currentWidth = 0;
	int currentHeight = 0;
	std::string lastError;

	~SerqetSpoutTransport() override {
		stop();
	}

	const char* protocolName() const override {
		return "Spout";
	}

	bool isAvailable() const override {
		return true;
	}

	std::string statusMessage() const override {
		if (!lastError.empty()) return lastError;
		if (active) return "Spout DX11 active";
		return "Spout DX11 ready";
	}

	bool start(const std::string& senderName, int width, int height) override {
		if (width <= 0 || height <= 0) {
			lastError = "Invalid frame dimensions";
			return false;
		}

		if (active && currentName == senderName && currentWidth == width && currentHeight == height) {
			return true;
		}

		// If sender name changed while active, release old name first so SpoutDX doesn't auto-suffix "_1"
		if (active && currentName != senderName) {
			sender.ReleaseSender();
			active = false;
		}

		if (!deviceOpen) {
			sender.OpenDirectX11();
			if (!sender.GetDX11Device() || !sender.GetDX11Context()) {
				lastError = "Failed to initialize DirectX 11 device for Spout";
				return false;
			}
			deviceOpen = true;
		}

		sender.SetSenderFormat(DXGI_FORMAT_B8G8R8A8_UNORM);
		if (!active) {
			std::string safeName = senderName.empty() ? "SERQET Main" : senderName;
			if (safeName.size() > 250) safeName.resize(250);
			sender.SetSenderName(safeName.c_str());
		}

		currentName = senderName;
		currentWidth = width;
		currentHeight = height;
		active = true;
		lastError.clear();
		return true;
	}

	bool sendFrameBGRA(const uint8_t* bgraPixels, int width, int height) override {
		if (!bgraPixels || width <= 0 || height <= 0) return false;

		if (!active || currentWidth != width || currentHeight != height) {
			if (!start(currentName.empty() ? "SERQET Main" : currentName, width, height)) {
				return false;
			}
		}

		// SpoutDX::SendImage handles texture creation/resize and DX11 shared texture upload
		if (!sender.SendImage(const_cast<unsigned char*>(bgraPixels), (unsigned int)width, (unsigned int)height)) {
			lastError = "SpoutDX::SendImage failed";
			return false;
		}
		lastError.clear();
		return true;
	}

	void stop() override {
		if (active || sender.IsInitialized()) {
			sender.ReleaseSender();
		}
		if (deviceOpen) {
			sender.CloseDirectX11();
			deviceOpen = false;
		}
		active = false;
		currentWidth = 0;
		currentHeight = 0;
	}
};

std::unique_ptr<SerqetVideoTransport> createSerqetVideoTransport(const std::string&) {
	return std::unique_ptr<SerqetVideoTransport>(new SerqetSpoutTransport());
}

#endif // !METAMODULE && _WIN32
