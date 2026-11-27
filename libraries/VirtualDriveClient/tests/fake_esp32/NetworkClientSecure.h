#ifndef VIRTUAL_DRIVE_FAKE_NETWORK_SECURE_CLIENT_H
#define VIRTUAL_DRIVE_FAKE_NETWORK_SECURE_CLIENT_H

#include "NetworkClient.h"

class NetworkClientSecure : public NetworkClient {
public:
    int connect(const char* host, uint16_t port, int32_t timeout) override {
        ++socket.secureConnections;
        socket.ca = ca_;
        socket.insecure = insecure_;
        socket.handshakeTimeout = handshake_;
        const bool trusted = insecure_ || (socket.trustedTls && ca_);
        lastError_ = trusted ? 0 : (socket.tlsError ? socket.tlsError : -29312);
        return open(host, port, timeout, socket.networkAvailable && trusted);
    }

    void setCACert(const char* ca) { ca_ = ca; insecure_ = false; }
    void setHandshakeTimeout(uint32_t timeout) { handshake_ = timeout; }

    int lastError(char*, size_t) { return lastError_; }
    void setInsecure() { insecure_ = true; }
    void setCertificate(const char*) { abort(); }
    void setPrivateKey(const char*) { abort(); }

private:
    const char* ca_ = nullptr;
    uint32_t handshake_ = 0;
    bool insecure_ = false;
    int lastError_ = 0;
};

#endif
