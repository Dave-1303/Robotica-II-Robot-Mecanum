# 8. Cómo funciona la versión final (1 dic)

Este documento explica **lo que hace hoy el robot**, de principio a fin. Los documentos 1 a 7 cuentan cómo se llegó hasta aquí. Los cambios y las pruebas del 30 nov están en el [documento 9](09_Cambios_y_pruebas_del_30nov.md).

La versión final está en el repo (se subió el 1 dic), en el espejo de OneDrive (`Proyecto/GitHub/Robotica-II-Robot-Mecanum/`) y en la Pi.

| Archivo | Dónde corre | md5 (inicio) |
|---|---|---|
| `Navegacion/navegacion.py` | Raspberry Pi | `99eebd01` (1 dic: registros por corrida y separación medida; 2 dic: informe en PDF al terminar) |
| `Navegacion/informe_corrida.py` y `croquis_F3-03.png` | Raspberry Pi | `0775508d` y `9bc1da52` (2 dic: informe en PDF de la corrida) |
| `Navegacion/vision.py` | Raspberry Pi | `9ec51b30` |
| `Navegacion/comportamientos.py` | Raspberry Pi | `dc873cae` |
| `Navegacion/parejas.py` | Raspberry Pi | `968fba76` (1 dic: devuelve la separación) |
| `Locomocion_Final.ino` (hex `30nov_lado_b`) | Teensy | `dcda2f1f` (hex) |
| `Percepcion.ino` | IdeaBoard | sin cambios desde el 26 nov |

## Quién hace qué

```
Sensores (ToF, Sharp) ──► IdeaBoard ──► matriz de distancias cada 0,72 s ──► Raspberry Pi
Cámara ──────────────────────────────────────────────────────────────────► Raspberry Pi
Raspberry Pi ──► "vx,vy,w" ──► IdeaBoard (lo pasa tal cual) ──► Teensy ──► motores
Teensy ──► velocidades medidas con los encoders ──► IdeaBoard ──► Raspberry Pi
```

- **Teensy (locomoción):** convierte `vx, vy, w` en la velocidad de cada rueda (cinemática del mecanum) y la controla con el PI y los encoders. Con la batería 2S y el programa `30nov_lado_b` también se mueve de lado (documento 1). Su botón arranca y para el robot, y los IR lo frenan si algo queda a pocos centímetros.
- **IdeaBoard (percepción):** barre el ToF y los dos Sharp con los servos y arma la matriz de distancias: 37 ángulos de 0° (derecha) a 180° (izquierda), cada 5°.
- **Raspberry Pi (navegación y visión):** diez veces por segundo toma una foto, busca conos, parejas y el ArUco (documento 2), revisa la matriz, decide el estado y manda la velocidad.

## Comando de la presentación

```bash
cd ~/Navegacion
python3 navegacion.py --seguir --parejas 5 --giros der,izq,izq,der,der --mapa pista --alinear --corregir --centrar --rapido
```

Hay que **arrancar siempre en el mismo punto**: ~3,1 m antes de la pareja de la rampa, mirándola de frente. El mapa se midió desde ahí.

| Opción | Qué hace |
|---|---|
| `--seguir` | Va de pareja en pareja: la más cercana que no ha cruzado. Después de la última busca el ArUco. |
| `--parejas 5` | Cuántas parejas tiene el recorrido. |
| `--giros der,izq,izq,der,der` | Hacia qué lado busca después de cruzar cada pareja. |
| `--mapa pista` | Posiciones aproximadas de las parejas y del ArUco. Solo es una guía (ver más abajo). |
| `--alinear` | Si llega muy inclinado a una pareja, se acomoda de frente antes de cruzarla (ALINEAR). |
| `--corregir` | Después de alinearse, confirma con la cámara que quedó en el centro y corrige (30 nov). |
| `--centrar` | Frente al ArUco, se acomoda en el eje antes de arrimarse a la pared (CENTRAR). |
| `--rapido` | Va más rápido: hasta 180 mm/s, el límite de la Teensy. |
| `--ver` | Abre la ventana de la cámara (solo por VNC). En la presentación **no** se usa. |

