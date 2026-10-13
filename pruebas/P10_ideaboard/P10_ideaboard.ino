// P10: primera prueba de la IdeaBoard (ESP32) -> serial y LED RGB
// El LED RGB (WS2812B) esta en IO2. Solo hace falta el cable USB-C.
// Placa en el IDE: "ESP32 Dev Module". Serial Monitor a 115200.

const int PIN_RGB = 2;

void setup() {
  Serial.begin(115200);
  delay(500);
  Serial.println("IdeaBoard lista");
  Serial.print("Chip: ");
  Serial.println(ESP.getChipModel());
  Serial.print("Nucleos: ");
  Serial.println(ESP.getChipCores());
  Serial.print("Flash (MB): ");
  Serial.println(ESP.getFlashChipSize() / (1024 * 1024));
}

void loop() {
  // rojo, verde, azul y apagado, con brillo bajo
  rgbLedWrite(PIN_RGB, 30, 0, 0);
  delay(500);
  rgbLedWrite(PIN_RGB, 0, 30, 0);
  delay(500);
  rgbLedWrite(PIN_RGB, 0, 0, 30);
  delay(500);
  rgbLedWrite(PIN_RGB, 0, 0, 0);
  delay(500);

  Serial.print("Segundos encendida: ");
  Serial.println(millis() / 1000);
}
