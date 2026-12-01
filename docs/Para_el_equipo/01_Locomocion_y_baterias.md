# 1. Locomoción: qué funciona, qué no y cómo se piensa arreglar

> **Actualización 30 nov:** con la batería 2S y el programa de la Teensy `30nov_lado_b`, el robot **ya se mueve de lado** (sección «Movimiento de lado con la Teensy 30nov_lado_b», al final). La navegación lo usa en ALINEAR y CENTRAR (documento 8). Lo que sigue en «En corto» es como estaba el 28 nov.

## En corto

- Hacia adelante y girando en su sitio, el robot anda bien.
- De lado no arranca: las cuatro ruedas se quedan quietas aunque reciban toda la potencia.
- **Plan B (aplicado el 27 nov):** la navegación ya no usa movimiento de lado. ACOPLAR era el único estado que lo usaba.
- **Arreglo de fondo:** darles más voltaje a los motores con una batería de 7,4 V. **Instalada el 28 nov** (ver «Batería 2S instalada»). Adelante y girando arranca mejor; de lado todavía no anda bien, así que el plan B se queda.
- **Adaptadores de las ruedas:** el 27 nov se rompieron dos. Ya hay un modelo en 3D para imprimir repuestos (ver al final).

## Lo que se probó (26 nov)

Antes de estas pruebas, a baja velocidad el robot avanzaba a saltos y al arrancar se desviaba. Se hicieron dos cambios en la Teensy (el detalle está en el documento 4):

1. **Más PWM de base en el piso (`FF_PISO`).** La tabla de PWM se había medido con las ruedas en el aire, y en el piso hace falta más.
2. **KP cuatro veces más grande.** Las ganancias del PI se calcularon con las ruedas en el aire, donde la rueda responde rápido. En el piso, con el peso del robot, responde unas 3,5 veces más lento, y con el KP original el control corregía muy lento.

Resultados en el piso (con la telemetría completa de la Teensy):

| Prueba | Comando (`vx,vy,w`) | Resultado |
|---|---|---|
| Adelante | `100,0,0` | Bien. Ninguna rueda se para (2,0–4,6 rad/s; se pidieron 3,33). |
| Adelante lento | `50,0,0` | Casi seguido. En 8 s hubo tres paradas cortas, de una sola rueda cada una. |
| Girar en su sitio | `0,0,80` | Bien. Gira sin moverse del lugar. |
| De lado | `0,80,0` y `0,150,0` | **No arranca.** Las cuatro ruedas llegan a PWM 255 y ninguna gira. A los 0,75 s salta la protección `FALLA,PWM_ALTO_SIN_ENCODER` y la Teensy queda detenida. |

**Para la navegación:** hacia adelante conviene no bajar de unos 80–100 mm/s. Más lento, las ruedas trabajan muy cerca de pararse.

**Ojo con la protección:** si una rueda pasa 0,75 s con PWM alto sin girar, la Teensy se detiene y solo sigue al apretar el botón. En el TEC eso termina el recorrido, porque no se puede tocar el robot.

## Por qué de lado no arranca

1. **Los rodillos.** En una rueda mecanum, al ir hacia adelante los rodillos casi no giran. Al girar en su sitio giran un poco, y de lado tienen que girar todos. Eso agrega roce, así que moverse de lado es lo que más fuerza pide.
2. **A los motores les llega poco voltaje.** La etiqueta dice **DC 6 V, 280 rpm**:
   - el PowerBoost da 5 V (4,9 V medidos con el robot andando);
   - en el L298N se pierden unos 2–2,5 V en el camino de cada motor. La corriente de cada motor pasa por dos transistores de su puente H (uno del lado + y otro del lado −), y cada uno se come algo más de 1 V. Según la hoja de datos, con 1 A se pierden entre 1,8 y 3,2 V en total. Esa pérdida se vuelve calor, y por eso el chip tiene disipador;
   - los dos drivers están en paralelo (los dos reciben los mismos 5 V), así que la pérdida no se reparte entre ellos: cada motor pierde lo suyo en su propio puente;
   - al motor le llegan unos 2,5–3 V, aun con el PWM al máximo. Al arrancar pasa más corriente, y entonces le llega todavía menos.
   
   La fuerza para arrancar depende del voltaje, así que los motores tienen más o menos la mitad de la fuerza que podrían dar.
3. **El programa ya da todo lo que puede.** PWM 255 es el 100 %: el motor queda conectado todo el tiempo. Desde el software no se puede sacar más fuerza.

