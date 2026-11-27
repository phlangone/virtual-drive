#include "VirtualDriveClient.h"

#include <ArduinoJson.h>
#include <HTTPClient.h>
#include <WiFiClientSecure.h>

#include <memory>
#include <new>
#include <string.h>

namespace {

using Error = VirtualDriveClient::Error;

constexpr uint16_t MAX_READ = 125;
constexpr uint16_t MAX_WRITE = 123;
constexpr uint16_t LAST_READ_ADDRESS = 849;

constexpr size_t MAX_BODY = 1024;
constexpr size_t MAX_METADATA = 2048;
constexpr uint16_t CONNECT_TIMEOUT_MS = 3000;
constexpr uint16_t HANDSHAKE_TIMEOUT_S = 5;
constexpr uint16_t RESPONSE_TIMEOUT_MS = 9000;

// Limita a entrada do HTTPClient sem interpretar cabeçalhos ou chunks.
struct ReceiveBudget {
    uint32_t sentAt = 0;
    size_t received = 0;
    size_t limit = MAX_METADATA;
    bool requestAttempted = false;
    bool exceeded = false;
    bool timedOut = false;
};

template <class ClientType>
class LimitedClient : public ClientType {
public:
    explicit LimitedClient(ReceiveBudget& budget) : budget_(budget) {}

    size_t write(const uint8_t* data, size_t size) override {
        budget_.requestAttempted = true;
        const size_t written = ClientType::write(data, size);
        budget_.sentAt = millis();
        return written;
    }

    int read(uint8_t* data, size_t size) override {
        if (!withinDeadline()) {
            return -1;
        }
        const size_t remaining = budget_.limit - budget_.received;
        if (size && !remaining) {
            budget_.exceeded = true;
            abortRead();
            return -1;
        }
        const int got = ClientType::read(data, size < remaining ? size : remaining);
        if (got > 0) {
            budget_.received += static_cast<size_t>(got);
        }
        return got;
    }

    int available() override {
        return withinDeadline() ? ClientType::available() : 0;
    }

    uint8_t connected() override {
        return withinDeadline() ? ClientType::connected() : 0;
    }

private:
    void abortRead() {
        // Interrompe também uma leitura de linha já iniciada no Stream do SDK.
        this->setTimeout(0);
        ClientType::stop();
    }

    bool withinDeadline() {
        if (!budget_.timedOut && budget_.requestAttempted && millis() - budget_.sentAt >= RESPONSE_TIMEOUT_MS) {
            budget_.timedOut = true;
            abortRead();
        }
        return !budget_.timedOut && !budget_.exceeded;
    }

    ReceiveBudget& budget_;
};

// HTTPClient escreve o corpo já decodificado. ArduinoJson lê os mesmos bytes,
// sem uma segunda cópia, e a posição permite rejeitar conteúdo após o objeto.
class BoundedBody : public Stream {
public:
    bool allocate(size_t capacity) {
        setTimeout(0);  // O corpo já está em memória. Não há bytes a aguardar.
        capacity_ = capacity;
        data_.reset(new (std::nothrow) uint8_t[capacity_]);
        return data_ != nullptr;
    }
    size_t size() const { return size_; }

    size_t write(uint8_t byte) override { return write(&byte, 1); }
    size_t write(const uint8_t* bytes, size_t length) override {
        if (length > capacity_ - size_ || memchr(bytes, '\0', length)) {
            setWriteError();
            return 0;
        }
        memcpy(data_.get() + size_, bytes, length);
        size_ += length;
        return length;
    }

    int available() override { return size_ - cursor_; }
    int peek() override { return available() ? data_[cursor_] : -1; }
    int read() override { return available() ? data_[cursor_++] : -1; }

