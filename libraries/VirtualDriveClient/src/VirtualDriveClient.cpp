#include "VirtualDriveClient.h"

#include <ArduinoJson.h>
#include <HTTPClient.h>
#include <StreamString.h>
#include <mbedtls/ssl.h>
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
constexpr size_t MAX_WIRE = 3072;
constexpr uint16_t CONNECT_TIMEOUT_MS = 10000;
constexpr uint16_t HANDSHAKE_TIMEOUT_S = 60;
constexpr uint16_t RESPONSE_TIMEOUT_MS = 30000;

struct Transfer {
    uint32_t sentAt = 0;
    size_t received = 0;
    bool opened = false;
    bool sent = false;
    bool timedOut = false;
    bool oversized = false;
};

// O SDK interpreta HTTP. Este limite evita cabeçalhos ilimitados e interrompe
// corpos parados também no core 3.3.12, que tem uma lacuna no timeout de leitura.
template <class NativeClient>
class SessionSocket : public NativeClient {
public:
    explicit SessionSocket(Transfer& transfer) : transfer_(transfer) {}

    int connect(const char* host, uint16_t port, int32_t timeout) override {
        transfer_.opened = true;
        const int connected = NativeClient::connect(host, port, timeout);
        if (connected) this->setNoDelay(true);
        return connected;
    }

    size_t write(const uint8_t* data, size_t size) override {
        const size_t written = NativeClient::write(data, size);
        transfer_.sentAt = millis();
        transfer_.sent = true;
        return written;
    }

    int read(uint8_t* data, size_t size) override {
        if (!withinBudget(size != 0)) {
            return -1;
        }
        const size_t remaining = MAX_WIRE - transfer_.received;
        const int got = NativeClient::read(data, size < remaining ? size : remaining);
        if (got > 0) {
            transfer_.received += got;
        }
        return got;
    }

    int available() override { return withinBudget() ? NativeClient::available() : 0; }
    uint8_t connected() override { return withinBudget() ? NativeClient::connected() : 0; }

private:
    bool withinBudget(bool reading = false) {
        if (transfer_.timedOut || transfer_.oversized) {
            return false;
        }
        transfer_.timedOut = transfer_.sent
            && static_cast<uint32_t>(millis()) - transfer_.sentAt >= RESPONSE_TIMEOUT_MS;
        transfer_.oversized = reading && transfer_.received == MAX_WIRE;
        if (transfer_.timedOut || transfer_.oversized) {
            this->setTimeout(0);
            NativeClient::stop();
            return false;
        }
        return true;
    }

    Transfer& transfer_;
};

// Recebe apenas o corpo que o HTTPClient já decodificou.
class ResponseBody : public StreamString {
public:
    size_t write(const uint8_t* bytes, size_t size) override {
        if (size > MAX_BODY - length() || memchr(bytes, '\0', size)) {
            return 0;
        }
        return StreamString::write(bytes, size);
    }

    // No core 3.3.12, StreamString::read() pode devolver bytes UTF-8 como negativos.
    size_t readBytes(char* buffer, size_t size) override {
        const size_t count = size < length() ? size : length();
        memcpy(buffer, c_str(), count);
        remove(0, count);
        return count;
    }
};

bool responseFraming(HTTPClient& http, bool& chunked) {
    String type;
    unsigned contentTypes = 0;
    unsigned lengths = 0;
    unsigned encodings = 0;
    for (int i = 0; i < http.headers(); ++i) {
        const String name = http.headerName(i);
        if (name.equalsIgnoreCase("Content-Type")) {
            if (++contentTypes != 1) return false;
            type = http.header(i);
        } else if (name.equalsIgnoreCase("Content-Encoding")) {
            return false;
        } else if (name.equalsIgnoreCase("Transfer-Encoding")) {
            if (++encodings != 1 || !http.header(i).equalsIgnoreCase("chunked")) return false;
        } else if (name.equalsIgnoreCase("Content-Length")) {
            const String length = http.header(i);
            if (++lengths != 1 || !length.length() || strspn(length.c_str(), "0123456789") != length.length()
                || length.toInt() > static_cast<long>(MAX_BODY)) return false;
        }
    }

    const int parameters = type.indexOf(';');
    if (parameters >= 0) type.remove(parameters);
    type.trim();
    chunked = encodings != 0;
    return type.equalsIgnoreCase("application/json")
        && (chunked ? !lengths : lengths && http.getSize() > 0 && http.getSize() <= static_cast<int>(MAX_BODY));
}

