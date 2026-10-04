# Locomocion - Teensy 4.1

Código para los tres primeros puntos: pulsador, dos IR discretos y recepción
USB de tres velocidades enteras. Incluye cuatro canales de frenado configurables
para los dos drivers. Todavía falta conocer el modelo exacto de los drivers.

## Abrir y configurar

1. Descomprimir y abrir `LocomocionTeensy41/LocomocionTeensy41.ino`.
2. Seleccionar placa **Teensy 4.1** y **USB Type > Serial** en Arduino IDE 2 con
   Teensyduino. No requiere bibliotecas externas: IntervalTimer viene con Teensy.
3. Editar el bloque CONFIGURACION de `LocomocionInterrupts.h`. Los pines son
   propuestas modificables, no un cableado ya confirmado.
4. El pulsador propuesto conecta pin 0 con GND y usa INPUT_PULLUP. Esta resistencia
   de polarización sigue siendo necesaria aunque el antirrebote sea por software.
5. Los IR propuestos usan pines 2 y 3, LED interno en pin 13. Si la salida IR es
   colector abierto, el pull-up debe ser hacia 3.3 V. Si el módulo tiene otro circuito
   de salida, revisar su esquema. Teensy 4.1 no admite 5 V en sus entradas.

## Identificar la detección de los IR

Un sensor digital tiene nivel de detección HIGH o LOW. No se puede deducir de
"normalmente abierto/cerrado" sin conocer su circuito. No se supone la polaridad.

1. Con `POLARIDAD_IR_CONFIRMADA = false`, cargar el programa. El botón no permite
   habilitar movimiento. Las consultas y los comandos de velocidades sí funcionan.
2. En el Monitor Serial seleccionar **Nueva línea** o **Ambos NL y CR** y enviar `IR?`.
   La respuesta `IR,RAW,1,0,CONFIRMADA,0` muestra los niveles crudos de IR1 e IR2.
3. Probar cada sensor libre y detectando el objeto/superficie que deba detener el
   robot. Ajustar manualmente su potenciómetro y repetir `IR?` en ambos estados.
4. Configurar `NIVEL_IR_DETECTADO` con el valor medido por sensor: LOW equivale a 0,
   HIGH a 1. Los dos sensores pueden tener polaridades diferentes.
5. Cambiar `POLARIDAD_IR_CONFIRMADA = true` y volver a cargar.

La calibración es manual. El código no convierte un potenciómetro en una
calibración automática ni deduce la polaridad de la primera lectura.

## Funcionamiento

- Arranca detenido y con velocidades en cero. Un botón sostenido al encender no
  habilita: hay que soltarlo y pulsarlo de nuevo.
- Cada pulsación estable alterna el permiso lógico de movimiento. Se confirman
  tanto pulsación como liberación durante 30 ms; mantenerlo presionado no repite.
- Cualquier IR detectado bloquea el permiso desde su ISR y enclava la parada.
  El timer comprueba también los niveles para detectar sensores activos al arrancar.
- No se filtra ni retrasa la detección IR. Un flanco de detección, incluso breve,
  puede enclavar la parada. Los 100 ms de estabilidad se exigen solo al quedar libres
  para permitir el rearme. Ajustar el potenciómetro evita detecciones falsas.
- Retirar el obstáculo no reanuda el robot. Se exige una nueva pulsación cuando
  ambos IR estén libres durante 100 ms. Pulsar antes no programa un arranque futuro.
- Las velocidades se conservan durante la parada, sin timeout de comando.
  Los comandos válidos recibidos detenido actualizan esos valores; al reanudar se
  utiliza el más reciente. ACK confirma recepción, no que el robot esté moviéndose.
- LED apagado: detenido por botón o configuración pendiente. Fijo: permiso
  habilitado. Parpadeo de 2 Hz: parada enclavada por IR. No hay PWM de movimiento.

## USB

Enviar una línea ASCII con tres enteros: `vx,vy,omega` y salto de línea.
Se permiten signo, espacios y finales LF o CRLF; no se permiten decimales.

| Entrada | Significado interno | Respuesta |
|---|---|---|
| `100,0,90` | 0.100 m/s, 0 m/s, pi/2 rad/s | `ACK,100,0,90` |
| `-100,25,-45` | -0.100 m/s, 0.025 m/s, -pi/4 rad/s | `ACK,-100,25,-45` |
| `IR?` | Consulta de niveles crudos | `IR,RAW,1,0,CONFIRMADA,1` (ejemplo) |
| `ESTADO?` | Consulta de estado actual | `ESTADO,HABILITADO` (ejemplo) |
| `100.5,0,0` | Mensaje inválido, conserva comando previo | `ERR,FORMATO` |

Las unidades externas elegidas para esta versión son mm/s, mm/s y grados/s.
El código solo almacena componentes x/y y giro; el marco y signos del robot deben
ser coherentes con la cinemática futura. Acepta int32 con signo y comprueba overflow.
Los límites físicos de velocidad deben añadirse al acordar el robot/controlador.

