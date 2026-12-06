#if !defined(METAMODULE) && defined(__APPLE__)

#import <Foundation/Foundation.h>
#import <Metal/Metal.h>
#import <objc/runtime.h>
#include "SerqetVideoTransport.hpp"

// ─────────────────────────────────────────────────────────────────────
//  SerqetSyphonBridge.mm
//  macOS Syphon Metal server bridge for SerqetOut (ARC enabled).
//  Dynamically loads Syphon.framework at runtime so plugin.dylib loads
//  cleanly on any macOS machine even if Syphon.framework is absent.
// ─────────────────────────────────────────────────────────────────────

@protocol GarmireSyphonMetalServerProto <NSObject>
- (instancetype)initWithName:(NSString*)serverName device:(id<MTLDevice>)theDevice options:(NSDictionary*)options;
- (void)publishFrameTexture:(id<MTLTexture>)textureToPublish
            onCommandBuffer:(id<MTLCommandBuffer>)commandBuffer
                imageRegion:(NSRect)region
                    flipped:(BOOL)isFlipped;
- (void)stop;
@property (readonly) BOOL hasClients;
@end

static Class loadSyphonMetalServerClass(const std::string& pluginDir, std::string& outError) {
	Class existing = NSClassFromString(@"SyphonMetalServer");
	if (existing) return existing;

	@autoreleasepool {
		NSMutableArray<NSString*>* candidates = [NSMutableArray array];
		if (!pluginDir.empty()) {
			NSString* pDir = [NSString stringWithUTF8String:pluginDir.c_str()];
			if (pDir) {
				[candidates addObject:[pDir stringByAppendingPathComponent:@"dep/Syphon.framework"]];
				[candidates addObject:[pDir stringByAppendingPathComponent:@"Syphon.framework"]];
			}
		}
		[candidates addObject:@"/Library/Frameworks/Syphon.framework"];
		[candidates addObject:[@"~/Library/Frameworks/Syphon.framework" stringByExpandingTildeInPath]];

		for (NSString* path in candidates) {
			if (![[NSFileManager defaultManager] fileExistsAtPath:path]) {
				continue;
			}
			NSBundle* bundle = [NSBundle bundleWithPath:path];
			NSError* err = nil;
			if (bundle && [bundle loadAndReturnError:&err]) {
				Class cls = NSClassFromString(@"SyphonMetalServer");
				if (cls) return cls;
			}
		}
	}

	outError = "Syphon.framework not found (install in /Library/Frameworks or plugin dep/)";
	return Nil;
}

struct SerqetSyphonTransport : SerqetVideoTransport {
	std::string pluginDir;
	Class syphonClass = Nil;
	id<MTLDevice> device = nil;
	id<MTLCommandQueue> commandQueue = nil;
	id<MTLTexture> texture = nil;
	id server = nil;

	std::string currentName;
	int currentWidth = 0;
	int currentHeight = 0;
	bool active = false;
	std::string lastError;

	explicit SerqetSyphonTransport(const std::string& pDir) : pluginDir(pDir) {
		syphonClass = loadSyphonMetalServerClass(pluginDir, lastError);
	}

	~SerqetSyphonTransport() override {
		stop();
	}

	const char* protocolName() const override {
		return "Syphon";
	}

	bool isAvailable() const override {
		if (syphonClass == Nil) return false;
		if (@available(macOS 10.11, *)) {
			return true;
		}
		return false;
	}

	std::string statusMessage() const override {
		if (!lastError.empty()) return lastError;
		if (syphonClass == Nil) return "Syphon.framework not installed";
		if (active) return "Syphon Metal active";
		return "Syphon Metal ready";
	}

	bool ensureTexture(int width, int height) {
		if (@available(macOS 10.11, *)) {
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
				desc.storageMode = [device hasUnifiedMemory] ? MTLStorageModeShared : MTLStorageModeManaged;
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
		if (syphonClass == Nil) {
			syphonClass = loadSyphonMetalServerClass(pluginDir, lastError);
			if (syphonClass == Nil) return false;
		}

		if (@available(macOS 10.11, *)) {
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
						[(id<GarmireSyphonMetalServerProto>)server stop];
						server = nil;
					}
					NSString* nsName = [NSString stringWithUTF8String:safeName.c_str()];
					id allocated = [syphonClass alloc];
					server = [(id<GarmireSyphonMetalServerProto>)allocated initWithName:nsName device:device options:nil];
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
			lastError = "Syphon Metal requires macOS 10.11 or newer";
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

		if (@available(macOS 10.11, *)) {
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
				[(id<GarmireSyphonMetalServerProto>)server publishFrameTexture:texture
				                                               onCommandBuffer:cmdBuf
				                                                   imageRegion:imgRect
				                                                       flipped:NO];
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
				[(id<GarmireSyphonMetalServerProto>)server stop];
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

std::unique_ptr<SerqetVideoTransport> createSerqetVideoTransport(const std::string& pluginDir) {
	return std::unique_ptr<SerqetVideoTransport>(new SerqetSyphonTransport(pluginDir));
}

#endif // !METAMODULE && __APPLE__
