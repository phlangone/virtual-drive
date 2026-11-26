#include "HttpTransport.h"

#include <Arduino.h>
#include <WiFiClient.h>
#include <WiFiClientSecure.h>
#include <string.h>

namespace virtualdrive_detail {
namespace {

class SocketReader : public ResponseReader {
public:
    explicit SocketReader(NetworkClient& client) : client_(client), start_(millis()) {}

    TransportError read(char& byte) override {
        while (millis() - start_ < RESPONSE_TIMEOUT_MS) {
            if (client_.available() > 0) {
                const int value = client_.read();
                if (value >= 0) {
                    byte = static_cast<char>(value);
                    return TransportError::None;
                }
            }
            if (!client_.connected()) {
                return TransportError::InvalidResponse;
            }
            delay(1);
        }
        return TransportError::Timeout;
    }

private:
    NetworkClient& client_;
    const uint32_t start_;
};

TransportError transact(NetworkClient& client, const HttpRequest& request, HttpResponse& response) {
    // O mesmo hostname vai para a conexão TLS e para o cabeçalho Host.
    const uint32_t start = millis();
    if (!client.connect(request.host, request.port, CONNECT_TIMEOUT_MS)) {
        return millis() - start >= CONNECT_TIMEOUT_MS ? TransportError::Timeout : TransportError::Network;
    }
    client.setTimeout(CONNECT_TIMEOUT_MS);

    char wire[600 + MAX_BODY];
    if (!formatRequest(request, wire, sizeof(wire))) {
        wipe(wire, sizeof(wire));
        return TransportError::Network;
    }
    const size_t length = strlen(wire);
    response.mayHaveSent = true;
    const size_t sent = client.write(reinterpret_cast<const uint8_t*>(wire), length);
    wipe(wire, sizeof(wire));
    if (sent != length) {
        return TransportError::Network;
    }

    SocketReader reader(client);
    return readResponse(reader, response);
}

}  // namespace

TransportError exchange(const HttpRequest& request, HttpResponse& response) {
    if (request.rootCA) {
        WiFiClientSecure client;
        client.setCACert(request.rootCA);
        client.setHandshakeTimeout(HANDSHAKE_TIMEOUT_S);
        return transact(client, request, response);
    }
    WiFiClient client;
    return transact(client, request, response);
}

}
