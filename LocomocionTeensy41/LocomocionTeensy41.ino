// Arduino IDE 2 + Teensyduino: Board = Teensy 4.1, USB Type = Serial.
// Configuracion, interrupciones y funciones publicas en el archivo .h.
#include "LocomocionInterrupts.h"

void setup() {
  Locomocion::iniciar();
}

void loop() {
  Locomocion::actualizarUSB();
  // El control de ruedas / PID se agregara posteriormente.
}
