#ifndef VIRTUAL_DRIVE_FAKE_ARDUINO_H
#define VIRTUAL_DRIVE_FAKE_ARDUINO_H

#include <stdint.h>
#include <string>

struct FakeSocket {
    std::string response;
    std::string request;
    std::string hostname;
    uint16_t port = 0;
    uint32_t now = 0;
    uint32_t readLatency = 0;
    uint32_t connectionTimeout = 0;
    uint32_t handshakeTimeout = 0;
    size_t received = 0;
    int plainConnections = 0;
    int secureConnections = 0;
    int writes = 0;
    int closes = 0;
    bool networkAvailable = true;
    bool trustedTls = true;
    bool stall = false;
    bool failWrite = false;
    const char* ca = nullptr;
};

inline FakeSocket socket;

inline uint32_t millis() { return socket.now; }
inline void delay(uint32_t duration) { socket.now += duration; }

#endif