    bool onlyWhitespaceLeft() {
        for (int byte = read(); byte != -1; byte = read()) {
            if (!strchr(" \t\r\n", byte)) {
                return false;
            }
        }
        return true;
    }

private:
    std::unique_ptr<uint8_t[]> data_;
    size_t capacity_ = 0;
    size_t size_ = 0;
    size_t cursor_ = 0;
};

bool isJsonResponse(HTTPClient& http) {
    String type;
    int types = 0;
    int lengths = 0;
    int encodings = 0;
    for (int i = 0; i < http.headers(); ++i) {
        const String name = http.headerName(i);
        if (name.equalsIgnoreCase("Content-Type")) {
            if (++types != 1) {
                return false;
            }
            type = http.header(i);
        } else if (name.equalsIgnoreCase("Content-Encoding")) {
            return false;
        } else if (name.equalsIgnoreCase("Transfer-Encoding")) {
            if (++encodings != 1 || !http.header(i).equalsIgnoreCase("chunked")) {
                return false;
            }
        } else if (name.equalsIgnoreCase("Content-Length")) {
            if (++lengths != 1) {
                return false;
            }
            const String length = http.header(i);
            if (!length.length() || strspn(length.c_str(), "0123456789") != length.length()
                || length.toInt() > static_cast<long>(MAX_BODY)) {
                return false;
            }
        }
    }
    const int parameters = type.indexOf(';');
    if (parameters >= 0) {
        type.remove(parameters);
    }
    type.trim();
    const int length = http.getSize();
    return type.equalsIgnoreCase("application/json") &&
        (encodings ? !lengths : lengths && length > 0 && length <= static_cast<int>(MAX_BODY));
}

Error httpFailure(int code, const ReceiveBudget& budget, uint32_t started) {
    if (budget.timedOut || (budget.requestAttempted && millis() - budget.sentAt >= RESPONSE_TIMEOUT_MS) ||
        (code == HTTPC_ERROR_CONNECTION_REFUSED && millis() - started >= CONNECT_TIMEOUT_MS)) {
        return Error::Timeout;
    }
    if (budget.exceeded || code == HTTPC_ERROR_NO_HTTP_SERVER || code == HTTPC_ERROR_ENCODING ||
        code == HTTPC_ERROR_STREAM_WRITE || code == HTTPC_ERROR_READ_TIMEOUT ||
        (budget.requestAttempted && (code == HTTPC_ERROR_CONNECTION_LOST || code == HTTPC_ERROR_NOT_CONNECTED))) {
        return Error::InvalidResponse;
    }
    return Error::Network;
}

Error exchange(NetworkClient& socket, ReceiveBudget& budget, const char* host, uint16_t port,
               const char* route, const char* token, bool secure, String& request,
               BoundedBody& body, int& status) {
    HTTPClient http;
    if (!http.begin(socket, host, port, route, secure)) {
        return Error::Network;
    }
    http.setReuse(false);
    http.setFollowRedirects(HTTPC_DISABLE_FOLLOW_REDIRECTS);
    http.setAcceptEncoding("identity");
    http.setAuthorizationType("Bearer");
    http.setAuthorization(token);
    http.setConnectTimeout(CONNECT_TIMEOUT_MS);
    http.setTimeout(RESPONSE_TIMEOUT_MS);
    http.addHeader("Accept", "application/json");
    http.collectAllHeaders();

    const uint32_t started = millis();
    int result;
    if (request.length()) {
        http.addHeader("Content-Type", "application/json");
        result = http.POST(reinterpret_cast<uint8_t*>(request.begin()), request.length());
    } else {
        result = http.GET();
    }
    if (result > 0) {
        status = result;
    }

    Error error;
    if (result <= 0 || budget.exceeded || budget.timedOut) {
        error = httpFailure(result, budget, started);
    } else if (status < 200 || (status >= 300 && status < 400) || status > 599 || !isJsonResponse(http)) {
        error = Error::InvalidResponse;
    } else if (!body.allocate(http.getSize() > 0 ? static_cast<size_t>(http.getSize()) : MAX_BODY)) {
        error = Error::Network;
    } else {
        // getStream() fornece os chunks brutos; writeToStream() remove o framing.
        budget.limit += MAX_BODY;
        result = http.writeToStream(&body);
        if (result < 0 || budget.exceeded || budget.timedOut) {
            error = httpFailure(result, budget, started);
        } else {
            error = body.size() && budget.received <= MAX_METADATA + body.size()
                ? Error::None : Error::InvalidResponse;
        }
    }
    http.end();
    return error;
}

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

bool matches(JsonString value, const char* expected) {
    return !value.isNull() && value.size() == strlen(expected) && !memcmp(value.c_str(), expected, value.size());
}

const char* bridgeCode(int status, JsonString code) {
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
        if (item.status == status && matches(code, item.name)) {
            return item.name;
        }
    }
    return nullptr;
}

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
    volatile char* tokenBytes = token_;
    for (size_t i = 0; i < sizeof(token_); ++i) {
        tokenBytes[i] = 0;
    }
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
    return request(Operation::Read, address, count, nullptr, values);
}

