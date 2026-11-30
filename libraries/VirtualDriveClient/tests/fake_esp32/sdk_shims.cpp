#include "Arduino.h"
#include "base64.h"
#include "stdlib_noniso.h"

// Conversões que a libc do ESP32 fornece ao String do core.
char* itoa(int value, char* buffer, int base) { return ltoa(value, buffer, base); }
char* utoa(unsigned int value, char* buffer, int base) { return ultoa(value, buffer, base); }

// Exigido para vincular a API legada. O Bridge usa Bearer.
String base64::encode(const String&) { abort(); }
