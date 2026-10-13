  // Teensy 4.1 — Prueba de velocidad de una rueda
  // Canal A -> pin 2
  // Canal B -> pin 3
  // GND del encoder -> GND del Teensy
  // Las señales A/B deben ser compatibles con 3.3 V.

  // ---- Pines ----
  const int PIN_ENC_A = 28;
  const int PIN_ENC_B = 29;

  // ---- Parámetros ----
  const float CUENTAS_POR_VUELTA = 900.0f;
  const unsigned long PERIODO_MS = 50;
  const float DOS_PI = 6.28318530718f;

  // ---- Variables ----
  volatile long cuentas = 0;
  long cuentasAnteriores = 0;
  unsigned long tAnterior = 0;

  // ---- Lectura del encoder en 4X ----
  void isrA() {
    if (digitalRead(PIN_ENC_A) == digitalRead(PIN_ENC_B)) {
      cuentas++;
    } else {
      cuentas--;
    }
  }

  void isrB() {
    if (digitalRead(PIN_ENC_A) != digitalRead(PIN_ENC_B)) {
      cuentas++;
    } else {
      cuentas--;
    }
  }

  void setup() {
    // INPUT supone que los pull-up del encoder ya están verificados.
    pinMode(PIN_ENC_A, INPUT);
    pinMode(PIN_ENC_B, INPUT);

    attachInterrupt(digitalPinToInterrupt(PIN_ENC_A), isrA, CHANGE);
    attachInterrupt(digitalPinToInterrupt(PIN_ENC_B), isrB, CHANGE);

    Serial.begin(115200);
    tAnterior = millis();
  }

  void loop() {
    // Enviar 'r' para reiniciar el conteo y la medición.
    if (Serial.available() > 0) {
      char comando = Serial.read();

      if (comando == 'r') {
        noInterrupts();
        cuentas = 0;
        cuentasAnteriores = 0;
        tAnterior = millis();
        interrupts();
      }
    }

    // ---- Bucle temporizado: cada 50 ms ----
    unsigned long ahora = millis();

    if (ahora - tAnterior >= PERIODO_MS) {
      // Copiar cuentas y tiempo sin que intervenga el encoder.
      noInterrupts();
      long cuentasActuales = cuentas;
      ahora = millis();
      interrupts();

      // Tiempo realmente transcurrido, en segundos.
      float dt = (ahora - tAnterior) / 1000.0f;

      // Cuentas registradas durante este intervalo.
      long deltaCuentas = cuentasActuales - cuentasAnteriores;

      // Velocidad angular de la rueda: rad/s.
      float omega = DOS_PI * deltaCuentas
                    / (CUENTAS_POR_VUELTA * dt);

      // Velocidad de la rueda: revoluciones por minuto.
      float rpm = 60.0f * deltaCuentas
                  / (CUENTAS_POR_VUELTA * dt);

      // Guardar datos para el siguiente intervalo.
      cuentasAnteriores = cuentasActuales;
      tAnterior = ahora;

      // Mostrar resultados.
      Serial.print("cuentas=");
      Serial.print(cuentasActuales);

      Serial.print("  delta=");
      Serial.print(deltaCuentas);

      Serial.print("  dt_ms=");
      Serial.print(dt * 1000.0f, 1);

      Serial.print("  omega_rad_s=");
      Serial.print(omega, 4);

      Serial.print("  rpm=");
      Serial.println(rpm, 2);
    }
  }