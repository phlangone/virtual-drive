#ifndef VIRTUAL_DRIVE_FAKE_ARDUINO_H
#define VIRTUAL_DRIVE_FAKE_ARDUINO_H

#include "WString.h"
#include "Stream.h"

#include <ctype.h>
#include <algorithm>
#include <stdarg.h>
#include <stdint.h>
#include <string>

struct FakeSocket {
    std::string response;
    std::string request;
    std::string hostname;
    uint32_t now = 0;
    uint32_t readLatency = 0;
    uint32_t connectLatency = 0;
    uint32_t connectionTimeout = 0;
    uint32_t handshakeTimeout = 0;
    size_t received = 0;
    size_t pauseAt = std::string::npos;
    uint32_t resumeAt = 0;
    uint16_t port = 0;
    int plainConnections = 0;
    int secureConnections = 0;
    int requests = 0;
    int responseAfterRequests = 0;
    int closes = 0;
    bool networkAvailable = true;
    bool trustedTls = true;
    bool insecure = false;
    int tlsError = 0;
    bool peerClosed = false;
    bool stall = false;
    bool failWrite = false;
    bool failPayload = false;
    const char* ca = nullptr;
};

inline FakeSocket socket;
using std::min;

inline unsigned long millis() { return socket.now; }
inline void delay(unsigned long duration) { socket.now += duration; }
inline bool isDigit(char value) { return isdigit(static_cast<unsigned char>(value)) != 0; }

#endif
