#pragma once

#include <cstdint>
#include <memory>
#include <string>

// ─────────────────────────────────────────────────────────────────────
//  SerqetVideoTransport.hpp
//  Platform-agnostic GPU texture sharing interface for SerqetOut.
//  - Windows: Spout2 DirectX 11 (SerqetSpoutTransport.cpp)
//  - macOS:   Syphon Metal (SerqetSyphonBridge.mm)
//  - Other:   Graceful unavailable stub
// ─────────────────────────────────────────────────────────────────────

struct SerqetVideoTransport {
	virtual ~SerqetVideoTransport() = default;

	virtual const char* protocolName() const = 0;
	virtual bool isAvailable() const = 0;
	virtual std::string statusMessage() const = 0;

	virtual bool start(const std::string& senderName, int width, int height) = 0;
	virtual bool sendFrameBGRA(const uint8_t* bgraPixels, int width, int height) = 0;
	virtual void stop() = 0;
};

#if !defined(METAMODULE) && (defined(_WIN32) || defined(__APPLE__))
std::unique_ptr<SerqetVideoTransport> createSerqetVideoTransport(const std::string& pluginDir);
#else
struct SerqetStubTransport : SerqetVideoTransport {
	const char* protocolName() const override { return "None"; }
	bool isAvailable() const override { return false; }
	std::string statusMessage() const override {
		return "Local GPU video sharing requires Windows (Spout) or macOS (Syphon)";
	}
	bool start(const std::string&, int, int) override { return false; }
	bool sendFrameBGRA(const uint8_t*, int, int) override { return false; }
	void stop() override {}
};

inline std::unique_ptr<SerqetVideoTransport> createSerqetVideoTransport(const std::string&) {
	return std::unique_ptr<SerqetVideoTransport>(new SerqetStubTransport());
}
#endif
