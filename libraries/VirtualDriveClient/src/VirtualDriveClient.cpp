#include "VirtualDriveClient.h"
#include "HttpTransport.h"

#include <ArduinoJson.h>

#include <stdio.h>
#include <string.h>

namespace {

using namespace virtualdrive_detail;

constexpr uint16_t MAX_READ = 125;
constexpr uint16_t MAX_WRITE = 123;
constexpr uint16_t LAST_READ_ADDRESS = 849;

bool inRange(uint16_t address, uint16_t count, uint16_t maxCount, uint16_t lastAddress) {
    return count && count <= maxCount && static_cast<uint32_t>(address) + count - 1 <= lastAddress;
}

bool alphaNumeric(char value) {
    return (value >= 'a' && value <= 'z') || (value >= 'A' && value <= 'Z')
        || (value >= '0' && value <= '9');
}

bool parseAuthority(const char* start, uint16_t defaultPort, char* host, size_t capacity, uint16_t& port) {
    const char* path = strchr(start, '/');
    if (!path || (strcmp(path, "/api/v1") && strcmp(path, "/api/v1/"))) {
        return false;
    }

    const char* end = start;
    while (end < path && (alphaNumeric(*end) || *end == '-' || *end == '.')) {
        ++end;
    }
    const size_t length = end - start;
    if (!length || length >= capacity || !alphaNumeric(*start) || !alphaNumeric(end[-1])) {
        return false;
    }

    unsigned number = defaultPort;
    if (end != path) {
        if (*end++ != ':' || end == path) {
            return false;
        }
        number = 0;
        for (; end < path; ++end) {
            if (*end < '0' || *end > '9') {
                return false;
            }
            number = 10 * number + (*end - '0');
            if (number > 65535) {
                return false;
            }
        }
        if (!number) {
            return false;
        }
    }
    memcpy(host, start, length);
    host[length] = '\0';
    port = static_cast<uint16_t>(number);
    return true;
}

const char* bridgeCode(int status, const char* code) {
    struct Code {
        int status;
        const char* name;
    };
    static constexpr Code codes[] = {
        {400, "invalid_json"}, {401, "unauthorized"}, {403, "address_not_allowed"},
        {404, "not_found"}, {405, "method_not_allowed"}, {413, "body_too_large"},
        {415, "unsupported_media_type"}, {422, "invalid_request"}, {422, "modbus_exception"},
        {429, "rate_limited"}, {429, "busy"}, {500, "internal_error"},
        {502, "invalid_modbus_response"}, {503, "modbus_unavailable"}, {504, "modbus_timeout"}
    };
    for (const auto& item : codes) {
        if (item.status == status && !strcmp(item.name, code)) {
            return item.name;
        }
    }
    return nullptr;
}

// A API v1 só usa inteiros não negativos, strings e booleanos. Descartar
// extensões do parser, como chaves sem aspas, aspas simples e números com +.
bool hasV1Tokens(const char* cursor, const char* end) {
    bool quoted = false;
    while (cursor != end) {
        const char byte = *cursor++;
        if (byte == '"') {
            quoted = !quoted;
        } else if (quoted) {
            if (static_cast<unsigned char>(byte) < 32) {
                return false;
            }
            if (byte == '\\') {
                if (cursor == end || !*cursor || !strchr("\"\\/bfnrtu", *cursor)) {
                    return false;
                }
                if (*cursor == 'u' && end - cursor >= 5 && !strncmp(cursor + 1, "0000", 4)) {
                    return false;  // Evita truncar chaves e códigos convertidos em strings C.
                }
                ++cursor;
            }
        } else if (byte >= '0' && byte <= '9') {
            if (byte == '0' && cursor != end && *cursor >= '0' && *cursor <= '9') {
                return false;
            }
            while (cursor != end && *cursor >= '0' && *cursor <= '9') {
                ++cursor;
            }
        } else if (byte == 't' || byte == 'f') {
            const char* rest = byte == 't' ? "rue" : "alse";
            const size_t length = strlen(rest);
            if (static_cast<size_t>(end - cursor) < length || strncmp(cursor, rest, length)) {
                return false;
            }
            cursor += length;
            const char* next = cursor;
            while (next != end && *next && strchr(" \t\r\n", *next)) {
                ++next;
            }
            if (next != end && *next == ':') {
                return false;
            }
        } else if (!byte || !strchr("{}[],: \t\r\n", byte)) {
            return false;
        }
    }
    return !quoted;
}

// ArduinoJson pode concluir após o primeiro objeto. O leitor verifica o restante.
class JsonReader {
public:
    JsonReader(const char* start, size_t length) : current_(start), end_(start + length) {}

