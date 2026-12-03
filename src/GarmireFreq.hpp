#pragma once

#include <algorithm>
#include <cctype>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <string>

namespace garmire {
namespace freq {

constexpr int RANGE_VERY_SLOW = 0; // 600.00 s down to 0.10 s (default 5.00 s at 0.5)
constexpr int RANGE_LFO = 1;       // 0.01 Hz to 200.00 Hz (default 60.00 Hz at 0.5)
constexpr int RANGE_VCO = 2;       // 150.00 Hz to 2000.00 Hz (default 523.25 Hz at 0.5)

// Exact double-precision calibration exponents so coarse = 0.5, fine = 0 gives:
//   RANGE_VERY_SLOW -> 5.00 s
//   RANGE_LFO       -> 60.00 Hz
//   RANGE_VCO       -> 523.25 Hz
constexpr double EXP_VERY_SLOW = 0.8616649321067765;
constexpr double EXP_LFO       = 1.7371339268238719;
constexpr double EXP_VCO       = 1.0518376826728912;

inline float clampf(float v, float lo, float hi) {
	return (v < lo) ? lo : (v > hi) ? hi : v;
}

inline double clampd(double v, double lo, double hi) {
	return (v < lo) ? lo : (v > hi) ? hi : v;
}

inline float fineMultiplier(float fine) {
	return 1.0f + clampf(fine, -1.0f, 1.0f) * 0.10f;
}

inline double computeCoarseHzOrPeriod(int rangeMode, float coarse) {
	double c = clampd((double)coarse, 0.0, 1.0);
	if (rangeMode == RANGE_VERY_SLOW) {
		// Returns period T in seconds [600.0 .. 0.1]
		double u = std::pow(c, EXP_VERY_SLOW);
		return 600.0 * std::pow(0.1 / 600.0, u);
	} else if (rangeMode == RANGE_LFO) {
		// Returns frequency in Hz [0.01 .. 200.0]
		double u = std::pow(c, EXP_LFO);
		return 0.01 + 199.99 * u;
	} else {
		// RANGE_VCO: returns frequency in Hz [150.0 .. 2000.0]
		double u = std::pow(c, EXP_VCO);
		return 150.0 * std::pow(2000.0 / 150.0, u);
	}
}

inline float calculateDisplayValue(int rangeMode, float coarse, float fine) {
	double base = computeCoarseHzOrPeriod(rangeMode, coarse);
	double fineMult = (double)fineMultiplier(fine);
	if (rangeMode == RANGE_VERY_SLOW) {
		double period = clampd(base / fineMult, 0.05, 1000.0);
		return (float)period;
	} else if (rangeMode == RANGE_LFO) {
		return (float)clampd(base * fineMult, 0.005, 250.0);
	} else {
		return (float)clampd(base * fineMult, 100.0, 2500.0);
	}
}

inline float calculateBaseFrequency(int rangeMode, float coarse, float fine) {
	float disp = calculateDisplayValue(rangeMode, coarse, fine);
	if (rangeMode == RANGE_VERY_SLOW) {
		return (disp > 1e-6f) ? (1.0f / disp) : 1.0f / 600.0f;
	}
	return disp;
}

inline float inverseCoarseFromTarget(int rangeMode, float rawVal, bool isPeriod, float fine) {
	double fineMult = (double)fineMultiplier(fine);
	if (fineMult < 1e-4) fineMult = 1e-4;

	if (rangeMode == RANGE_VERY_SLOW) {
		double targetPeriod = isPeriod ? (double)rawVal : ((rawVal > 1e-6f) ? (1.0 / (double)rawVal) : 600.0);
		double tCoarse = clampd(targetPeriod * fineMult, 0.1, 600.0);
		double u = clampd(std::log(tCoarse / 600.0) / std::log(0.1 / 600.0), 0.0, 1.0);
		return (float)clampd(std::pow(u, 1.0 / EXP_VERY_SLOW), 0.0, 1.0);
	} else if (rangeMode == RANGE_LFO) {
		double targetHz = !isPeriod ? (double)rawVal : ((rawVal > 1e-6f) ? (1.0 / (double)rawVal) : 0.01);
		double fCoarse = clampd(targetHz / fineMult, 0.01, 200.0);
		double u = clampd((fCoarse - 0.01) / 199.99, 0.0, 1.0);
		return (float)clampd(std::pow(u, 1.0 / EXP_LFO), 0.0, 1.0);
	} else {
		double targetHz = !isPeriod ? (double)rawVal : ((rawVal > 1e-6f) ? (1.0 / (double)rawVal) : 150.0);
		double fCoarse = clampd(targetHz / fineMult, 150.0, 2000.0);
		double u = clampd(std::log(fCoarse / 150.0) / std::log(2000.0 / 150.0), 0.0, 1.0);
		return (float)clampd(std::pow(u, 1.0 / EXP_VCO), 0.0, 1.0);
	}
}

inline bool parseTypedFrequencyString(const std::string& s, int rangeMode, float& outVal, bool& outIsPeriod) {
	std::string str = s;
	while (!str.empty() && std::isspace((unsigned char)str.front())) str.erase(str.begin());
	while (!str.empty() && std::isspace((unsigned char)str.back())) str.pop_back();
	if (str.empty()) return false;

	std::string lowerStr = str;
	for (char& c : lowerStr) {
		c = (char)std::tolower((unsigned char)c);
	}

	enum UnitType { UNIT_DEFAULT, UNIT_HZ, UNIT_KHZ, UNIT_MHZ, UNIT_SEC, UNIT_MS, UNIT_MIN };
	UnitType unitType = UNIT_DEFAULT;

	auto endsWith = [&](const std::string& suffix) {
		return lowerStr.size() >= suffix.size() &&
		       lowerStr.compare(lowerStr.size() - suffix.size(), suffix.size(), suffix) == 0;
	};

	if (endsWith("seconds")) { unitType = UNIT_SEC; str.resize(str.size() - 7); }
	else if (endsWith("second")) { unitType = UNIT_SEC; str.resize(str.size() - 6); }
	else if (endsWith("secs")) { unitType = UNIT_SEC; str.resize(str.size() - 4); }
	else if (endsWith("sec")) { unitType = UNIT_SEC; str.resize(str.size() - 3); }
	else if (endsWith("minutes")) { unitType = UNIT_MIN; str.resize(str.size() - 7); }
	else if (endsWith("minute")) { unitType = UNIT_MIN; str.resize(str.size() - 6); }
	else if (endsWith("mins")) { unitType = UNIT_MIN; str.resize(str.size() - 4); }
	else if (endsWith("min")) { unitType = UNIT_MIN; str.resize(str.size() - 3); }
	else if (endsWith("msec")) { unitType = UNIT_MS; str.resize(str.size() - 4); }
	else if (endsWith("khz")) { unitType = UNIT_KHZ; str.resize(str.size() - 3); }
	else if (endsWith("mhz")) { unitType = UNIT_MHZ; str.resize(str.size() - 3); }
	else if (endsWith("hz")) { unitType = UNIT_HZ; str.resize(str.size() - 2); }
	else if (endsWith("ms")) { unitType = UNIT_MS; str.resize(str.size() - 2); }
	else if (endsWith("s")) { unitType = UNIT_SEC; str.pop_back(); }
	else if (endsWith("m")) { unitType = UNIT_MIN; str.pop_back(); }
	else if (endsWith("k")) { unitType = UNIT_KHZ; str.pop_back(); }

	while (!str.empty() && std::isspace((unsigned char)str.back())) str.pop_back();
	if (str.empty()) return false;

	char* endPtr = nullptr;
	float rawVal = std::strtof(str.c_str(), &endPtr);
	if (endPtr == str.c_str() || !std::isfinite(rawVal) || rawVal <= 0.0f) return false;

	switch (unitType) {
		case UNIT_SEC:
			outIsPeriod = true;
			outVal = rawVal;
			break;
		case UNIT_MS:
			outIsPeriod = true;
			outVal = rawVal * 0.001f;
			break;
		case UNIT_MIN:
			outIsPeriod = true;
			outVal = rawVal * 60.0f;
			break;
		case UNIT_HZ:
			outIsPeriod = false;
			outVal = rawVal;
			break;
		case UNIT_KHZ:
			outIsPeriod = false;
			outVal = rawVal * 1000.0f;
			break;
		case UNIT_MHZ:
			outIsPeriod = false;
			outVal = rawVal * 1000000.0f;
			break;
		case UNIT_DEFAULT:
		default:
			outIsPeriod = (rangeMode == RANGE_VERY_SLOW);
			outVal = rawVal;
			break;
	}
	return true;
}

inline std::string formatDisplayValue(int /*rangeMode*/, float val) {
	char buf[32];
	std::snprintf(buf, sizeof(buf), "%.2f", val);
	return std::string(buf);
}

inline float applySyncWithFine(float syncPeriod, float fineParam) {
	if (syncPeriod <= 1e-6f) return 1.0f;
	float fineFactor = fineMultiplier(fineParam);
	return std::max(0.0001f, (1.0f / syncPeriod) * fineFactor);
}

inline bool shouldHardResetOnSync(float fineParam) {
	return std::abs(fineParam) < 1e-4f;
}

#ifdef GARMIRE_HAVE_RACK
template <typename ModuleT, int FINE_PARAM_ID>
struct StandardFreqParamQuantity : rack::engine::ParamQuantity {
	ModuleT* getTypedModule() {
		return dynamic_cast<ModuleT*>(this->module);
	}

