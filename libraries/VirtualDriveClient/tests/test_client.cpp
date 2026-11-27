#include "VirtualDriveClient.h"

#include "Arduino.h"

#include <cassert>
#include <cstring>
#include <iostream>
#include <string>

#if defined(__SANITIZE_ADDRESS__)
extern "C" size_t __sanitizer_get_current_allocated_bytes();
#endif

namespace {

using Error = VirtualDriveClient::Error;
using State = VirtualDriveClient::ModbusState;

constexpr const char* HTTP_URL = "http://127.0.0.1:8080/api/v1";
constexpr const char* HTTPS_URL = "https://bridge.example.invalid:8443/api/v1/";
constexpr const char* TOKEN = "token-ficticio_1";
constexpr const char* CA = "CA fictícia para o dublê";

void respond(const std::string& body, int status = 200) {
    socket = {};
    socket.response = "HTTP/1.1 " + std::to_string(status) + " Teste\r\n"
        "Content-Type: application/json\r\nContent-Length: " + std::to_string(body.size())
        + "\r\nConnection: close\r\n\r\n" + body;
}

void configure(VirtualDriveClient& drive) {
    drive.allowHttpForDevelopment();
    assert(drive.begin(HTTP_URL, TOKEN));
}

void assertRequest(const std::string& method, const std::string& route, const std::string& body = "") {
    assert(socket.request.find(method + " /api/v1" + route + " HTTP/1.1\r\n") == 0);
    assert(socket.request.find("Authorization: Bearer token-ficticio_1\r\n") != std::string::npos);
    const auto separator = socket.request.find("\r\n\r\n");
    assert(separator != std::string::npos);
    assert(socket.request.substr(separator + 4) == body);
    if (!body.empty()) {
        assert(socket.request.find("Content-Type: application/json\r\n") != std::string::npos);
        assert(socket.request.find("Content-Length: " + std::to_string(body.size()) + "\r\n")
               != std::string::npos);
    }
    assert(socket.requests == 1);
    assert(socket.closes == 1);
    assert(socket.plainConnections + socket.secureConnections == 1);
}

void testOperations() {
    VirtualDriveClient drive;
    configure(drive);
    uint16_t values[] = {0, 0};
    respond(R"({"ok":true,"address":680,"values":[513,61440]})");
    assert(drive.readHreg(680, values, 2));
    assert(values[0] == 513 && values[1] == 61440);
    assertRequest("POST", "/modbus/read", R"({"address":680,"count":2})");

    respond(R"({"ok":true,"address":100,"count":1})");
    assert(drive.writeHreg(100, 50));
    assertRequest("POST", "/modbus/write", R"({"address":100,"value":50})");

    const uint16_t command[] = {23, 4096};
    respond(R"({"ok":true,"address":684,"count":2})");
    assert(drive.writeHreg(684, command, 2));
    assertRequest("POST", "/modbus/write-multiple", R"({"address":684,"values":[23,4096]})");
    assert(!drive.lastError().writeOutcomeUnknown);
    assert(drive.lastError().httpStatus == 200);
}

void testConfigurationAndTls() {
    socket = {};
    VirtualDriveClient drive;
    assert(!drive.begin(HTTP_URL, TOKEN));
    assert(!drive.begin(HTTPS_URL, TOKEN));
    assert(!drive.begin(HTTPS_URL, TOKEN, ""));
    assert(!drive.health() && drive.lastError().kind == Error::NotConfigured);

    drive.allowHttpForDevelopment();
    for (const char* url : {"http://bridge.example.invalid/api/v1?token=x",
                           "https://user@bridge.example.invalid/api/v1",
                           "https://bridge.example.invalid:65536/api/v1",
                           "https://bridge.example.invalid:0/api/v1",
                           "https://bridge.example.invalid/other",
                           "https://bad\r\nhost/api/v1"}) {
        assert(!drive.begin(url, TOKEN, CA));
    }
    assert(!drive.begin(HTTPS_URL, "token\r\nHost: outro", CA));
    assert(!drive.begin(HTTPS_URL, std::string(129, 'a').c_str(), CA));
    assert(socket.requests == 0 && socket.secureConnections == 0 && socket.plainConnections == 0);
    assert(drive.begin(HTTPS_URL, TOKEN, CA));

    respond(R"({"ok":true,"api_version":"1","modbus":"connected"})");
    assert(drive.health() && drive.modbusState() == State::Connected);
    assertRequest("GET", "/health");
    assert(socket.request.find("Host: bridge.example.invalid:8443\r\n") != std::string::npos);
    assert(socket.ca == CA && socket.hostname == "bridge.example.invalid" && socket.port == 8443);
    assert(socket.connectionTimeout == 10000);
    assert(socket.handshakeTimeout == 60);

    respond(R"({"ok":true,"api_version":"1","modbus":"disconnected"})");
    assert(drive.health() && drive.modbusState() == State::Disconnected);
    respond(R"({"ok":true,"api_version":1,"modbus":"connected"})");
    assert(!drive.health() && drive.modbusState() == State::Disconnected);
    respond(R"({"ok":true,"api_version":"1","modbus":"unknown"})");
    assert(drive.health() && drive.modbusState() == State::Unknown);

    socket = {};
    socket.trustedTls = false;
    assert(!drive.writeHreg(100, 50));
    assert(drive.lastError().kind == Error::Network);
    assert(!drive.lastError().writeOutcomeUnknown);
    assert(drive.lastError().httpClientError == -1 && drive.lastError().tlsError == -29312);
    assert(socket.requests == 0 && socket.secureConnections == 1 && socket.plainConnections == 0);

    assert(!drive.begin(HTTPS_URL, TOKEN));
    assert(!drive.health() && drive.lastError().kind == Error::NotConfigured);
    drive.end();
    assert(!drive.begin(HTTP_URL, TOKEN));
}

void testLimits() {
    VirtualDriveClient drive;
    configure(drive);
    socket = {};
    uint16_t values[126] = {};
    assert(!drive.readHreg(0, nullptr) && !drive.readHreg(0, values, 0));
    assert(!drive.readHreg(0, values, 126) && !drive.readHreg(849, values, 2));
    assert(!drive.readHreg(65535, values, 2));
    assert(!drive.writeHreg(0, nullptr, 1) && !drive.writeHreg(0, values, 0));
    assert(!drive.writeHreg(0, values, 124) && !drive.writeHreg(65535, values, 2));
    assert(socket.requests == 0 && socket.plainConnections == 0);
    assert(drive.lastError().kind == Error::InvalidArgument);

    std::string data = "65535";
    for (int i = 1; i < 125; ++i) {
        data += ",65535";
    }
    respond("{\"ok\":true,\"address\":725,\"values\":[" + data + "]}");
    assert(drive.readHreg(725, values, 125));
    assert(values[0] == 65535 && values[124] == 65535 && values[125] == 0);

    std::string fullBody = R"({"ok":true,"address":5,"values":[300]})";
    fullBody.resize(1024, ' ');
    respond(fullBody);
    assert(drive.readHreg(5, values) && values[0] == 300);
    fullBody += ' ';
    respond(fullBody);
    assert(!drive.readHreg(5, values) && drive.lastError().kind == Error::InvalidResponse);
    assert(values[0] == 300);

    respond(R"({"ok":false,"error":{"code":"address_not_allowed","message":"Fora do escopo."}})", 403);
    assert(!drive.writeHreg(0, values, 123));
    assert(drive.lastError().kind == Error::Http);
    assert(!drive.lastError().writeOutcomeUnknown);
    assert(socket.requests == 1);
}

void testInvalidReadResponsesPreserveBuffer() {
    VirtualDriveClient drive;
    configure(drive);
    const char* bodies[] = {
        R"({"ok":true,"address":680,"values":[1,2])",
        R"({"ok":true,"address":680,"values":[1,2]}invalid)",
        R"({"ok":true,"address":680,"values":[1,-1]})",
        R"({"ok":true,"address":680,"values":[1,65536]})",
        R"({"ok":true,"address":680,"values":[1,2.0]})",
        R"({"ok":true,"address":680,"values":[1,"2"]})",
        R"({"ok":true,"address":680,"values":[1,true]})",
        R"({"ok":true,"address":"680","values":[1,2]})",
        R"({"ok":true,"address":681,"values":[1,2]})",
        R"({"ok":true,"address":680,"values":[1]})",
        R"({"ok":true,"address":680,"values":[1,2,3]})",
        R"({"ok":1,"address":680,"values":[1,2]})",
        R"({"ok":true,"address":680,"address":681,"values":[1,2]})",
        R"({"ok":true,"address":680,"values":[1,2]}{"ok":true})",
        R"({"ok":true,"address":680,"values":[1,{}]})"
    };
    for (const char* body : bodies) {
        uint16_t values[] = {42, 43};
        respond(body);
        assert(!drive.readHreg(680, values, 2));
        assert(drive.lastError().kind == Error::InvalidResponse);
        assert(values[0] == 42 && values[1] == 43);
    }
}

void testHttpErrors() {
    VirtualDriveClient drive;
    configure(drive);
    respond(R"({"ok":false,"error":{"code":"unauthorized","message":"Token inválido."}})", 401);
    assert(!drive.writeHreg(100, 50));
    auto error = drive.lastError();
    assert(error.kind == Error::Http && error.httpStatus == 401);
    assert(!strcmp(error.bridgeCode, "unauthorized") && !error.writeOutcomeUnknown);
    assert(socket.requests == 1);

    respond(R"({"ok":false,"error":{"code":"modbus_exception","message":"Rejeitado.","modbus_exception":2}})", 422);
    assert(!drive.writeHreg(100, 50));
    error = drive.lastError();
    assert(error.kind == Error::Http && error.httpStatus == 422 && error.modbusException == 2);
    assert(!error.writeOutcomeUnknown);

    for (const char* code : {"rate_limited", "busy"}) {
        respond(std::string(R"({"ok":false,"error":{"code":")") + code + R"(","message":"Aguarde."}})", 429);
        assert(!drive.writeHreg(100, 50));
        error = drive.lastError();
        assert(error.kind == Error::Http && error.httpStatus == 429);
        assert(!strcmp(error.bridgeCode, code) && !error.writeOutcomeUnknown);
        assert(socket.requests == 1);
    }

    respond(R"({"ok":false,"error":{"code":"modbus_timeout","message":"Sem resposta.","write_outcome":"unknown"}})", 504);
    assert(!drive.writeHreg(100, 50));
    assert(drive.lastError().writeOutcomeUnknown && socket.requests == 1);
    assert(drive.lastError().kind == Error::Http && drive.lastError().httpStatus == 504);

    respond(R"({"ok":false,"error":{"code":"modbus_timeout","message":"Sem resposta."}})", 504);
    assert(!drive.writeHreg(100, 50));
    assert(!drive.lastError().writeOutcomeUnknown);
}

void testProxyFraming() {
    VirtualDriveClient drive;
    configure(drive);
    const std::string head = "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n"
        "CF-Ray: teste\r\nTransfer-Encoding: chunked\r\n";
    const std::string success = "a\r\n{\"ok\":true\r\n1b\r\n,\"address\":100,\"count\":1}  \r\n0\r\n\r\n";
    socket = {};
    socket.response = head + "\r\n" + success;
    assert(drive.writeHreg(100, 50));
    assert(socket.request.find("Accept-Encoding: identity\r\n") != std::string::npos);
    assert(socket.requests == 1 && !drive.lastError().writeOutcomeUnknown);

    socket = {};
    socket.response = head + "\r\n" + success;
    socket.pauseAt = socket.response.find("{");
    socket.resumeAt = 150;
    assert(drive.writeHreg(100, 50));
    assert(socket.now >= socket.resumeAt && socket.requests == 1);

    std::string overhead;
    for (int index = 0; index < 600; ++index) {
        overhead += "1\r\nx\r\n";
    }
    const std::string invalid[] = {
        "Content-Length: 36\r\n\r\n" + success,
        "Content-Encoding: gzip\r\n\r\n" + success,
        "Transfer-Encoding: chunked\r\n\r\n" + success,
        "\r\n401\r\n",
        "\r\n10\r\n{\"truncated\":",
        "\r\n" + overhead + "0\r\n\r\n",
        "\r\n401\r\n" + std::string(1025, 'a') + "\r\n0\r\n\r\n",
    };
    for (const auto& body : invalid) {
        socket = {};
        socket.response = head + body;
        assert(!drive.writeHreg(100, 50));
        if (drive.lastError().kind != Error::InvalidResponse) {
            std::cerr << "Framing: " << body.substr(0, 24) << " erro=" << int(drive.lastError().kind)
                      << " status=" << drive.lastError().httpStatus << " t=" << socket.now
                      << " bytes=" << socket.received << '\n';
        }
        assert(drive.lastError().kind == Error::InvalidResponse);
        assert(drive.lastError().writeOutcomeUnknown && socket.requests == 1);
    }
    respond("<html>Gateway indisponível</html>", 502);
    const auto type = socket.response.find("application/json");
    socket.response.replace(type, strlen("application/json"), "text/html");
    assert(!drive.writeHreg(100, 50));
    assert(drive.lastError().kind == Error::InvalidResponse);
    assert(drive.lastError().writeOutcomeUnknown && socket.requests == 1);

    socket = {};
    socket.response = head + "\r\n" + success;
    socket.pauseAt = socket.response.find("{");
    socket.resumeAt = 40000;
    assert(!drive.writeHreg(100, 50));
    assert(drive.lastError().kind == Error::Timeout);
    assert(drive.lastError().writeOutcomeUnknown && socket.requests == 1);
}

void testAmbiguousWritesAndWireLimits() {
    VirtualDriveClient drive;
    configure(drive);
    for (const auto& response : {
            std::string("HTTP/1.1 307 Temporary Redirect\r\nLocation: https://other.invalid/\r\n\r\n"),
            std::string("HTTP/1.1 200 OK\r\nContent-Length: 1040\r\n\r\n"),
            std::string("HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n"),
            std::string("HTTP/1.1 200 OK\r\nContent-Length: 5\r\nContent-Length: 10\r\n\r\n"),
            std::string("HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: 44\r\n\r\n{\"ok\":"),
            std::string("HTTP/1.1 200 OK\r\nX-Large: ") + std::string(2048, 'a') + "\r\n\r\n"
        }) {
        socket = {};
        socket.response = response;
        assert(!drive.writeHreg(100, 50));
        assert(drive.lastError().kind == Error::InvalidResponse);
        assert(drive.lastError().writeOutcomeUnknown && socket.requests == 1);
        assert(socket.plainConnections == 1 && socket.secureConnections == 0);
    }

    respond(R"({"ok":true,"address":100,"count":2})");
    assert(!drive.writeHreg(100, 50));
    assert(drive.lastError().kind == Error::InvalidResponse);
    assert(drive.lastError().writeOutcomeUnknown);

    socket = {};
    socket.failWrite = true;
    assert(!drive.writeHreg(100, 50));
    assert(drive.lastError().kind == Error::Network);
    assert(drive.lastError().writeOutcomeUnknown && socket.requests == 1);

    socket = {};
    socket.stall = true;
    assert(!drive.writeHreg(100, 50));
    assert(drive.lastError().kind == Error::Timeout);
    assert(socket.now >= 30000 && socket.now < 30500);
    assert(drive.lastError().writeOutcomeUnknown && socket.requests == 1);

    respond(R"({"ok":true,"address":100,"count":1})");
    socket.readLatency = 400;
    assert(!drive.writeHreg(100, 50));
    assert(drive.lastError().kind == Error::Timeout);
    assert(socket.now >= 30000 && socket.now < 30500);
    assert(socket.received < socket.response.size());
    assert(drive.lastError().writeOutcomeUnknown && socket.requests == 1);

    socket = {};
    socket.failPayload = true;
    assert(!drive.writeHreg(100, 50));
    assert(drive.lastError().kind == Error::Network);
    assert(drive.lastError().writeOutcomeUnknown && socket.requests == 1);

    socket = {};
    socket.networkAvailable = false;
    assert(!drive.writeHreg(100, 50));
    assert(drive.lastError().kind == Error::Network);
    assert(!drive.lastError().writeOutcomeUnknown && socket.requests == 0);
}

void testRepeatedRequests() {
    VirtualDriveClient drive;
    assert(drive.begin(HTTPS_URL, TOKEN, CA));
#if defined(__SANITIZE_ADDRESS__)
    size_t before = 0;
#endif
    for (int i = -10; i < 500; ++i) {
#if defined(__SANITIZE_ADDRESS__)
        if (i == 0) {
            socket = {};
            before = __sanitizer_get_current_allocated_bytes();
        }
#endif
        respond(R"({"ok":true,"address":5,"values":[300]})");
        uint16_t value = 0;
        assert(drive.readHreg(5, &value) && value == 300);
        assert(socket.secureConnections == 1 && socket.closes == 1);
        assert(socket.requests == 1);
        respond(R"({"ok":false,"error":{"code":"busy","message":"Aguarde."}})", 429);
        assert(!drive.writeHreg(100, 50));
        assert(drive.lastError().kind == Error::Http && !drive.lastError().writeOutcomeUnknown);
        assert(socket.secureConnections == 1 && socket.closes == 1);
        assert(socket.requests == 1);
    }
#if defined(__SANITIZE_ADDRESS__)
    socket = {};
    const size_t after = __sanitizer_get_current_allocated_bytes();
    std::cerr << "Heap ativo no host após 1000 requisições: " << before << " -> " << after << " bytes\n";
    assert(after <= before);
#endif
}

void testKeepAliveAndOptIn() {
    VirtualDriveClient drive;
    assert(!drive.begin(HTTPS_URL, TOKEN));
    drive.allowInsecureTlsForDevelopment();
    assert(drive.begin(HTTPS_URL, TOKEN));
    socket = {};
    socket.trustedTls = false;
    socket.connectLatency = 1200;
    const std::string body = R"({"ok":true,"address":100,"count":1})";
    const std::string keep = "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: "
        + std::to_string(body.size()) + "\r\n\r\n" + body;
    auto nextResponse = [&](const std::string& response) {
        socket.response = response;
        socket.received = 0;
        socket.request.clear();
        socket.responseAfterRequests = socket.requests + 1;
    };

    nextResponse(keep);
    assert(drive.writeHreg(100, 50));
    assert(socket.secureConnections == 1 && socket.closes == 0 && socket.insecure);
    const auto cold = drive.lastError();
    assert(!cold.reusedConnection && cold.durationMs >= 1200);

    nextResponse(keep);
    assert(drive.writeHreg(100, 51));
    assert(socket.secureConnections == 1 && socket.requests == 2);
    assert(drive.lastError().reusedConnection && drive.lastError().durationMs < cold.durationMs);

    nextResponse(keep);
    socket.failWrite = true;
    assert(!drive.writeHreg(100, 52));
    assert(drive.lastError().writeOutcomeUnknown && drive.lastError().reusedConnection);
    assert(socket.secureConnections == 1 && socket.requests == 3 && socket.closes == 1);

    socket.failWrite = false;
    nextResponse(keep);
    assert(drive.writeHreg(100, 53));
    assert(socket.secureConnections == 2 && !drive.lastError().reusedConnection);

    const std::string close = "HTTP/1.1 200 OK\r\nConnection: close\r\n" + keep.substr(17);
    nextResponse(close);
    assert(drive.writeHreg(100, 54));
    assert(socket.secureConnections == 2 && socket.closes == 2);
    nextResponse(keep);
    assert(drive.writeHreg(100, 55));
    assert(socket.secureConnections == 3);

    socket.peerClosed = true;
    // O próximo connect abre uma conexão nova após observar o FIN.
    nextResponse(keep);
    assert(drive.writeHreg(100, 56));
    assert(socket.secureConnections == 4 && !drive.lastError().reusedConnection);

    nextResponse("HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nTransfer-Encoding: chunked\r\n\r\n"
                 "a\r\n{\"ok\":true\r\n1b\r\n,\"address\":100,\"count\":1}  \r\n0\r\n\r\n");
    assert(drive.writeHreg(100, 57));
    assert(socket.secureConnections == 4 && socket.closes == 4 && drive.lastError().reusedConnection);
    assert(drive.lastError().chunkedResponse);
    nextResponse(keep);
    assert(drive.writeHreg(100, 58));
    assert(socket.secureConnections == 5 && !drive.lastError().reusedConnection);

    drive.end();
    assert(socket.closes == 5);
    assert(!drive.begin(HTTPS_URL, TOKEN));

    drive.allowInsecureTlsForDevelopment();
    assert(drive.begin(HTTPS_URL, TOKEN, CA));  // Uma CA explícita prevalece.
    socket = {};
    socket.trustedTls = false;
    assert(!drive.writeHreg(100, 50));
    assert(!socket.insecure && socket.secureConnections == 1 && socket.requests == 0);
}

}  // namespace

int main() {
    testOperations();
    testConfigurationAndTls();
    testLimits();
    testInvalidReadResponsesPreserveBuffer();
    testHttpErrors();
    testAmbiguousWritesAndWireLimits();
    testProxyFraming();
    testRepeatedRequests();
    testKeepAliveAndOptIn();
    std::cout << "9 grupos de testes do VirtualDriveClient aprovados\n";
}