Correrlo con `nohup` o `tmux`, para que una caída del SSH no detenga el programa.

**Si algo falla:** se quita la opción que da problemas. Sin `--corregir` queda como en la corrida de las 17:01 del 30 nov; esa versión exacta también está en `Proyecto/Respaldos/2026-11-30_1701_exito/`. La versión de antes del arreglo del centro en ALINEAR (1 dic) está en `Proyecto/Respaldos/2026-12-01_antes_centro_alinear/`.

### Si llueve

La rampa no tiene techo, y con lluvia la salida cambia. Hay dos opciones; el profe decide:

```bash
# A: arranca en el pasillo largo frente a la rampa, mirando hacia la rampa
python3 navegacion.py --seguir --parejas 5 --giros izq,izq,izq,der,der --mapa lluviaA --alinear --corregir --centrar --rapido
# B: arranca en el pasillo a la izquierda de la rampa, en línea con la pareja 2, mirándola
python3 navegacion.py --seguir --parejas 5 --giros izq,izq,izq,der,der --mapa lluviaB --alinear --corregir --centrar --rapido
```

Antes de la pareja 2 no hay mapa: el robot se guía con los giros. Al cruzar la pareja 2, el mapa de la pista se «cuelga» de donde de verdad la cruzó, y desde ahí todo es igual que en la ruta normal. Solo está probado en la simulación (documento 9). En el pasillo de la opción A hay una zanja que las ruedas mecanum no pueden cruzar: hay que preguntar al profe.

## Los estados

```mermaid
stateDiagram-v2
    [*] --> ESPERA
    ESPERA --> EXPLORAR: botón y matriz lista
    EXPLORAR --> CONOS: pareja a 4,5 m o menos
    EXPLORAR --> IR_HACIA_PAREJA: pareja lejana, cono suelto o pedazo
    EXPLORAR --> BUSCAR: 3 s sin ver nada
    IR_HACIA_PAREJA --> CONOS: confirma la pareja
    IR_HACIA_PAREJA --> BUSCAR: llegó a su zona o dejó de acercarse
    BUSCAR --> CONOS: ve una pareja
    BUSCAR --> IR_HACIA_PAREJA: pareja lejana, cono suelto o pedazo
    BUSCAR --> EXPLORAR: 360° sin ver nada
    CONOS --> ALINEAR: llega muy inclinado (--alinear)
    ALINEAR --> CONOS: alineado y confirmado con la cámara
    CONOS --> BUSCAR: cruzó la pareja
    CONOS --> IR_HACIA_PAREJA: la perdió de lejos
    EXPLORAR --> MIEDO: obstáculo a menos de 50 cm
    IR_HACIA_PAREJA --> MIEDO: obstáculo a menos de 50 cm
    CONOS --> MIEDO: obstáculo antes de la pareja
    MIEDO --> EXPLORAR: frente libre
    BUSCAR --> ACOPLAR: ArUco a menos de 4 m y ninguna pareja pendiente a la vista
    ACOPLAR --> MIEDO: obstáculo antes de la pared
    ACOPLAR --> CENTRAR: alineado a 0,65 m (--centrar)
    CENTRAR --> ARRIMAR: en el eje del ArUco
    ACOPLAR --> ARRIMAR: alineado a 0,65 m (sin --centrar)
    ARRIMAR --> LLEGO: lo frenan los IR o recorrió 0,45 m
```

Si la Teensy se detiene (botón, IR o falla), cualquier estado pasa a ESPERA; al volver a habilitarla, sigue donde iba. Existe también ESQUIVAR (correrse de lado ante un obstáculo, con `--lado`), pero **no se usa**: en la prueba de la casa chocó con las cajas porque de lado no ve los costados.