**Prueba del empujón (27 nov):** mientras las ruedas estaban en 255 de lado, se empujó el robot con la mano. Empujándolo avanzó un poco, y al soltarlo se volvió a parar. O sea que a los motores les falta fuerza también andando, no solo para arrancar. Esto apoya que hace falta más voltaje (la batería de 7,4 V).

Cosas que se revisaron y no eran la causa:

- **Los tornillos de las ruedas 1 y 4.** Los adaptadores impresos que unen la llanta con el eje se aflojaron, y se les puso un tornillo para apretarlos. Se volvieron a alinear las cuatro ruedas y de lado sigue igual.
- **El control.** Mientras la rueda no arranca, el PWM solo sube en rampa (`TASA_DESPEGUE`); el KP todavía no se usa. Así que el cambio de KP no afecta el arranque.

**Pendiente:** con un programa de prueba que deja las ruedas 2 s en 255, medir durante un intento de lado:

- el voltaje en VMS (entrada de los drivers). Si se cae mucho, también se está perdiendo fuerza en los cables y los contactos;
- el voltaje en los bornes verdes de un motor. La diferencia con VMS es lo que se pierde en el driver.

Esta medición todavía no se ha hecho. El primer intento (27 nov) no sirvió: se arrancó con el botón blanco de la Teensy, que es el de grabar, y no con el pulsador del robot. Ese botón deja la Teensy en «modo de grabar», el programa se para y los drivers quedan sin control (una rueda giró sola a todo). **Para arrancar el robot siempre se usa el pulsador; el botón blanco es solo para grabar.**

## Plan B: sin moverse de lado (aplicado el 27 nov)

- DEAMBULAR, MIEDO y CONOS ya mandaban solo `vx` y `w`, como un robot diferencial.
- ACOPLAR era el único que usaba `vy`, para enderezarse frente al ArUco. Ahora `VY_AR_MAX = 0` (`navegacion.py`, línea 97; antes 60), así que se acerca a la base solo girando y avanzando.
- También se cambió `TOL_ASIM = 1.0` (línea 99; antes 0,01). ACOPLAR solo daba por llegado al robot si quedaba exactamente de frente al ArUco, y sin moverse de lado no puede corregir eso: se iba a quedar esperando para siempre. Ahora le basta con la distancia y el ángulo.
- Lo que se pierde es la corrección lateral fina; hay que llegar a la base lo más derecho posible.
- Para volver al plan A (con la batería), se devuelven esos dos números (60 y 0,01).
- Con esto el robot hizo el recorrido de prueba en la casa sin moverse de lado (documento 5).

## Batería 2S instalada (28 nov)

**Cómo quedó conectado:**

- Dos IMR18650 de 1200 mAh en serie (8,26 V recién cargadas) → interruptor → **VMS del driver derecho**. De ahí sale un cable al VMS del driver izquierdo. El − de la batería va al GND del driver derecho.
- Los bornes **5V de los dos drivers quedan vacíos** (se quitó el cable VMS–5V) y los dos pines **5V-EN tienen su tapita**, así que el regulador de cada driver hace sus 5 V de control.
- Los servos y los sensores se alimentan desde la misma batería con un **LM2596** ajustado a 5,13 V, que va a la bornera de los servos. El capacitor de 470 µF en IO04 se dejó.
- Se quitaron el PowerBoost y el Pocket Juice.
- No dejar que la batería baje de 6,6 V (3,3 V por celda): hay que medirla antes de cada prueba.

**Programa (`Locomocion_Final.ino`):** las tablas y el PI se hicieron con ~5 V, así que el control sigue trabajando en «PWM de 5 V» y al escribir al pin se multiplica por `ESCALA_PWM = 0.7`. Por eso `PWM_MAX = 255 / 0,7 ≈ 364` (internos) equivale a 255 en el pin. Al aire se probó primero con 0,6; en el piso, con 0,7, lo que usa al andar cuadra con lo que da la tabla con `FF_PISO`. `PWM_ALTO` (la protección de la rueda trabada) pasó de 180 a 0,9 · `PWM_MAX`, porque con la escala 180 internos eran solo 108 en el pin y la protección cortaba el despegue antes de tiempo. El hex grabado es `Locomocion_Final_28nov_2s_b.hex`.

**Resultados en el piso (28 nov):** adelante, atrás y girando arranca y anda (tarda ~0,7 s en arrancar). De lado a la izquierda avanza a pulsos y a la derecha no arranca, así que la navegación sigue sin usar `vy` (plan B). La rueda 4 (trasera derecha) dio `FALLA,PWM_ALTO_SIN_ENCODER` una vez, estando 0,75 s a todo sin girar: hay que revisarla (si gira libre a mano, el adaptador y los cables del driver trasero). Con esta batería el robot hizo los recorridos completos del F3-03 (documento 7).

