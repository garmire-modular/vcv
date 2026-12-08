#if !defined(METAMODULE) && defined(__APPLE__)

#import <Foundation/Foundation.h>
#import <Metal/Metal.h>
#import "SyphonMetalServer.h"
#include "SerqetVideoTransport.hpp"

// ─────────────────────────────────────────────────────────────────────
//  SerqetSyphonBridge.mm
//  Self-contained macOS Syphon Metal server bridge for SerqetOut.
//  Compiles Syphon Metal server directly into plugin.dylib (no external
//  Syphon.framework installation required).
// ─────────────────────────────────────────────────────────────────────

struct SerqetSyphonTransport : SerqetVideoTransport {
	id<MTLDevice> device = nil;
	id<MTLCommandQueue> commandQueue = nil;
	id<MTLTexture> texture = nil;
	SyphonMetalServer* server = nil;

	std::string currentName;
	int currentWidth = 0;
	int currentHeight = 0;
	bool active = false;
	std::string lastError;

	~SerqetSyphonTransport() override {
		stop();
	}

	const char* protocolName() const override {
		return "Syphon";
	}

	bool isAvailable() const override {
		if (@available(macOS 10.12, *)) {
			return true;
		}
		return false;
	}

	std::string statusMessage() const override {
		if (!lastError.empty()) return lastError;
		if (!isAvailable()) return "Syphon Metal requires macOS 10.12 or newer";
		if (active) return "Syphon Metal active";
		return "Syphon Metal ready";
	}

	bool ensureTexture(int width, int height) {
		if (@available(macOS 10.12, *)) {
			if (texture && currentWidth == width && currentHeight == height) {
				return true;
			}
			texture = nil;
			MTLTextureDescriptor* desc = [MTLTextureDescriptor texture2DDescriptorWithPixelFormat:MTLPixelFormatBGRA8Unorm
			                                                                                width:(NSUInteger)width
			                                                                               height:(NSUInteger)height
			                                                                            mipmapped:NO];
			desc.usage = MTLTextureUsageShaderRead;
			if (@available(macOS 10.15, *)) {
				// On macOS, MTLStorageModeShared for 2D textures is only valid on Apple Silicon GPUs;
				// Intel integrated GPUs report hasUnifiedMemory == YES but still require Managed textures.
				desc.storageMode = [device supportsFamily:MTLGPUFamilyApple1]
					? MTLStorageModeShared
					: MTLStorageModeManaged;
			} else {
				desc.storageMode = MTLStorageModeManaged;
			}
			texture = [device newTextureWithDescriptor:desc];
			if (!texture) {
				lastError = "Failed to allocate Metal texture";
				return false;
			}
			currentWidth = width;
			currentHeight = height;
			return true;
		}
		return false;
	}

	bool start(const std::string& senderName, int width, int height) override {
		if (width <= 0 || height <= 0) {
			lastError = "Invalid frame dimensions";
			return false;
		}

		if (@available(macOS 10.12, *)) {
			@autoreleasepool {
				if (!device) {
					device = MTLCreateSystemDefaultDevice();
					if (!device) {
						lastError = "Metal device unavailable";
						return false;
					}
					commandQueue = [device newCommandQueue];
					if (!commandQueue) {
						lastError = "Failed to create Metal command queue";
						device = nil;
						return false;
					}
				}

				std::string safeName = senderName.empty() ? "SERQET Main" : senderName;
				if (!server || currentName != safeName) {
					if (server) {
						[server stop];
						server = nil;
					}
					NSString* nsName = [NSString stringWithUTF8String:safeName.c_str()];
					server = [[SyphonMetalServer alloc] initWithName:nsName device:device options:nil];
					if (!server) {
						lastError = "Failed to initialize SyphonMetalServer";
						return false;
					}
					currentName = safeName;
				}

				if (!ensureTexture(width, height)) {
					return false;
				}

				active = true;
				lastError.clear();
				return true;
			}
		} else {
			lastError = "Syphon Metal requires macOS 10.12 or newer";
			return false;
		}
	}

	bool sendFrameBGRA(const uint8_t* bgraPixels, int width, int height) override {
		if (!bgraPixels || width <= 0 || height <= 0) return false;
		if (!active || currentWidth != width || currentHeight != height || !server || !texture) {
			if (!start(currentName.empty() ? "SERQET Main" : currentName, width, height)) {
				return false;
			}
		}

		if (@available(macOS 10.12, *)) {
			@autoreleasepool {
				MTLRegion region = MTLRegionMake2D(0, 0, (NSUInteger)width, (NSUInteger)height);
				[texture replaceRegion:region
				           mipmapLevel:0
				             withBytes:bgraPixels
				           bytesPerRow:(NSUInteger)(width * 4)];

				id<MTLCommandBuffer> cmdBuf = [commandQueue commandBuffer];
				if (!cmdBuf) {
					lastError = "Failed to allocate Metal command buffer";
					return false;
				}

				NSRect imgRect = NSMakeRect(0, 0, (CGFloat)width, (CGFloat)height);
				// Top-down Metal textures have flipped (top-left) origin relative to
				// Syphon's OpenGL bottom-left IOSurface convention; pass flipped:YES so
				// SyphonServerRendererMetal flips vertically into the shared IOSurface.
				[server publishFrameTexture:texture
				            onCommandBuffer:cmdBuf
				                imageRegion:imgRect
				                    flipped:YES];
				[cmdBuf commit];
				lastError.clear();
				return true;
			}
		}
		return false;
	}

	void stop() override {
		@autoreleasepool {
			if (server) {
				[server stop];
				server = nil;
			}
			texture = nil;
			commandQueue = nil;
			device = nil;
		}
		active = false;
		currentWidth = 0;
		currentHeight = 0;
	}
};

std::unique_ptr<SerqetVideoTransport> createSerqetVideoTransport(const std::string&) {
	return std::unique_ptr<SerqetVideoTransport>(new SerqetSyphonTransport());
}

#endif // !METAMODULE && __APPLE__
