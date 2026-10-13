// P6a: probar los 2 IR y el boton (solo leer, sin motores)
// IR1 -> pin 22, IR2 -> pin 21, boton -> pin 23 (la otra pata a GND)

const int PIN_IR1 = 22;
const int PIN_IR2 = 21;
const int PIN_BOTON = 23;

void setup() {
  pinMode(PIN_IR1, INPUT_PULLUP);
  pinMode(PIN_IR2, INPUT_PULLUP);
  pinMode(PIN_BOTON, INPUT_PULLUP);
  Serial.begin(115200);
}

void loop() {
  Serial.print("IR1=");
  Serial.print(digitalRead(PIN_IR1));
  Serial.print("  IR2=");
  Serial.print(digitalRead(PIN_IR2));
  Serial.print("  boton=");
  Serial.println(digitalRead(PIN_BOTON));
  delay(200);
}