## Plan con baterías: el arreglo de fondo (como se planeó el 26 nov)

**Idea:** alimentar los motores con 7,4 V en vez de 5 V. Restando lo que se pierde en el driver, les llegan unos 5–6 V en vez de 2,5–3 V: casi el doble de fuerza, y todavía dentro de lo que aguantan (6 V).

**De dónde sale la batería:** David tiene bombillos de emergencia que traen 2 celdas **IMR18650 de 1200 mAh** cada uno. «IMR» quiere decir que aguantan mucha corriente, que es lo que piden los motores al arrancar. Dos en serie dan 7,4 V (8,4 V recién cargadas).

**Qué hay que comprar** (microjpm.store), unos $5:

| Qué | Código | Precio (26 nov) | Enlace |
|---|---|---|---|
| Portapilas 2×18650 con cables | AD33712 | $2,95 | https://www.microjpm.store/products/ad33712 |
| Interruptor de balancín KCD1-110 (trae terminales, sin cables: hay que soldarle cables) | AD5601 | $1,95 | https://www.microjpm.store/products/ad5601 |

Al poner las celdas cargadas, medir que el portapilas dé 7,4–8,4 V (o sea, que las celdas queden en serie). Si da ~4 V, están en paralelo y así no sirve.

**Montaje:**

1. **Drivers:** cómo están hoy y qué cambia.
   - **Hoy:** en la bornera azul de cada driver (VMS · GND · 5V) hay un **cable corto que une VMS con 5V**. Así los 5 V del PowerBoost alimentan los motores (VMS) y también la parte de control del L298N (5V). Las únicas tapitas amarillas puestas son CSA y CSB, y esas se quedan. Los dos pines **5V-EN**, junto al regulador, están sin tapita.
   - **Con la batería de 7,4 V:**
     - dejar **vacío el borne 5V** de los dos drivers, quitando el cable corto que lo une con VMS. VMS y GND se quedan con sus cables. Para comprobarlo, con todo apagado y el multímetro en continuidad, VMS y 5V del mismo driver no deben sonar;
     - poner una tapita (o un Dupont hembra-hembra corto) en los dos pines 5V-EN. Así el regulador de la placa (78M05) baja los 7,4 V a 5 V para la parte de control. Ese regulador necesita al menos 7 V en VMS, y por eso hoy, con 5 V, no se usa.
   - ⚠ **Nunca conectar la batería de 7,4 V con el cable VMS–5V puesto.** La parte de control del L298N aguanta máximo 7 V y le llegarían hasta 8,4 V: se puede quemar.
2. **Cables:** solo cambia de dónde sale la energía.
   - Hoy, en el driver delantero, el cable café (+) del PowerBoost llega a VMS y el verde (−) a GND. De ahí salen dos cables cortos al VMS y al GND del driver trasero. Del GND de uno de los drivers sale un cable a la regleta de GND, que es la tierra común con la Teensy.
   - Con la batería: el + de la batería va al interruptor y de ahí al VMS del driver delantero (donde estaba el café); el − va al GND del driver delantero (donde estaba el verde).
   - No se tocan los cables del delantero al trasero, el de la regleta de GND, los de los motores ni los de las señales (ENA, IN1–IN4, ENB).
   - El PowerBoost y la LiPo ya no alimentarían los motores y se pueden quitar.
   - Antes de mover el robot, con el interruptor encendido, medir en los dos drivers: VMS–GND entre 7,4 y 8,4 V, y 5V–GND ~5 V. Si 5V–GND da 7–8 V, apagar enseguida: quedó puesto un cable VMS–5V.
3. **Programa:** con más voltaje, el mismo PWM empuja casi el doble. Lo más simple es multiplicar el PWM final por ~0,55. Así las tablas y el PI siguen sirviendo, y el control puede usar la fuerza extra cuando hace falta (por ejemplo, para arrancar de lado).
4. **Pruebas:** en el aire, hacia adelante, girando y de lado.

**Cuidados con las celdas:**

- Cargar las dos juntas en el bombillo.
- Antes de usarlas, cada una debe dar 4,1–4,2 V, y entre ellas la diferencia no debe pasar de 0,05 V.
- Usar siempre las dos del mismo bombillo.
- No dejar que bajen de 6,6 V entre las dos (3,3 V por celda). No hay circuito que corte, así que hay que medir antes de cada prueba.
- Con varios bombillos hay pares de repuesto para el día del TEC.

