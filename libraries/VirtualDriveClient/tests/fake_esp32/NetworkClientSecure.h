#ifndef VIRTUAL_DRIVE_FAKE_NETWORK_SECURE_CLIENT_H
#define VIRTUAL_DRIVE_FAKE_NETWORK_SECURE_CLIENT_H

#include "NetworkClient.h"

class NetworkClientSecure : public NetworkClient {
public:
    int connect(const char* host, uint16_t port, int32_t timeout) override {
        ++socket.secureConnections;
        return open(host, port, timeout, socket.networkAvailable && socket.trustedTls && socket.ca);
    }

    void setCACert(const char* ca) { socket.ca = ca; }
    void setHandshakeTimeout(uint32_t timeout) { socket.handshakeTimeout = timeout; }

    // Exigidos para vincular APIs legadas do SDK. O cliente nunca os chama.
    void setInsecure() { abort(); }
    void setCertificate(const char*) { abort(); }
    void setPrivateKey(const char*) { abort(); }
};

#endif
