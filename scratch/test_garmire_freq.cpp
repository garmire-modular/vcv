#include "../src/GarmireFreq.hpp"
#include <cassert>
#include <cmath>
#include <cstdio>
#include <string>

static bool near(float a, float b, float eps) {
    return std::fabs(a - b) <= eps;
}

int main() {
    using namespace garmire::freq;

    // 1. Default values at coarse = 0.5, fine = 0.0
    float lfoDef = calculateDisplayValue(RANGE_LFO, 0.5f, 0.0f);
    float vcoDef = calculateDisplayValue(RANGE_VCO, 0.5f, 0.0f);
    float vsDef  = calculateDisplayValue(RANGE_VERY_SLOW, 0.5f, 0.0f);

    std::printf("Defaults: LFO=%.4f Hz, VCO=%.4f Hz, VerySlow=%.4f s\n", lfoDef, vcoDef, vsDef);
    assert(near(lfoDef, 60.00f, 1e-3f));
    assert(near(vcoDef, 523.25f, 1e-2f));
    assert(near(vsDef, 5.00f, 1e-3f));

    // Formatted strings
    assert(formatDisplayValue(RANGE_LFO, lfoDef) == "60.00");
    assert(formatDisplayValue(RANGE_VCO, vcoDef) == "523.25");
    assert(formatDisplayValue(RANGE_VERY_SLOW, vsDef) == "5.00");

    // 2. Round-trip typed string parsing across all 3 ranges
    struct Case {
        int mode;
        const char* input;
        float fine;
        float expectedDisplay;
        float tol;
    };
    Case cases[] = {
        {RANGE_LFO, "60", 0.0f, 60.00f, 0.01f},
        {RANGE_LFO, "60 Hz", 0.0f, 60.00f, 0.01f},
        {RANGE_LFO, "120.5hz", 0.0f, 120.50f, 0.01f},
        {RANGE_LFO, "12.34 Hz", 0.5f, 12.34f, 0.02f},
        {RANGE_LFO, "500 ms", 0.0f, 2.00f, 0.01f},
        {RANGE_VCO, "523.25", 0.0f, 523.25f, 0.05f},
        {RANGE_VCO, "1.2 kHz", 0.0f, 1200.00f, 0.2f},
        {RANGE_VCO, "440 Hz", -0.5f, 440.00f, 0.1f},
        {RANGE_VERY_SLOW, "5", 0.0f, 5.00f, 0.01f},
        {RANGE_VERY_SLOW, "5 s", 0.0f, 5.00f, 0.01f},
        {RANGE_VERY_SLOW, "500 ms", 0.0f, 0.50f, 0.01f},
        {RANGE_VERY_SLOW, "2 min", 0.0f, 120.00f, 0.05f},
        {RANGE_VERY_SLOW, "0.25 Hz", 0.0f, 4.00f, 0.01f},
        {RANGE_VERY_SLOW, "12.5 s", 0.4f, 12.50f, 0.02f},
    };
    for (const auto& tc : cases) {
        float val = 0.0f;
        bool isPeriod = false;
        assert(parseTypedFrequencyString(tc.input, tc.mode, val, isPeriod));
        float c = inverseCoarseFromTarget(tc.mode, val, isPeriod, tc.fine);
        float got = calculateDisplayValue(tc.mode, c, tc.fine);
        if (!near(got, tc.expectedDisplay, tc.tol)) {
            std::printf("FAIL mode=%d input='%s' fine=%.2f expected=%.4f got=%.4f\n",
                        tc.mode, tc.input, tc.fine, tc.expectedDisplay, got);
            return 1;
        }
    }

    // 3. Sync decoupling checks
    assert(near(applySyncWithFine(1.0f / 60.0f, 0.0f), 60.0f, 1e-4f));
    assert(near(applySyncWithFine(1.0f / 60.0f, 0.5f), 63.0f, 1e-3f));
    assert(near(applySyncWithFine(1.0f / 60.0f, -1.0f), 54.0f, 1e-3f));
    assert(shouldHardResetOnSync(0.0f) == true);
    assert(shouldHardResetOnSync(0.01f) == false);
    assert(shouldHardResetOnSync(-0.01f) == false);

    std::printf("All GarmireFreq unit tests PASSED.\n");
    return 0;
}
