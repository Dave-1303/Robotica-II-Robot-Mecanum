// P1a: revisar los cables Teensy -> drivers, sin mover los motores
// Pone en ALTO un pin a la vez y dice en que pin del driver se debe medir ~3 V.
// Hacerla SIN bateria: asi los motores no se pueden mover.

const int N = 12;
const int PINES[N] = {2, 6, 7, 3, 8, 9, 4, 10, 11, 5, 24, 25};
const char *NOMBRES[N] = {
  "ENA delantero (rueda 1)", "IN1 delantero (rueda 1)", "IN2 delantero (rueda 1)",
  "ENB delantero (rueda 2)", "IN3 delantero (rueda 2)", "IN4 delantero (rueda 2)",
  "ENA trasero (rueda 4)",   "IN1 trasero (rueda 4)",   "IN2 trasero (rueda 4)",
  "ENB trasero (rueda 3)",   "IN3 trasero (rueda 3)",   "IN4 trasero (rueda 3)"
};

void setup() {
  for (int i = 0; i < N; i++) {
    pinMode(PINES[i], OUTPUT);
    digitalWrite(PINES[i], LOW);
  }
  Serial.begin(115200);
}

void loop() {
  for (int i = 0; i < N; i++) {
    digitalWrite(PINES[i], HIGH);
    Serial.print("Pin ");
    Serial.print(PINES[i]);
    Serial.print(" en ALTO -> ~3 V en ");
    Serial.println(NOMBRES[i]);
    delay(2000);
    digitalWrite(PINES[i], LOW);
  }
  Serial.println("--- otra vuelta ---");
}
