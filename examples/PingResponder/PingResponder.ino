/*
 * PingResponder — mcupeek example sketch
 * ======================================
 * Minimal line-command responder for testing mcupeek:
 *
 *   mcupeek monitor          -> watch the boot line and replies
 *   mcupeek send PING        -> PONG uptime=...s
 *   mcupeek send HELP        -> command list
 *
 * Works on ESP8266/ESP32 and plain Arduino (AVR) — only Serial is used.
 * Baud: 115200 (mcupeek default).
 *
 * Upload with:
 *   mcupeek upload examples/PingResponder --fqbn esp8266:esp8266:nodemcuv2 --port COM3
 */

unsigned long bootMs = 0;

void setup() {
    Serial.begin(115200);
    bootMs = millis();
    delay(200);
    Serial.println("PingResponder ready — type PING or HELP");
}

void loop() {
    if (!Serial.available()) {
        return;
    }
    String cmd = Serial.readStringUntil('\n');
    cmd.trim();
    cmd.toUpperCase();
    if (cmd.length() == 0) {
        return;
    }
    if (cmd == "PING") {
        Serial.print("PONG uptime=");
        Serial.print((millis() - bootMs) / 1000);
        Serial.println("s");
    } else if (cmd == "HELP" || cmd == "?") {
        Serial.println("PING   -> PONG + uptime");
        Serial.println("HELP   -> this list");
        Serial.println("UPTIME -> seconds since boot");
    } else if (cmd == "UPTIME") {
        Serial.print((millis() - bootMs) / 1000);
        Serial.println("s");
    } else {
        Serial.print("UNKNOWN: ");
        Serial.println(cmd);
    }
}
