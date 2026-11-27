# 1. Locomoción: qué funciona, qué no y cómo se piensa arreglar

## En corto

- Hacia adelante y girando en su sitio, el robot anda bien.
- De lado no arranca: las cuatro ruedas se quedan quietas aunque reciban toda la potencia.
- **Plan B:** que la navegación no use movimiento de lado. Hoy solo el estado ACOPLAR lo usa.
- **Arreglo de fondo:** darles más voltaje a los motores con una batería de 7,4 V.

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

Cosas que se revisaron y no eran la causa:

- **Los tornillos de las ruedas 1 y 4.** Los adaptadores impresos que unen la llanta con el eje se aflojaron, y se les puso un tornillo para apretarlos. Se volvieron a alinear las cuatro ruedas y de lado sigue igual.
- **El control.** Mientras la rueda no arranca, el PWM solo sube en rampa (`TASA_DESPEGUE`); el KP todavía no se usa. Así que el cambio de KP no afecta el arranque.

**Pendiente:** con un programa de prueba que deja las ruedas 2 s en 255, medir durante un intento de lado:

- el voltaje en VMS (entrada de los drivers). Si se cae mucho, también se está perdiendo fuerza en los cables y los contactos;
- el voltaje en los bornes verdes de un motor. La diferencia con VMS es lo que se pierde en el driver.

## Plan B: sin moverse de lado

- DEAMBULAR, MIEDO y CONOS ya mandan solo `vx` y `w`, como un robot diferencial.
- **Solo ACOPLAR usa `vy`**, para enderezarse frente al ArUco, hasta 60 mm/s (`navegacion.py`, líneas 320–321).
- Propuesta: quitar ese `vy` de ACOPLAR y que el robot se acerque a la base solo girando y avanzando. Lo que se pierde es la corrección lateral fina, que habría que compensar llegando más derecho desde antes. Se decide cuando se sepa cómo es la base.
- Con eso el robot puede hacer todo el recorrido sin moverse de lado.

## Plan con baterías: el arreglo de fondo

**Idea:** alimentar los motores con 7,4 V en vez de 5 V. Restando lo que se pierde en el driver, les llegan unos 5–6 V en vez de 2,5–3 V: casi el doble de fuerza, y todavía dentro de lo que aguantan (6 V).

**De dónde sale la batería:** David tiene bombillos de emergencia que traen 2 celdas **IMR18650 de 1200 mAh** cada uno. «IMR» quiere decir que aguantan mucha corriente, que es lo que piden los motores al arrancar. Dos en serie dan 7,4 V (8,4 V recién cargadas).

**Qué hay que comprar** (microjpm.store), unos $5:

| Qué | Código | Precio |
|---|---|---|
| Portapilas 2×18650 con cables | AD33712 | $2,95 |
| Interruptor con cables | AD5601 | $1,95 |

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

## Pendientes de locomoción

- [ ] Medir VMS con el programa de prueba (2 s en 255).
- [ ] Comprar el portapilas y el interruptor.
- [ ] Revisar el conector del encoder de la rueda 1 (dio algunas lecturas raras).
- [ ] Decidir el plan B en `navegacion.py` (ACOPLAR sin `vy`).
