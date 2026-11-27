#ifndef VIRTUAL_DRIVE_CLIENT_H
#define VIRTUAL_DRIVE_CLIENT_H

#include <memory>
#include <stdint.h>

class VirtualDriveClient {
public:
    enum class Error {
        None,
        InvalidArgument,
        NotConfigured,
        Network,
        Timeout,
        InvalidResponse,
        Http
    };

    enum class ModbusState { Unknown, Connected, Disconnected };

    struct ErrorInfo {
        Error kind = Error::None;
        int httpStatus = 0;
        const char* bridgeCode = nullptr;
        uint8_t modbusException = 0;
        bool writeOutcomeUnknown = false;
        int httpClientError = 0;
        int tlsError = 0;
        uint32_t durationMs = 0;
        bool reusedConnection = false;
        bool chunkedResponse = false;
    };

    VirtualDriveClient();
    VirtualDriveClient(const VirtualDriveClient&) = delete;
    VirtualDriveClient& operator=(const VirtualDriveClient&) = delete;
    ~VirtualDriveClient();

    // Permite HTTP sem TLS em laboratório isolado até a chamada de end().
    void allowHttpForDevelopment();
    // Permite HTTPS sem CA até end(), somente quando begin() não recebe uma CA.
    void allowInsecureTlsForDevelopment();
    // Configura sem fazer I/O. A CA PEM deve permanecer válida até end() ou novo begin().
    bool begin(const char* baseUrl, const char* token, const char* rootCA = nullptr);
    bool readHreg(uint16_t address, uint16_t* values, uint16_t count = 1);
    bool writeHreg(uint16_t address, uint16_t value);
    bool writeHreg(uint16_t address, const uint16_t* values, uint16_t count);
    bool health();
    void end();

    ErrorInfo lastError() const { return error_; }
    ModbusState modbusState() const { return state_; }

private:
    enum class Operation { Health, Read, Write, WriteMultiple };

    bool request(Operation operation, uint16_t address, uint16_t count,
                 const uint16_t* input, uint16_t* output);
    bool fail(Error error);
    void clearSession();

    struct Connection;
    std::unique_ptr<Connection> connection_;
    bool allowHttp_ = false;
    bool allowInsecureTls_ = false;
    ErrorInfo error_;
    ModbusState state_ = ModbusState::Unknown;
};

#endif