    int read() {
        return current_ == end_ ? -1 : static_cast<unsigned char>(*current_++);
    }

    size_t readBytes(char* buffer, size_t length) {
        const size_t remaining = end_ - current_;
        const size_t count = length < remaining ? length : remaining;
        memcpy(buffer, current_, count);
        current_ += count;
        return count;
    }

    bool onlyWhitespaceLeft() {
        while (current_ != end_) {
            if (!strchr(" \t\r\n", *current_) || !*current_) {
                return false;
            }
            ++current_;
        }
        return true;
    }

private:
    const char* current_;
    const char* const end_;
};

}  // namespace

VirtualDriveClient::~VirtualDriveClient() {
    clearSession();
}

void VirtualDriveClient::allowHttpForDevelopment() {
    allowHttp_ = true;
}

bool VirtualDriveClient::begin(const char* baseUrl, const char* token, const char* rootCA) {
    clearSession();
    if (!baseUrl || !token || !*token) {
        return fail(Error::InvalidArgument);
    }

    const bool secure = !strncmp(baseUrl, "https://", 8);
    if (secure ? (!rootCA || !*rootCA) : (strncmp(baseUrl, "http://", 7) || !allowHttp_ || rootCA)) {
        return fail(Error::InvalidArgument);
    }
    size_t tokenLength = 0;
    while (token[tokenLength]) {
        const char byte = token[tokenLength];
        if (tokenLength == sizeof(token_) - 1 || (!alphaNumeric(byte) && byte != '-' && byte != '_')) {
            return fail(Error::InvalidArgument);
        }
        ++tokenLength;
    }
    if (!parseAuthority(baseUrl + (secure ? 8 : 7), secure ? 443 : 80, host_, sizeof(host_), port_)) {
        return fail(Error::InvalidArgument);
    }
    memcpy(token_, token, tokenLength + 1);
    rootCA_ = rootCA;
    return true;
}

void VirtualDriveClient::clearSession() {
    wipe(token_, sizeof(token_));
    host_[0] = '\0';
    rootCA_ = nullptr;
    port_ = 0;
    error_ = {};
    state_ = ModbusState::Unknown;
}

void VirtualDriveClient::end() {
    clearSession();
    allowHttp_ = false;
}

bool VirtualDriveClient::fail(Error error) {
    error_.kind = error;
    return false;
}

bool VirtualDriveClient::readHreg(uint16_t address, uint16_t* values, uint16_t count) {
    error_ = {};
    if (!values || !inRange(address, count, MAX_READ, LAST_READ_ADDRESS)) {
        return fail(Error::InvalidArgument);
    }
    char body[40];
    snprintf(body, sizeof(body), "{\"address\":%u,\"count\":%u}",
             static_cast<unsigned>(address), static_cast<unsigned>(count));
    return request(Operation::Read, address, count, body, values);
}

bool VirtualDriveClient::writeHreg(uint16_t address, uint16_t value) {
    error_ = {};
    char body[40];
    snprintf(body, sizeof(body), "{\"address\":%u,\"value\":%u}",
             static_cast<unsigned>(address), static_cast<unsigned>(value));
    return request(Operation::Write, address, 1, body, nullptr);
}

bool VirtualDriveClient::writeHreg(uint16_t address, const uint16_t* values, uint16_t count) {
    error_ = {};
    if (!values || !inRange(address, count, MAX_WRITE, UINT16_MAX)) {
        return fail(Error::InvalidArgument);
    }
    // Cada registrador ocupa no máximo cinco dígitos e uma vírgula.
    char body[32 + 6 * MAX_WRITE];
    size_t offset = snprintf(body, sizeof(body), "{\"address\":%u,\"values\":[",
                             static_cast<unsigned>(address));
    for (uint16_t i = 0; i < count; ++i) {
        offset += snprintf(body + offset, sizeof(body) - offset, "%s%u", i ? "," : "",
                           static_cast<unsigned>(values[i]));
    }
    memcpy(body + offset, "]}", 3);
    return request(Operation::WriteMultiple, address, count, body, nullptr);
}

