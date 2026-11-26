#ifndef VIRTUAL_DRIVE_FAKE_WIFI_CLIENT_H
#define VIRTUAL_DRIVE_FAKE_WIFI_CLIENT_H

#include "Arduino.h"

class NetworkClient {
public:
    virtual ~NetworkClient() {
        if (open_) {
            ++socket.closes;
        }
    }

    virtual int connect(const char* host, uint16_t port, int32_t timeout) {
        ++socket.plainConnections;
        return open(host, port, timeout, socket.networkAvailable);
    }

    void setTimeout(uint32_t) {}

    size_t write(const uint8_t* data, size_t size) {
        ++socket.writes;
        socket.request.assign(reinterpret_cast<const char*>(data), size);
        return socket.failWrite ? size / 2 : size;
    }

    int available() const {
        return socket.received < socket.response.size();
    }

    int read() {
        socket.now += socket.readLatency;
        return available() ? static_cast<unsigned char>(socket.response[socket.received++]) : -1;
    }

    bool connected() const { return open_ && (available() || socket.stall); }

protected:
    int open(const char* host, uint16_t port, int32_t timeout, bool established) {
        socket.hostname = host;
        socket.port = port;
        socket.connectionTimeout = timeout;
        open_ = established;
        return open_;
    }

private:
    bool open_ = false;
};

using WiFiClient = NetworkClient;

#endif