**Riesgo:** es un cambio de hardware a pocos días de la presentación. Por eso el plan B va primero.

## Adaptadores de las ruedas (27 nov)

El adaptador es la pieza impresa que une el eje del motor con la rueda. El 27 nov se rompieron dos; se cambiaron por uno hecho a mano con un plástico negro, de una sola pieza, y el robot volvió a andar igual (adelante, atrás y girando).

**Por qué se aflojaban:** el eje del motor tiene una **cara plana (forma de D)**, pero los adaptadores impresos tienen el agujero redondo y un poco más chico, para que entre a presión. Toda la fuerza la aguantaba el apriete, y con el uso se fue soltando.

**Repuestos en 3D** (`Proyecto/Piezas_3D/adaptador_rueda/`), medidos con pie de rey del original:

| Medida | Valor |
|---|---|
| Largo | 17,3 mm |
| Diámetro de afuera | 11,8 mm (lado del motor) a 11,95 mm (lado de la rueda) |
| Agujero del motor | 7,1 mm de profundidad |
| Agujero de la rueda | Ø 9,0 mm, 6,88 mm de profundidad; ahí entra a presión el eje de la rueda (Ø 8,99 mm) |

Hay dos versiones del agujero del motor:

- `adaptador_rueda_D.stl`: en D, Ø 4,10 mm y la cara plana a 3,55 mm del lado redondo (el eje mide 4 y 3,45; se dejó 0,1 mm de holgura). La cara plana es la que transmite la fuerza.
- `adaptador_rueda_redondo.stl`: redondo de Ø 4,00 mm, a presión, como el original.

No llevan agujero para tornillo; si hace falta, se hace a mano (broca de 2,5 mm para M3), del lado de la cara plana y a unos 3,5 mm de la punta del motor. Para imprimir: de pie con el agujero chico sobre la cama, 100 % de relleno (o 4 perímetros), PETG o PLA, sin soportes. Cada una pesa unos 2 g; las dos juntas tardan unos 20–30 min.

## Movimiento de lado con la Teensy `30nov_lado_b` (30 nov)

**El problema.** Con `prueba_lado.py` (manda `0,±V,0` unos segundos y resume cada rueda) se vio que de lado, en el piso, las ruedas despegaban con un PWM interno de 300–364, el PI les bajaba el PWM a ~220 y con ~250 se volvían a parar. Andaban a pulsos: giraban solo el 22–33 % del tiempo y el robot iba a ~25 mm/s en vez de 80. De lado giran todos los rodillos y hace falta mucho más empuje que hacia adelante.

**El cambio** (`Locomocion_Final.ino`, solo cuando el comando es de lado: |vy| ≥ 20 mm/s y |vy| ≥ |vx|):
- `FF_LADO = 100`: se suman 100 de PWM a la prealimentación;
- `PISO_LADO = 270`: ya girando, el PWM no baja de 270 (justo encima de donde las ruedas se paran).

Hacia adelante y girando no cambia nada. Para saber qué programa tiene la Teensy, se le manda `VERSION?` y contesta `VERSION,30nov_lado_b`. El hex está en `Proyecto/Subir_Teensy/Locomocion_Final_30nov_lado_b.hex`.

**Resultado en el piso:**

| Comando | vy medida | Tiempo girando | Paradas |
|---|---|---|---|
| ±80 mm/s | +84 / −82 mm/s | 94–100 % | 0–2 (al arrancar) |
| ±120 mm/s | +128 / −130 mm/s | 90–100 % | 0–1 |

El robot se mueve de lado sin desviarse: vx ≈ 0 y giro de 0 a −1 °/s. `SIGNO_VY = 1` quedó confirmado (vy positivo = izquierda).

**Ojo:** las ruedas patinan de lado en pisos ásperos o con grietas, y entonces la estima cree que el robot se corrió más de lo que se movió. En la puerta del F3-03 eso lo dejó hasta 22 cm corrido; por eso ALINEAR confirma con la cámara (`--corregir`, documento 8).

## Pendientes de locomoción

- [ ] Medir VMS con el programa de prueba (2 s en 255).
- [x] Comprar el portapilas y el interruptor, e instalar la batería 2S y el LM2596 (28 nov).
- [ ] Revisar la rueda 4 (`FALLA,PWM_ALTO_SIN_ENCODER`).
- [ ] Imprimir los adaptadores (las dos versiones) y probar cuál entra mejor.
- [ ] Revisar el conector del encoder de la rueda 1 (dio algunas lecturas raras).
- [x] Plan B en `navegacion.py` (ACOPLAR sin `vy`), 27 nov.