	float getDisplayValue() override {
		ModuleT* mod = getTypedModule();
		if (!mod) return calculateDisplayValue(RANGE_LFO, getValue(), 0.f);
		float fine = (mod->paramQuantities.size() > (size_t)FINE_PARAM_ID) ? mod->params[FINE_PARAM_ID].getValue() : 0.f;
		return calculateDisplayValue((int)mod->rangeMode, getValue(), fine);
	}

	std::string getUnit() override {
		ModuleT* mod = getTypedModule();
		int mode = mod ? (int)mod->rangeMode : RANGE_LFO;
		return (mode == RANGE_VERY_SLOW) ? " s" : " Hz";
	}

	std::string getDisplayValueString() override {
		ModuleT* mod = getTypedModule();
		int mode = mod ? (int)mod->rangeMode : RANGE_LFO;
		return formatDisplayValue(mode, getDisplayValue());
	}

	void setDisplayValue(float displayValue) override {
		ModuleT* mod = getTypedModule();
		int mode = mod ? (int)mod->rangeMode : RANGE_LFO;
		float fine = (mod && mod->paramQuantities.size() > (size_t)FINE_PARAM_ID) ? mod->params[FINE_PARAM_ID].getValue() : 0.f;
		bool isPeriod = (mode == RANGE_VERY_SLOW);
		setValue(inverseCoarseFromTarget(mode, displayValue, isPeriod, fine));
	}

	void setDisplayValueString(std::string s) override {
		ModuleT* mod = getTypedModule();
		int mode = mod ? (int)mod->rangeMode : RANGE_LFO;
		float fine = (mod && mod->paramQuantities.size() > (size_t)FINE_PARAM_ID) ? mod->params[FINE_PARAM_ID].getValue() : 0.f;
		float parsedVal = 0.f;
		bool isPeriod = false;
		if (parseTypedFrequencyString(s, mode, parsedVal, isPeriod)) {
			setValue(inverseCoarseFromTarget(mode, parsedVal, isPeriod, fine));
		}
	}
};
#endif

} // namespace freq
} // namespace garmire
