#ifndef LAB06_TLS_POLICY_H
#define LAB06_TLS_POLICY_H

#include <esp_arduino_version.h>
#include <esp_idf_version.h>
#include <mbedtls/build_info.h>
#include <sdkconfig.h>

// A combinação do pacote oficial ESP32 mantém TLS 1.2 e exclui o caminho TLS 1.3.
#if !defined(CONFIG_IDF_TARGET_ESP32) || ESP_ARDUINO_VERSION != ESP_ARDUINO_VERSION_VAL(3, 3, 13) || \
    ESP_IDF_VERSION != ESP_IDF_VERSION_VAL(5, 5, 6) || MBEDTLS_VERSION_NUMBER != 0x03060700 || \
    !defined(CONFIG_MBEDTLS_SSL_PROTO_TLS1_2) || !defined(MBEDTLS_SSL_PROTO_TLS1_2) || \
    defined(CONFIG_MBEDTLS_SSL_PROTO_TLS1_3) || defined(MBEDTLS_SSL_PROTO_TLS1_3)
#error "LAB06: compile com ESP32 classico, Arduino 3.3.13, IDF 5.5.6 e Mbed TLS 3.6.7 somente TLS 1.2."
#endif

#endif