Error httpFailure(int code, const Transfer& transfer, uint32_t elapsed, int tlsError) {
    if (transfer.timedOut || tlsError == MBEDTLS_ERR_SSL_TIMEOUT ||
        (code == HTTPC_ERROR_CONNECTION_REFUSED && !tlsError && elapsed >= CONNECT_TIMEOUT_MS)) {
        return Error::Timeout;
    }
    if (transfer.oversized || code == HTTPC_ERROR_NO_HTTP_SERVER || code == HTTPC_ERROR_ENCODING ||
        code == HTTPC_ERROR_STREAM_WRITE || code == HTTPC_ERROR_READ_TIMEOUT ||
        (transfer.sent && (code == HTTPC_ERROR_CONNECTION_LOST || code == HTTPC_ERROR_NOT_CONNECTED))) {
        return Error::InvalidResponse;
    }
    return Error::Network;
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

    unsigned long number = defaultPort;
    if (end != path) {
        if (*end != ':' || end + 1 == path || strspn(end + 1, "0123456789") != size_t(path - end - 1)) {
            return false;
        }
        number = strtoul(end + 1, nullptr, 10);
        if (!number || number > UINT16_MAX) return false;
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

struct VirtualDriveClient::Connection {
    Transfer transfer;
    std::unique_ptr<NetworkClient> socket;
    WiFiClientSecure* tls = nullptr;
    HTTPClient http;
    char host[254] = {};
    uint16_t port = 0;
    char token[129] = {};

    ~Connection() {
        if (socket) {
            socket->stop();
            http.end();
        }
        for (volatile char& byte : token) byte = 0;
    }
};

VirtualDriveClient::VirtualDriveClient() = default;
VirtualDriveClient::~VirtualDriveClient() = default;

void VirtualDriveClient::allowHttpForDevelopment() {
    allowHttp_ = true;
}

void VirtualDriveClient::allowInsecureTlsForDevelopment() {
    allowInsecureTls_ = true;
}

bool VirtualDriveClient::begin(const char* baseUrl, const char* token, const char* rootCA) {
    clearSession();
    if (!baseUrl || !token || !*token || (rootCA && !*rootCA)) {
        return fail(Error::InvalidArgument);
    }

    const bool secure = !strncmp(baseUrl, "https://", 8);
    if (secure ? (!rootCA && !allowInsecureTls_) : (strncmp(baseUrl, "http://", 7) || !allowHttp_ || rootCA)) {
        return fail(Error::InvalidArgument);
    }
    const size_t tokenLength = strnlen(token, 129);
    if (tokenLength >= 129) return fail(Error::InvalidArgument);
    for (size_t i = 0; i < tokenLength; ++i) {
        if (!alphaNumeric(token[i]) && token[i] != '-' && token[i] != '_') return fail(Error::InvalidArgument);
    }

    std::unique_ptr<Connection> next(new (std::nothrow) Connection);
    if (!next) return fail(Error::Network);
    if (!parseAuthority(baseUrl + (secure ? 8 : 7), secure ? 443 : 80,
                        next->host, sizeof(next->host), next->port)) {
        return fail(Error::InvalidArgument);
    }

    if (secure) {
        next->tls = new (std::nothrow) SessionSocket<WiFiClientSecure>(next->transfer);
        next->socket.reset(next->tls);
        if (!next->tls) return fail(Error::Network);
        next->tls->setHandshakeTimeout(HANDSHAKE_TIMEOUT_S);
        if (rootCA) {
            next->tls->setCACert(rootCA);
        } else {
            next->tls->setInsecure();
        }
    } else {
        next->socket.reset(new (std::nothrow) SessionSocket<NetworkClient>(next->transfer));
        if (!next->socket) return fail(Error::Network);
    }
    memcpy(next->token, token, tokenLength + 1);
    next->http.setFollowRedirects(HTTPC_DISABLE_FOLLOW_REDIRECTS);
    next->http.setAcceptEncoding("identity");
    next->http.setConnectTimeout(CONNECT_TIMEOUT_MS);
    next->http.collectAllHeaders();
    connection_ = std::move(next);
    return true;
}

void VirtualDriveClient::clearSession() {
    connection_.reset();
    error_ = {};
    state_ = ModbusState::Unknown;
}

void VirtualDriveClient::end() {
    clearSession();
    allowHttp_ = false;
    allowInsecureTls_ = false;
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
    if (!connection_) {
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

    auto& session = *connection_;
    auto& http = session.http;
    auto& socket = *session.socket;
    auto& transfer = session.transfer;
    transfer = {};
    const uint32_t started = millis();
    const char* route = routes[static_cast<unsigned>(operation)];
    if (!http.begin(socket, session.host, session.port, route, session.tls != nullptr)) {
        socket.stop();
        return fail(Error::Network);
    }
    http.setReuse(true);
    http.setTimeout(RESPONSE_TIMEOUT_MS);
    http.setAuthorizationType("Bearer");
    http.setAuthorization(session.token);
    http.addHeader("Accept", "application/json");

    int result;
    if (payload.length()) {
        http.addHeader("Content-Type", "application/json");
        result = http.POST(reinterpret_cast<uint8_t*>(payload.begin()), payload.length());
    } else {
        result = http.GET();
    }
    error_.writeOutcomeUnknown = writing && transfer.sent;
    error_.reusedConnection = transfer.sent && !transfer.opened;
    error_.httpStatus = result > 0 ? result : 0;

    auto finish = [&](Error reason) {
        error_.durationMs = millis() - started;
        if (result < 0) error_.httpClientError = result;
        if (reason != Error::None && reason != Error::Http) socket.stop();
        return reason == Error::None || fail(reason);
    };
    auto transportFailure = [&]() {
        if (session.tls && result < 0) {
            char description[1];
            const int native = session.tls->lastError(description, sizeof(description));
            if (native < 0) error_.tlsError = native;
        }
        return finish(httpFailure(result, transfer, millis() - started, error_.tlsError));
    };
    if (result <= 0 || transfer.timedOut || transfer.oversized) return transportFailure();

    bool chunked = false;
    if (result < 200 || (result >= 300 && result < 400) || result > 599 || !responseFraming(http, chunked)) {
        return finish(Error::InvalidResponse);
    }
    // O core encerra a leitura na linha do chunk zero. Os trailers podem
    // chegar depois, então só reaproveitamos respostas com Content-Length.
    error_.chunkedResponse = chunked;
    http.setReuse(!chunked);
    ResponseBody body;
    body.setTimeout(0);
    result = http.writeToStream(&body);
    if (result < 0 || transfer.timedOut || transfer.oversized) return transportFailure();

    const size_t arrayCapacity = operation == Operation::Read ? JSON_ARRAY_SIZE(count) : 0;
    DynamicJsonDocument json(JSON_OBJECT_SIZE(7) + arrayCapacity + body.length());
    if (deserializeJson(json, static_cast<Stream&>(body), DeserializationOption::NestingLimit(4))
        || strspn(body.c_str(), " \t\r\n") != body.length() || !json["ok"].is<bool>()) {
        return finish(Error::InvalidResponse);
    }
    if (error_.httpStatus != 200) {
        const auto error = json["error"].as<JsonObjectConst>();
        const auto code = error["code"].as<JsonString>();
        const auto message = error["message"].as<JsonString>();
        const char* knownCode = bridgeCode(error_.httpStatus, code);
        if (json["ok"].as<bool>() || !knownCode || message.isNull() || !*message.c_str()) {
            return finish(Error::InvalidResponse);
        }
        const auto exception = error["modbus_exception"];
        const bool hasException = !strcmp(knownCode, "modbus_exception");
        if (hasException ? (!exception.is<uint8_t>() || !exception.as<uint8_t>())
                         : error.containsKey("modbus_exception")) {
            return finish(Error::InvalidResponse);
        }
        const auto outcome = error["write_outcome"].as<JsonString>();
        const bool unknown = error.containsKey("write_outcome");
        if (unknown && (!writing || hasException || !matches(outcome, "unknown"))) {
            return finish(Error::InvalidResponse);
        }
        error_.bridgeCode = knownCode;
        error_.modbusException = exception.as<uint8_t>();
        error_.writeOutcomeUnknown = unknown;
        return finish(Error::Http);
    }

    if (!json["ok"].as<bool>() || json.containsKey("error")) {
        return finish(Error::InvalidResponse);
    }
    if (operation == Operation::Health) {
        const auto version = json["api_version"].as<JsonString>();
        const auto modbus = json["modbus"].as<JsonString>();
        if (!matches(version, "1")) {
            return finish(Error::InvalidResponse);
        }
        if (matches(modbus, "connected")) {
            state_ = ModbusState::Connected;
        } else if (matches(modbus, "disconnected")) {
            state_ = ModbusState::Disconnected;
        } else if (matches(modbus, "unknown")) {
            state_ = ModbusState::Unknown;
        } else {
            return finish(Error::InvalidResponse);
        }
    } else {
        if (!json["address"].is<uint16_t>() || json["address"].as<uint16_t>() != address) {
            return finish(Error::InvalidResponse);
        }
        if (writing) {
            if (!json["count"].is<uint16_t>() || json["count"].as<uint16_t>() != count) {
                return finish(Error::InvalidResponse);
            }
        } else {
            const auto values = json["values"].as<JsonArrayConst>();
            if (values.size() != count) {
                return finish(Error::InvalidResponse);
            }
            for (const auto value : values) {
                if (!value.is<uint16_t>()) {
                    return finish(Error::InvalidResponse);
                }
            }
            for (const auto value : values) {
                *output++ = value.as<uint16_t>();
            }
        }
    }
    error_.writeOutcomeUnknown = false;
    return finish(Error::None);
}