| Estado | Qué hace | Cuándo sale |
|---|---|---|
| ESPERA | Quieto. | Botón de la Teensy y primera matriz. |
| EXPLORAR | Avanza con DEAMBULAR de la Tarea 8 (esquiva lo que tiene a los lados) y corrige el rumbo hacia la siguiente pareja del mapa. | Ve una pareja, un cono suelto, un pedazo o el ArUco; 3 s sin nada → BUSCAR. |
| IR_HACIA_PAREJA | Igual, pero hacia donde recuerda una pareja que vio de lejos o que perdió. | Confirma la pareja → CONOS. Llega a su zona sin verla → BUSCAR (o la cuenta como cruzada; ver reglas). 8 s sin acercarse → BUSCAR. |
| BUSCAR | Gira por tramos de 30°: mira quieto 0,4 s, gira y vuelve a mirar. El lado lo dicen `--giros` o el mapa. | Ve algo (pareja, cono, pedazo, ArUco) o completa 360°. |
| CONOS | Va hacia el centro de la pareja que ve y sigue 35 cm más allá para que los conos queden atrás. | La cruzó → BUSCAR. La perdió estando a más de 1 m → IR_HACIA_PAREJA. Muy inclinada → ALINEAR. |
| ALINEAR | Se detiene, gira hasta quedar de frente a la pareja, se corre de lado hasta su eje y, con `--corregir`, confirma con la cámara. | Termina → CONOS, que cruza derecho por el eje. |
| MIEDO | De la Tarea 8: gira en su sitio hacia el lado más libre. | Frente libre a más de 60 cm (o 50 cm después de 3 s). |
| ACOPLAR | Se centra con el ArUco y se acerca hasta 0,65 m. | Alineado 5 ciclos → CENTRAR o ARRIMAR. 4 s sin verlo → vuelve a avanzar. |
| CENTRAR | Con la asimetría del ArUco mide si está corrido del eje; si lo está, gira de frente a la pared y se corre de lado. | → ARRIMAR. |
| ARRIMAR | Avanza derecho hasta la pared. | Lo frenan los IR o recorre 0,45 m → LLEGO. |
| LLEGO | Quieto. | — |

## Reglas que salieron de las pruebas

**Parejas**
- Dos conos forman pareja si están a 0,6 ± 0,3 m (en el F3-03 se midieron 66 cm). Si hay varias, la más cercana.
- Los conos a menos de 0,8 m de una pareja ya cruzada no cuentan, para no devolverse.
- Una pareja a más de 4,5 m solo se recuerda, y el robot va hacia ella (IR_HACIA_PAREJA). Con mapa, solo si está cerca de donde el mapa dice que va la siguiente.
- **Cono suelto:** si ve un solo cono entero, se acerca hasta 0,6 m antes para ver el otro.
- **Pedazo:** lo naranja que no pasa como cono entero (tapado o muy lejos). Si está hacia la siguiente pareja del mapa, avanza 1 m hacia él y vuelve a mirar.
- **Pareja perdida de cerca:** si la perdió en CONOS a menos de 2 m y llega a su zona, la cuenta como cruzada. Pero no si la veía como «cono entero y pedazo», porque ese centro puede estar corrido (así se saltó la pareja 4 el 30 nov).
- **De cerca no hace caso a «cono entero y pedazo»:** a menos de 1 m un cono suele salir cortado por el borde de la imagen y el centro sale mal. Esa vista no cambia hacia dónde va.
- **No se salta una pareja por el ArUco:** si va hacia una pareja que falta y está más cerca que el ArUco, primero la cruza.

**Obstáculos**
- MIEDO entra con algo a menos de 50 cm en la franja del ancho del robot (±18 cm) y sale con más de 60 cm.
- En CONOS solo entra si el obstáculo está antes de la pareja (los conos también salen en la matriz).
- En ACOPLAR solo entra si el obstáculo está al menos 30 cm antes de la pared del ArUco (la pared no lo asusta). En ARRIMAR no hay MIEDO.
- Los pies de una persona no los ve el sensor del frente: **nadie se debe parar en el camino**.

