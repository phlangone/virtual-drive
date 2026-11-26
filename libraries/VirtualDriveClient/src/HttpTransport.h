#ifndef VIRTUAL_DRIVE_HTTP_TRANSPORT_H
#define VIRTUAL_DRIVE_HTTP_TRANSPORT_H

#include <stddef.h>
#include <stdint.h>

namespace virtualdrive_detail {

constexpr size_t MAX_BODY = 1024;
constexpr size_t MAX_HEADERS = 2048;
constexpr uint32_t CONNECT_TIMEOUT_MS = 3000;
constexpr uint32_t HANDSHAKE_TIMEOUT_S = 5;
constexpr uint32_t RESPONSE_TIMEOUT_MS = 9000;

enum class TransportError { None, Network, Timeout, InvalidResponse };

struct HttpRequest {
    const char* host;
    uint16_t port;
    const char* rootCA;
    const char* token;
    const char* route;
    const char* body;
};

struct HttpResponse {
    int status = 0;
    size_t length = 0;
    char body[MAX_BODY + 1] = {};
    bool mayHaveSent = false;
};

// Leitor por byte com prazo compartilhado entre cabeçalhos e corpo.
class ResponseReader {
public:
    virtual ~ResponseReader() = default;
    virtual TransportError read(char& byte) = 0;
};

void wipe(char* buffer, size_t length);
bool formatRequest(const HttpRequest& request, char* buffer, size_t capacity);
TransportError readResponse(ResponseReader& reader, HttpResponse& response);
TransportError exchange(const HttpRequest& request, HttpResponse& response);

}

#endif