bool VirtualDriveClient::writeHreg(uint16_t address, uint16_t value) {
    error_ = {};
    return request(Operation::Write, address, 1, &value, nullptr);
}

bool VirtualDriveClient::writeHreg(uint16_t address, const uint16_t* values, uint16_t count) {
    error_ = {};
    if (!values || !inRange(address, count, MAX_WRITE, UINT16_MAX)) {
        return fail(Error::InvalidArgument);
    }
    return request(Operation::WriteMultiple, address, count, values, nullptr);
}

bool VirtualDriveClient::health() {
    error_ = {};
    return request(Operation::Health, 0, 0, nullptr, nullptr);
}

bool VirtualDriveClient::request(Operation operation, uint16_t address, uint16_t count,
                                 const uint16_t* input, uint16_t* output) {
    if (!port_) {
        return fail(Error::NotConfigured);
    }

    static constexpr const char* routes[] = {
        "/api/v1/health", "/api/v1/modbus/read", "/api/v1/modbus/write", "/api/v1/modbus/write-multiple"
    };
    const bool writing = input != nullptr;
    String payload;
    if (operation != Operation::Health) {
        const bool multiple = operation == Operation::WriteMultiple;
        DynamicJsonDocument json(JSON_OBJECT_SIZE(2) + (multiple ? JSON_ARRAY_SIZE(count) : 0));
        json["address"] = address;
        if (multiple) {
            JsonArray values = json.createNestedArray("values");
            for (uint16_t i = 0; i < count; ++i) {
                values.add(input[i]);
            }
        } else if (writing) {
            json["value"] = *input;
        } else {
            json["count"] = count;
        }
        const size_t length = measureJson(json);
        if (json.overflowed() || !payload.reserve(length) || serializeJson(json, payload) != length) {
            return fail(Error::Network);
        }
    }

    BoundedBody body;
    ReceiveBudget budget;
    const char* route = routes[static_cast<unsigned>(operation)];
    Error transportError;
    if (rootCA_) {
        LimitedClient<WiFiClientSecure> socket(budget);
        socket.setCACert(rootCA_);
        socket.setHandshakeTimeout(HANDSHAKE_TIMEOUT_S);
        transportError = exchange(socket, budget, host_, port_, route, token_, true, payload, body, error_.httpStatus);
    } else {
        LimitedClient<NetworkClient> socket(budget);
        transportError = exchange(socket, budget, host_, port_, route, token_, false, payload, body, error_.httpStatus);
    }
    error_.writeOutcomeUnknown = writing && budget.requestAttempted;
    if (transportError != Error::None) {
        return fail(transportError);
    }

    const size_t arrayCapacity = operation == Operation::Read ? JSON_ARRAY_SIZE(count) : 0;
    DynamicJsonDocument json(JSON_OBJECT_SIZE(7) + arrayCapacity + body.size());
    if (deserializeJson(json, body, DeserializationOption::NestingLimit(4))
        || !body.onlyWhitespaceLeft() || !json["ok"].is<bool>()) {
        return fail(Error::InvalidResponse);
    }
    if (error_.httpStatus != 200) {
        const auto error = json["error"].as<JsonObjectConst>();
        const auto code = error["code"].as<JsonString>();
        const auto message = error["message"].as<JsonString>();
        const char* knownCode = bridgeCode(error_.httpStatus, code);
        if (json["ok"].as<bool>() || !knownCode || message.isNull() || !*message.c_str()) {
            return fail(Error::InvalidResponse);
        }
        const auto exception = error["modbus_exception"];
        const bool hasException = !strcmp(knownCode, "modbus_exception");
        if (hasException ? (!exception.is<uint8_t>() || !exception.as<uint8_t>())
                         : error.containsKey("modbus_exception")) {
            return fail(Error::InvalidResponse);
        }
        const auto outcome = error["write_outcome"].as<JsonString>();
        const bool unknown = error.containsKey("write_outcome");
        if (unknown && (!writing || hasException || !matches(outcome, "unknown"))) {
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
        const auto version = json["api_version"].as<JsonString>();
        const auto modbus = json["modbus"].as<JsonString>();
        if (!matches(version, "1")) {
            return fail(Error::InvalidResponse);
        }
        if (matches(modbus, "connected")) {
            state_ = ModbusState::Connected;
        } else if (matches(modbus, "disconnected")) {
            state_ = ModbusState::Disconnected;
        } else if (matches(modbus, "unknown")) {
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
