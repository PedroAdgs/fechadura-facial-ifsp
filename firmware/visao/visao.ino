#include <Arduino.h>
#include "esp_camera.h"
#include "esp_timer.h"
#include "face_recognition_112_v1_s8.hpp"
#include "human_face_detect_mnp01.hpp"
#include "human_face_detect_msr01.hpp"
#include "protocolo.hpp"

constexpr int cadastroPin = 6; // D5
constexpr int64_t maxAgeUs = 750000;

struct GpioBus {
    void write(visao::Line pin, bool value) { digitalWrite(pin, value); }
    void waitUs(unsigned us) { delayMicroseconds(us); }
} bus;

HumanFaceDetectMSR01 detector(0.1F, 0.5F, 10, 0.2F);
HumanFaceDetectMNP01 refinement(0.5F, 0.3F, 5);
FaceRecognition112V1S8 recognizer;
bool tag = false;
bool cameraReady = false;
bool databaseReady = false;
bool wasAdministrative = false;

void send(const visao::Observation &sample) {
    tag = !tag;
    visao::publish(bus, visao::encode(sample, tag));
}

bool compatibleFrame(const camera_fb_t &frame) {
    return frame.format == PIXFORMAT_RGB565 &&
           frame.width == 240 && frame.height == 240 &&
           frame.len >= frame.width * frame.height * 2;
}

bool recentFrame(const camera_fb_t &frame) {
    const int64_t timestamp = static_cast<int64_t>(frame.timestamp.tv_sec) * 1000000 +
                              frame.timestamp.tv_usec;
    const int64_t age = esp_timer_get_time() - timestamp;
    return age >= 0 && age <= maxAgeUs;
}

void setup() {
    for (const auto pin : {visao::Window, visao::Load, visao::Sclk, visao::Data}) {
        pinMode(pin, OUTPUT);
        digitalWrite(pin, LOW);
    }
    pinMode(cadastroPin, INPUT_PULLUP);
    send({});
    Serial.begin(115200);
    Serial.println("E: cadastrar, X: apagar ultimo. Habilite D5-GND para administrar.");

    camera_config_t config{};
    // XIAO ESP32S3 Sense, conforme o exemplo oficial CameraWebServer.
    config.pin_d0 = 15; config.pin_d1 = 17; config.pin_d2 = 18; config.pin_d3 = 16;
    config.pin_d4 = 14; config.pin_d5 = 12; config.pin_d6 = 11; config.pin_d7 = 48;
    config.pin_xclk = 10; config.pin_pclk = 13; config.pin_vsync = 38; config.pin_href = 47;
    config.pin_sccb_sda = 40; config.pin_sccb_scl = 39;
    config.pin_pwdn = -1; config.pin_reset = -1;
    config.xclk_freq_hz = 20000000;
    config.ledc_timer = LEDC_TIMER_0;
    config.ledc_channel = LEDC_CHANNEL_0;
    config.pixel_format = PIXFORMAT_RGB565;
    config.frame_size = FRAMESIZE_240X240;
    config.fb_count = 1;
    config.fb_location = CAMERA_FB_IN_PSRAM;
    config.grab_mode = CAMERA_GRAB_WHEN_EMPTY;
    cameraReady = psramFound() && esp_camera_init(&config) == ESP_OK;
    databaseReady = recognizer.set_partition(ESP_PARTITION_TYPE_DATA, ESP_PARTITION_SUBTYPE_ANY, "fr") == 1;
    if (databaseReady)
        recognizer.set_ids_from_flash();
    // Exporta o candidato do modelo. O limiar acadêmico pertence ao 74HC85.
    recognizer.set_thresh(-1.0f);
    Serial.printf("Camera %s; banco %s\n", cameraReady ? "OK" : "erro",
                  databaseReady ? "selecionado" : "indisponivel");
}

void loop() {
    const bool administrative = digitalRead(cadastroPin) == LOW;
    if (!administrative || !wasAdministrative) {
        for (int pending = Serial.available(); pending > 0; --pending)
            Serial.read();
        if (administrative)
            Serial.println("Cadastro habilitado. Posicione um rosto e envie E.");
    }
    wasAdministrative = administrative;
    const int command = administrative && Serial.available() ? Serial.read() : -1;
    if (administrative)
        send({});
    if (!cameraReady || !databaseReady) {
        send({});
        delay(200);
        return;
    }
    if (administrative && command == 'X' && digitalRead(cadastroPin) == LOW) {
        const int result = recognizer.delete_id(true);
        Serial.printf("Remocao do ultimo: %d\n", result);
        return;
    }
    camera_fb_t *frame = esp_camera_fb_get();
    visao::Observation sample{};
    if (frame && compatibleFrame(*frame) && recentFrame(*frame)) {
        auto *pixels = reinterpret_cast<uint16_t *>(frame->buf);
        const std::vector<int> shape{static_cast<int>(frame->height),
                                     static_cast<int>(frame->width), 3};
        auto &candidates = detector.infer(pixels, shape);
        auto &faces = refinement.infer(pixels, shape, candidates);
        sample.faces = faces.size();
        if (faces.size() == 1 && faces.front().keypoint.size() == 10) {
            auto &points = faces.front().keypoint;
            const int count = recognizer.get_enrolled_id_num();
            if (administrative && command == 'E' && count < 9 &&
                digitalRead(cadastroPin) == LOW && recentFrame(*frame)) {
                unsigned used = 0;
                for (const auto &record : recognizer.get_enrolled_ids())
                    used |= 1u << visao::slotFromName(record.name);
                for (int slot = 1; slot <= 9; ++slot) {
                    if (!(used & (1u << slot))) {
                        const int id = recognizer.enroll_id(pixels, shape, points,
                                                          std::to_string(slot), true);
                        Serial.printf("Cadastro FACE_ID=%d, retorno do modelo=%d\n", slot, id);
                        break;
                    }
                }
            } else if (!administrative && count > 0) {
                const auto result = recognizer.recognize(pixels, shape, points);
                if (result.id >= 0)
                    sample.candidateId = visao::slotFromName(result.name);
                sample.similarity = result.similarity;
            }
        }
        if (administrative || !recentFrame(*frame))
            sample = {};
    }
    if (frame)
        esp_camera_fb_return(frame);
    send(sample);
}
