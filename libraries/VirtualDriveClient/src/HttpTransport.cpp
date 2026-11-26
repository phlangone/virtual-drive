#include "HttpTransport.h"

#include <stdio.h>
#include <string.h>

namespace virtualdrive_detail {
namespace {

bool digit(char value) {
    return value >= '0' && value <= '9';
}

char lower(char value) {
    return value >= 'A' && value <= 'Z' ? value + ('a' - 'A') : value;
}

bool equalIgnoreCase(const char* left, const char* right) {
    while (*left && lower(*left) == lower(*right)) {
        ++left;
        ++right;
    }
    return *left == *right;
}

TransportError readLine(ResponseReader& reader, char* line, size_t capacity, size_t& remaining) {
    size_t length = 0;
    while (remaining) {
        char byte;
        const auto error = reader.read(byte);
        if (error != TransportError::None) {
            return error;
        }
        --remaining;
        if (byte == '\n') {
            if (!length || line[length - 1] != '\r') {
                break;
            }
            line[length - 1] = '\0';
            return TransportError::None;
        }
        if (length == capacity || (length && line[length - 1] == '\r')
            || (byte < ' ' && byte != '\r' && byte != '\t')) {
            break;
        }
        line[length++] = byte;
    }
    return TransportError::InvalidResponse;
}

char* trim(char* value) {
    while (*value == ' ' || *value == '\t') {
        ++value;
    }
    char* end = value + strlen(value);
    while (end != value && (end[-1] == ' ' || end[-1] == '\t')) {
        *--end = '\0';
    }
    return value;
}

bool bodyLength(const char* value, size_t& length) {
    if (!*value) {
        return false;
    }
    length = 0;
    for (; *value; ++value) {
        if (!digit(*value)) {
            return false;
        }
        length = 10 * length + (*value - '0');
        if (length > MAX_BODY) {
            return false;
        }
    }
    return length != 0;
}

}  // namespace

void wipe(char* buffer, size_t length) {
    volatile char* bytes = buffer;
    while (length--) {
        *bytes++ = 0;
    }
}

bool formatRequest(const HttpRequest& request, char* buffer, size_t capacity) {
    char content[90] = "";
    if (request.body) {
        snprintf(content, sizeof(content), "Content-Type: application/json\r\nContent-Length: %u\r\n",
                 static_cast<unsigned>(strlen(request.body)));
    }
    const int length = snprintf(
        buffer, capacity,
        "%s /api/v1%s HTTP/1.1\r\nHost: %s:%u\r\nAuthorization: Bearer %s\r\n"
        "Accept: application/json\r\nConnection: close\r\n%s\r\n%s",
        request.body ? "POST" : "GET", request.route, request.host,
        static_cast<unsigned>(request.port), request.token, content, request.body ? request.body : "");
    return length >= 0 && static_cast<size_t>(length) < capacity;
}

TransportError readResponse(ResponseReader& reader, HttpResponse& response) {
    char line[256];
    size_t remaining = MAX_HEADERS;
    auto error = readLine(reader, line, sizeof(line), remaining);
    if (error != TransportError::None) {
        return error;
    }
    if ((strncmp(line, "HTTP/1.0 ", 9) && strncmp(line, "HTTP/1.1 ", 9))
        || strlen(line) < 12 || !digit(line[9]) || !digit(line[10]) || !digit(line[11])
        || (line[12] && line[12] != ' ')) {
        return TransportError::InvalidResponse;
    }
    response.status = (line[9] - '0') * 100 + (line[10] - '0') * 10 + line[11] - '0';
    if (response.status < 200 || (response.status >= 300 && response.status < 400)
        || response.status > 599) {
        return TransportError::InvalidResponse;
    }

    bool json = false;
    size_t length = 0;
    for (;;) {
        error = readLine(reader, line, sizeof(line), remaining);
        if (error != TransportError::None) {
            return error;
        }
        if (!*line) {
            break;
        }
        char* separator = strchr(line, ':');
        constexpr const char* fieldChars =
            "!#$%&'*+-.^_`|~0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz";
        if (!separator || separator == line || strspn(line, fieldChars) != static_cast<size_t>(separator - line)) {
            return TransportError::InvalidResponse;
        }
        *separator = '\0';
        char* value = trim(separator + 1);
        if (equalIgnoreCase(line, "Content-Length")) {
            if (length || !bodyLength(value, length)) {
                return TransportError::InvalidResponse;
            }
        } else if (equalIgnoreCase(line, "Content-Type")) {
            if (char* parameters = strchr(value, ';')) {
                *parameters = '\0';
            }
            if (json || !equalIgnoreCase(trim(value), "application/json")) {
                return TransportError::InvalidResponse;
            }
            json = true;
        } else if (equalIgnoreCase(line, "Transfer-Encoding")
                   || equalIgnoreCase(line, "Content-Encoding")) {
            return TransportError::InvalidResponse;
        }
    }
    if (!length || !json) {
        return TransportError::InvalidResponse;
    }
    for (size_t index = 0; index < length; ++index) {
        error = reader.read(response.body[index]);
        if (error != TransportError::None) {
            return error;
        }
    }
    response.body[length] = '\0';
    response.length = length;
    return TransportError::None;
}

}
