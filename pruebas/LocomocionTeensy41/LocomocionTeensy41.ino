// Copia de prueba del codigo de Cesar (5 oct). Solo cambia la CONFIGURACION del .h
// para el cableado del robot: boton 23, IR 22 y 21, pines de los drivers y frenado L298N.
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
