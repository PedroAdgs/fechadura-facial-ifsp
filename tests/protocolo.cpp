#include "../firmware/visao/protocolo.hpp"
#include <cassert>
#include <iostream>
#include <limits>

struct Monitor {
    uint16_t shift = 0, stored = 0;
    bool window = true, clock = false, data = false, load = false;
    unsigned now = 0, changed = 0, rise = 0, blanked = 0, committed = 0, edges = 0;

    void write(visao::Line pin, bool state) {
        switch (pin) {
        case visao::Window:
            if (state) assert(!clock && !load && edges == 16 && now - committed >= 20);
            else { blanked = now; edges = 0; }
            window = state;
            break;
        case visao::Data:
            assert(!clock && !window);
            data = state;
            changed = now;
            break;
        case visao::Sclk:
            assert(state != clock && !window);
            if (state) {
                assert(now-changed >= 2 && now-blanked >= 20);
                shift = uint16_t(shift << 1) | data;
                rise = now;
                ++edges;
            } else assert(now-rise >= 2);
            clock = state;
            break;
        case visao::Load:
            assert(state != load && !clock && !window && edges == 16);
            if (state) { stored = shift; committed = now; }
            else { assert(now-committed >= 100); committed = now; }
            load = state;
            break;
        }
    }
    void waitUs(unsigned value) { now += value; }
};

int main() {
    Monitor monitor;
    unsigned count = 0;
    for (unsigned faces : {0,1,2,5}) {
        for (int id = -2; id < 17; ++id) {
            for (int ratio = -16; ratio <= 32; ++ratio) {
                for (bool tag : {false,true}) {
                    const float s = ratio / 16.0f;
                    const auto encoded = visao::encode({faces,id,s}, tag);
                    const bool actualCandidate = (encoded & 0x0400) != 0;
                    const bool expectedCandidate = faces==1 && id>=1 && id<=9;
                    assert(actualCandidate == expectedCandidate && (encoded & 0xf100) == 0);
                    assert(bool(encoded & 0x0800) == tag && bool(encoded & 0x0200) == (faces>0));
                    if (expectedCandidate) {
                        const int expectedScore = ratio <= 0 ? 0 : ratio >= 16 ? 15 : (15*ratio+8)/16;
                        assert((encoded & 15) == id && ((encoded >> 4)&15) == expectedScore);
                    } else assert((encoded & 255) == 0);
                    visao::publish(monitor,encoded);
                    assert(monitor.stored == encoded && monitor.window);
                    ++count;
                }
            }
        }
    }
    for (const std::string_view bad : {"", "0", "10", "01", "-1", "a", " 1"})
        { assert(visao::slotFromName(bad)==0); ++count; }
    for (int expected=1; expected<=9; ++expected)
        { assert(visao::slotFromName(std::to_string(expected))==expected); ++count; }
    for (float bad : {std::numeric_limits<float>::quiet_NaN(),
                      std::numeric_limits<float>::infinity(),
                      -std::numeric_limits<float>::infinity()}) {
        assert(visao::encode({1,1,bad},true)==0xa00);
        ++count;
    }
    std::cout << "CASOS_PROTOCOLO=" << count << '\n';
}
