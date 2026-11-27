#ifndef VIRTUAL_DRIVE_FAKE_NETWORK_CLIENT_H
#define VIRTUAL_DRIVE_FAKE_NETWORK_CLIENT_H

#include "Arduino.h"
#include "Stream.h"

#include <algorithm>

class NetworkClient : public Stream {
public:
    virtual ~NetworkClient() { stop(); }

    virtual int connect(const char* host, uint16_t port, int32_t timeout) {
        ++socket.plainConnections;
        return open(host, port, timeout, socket.networkAvailable);
    }

    size_t write(uint8_t value) override { return write(&value, 1); }
    size_t write(const uint8_t* data, size_t size) override {
        const bool header = (size >= 4 && memcmp(data, "GET ", 4) == 0)
            || (size >= 5 && memcmp(data, "POST ", 5) == 0);
        attempted_ = true;
        if (header) {
            ++socket.requests;
        }
        if (socket.failWrite || (!header && socket.failPayload)) {
            return 0;
        }
        socket.request.append(reinterpret_cast<const char*>(data), size);
        return size;
    }

    int available() override {
        const size_t end = socket.now < socket.resumeAt
            ? std::min(socket.pauseAt, socket.response.size()) : socket.response.size();
        return open_ && attempted_ && socket.requests >= socket.responseAfterRequests ? end - socket.received : 0;
    }

    int peek() override {
        return available() ? static_cast<unsigned char>(socket.response[socket.received]) : -1;
    }

    int read() override {
        uint8_t byte;
        return read(&byte, 1) == 1 ? byte : -1;
    }

    virtual int read(uint8_t* data, size_t size) {
        socket.now += socket.readLatency;
        const size_t count = std::min(static_cast<size_t>(available()), size);
        if (size && !count) {
            ++socket.now;
            if (!socket.stall && socket.received == socket.response.size()) {
                stop();
            }
        }
        memcpy(data, socket.response.data() + socket.received, count);
        socket.received += count;
        return count;
    }

    using Stream::readBytes;
    size_t readBytes(char* data, size_t length) override {
        const int count = read(reinterpret_cast<uint8_t*>(data), length);
        return count > 0 ? static_cast<size_t>(count) : 0;
    }

    virtual uint8_t connected() {
        if (socket.peerClosed) { stop(); socket.peerClosed = false; }
        return open_;
    }

    virtual void stop() {
        if (open_) {
            ++socket.closes;
            open_ = false;
        }
    }

    void clear() {}
    void setNoDelay(bool) {}

protected:
    int open(const char* host, uint16_t port, int32_t timeout, bool established) {
        socket.hostname = host;
        socket.port = port;
        socket.connectionTimeout = timeout;
        socket.now += socket.connectLatency;
        open_ = established;
        attempted_ = false;
        return open_;
    }

private:
    bool open_ = false;
    bool attempted_ = false;
};

#endif