Avisos automáticos:

```
ESTADO,DETENIDO,BOTON
ESTADO,HABILITADO
INTERRUMPIDO,BOTON
INTERRUMPIDO,IR,1
ESTADO,DETENIDO,IR,1
ARRANQUE,BLOQUEADO
```

La máscara IR vale 1 para IR1, 2 para IR2 y 3 para ambos. En ESTADO representa
los sensores enclavados desde la última habilitación; no necesariamente detectan
todavía. Eventos repetidos antes de comunicar pueden agruparse en una máscara.
Los avisos de parada tienen prioridad sobre ACK y consultas. Si el PC no está
conectado o no hay espacio para transmitir, permanecen pendientes. Las ISR nunca
imprimen. Reconectar USB informa el estado y descarta una línea parcial de la
sesión anterior; no modifica la última velocidad completa. El PC debe leer las
respuestas para evitar aplicar backpressure a la recepción de comandos.

## Frenado y habilitación: dato pendiente

`habilitado()` es el enable lógico pedido para esta etapa. No conecta automáticamente
EN al PWM ni determina la dirección de las ruedas. El controlador posterior lo usará.

Por defecto `USAR_SALIDAS_DRIVER = false`: no se escriben los pines de los drivers,
por lo que este sketch todavía NO aplica físicamente frenado eléctrico. Hace falta
el nombre exacto de los drivers para completar su tabla de verdad. Tener dos
canales no determina esa tabla. El adaptador presupone un driver con IN1, IN2 y
EN por canal; si usa STBY, SLEEP u otro esquema, habrá que adaptarlo.

Para activar el adaptador se deben confirmar y completar los niveles EN desactivado,
IN1 de freno, IN2 de freno y EN de freno; después marcar TABLA_DRIVER_CONFIRMADA y
USAR_SALIDAS_DRIVER como true. El compilador impide habilitar las salidas dejando
los niveles desconocidos. Con tabla confirmada, se frena al iniciar, por botón y
directamente en la ISR del IR. Habilitar solo concede permiso, sin generar marcha.

## Integración posterior

En setup llamar `Locomocion::iniciar()` una sola vez. En loop llamar
`Locomocion::actualizarUSB()` con frecuencia, sin bloqueos largos. El botón,
antirrebote, enclavamiento y LED funcionan mediante IRQ aun con loop ocupado;
el parser USB y la notificación al PC sí necesitan este servicio.

Las APIs de lectura son `Locomocion::habilitado()` y `Locomocion::comando()`.
El controlador debe comprobar el permiso en el momento de escribir sus salidas,
no solo antes de calcular el PID. Para evitar que una escritura de PWM posterior
a una interrupción deshaga el freno, proteger solo el tramo corto de comprobación
y escritura con `Locomocion::GuardiaIRQ`. Calcular cinemática/PID fuera del tramo.
No llamar Serial, delay o código bloqueante con IRQ deshabilitadas. Un IR pendiente
se atenderá al terminar ese tramo; hay que mantenerlo corto.

Se consume un IntervalTimer (PIT) a 1 kHz. GPIO tiene prioridad 64 y el timer 96.
Los GPIO de attachInterrupt comparten IRQ_GPIO6789, por lo que este ajuste también
afecta encoders futuros. Los canales PIT comparten su IRQ y la prioridad de sus
timers debe revisarse al integrarlos. Estas prioridades no son una garantía de
latencia si otras partes deshabilitan IRQ o ejecutan ISR largas.

USB usa las interrupciones internas del core de Teensyduino y Serial. No se
sustituye la ISR USB del core y no se presenta serialEvent() como una ISR propia.
Si el curso exige una ISR de recepción escrita por el grupo, habría que acordar
UART por pines u otra implementación concreta. Serial USB no fija su velocidad
real por el valor de baudios del Monitor Serial.

## Comprobaciones de esta entrega

Pruebas en C++ con APIs Arduino/Teensy simuladas: parser, conversiones, mensajes
fragmentados, datos inválidos, overflow, antirrebote, botón sostenido, enclavamiento,
ambas polaridades IR, rearme, conservación del comando, desconexión y avisos USB.
Se comprueban además los niveles de freno con una tabla ficticia, sin atribuirla
a sus drivers. Estas pruebas no reemplazan compilar con Teensyduino ni medir en
la placa. No se ha probado todavía el hardware ni el frenado de los drivers reales.

Referencias oficiales:
- https://www.pjrc.com/store/teensy41.html
- https://www.pjrc.com/teensy/td_serial.html
- https://github.com/PaulStoffregen/cores/blob/master/teensy4/interrupt.c
- https://github.com/PaulStoffregen/cores/blob/master/teensy4/IntervalTimer.h
- https://github.com/PaulStoffregen/cores/blob/master/teensy4/usb_serial.c
