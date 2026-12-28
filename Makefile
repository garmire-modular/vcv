# Set RACK_DIR to the Rack SDK path
RACK_DIR ?= G:/dupe/work/rack/Rack-SDK

# Add source files
SOURCES += src/plugin.cpp
SOURCES += src/Chromance.cpp
SOURCES += src/Ants.cpp
SOURCES += src/HsvRgb.cpp
SOURCES += src/OklchRgb.cpp
SOURCES += src/Rgb.cpp
SOURCES += src/Instability.cpp
SOURCES += src/Scale.cpp
SOURCES += src/Position.cpp
SOURCES += src/Rotate.cpp
SOURCES += src/Spin.cpp
SOURCES += src/Fold.cpp
SOURCES += src/Stretch.cpp
SOURCES += src/Shear.cpp
SOURCES += src/Smooth.cpp
SOURCES += src/Wiggle.cpp
SOURCES += src/Crest.cpp
SOURCES += src/Quake.cpp
SOURCES += src/Steps.cpp
SOURCES += src/Copycat.cpp
SOURCES += src/Petals.cpp
SOURCES += src/Knots.cpp
SOURCES += src/Vortex.cpp
SOURCES += src/Trough.cpp
SOURCES += src/Switch.cpp
SOURCES += src/Route.cpp
SOURCES += src/SumMult.cpp
SOURCES += src/SwitchXL.cpp
SOURCES += src/RouteXL.cpp
SOURCES += src/SumMixXL.cpp
SOURCES += src/Andxy.cpp
SOURCES += src/Orxy.cpp
SOURCES += src/Xorxy.cpp
SOURCES += src/ChopXL.cpp
SOURCES += src/Rescale.cpp
SOURCES += src/Bleed.cpp
SOURCES += src/Lisa.cpp
SOURCES += src/Daisy.cpp
SOURCES += src/Polly.cpp
SOURCES += src/Circe.cpp
SOURCES += src/Maude.cpp
SOURCES += src/Eunice.cpp
SOURCES += src/SteppedSlew.cpp
SOURCES += src/BitModules.cpp
SOURCES += src/RgbIVca.cpp
SOURCES += src/Matrix3x3.cpp
SOURCES += src/Ampara.cpp
SOURCES += src/Georgia.cpp
SOURCES += src/Panopia.cpp
SOURCES += src/Panopticon.cpp
SOURCES += src/Crissy.cpp
SOURCES += src/Ziggy.cpp
SOURCES += src/Annette.cpp
SOURCES += src/Eris.cpp
SOURCES += src/Aion.cpp
SOURCES += src/Aionidion.cpp
SOURCES += src/Aiona.cpp
SOURCES += src/Beatrice.cpp
SOURCES += src/Reverie.cpp
SOURCES += src/Octavia.cpp
SOURCES += src/Randi.cpp
SOURCES += src/Grainne.cpp
SOURCES += src/Lain.cpp
SOURCES += src/Salus.cpp
SOURCES += src/Serqet.cpp
SOURCES += src/SerqetOut.cpp
SOURCES += src/Joy.cpp
SOURCES += src/Hecate.cpp
SOURCES += src/Silvia.cpp
SOURCES += src/Ilda.cpp
SOURCES += src/Ildacord.cpp
SOURCES += src/Tripotica.cpp
SOURCES += src/SwapXL.cpp
SOURCES += src/Nephele.cpp
SOURCES += src/PanopticonXL.cpp
SOURCES += src/Selene.cpp

# Platform-specific desktop video transport sources (tab-indented so MetaModule CMake does not scrape them)
include $(RACK_DIR)/arch.mk
ifdef ARCH_WIN
	SOURCES += src/SerqetSpoutTransport.cpp
	SOURCES += dep/spout/SpoutCopy.cpp dep/spout/SpoutDirectX.cpp dep/spout/SpoutDX.cpp dep/spout/SpoutFrameCount.cpp dep/spout/SpoutSenderNames.cpp dep/spout/SpoutSharedMemory.cpp dep/spout/SpoutUtils.cpp
	FLAGS += -Idep/spout
endif
ifdef ARCH_MAC
	SOURCES += src/SerqetSyphonBridge.mm
	SOURCES += dep/syphon/SyphonMetalServer.m dep/syphon/SyphonServerRendererMetal.m dep/syphon/SyphonServerBase.m dep/syphon/SyphonServerConnectionManager.m dep/syphon/SyphonPrivate.m dep/syphon/SyphonMessaging.m dep/syphon/SyphonMessageReceiver.m dep/syphon/SyphonMessageSender.m dep/syphon/SyphonMessageQueue.m dep/syphon/SyphonCFMessageReceiver.m dep/syphon/SyphonCFMessageSender.m dep/syphon/SyphonDispatch.c
	FLAGS += -Idep/syphon
endif

# Add distributable files
DISTRIBUTABLES += res
DISTRIBUTABLES += plugin.json

RACK_USER_DIR ?= C:/Users/Pat/AppData/Local/Rack2/plugins-win-x64/Garmire
RACK_PLUGINS_DIR ?= C:/Users/Pat/AppData/Local/Rack2/plugins-win-x64

# Include the Rack SDK build system
include $(RACK_DIR)/plugin.mk

# Link OpenGL for real-time CRT oscilloscope rendering & platform video sharing
ifdef ARCH_WIN
	LDFLAGS += -lopengl32 -ld3d11 -ldxgi -lshlwapi -ladvapi32 -lshell32 -lversion
build/dep/spout/%.cpp.o: CXXFLAGS += -w
endif
ifdef ARCH_LIN
	LDFLAGS += -lGL
endif
ifdef ARCH_MAC
	LDFLAGS += -framework OpenGL -framework Foundation -framework Metal -framework IOSurface -framework AppKit -framework Cocoa -framework CoreVideo
build/dep/syphon/%.m.o: CFLAGS += -fobjc-arc -mmacosx-version-min=10.13 -include dep/syphon/Syphon_Prefix.pch -w
build/dep/syphon/%.c.o: CFLAGS += -mmacosx-version-min=10.13 -w
build/src/SerqetSyphonBridge.mm.o: CXXFLAGS += -fobjc-arc -mmacosx-version-min=10.13 -include dep/syphon/Syphon_Prefix.pch
endif

check-compliance:
	@python scratch/verify_compliance.py

install: dist
	@mkdir -p "$(RACK_USER_DIR)"
	@cp -r res "$(RACK_USER_DIR)/" 2>/dev/null || true
	@cp plugin.json "$(RACK_USER_DIR)/" 2>/dev/null || true
	@cp plugin.dll "$(RACK_USER_DIR)/" 2>/dev/null || echo "[!] Notice: VCV Rack is currently running and locking plugin.dll. Please close VCV Rack to complete copying plugin.dll."
	@cp dist/*.vcvplugin "$(RACK_PLUGINS_DIR)/" 2>/dev/null || true
	@echo "Plugin install process finished for $(RACK_USER_DIR) and $(RACK_PLUGINS_DIR)"
