#!/usr/bin/env bash
set -euo pipefail

# Usa HTTPClient, String e Stream reais do core. Só o socket e o relógio são simulados.
core=$(realpath "$1/cores/esp32")
http=$(realpath "$1/libraries/HTTPClient/src")
json=$(realpath "$2")
tests=$(cd "$(dirname "$0")" && pwd)
fake="$tests/fake_esp32"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

# Os fontes precisam encontrar o Arduino.h de host antes do cabeçalho do ESP32.
cp "$http/HTTPClient.cpp" "$core"/{WString,Print,Stream,StreamString}.cpp "$core/stdlib_noniso.c" "$work/"
flags=(-fsanitize=address,undefined -fno-omit-frame-pointer -g -O1 -fno-pie)
includes=(-I "$fake" -isystem "$core" -isystem "$http" -isystem "$json")
gcc -std=gnu11 "${flags[@]}" "${includes[@]}" -c "$work/stdlib_noniso.c" -o "$work/stdlib_noniso.o"

for source in HTTPClient WString Print Stream StreamString; do
  g++ -std=gnu++17 "${flags[@]}" "${includes[@]}" -c "$work/$source.cpp" -o "$work/$source.o"
done

g++ -std=c++17 -Wall -Wextra -Werror -pedantic "${flags[@]}" "${includes[@]}" -no-pie \
  -DARDUINOJSON_ENABLE_ARDUINO_STREAM=1 -DARDUINOJSON_ENABLE_ARDUINO_STRING=1 \
  -I "$tests/../src" "$tests/../src/VirtualDriveClient.cpp" "$tests/test_client.cpp" \
  "$fake/sdk_shims.cpp" "$work"/*.o -o "$work/test-client"
ASAN_OPTIONS="${ASAN_OPTIONS:-detect_leaks=1}" UBSAN_OPTIONS=halt_on_error=1 "$work/test-client"
