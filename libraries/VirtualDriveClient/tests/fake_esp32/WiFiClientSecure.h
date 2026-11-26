#ifndef VIRTUAL_DRIVE_FAKE_WIFI_CLIENT_SECURE_H
#define VIRTUAL_DRIVE_FAKE_WIFI_CLIENT_SECURE_H

#include "WiFiClient.h"

class WiFiClientSecure : public NetworkClient {
public:
    int connect(const char* host, uint16_t port, int32_t timeout) override {
        ++socket.secureConnections;
        return open(host, port, timeout, socket.networkAvailable && socket.trustedTls && socket.ca);
    }

    void setCACert(const char* ca) { socket.ca = ca; }
    void setHandshakeTimeout(uint32_t timeout) { socket.handshakeTimeout = timeout; }

    // O dublê não oferece redução do nível de segurança.
};

#endif
