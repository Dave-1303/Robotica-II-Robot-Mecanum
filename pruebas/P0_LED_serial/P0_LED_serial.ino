// P0: LED interno y serial de la Teensy 4.1
const int PIN_LED = 13;   // LED interno de la Teensy 4.1

void setup() {
  pinMode(PIN_LED, OUTPUT);
  Serial.begin(115200);
}

void loop() {
  digitalWrite(PIN_LED, HIGH);
  Serial.println("LED prendido");
  delay(100);
  digitalWrite(PIN_LED, LOW);
  Serial.println("LED apagado");
  delay(900);
}