bool VirtualDriveClient::health() {
    error_ = {};
    return request(Operation::Health, 0, 0, nullptr, nullptr);
}

bool VirtualDriveClient::request(Operation operation, uint16_t address, uint16_t count,
                                 const char* body, uint16_t* output) {
    if (!port_) {
        return fail(Error::NotConfigured);
    }
    static constexpr const char* routes[] = {"/health", "/modbus/read", "/modbus/write", "/modbus/write-multiple"};
    const bool writing = operation == Operation::Write || operation == Operation::WriteMultiple;
    HttpResponse response;
    const auto result = exchange({host_, port_, rootCA_, token_, routes[static_cast<unsigned>(operation)], body},
                                 response);
    error_.httpStatus = response.status;
    error_.writeOutcomeUnknown = writing && response.mayHaveSent;
    switch (result) {
        case TransportError::Network: return fail(Error::Network);
        case TransportError::Timeout: return fail(Error::Timeout);
        case TransportError::InvalidResponse: return fail(Error::InvalidResponse);
        case TransportError::None: break;
    }

    StaticJsonDocument<JSON_ARRAY_SIZE(MAX_READ) + JSON_OBJECT_SIZE(7) + 256> json;
    JsonReader reader(response.body, response.length);
    if (!hasV1Tokens(response.body, response.body + response.length)
        || deserializeJson(json, reader, DeserializationOption::NestingLimit(4)) || !reader.onlyWhitespaceLeft()
        || !json["ok"].is<bool>()) {
        return fail(Error::InvalidResponse);
    }
    if (response.status != 200) {
        const auto error = json["error"].as<JsonObjectConst>();
        const char* code = error["code"].as<const char*>();
        const char* message = error["message"].as<const char*>();
        const char* knownCode = code ? bridgeCode(response.status, code) : nullptr;
        if (json["ok"].as<bool>() || !knownCode || !message || !*message) {
            return fail(Error::InvalidResponse);
        }
        const auto exception = error["modbus_exception"];
        const bool hasException = !strcmp(knownCode, "modbus_exception");
        if (hasException ? (!exception.is<uint8_t>() || !exception.as<uint8_t>())
                         : error.containsKey("modbus_exception")) {
            return fail(Error::InvalidResponse);
        }
        const char* outcome = error["write_outcome"].as<const char*>();
        const bool unknown = error.containsKey("write_outcome");
        if (unknown && (!writing || hasException || !outcome || strcmp(outcome, "unknown"))) {
            return fail(Error::InvalidResponse);
        }
        error_.bridgeCode = knownCode;
        error_.modbusException = exception.as<uint8_t>();
        error_.writeOutcomeUnknown = unknown;
        return fail(Error::Http);
    }

    if (!json["ok"].as<bool>() || json.containsKey("error")) {
        return fail(Error::InvalidResponse);
    }
    if (operation == Operation::Health) {
        const char* version = json["api_version"].as<const char*>();
        const char* modbus = json["modbus"].as<const char*>();
        if (!version || strcmp(version, "1") || !modbus) {
            return fail(Error::InvalidResponse);
        }
        if (!strcmp(modbus, "connected")) {
            state_ = ModbusState::Connected;
        } else if (!strcmp(modbus, "disconnected")) {
            state_ = ModbusState::Disconnected;
        } else if (!strcmp(modbus, "unknown")) {
            state_ = ModbusState::Unknown;
        } else {
            return fail(Error::InvalidResponse);
        }
    } else {
        if (!json["address"].is<uint16_t>() || json["address"].as<uint16_t>() != address) {
            return fail(Error::InvalidResponse);
        }
        if (writing) {
            if (!json["count"].is<uint16_t>() || json["count"].as<uint16_t>() != count) {
                return fail(Error::InvalidResponse);
            }
        } else {
            const auto values = json["values"].as<JsonArrayConst>();
            if (values.size() != count) {
                return fail(Error::InvalidResponse);
            }
            for (const auto value : values) {
                if (!value.is<uint16_t>()) {
                    return fail(Error::InvalidResponse);
                }
            }
            for (const auto value : values) {
                *output++ = value.as<uint16_t>();
            }
        }
    }
    error_.writeOutcomeUnknown = false;
    return true;
}
