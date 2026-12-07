#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <string_view>

namespace visao {

enum Line : uint8_t { Data = 1, Sclk = 2, Load = 4, Window = 5 };

struct Observation {
    unsigned faces = 0;
    int candidateId = 0;
    float similarity = 0;
};

inline int slotFromName(std::string_view name) {
    if (name.size() == 1 && name.front() >= '1' && name.front() <= '9')
        return name.front() - '0';
    return 0;
}

inline uint16_t encode(const Observation &observation, bool tag) {
    uint16_t word = tag ? 0x0800 : 0;
    if (observation.faces != 0)
        word |= 0x0200;
    if (observation.faces == 1 && observation.candidateId >= 1 &&
        observation.candidateId <= 9 && std::isfinite(observation.similarity)) {
        const float clamped = std::clamp(observation.similarity, 0.0f, 1.0f);
        const unsigned score = std::lround(15 * clamped);
        word |= 0x0400 | (score << 4) | observation.candidateId;
    }
    return word;
}

template <typename Bus>
void publish(Bus &bus, uint16_t word) {
    bus.write(Window, false);
    bus.waitUs(20);
    for (int bit = 15; bit >= 0; --bit) {
        bus.write(Data, (word >> bit) & 1);
        bus.waitUs(2);
        bus.write(Sclk, true);
        bus.waitUs(2);
        bus.write(Sclk, false);
    }
    bus.waitUs(2);
    bus.write(Load, true);
    bus.waitUs(100);
    bus.write(Load, false);
    bus.waitUs(20);
    bus.write(Window, true);
}

} // namespace visao