**ALINEAR (`--alinear`)**
1. En CONOS, con la pareja a 1,3 m o menos y más de 15° entre el frente del robot y la perpendicular a la línea de los conos, se detiene 0,8 s a promediar la pareja.
2. Gira hasta quedar perpendicular a la línea de los conos. Girando, la cámara suele ver «un cono entero y un pedazo»; esa vista ya no cambia el centro que promedió, porque lo corría ~17 cm (1 dic). Una vista de la pareja entera sí lo actualiza.
3. Se corre de lado hasta el eje de la pareja (hasta pasarlo, no 4 cm antes). Si a menos de 0,8 m hay algo que no es un cono, no se corre de lado: llega al eje avanzando y girando.
4. **Con `--corregir` (30 nov):** quieto 0,5 s, mira los conos. Con los dos conos, se corre hasta el centro de la pareja. Con uno solo, pone el centro a media separación de ese cono (la separación que midió al alinearse: 25 cm con conos a 50 cm, 33 cm con 66 cm), del lado hacia donde se venía corriendo (de lado se queda corto). Si el centro está a más de 3 cm, se corre y vuelve a mirar, como mucho 2 veces.
5. En CONOS cruza derecho por el eje, sin volver a apuntar con la cámara y sin soltar la pareja.

Para qué: en la puerta del F3-03 el robot llega con ~45–55° de inclinación. Sin alinearse tocaba los conos. En las corridas de 16:25 y 16:49 quedó ~20 cm corrido, sobre todo porque la vista de «cono entero y pedazo» del paso 2 le corría el centro (documento 9); además, en el concreto agrietado antes del umbral las ruedas patinan de lado.

**ArUco**
- Lo toma desde 4 m. Si deja de verlo hasta 0,3 s, sigue con el último comando (antes se paraba y las ruedas tardaban ~0,7 s en arrancar). Si lo pierde más, gira hasta donde lo vio y espera.
- **CENTRAR (`--centrar`):** con las esquinas del ArUco a subpíxel, la asimetría entre los bordes izquierdo y derecho dice el ángulo entre el robot y la pared (documento 2). Con eso calcula cuánto está corrido. Si son más de 5 cm, gira de frente a la pared y se corre de lado hasta el eje. En el F3-03 dejó el robot a 2–3 cm del eje en todas las corridas.

**El mapa es solo una guía.** Dice hacia qué lado buscar, hacia dónde explorar cuando no ve nada y si un pedazo de cono o una pareja lejana sirve. No obliga a pasar por un punto ni corrige la estima: la que decide qué pareja se cruza es la cámara.

## Qué está probado

| Qué | Dónde | Resultado |
|---|---|---|
| Ruta completa sin lluvia, sin `--alinear` | F3-03, 30 nov 15:19 | Llegó en 262 s; tocó los conos de la puerta y no pasó por el centro de la pareja 4 (una caja la tapaba). |
| Con `--alinear --centrar` | F3-03, 16:10 | Llegó en 235 s; se alineó en la puerta y se centró frente al ArUco. |
| Con `--alinear --centrar --rapido` | F3-03, 16:25, 16:49 y 17:01 | Llegó en 202, 204 y 220 s. En las dos primeras tocó un cono de la puerta; a las 17:01 pasó perfecto. |
| `--corregir` | Simulación | Con patinaje de lado: 20/20 sin tocar conos (sin él, 13/20). **Falta probarlo en la casa.** |
| Rutas de lluvia A y B | Simulación | Ver documento 9. Sin probar en el robot. |

Detalle de cada corrida y de los cambios en el [documento 9](09_Cambios_y_pruebas_del_30nov.md).
