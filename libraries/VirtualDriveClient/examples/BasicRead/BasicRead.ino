#include <Arduino.h>
#include <VirtualDriveClient.h>
#include "connection.h"

// Configure a URL, o PEM confiável e o servidor NTP.
// Wi-Fi e token são informados no Monitor Serial após gravar.
const char* BRIDGE_URL = "https://bridge.example.invalid/api/v1";
const char* ROOT_CA = "";
const char* NTP_SERVER = "ntp.example.invalid";
constexpr bool USE_HTTP_DEV = false;  // HTTP somente em laboratório isolado.
VirtualDriveClient drive;
bool monitoring = false;

void setup() {
    Serial.begin(115200);
    monitoring = connectWiFi() && configureBridge(drive, BRIDGE_URL, ROOT_CA, NTP_SERVER, USE_HTTP_DEV);
}

void loop() {
    if (monitoring) {
        uint16_t frequency;
        // FC03: P0005 tem resolução de 0,1 Hz.
        if (drive.readHreg(5, &frequency)) {
            Serial.printf("P0005 = %.1f Hz\n", frequency / 10.0);
        } else {
            reportError(drive, "Leitura de P0005");
            drive.end();
            monitoring = false;
        }
    }
    delay(1000);
}
