# 7. Cambios y pruebas del 28 de noviembre

Este documento corresponde a la versión del repo del 28 nov (commit `25886c7`). Con esa versión el robot fue solo desde la puerta del F3-03 hasta el ArUco en **2 min 18 s**, sin que nadie lo tocara.

La ruta completa desde la rampa (con y sin lluvia) todavía está en prueba y **no está en el repo**. Se va a probar el lunes 30 nov (ver «Lo que falta»).

## En corto

- Los motores ya se alimentan con la batería 2S (dos 18650 en serie), y la Teensy escala el PWM para eso (documento 1).
- En el F3-03 se hicieron cuatro recorridos completos desde la puerta: 320 s, 180 s, 144 s y 138 s. Cada cambio salió de lo que se vio en el recorrido anterior.
- Cambios en la navegación:
  - la búsqueda gira por tramos y se detiene a mirar;
  - con `--giros` o `--mapa lab` el robot sabe hacia qué lado buscar;
  - se acerca a un cono suelto o a un pedazo de cono;
  - toma el ArUco desde 4 m y, si lo pierde, no se pasa de largo;
  - el estado nuevo ARRIMAR lo lleva hasta la pared.

## Qué se vio y qué se cambió

| Lo que pasó en el F3-03 | Cambio | Dónde (`navegacion.py`) |
|---|---|---|
| Después de la pareja 2 siempre buscaba a la izquierda, y la pareja 3 estaba a la derecha. | `--giros izq,der,der` dice hacia dónde buscar después de cada pareja. Sin `--giros`, decide en este orden: donde vio otra pareja, el mapa y, si no hay nada, la izquierda. | `entrarBuscar` |
| Los giros duraban mucho, y girando la imagen sale movida y casi no arma parejas. | BUSCAR gira a 45 °/s por tramos de 30° medidos con la estima: mira quieto 0,4 s, gira 30°, vuelve a mirar. Termina al completar 360° o a los 30 s. Antes giraba por tiempo, y cada tramo daba solo ~10° porque las ruedas tardan ~0,5 s en arrancar. | `buscarATramos`, `W_BUSCAR`, `T_MIRAR_S`, `PASO_BUSCAR_DEG` |
| Veía la pareja siguiente, pero seguía girando hasta terminar la vuelta (13 s). | Si en BUSCAR ve una pareja a más de 4,5 m, deja de girar y va hacia ella (IR_HACIA_PAREJA). | `pasoSeguir` |
| Yendo hacia una pareja recordada, ignoraba la pareja de verdad si quedaba a más de 1 m del punto recordado. | En IR_HACIA_PAREJA también sirve una pareja que esté más cerca que la recordada. | `MARGEN_CERCA_M` |
| Si veía un cono entero y solo un pedazo del otro, no iba hacia ellos y se quedaba girando. | **Cono suelto:** se acerca hasta 0,6 m antes del cono; de cerca ya ve los dos y confirma la pareja. **Pedazos** (con mapa): ver la sección de abajo. | `conoSuelto`, `irHaciaCono` |
| El ArUco se veía a 3,2–3,5 m y lo ignoraba. | Se toma desde 4 m (`D_VER_ARUCO_M`; antes 3). Si está a más de 12° de lado, primero gira sin avanzar. | `acoplar` |
| Al perder el ArUco giró 3 s a 45 °/s, pasó de +11° a −94° y gastó 31 s en volver a encontrarlo. | Guarda el rumbo donde lo vio por última vez. Si lo pierde, gira a 20 °/s solo hasta ese rumbo y ahí espera quieto hasta 4 s. | `acoplar`, `W_VOLVER_ARUCO` |
| Llegaba a 0,65 m del ArUco, pero no a la pared. | Estado nuevo **ARRIMAR**: ya alineado, sigue derecho a 100 mm/s, centrado con el ArUco mientras lo ve. Termina en LLEGO cuando los IR de la Teensy lo frenan o cuando recorre 0,45 m por estima (`D_ARRIMAR_M`). No se usó «hasta dejar de ver el ArUco», porque se sale de la imagen a ~0,55 m, todavía lejos de la pared. | `arrimar` |

## El mapa como guía (`--mapa lab`)

El mapa tiene las posiciones aproximadas de las parejas y del ArUco, contadas desde donde arranca el robot: 1,5 m antes de la pareja de la puerta y mirándola. Se sacó de la estima de los recorridos de 17:39 y 17:53, que coincidieron entre sí.

| | x (m) | y (m) |
|---|---|---|
| Pareja 1 (puerta) | 1,6 | 0,0 |
| Pareja 2 | 4,7 | 3,1 |
| Pareja 3 | 8,6 | 3,9 |
| ArUco | 12,15 | 3,25 |

Qué hace el mapa:

- dice hacia qué lado buscar después de cada pareja;
- si no ve nada, el robot explora hacia la siguiente pareja del mapa en vez de seguir derecho;
- al ver una pareja, la terminal dice a cuántos metros quedó de donde dice el mapa (por ejemplo, «pareja 2 a 3.25 m, a 0.1 m de donde dice el mapa»);
- permite usar los pedazos de cono (sección siguiente).

Qué no hace: no corrige la estima ni obliga al robot a pasar por un punto. La que decide qué pareja se cruza es la cámara. Es lo que pide la sección 8 del enunciado: navegar con la estima y las medidas del espacio, y usar los conos para guiarse.

## Pedazos de cono

En las fotos de los registros, los «pedazos» son conos tapados por las patas y los travesaños de los bancos de madera del F3-03, o conos lejanos que salen muy chicos.

- `vision.py` devuelve aparte lo naranja de al menos 60 px que no pasa como cono entero: manchas chicas, más anchas que altas o cortadas por un lado. Las cortadas abajo no, porque están muy cerca. De cada pedazo solo se usa el ángulo, porque el alto no sirve para medir la distancia. Con `--ver` salen en un recuadro amarillo. Los conos enteros se detectan igual que antes: se comparó en las 484 fotos de los registros.
- Solo se usan con `--mapa`:
  - **un pedazo solo:** si no hay pareja ni cono entero y el pedazo está a menos de 30° de la dirección de la siguiente pareja del mapa, el robot avanza 1 m hacia él y vuelve a mirar. Lo intenta como máximo 2 veces por pareja;
  - **un cono entero y un pedazo al lado:** se toman como pareja (suponiendo el pedazo a la misma distancia) si la separación es de 30–90 cm y el centro queda a menos de 1,5 m del mapa. La terminal lo marca como «(un cono entero y un pedazo)».
- El reflejo rojo del piso debajo de un cono también sale como pedazo, pero no molesta: queda en la misma dirección que el cono y no arma pareja con él.

## Recorridos completos desde la puerta del F3-03

Todos con `--seguir --parejas 3`, arrancando a ~1,5 m de la pareja de la puerta.

| Hora | Registro | Qué tenía | Tiempo hasta LLEGO | Lo que se vio |
|---|---|---|---|---|
| 16:24 | `nav_20261128_162422` | Búsqueda por tiempo, sin ARRIMAR | 320 s | Primer recorrido completo. En la pareja 3 «se pegó» y hubo que apretar el pulsador. |
| 17:39 | `nav_20261128_173942` | `--mapa lab` (el primero), giros por ángulo, ArUco a 4 m, ARRIMAR | 180 s | El mapa acertó el lado en cada búsqueda. Al perder el ArUco giró de más y gastó 31 s. |
| 17:53 | `nav_20261128_175357` | Vuelta al ArUco a 20 °/s | 144 s | El cono suelto funcionó dos veces. Perdió el ArUco un momento y lo recuperó sin pasarse. |
| 18:32 | `nav_20261128_183222` | Mapa nuevo y pedazos | **138 s** | Después de la puerta tomó un pedazo de la pareja 2 y no se quedó girando. Esquivó 3 veces las cajas de cartón. |

MIEDO esquivó las cajas de cartón puestas junto a las parejas 2 y 3. En los tres últimos, LLEGO fue «por estima» (0,45–0,46 m después de alinearse) y, al parar, el sensor del frente marcaba 27–33 cm.

**Repetibilidad de la estima** (sirve para el informe). Posición de cada pareja y del ArUco según la estima, promediando lo que se vio a menos de 1,6 m (pareja) o 1 m (ArUco):

| | 17:39 | 17:53 | 18:32 |
|---|---|---|---|
| Pareja 1 | (1,61; 0,02) | (1,61; 0,02) | (1,62; −0,03) |
| Pareja 2 | (4,73; 3,09) | (4,68; 3,10) | (4,76; 3,07) |
| Pareja 3 | (8,65; 3,89) | (8,61; 3,93) | (8,77; 3,49) |
| ArUco | (12,14; 3,12) | (12,16; 3,38) | (12,24; 2,55) |

Las dos primeras parejas salen casi iguales en las tres corridas. La pareja 3 y el ArUco varían hasta ~0,4 y ~0,8 m en y: cuanto más lejos, más se acumula el error de rumbo de la estima. En la corrida de 16:24, que giró mucho más buscando, la pareja 3 salió en (8,61; 2,86) y el ArUco en (11,90; 1,39).

## Cómo se corre

```bash
cd ~/Navegacion
python3 navegacion.py --seguir --parejas 3 --mapa lab --ver        # desde la puerta del F3-03
python3 navegacion.py --seguir --parejas 3 --giros izq,der,der      # sin mapa: solo el lado de cada búsqueda
```

`--giros` y `--mapa` solo sirven con `--seguir`. El mapa lab cuenta desde la puerta del F3-03: arrancando desde otro lugar no sirve.

## Pruebas en la PC

- `python -m unittest discover -s Navegacion`: 27 pruebas, entre ellas las 7 de César para la salida. Las nuevas revisan, entre otras cosas, los giros, el mapa, la búsqueda por ángulo, el cono suelto, los pedazos (incluida una de `vision.py` con una imagen dibujada), ARRIMAR y la vuelta al ArUco.
- Simulación en la PC (no está en el repo): con un mundo como el F3-03, la imagen borrosa al girar y conos que a veces se ven solos, `--mapa lab` llegó 20 de 20 veces; sin mapa, 14 de 20. Con conos que de lejos solo se ven como pedazo, usando los pedazos llegó 19 de 20 (sin usarlos, 11 de 20). Con el ArUco borroso al girar, antes salía «se perdió el ArUco» 17–18 veces en 20 corridas; con la vuelta nueva, ninguna.

## Lo que falta

- [ ] Medir, en LLEGO, cuánto queda del frente del robot a la pared, para ajustar `D_ARRIMAR_M` y que pare a ~10 cm.
- [ ] Revisar el cable del ToF: sale `AVISO,TOF_I2C` cada 10–15 s.
- [ ] Rueda 4 (trasera derecha): a veces da `FALLA,PWM_ALTO_SIN_ENCODER`.
- [ ] `INTERRUMPIDO,IR,1` salió dos veces unos segundos después de LLEGO.
- [ ] **Ruta completa desde la rampa.** Primera prueba a las 19:08 (`nav_20261128_190828`): cruzó bien la pareja de la rampa. Después, `--salida normal` buscó la segunda pareja a la derecha y la ignoró, porque quieto solo veía un cono entero, y en ese modo hace falta la pareja completa a menos de 4,5 m. Para esta ruta se está probando `--seguir` con giros y un mapa del recorrido completo (y otro para cada salida con lluvia). Esa versión no está en el repo; se prueba el lunes.
- [ ] Preguntarle al profe por la zanja del pasillo largo (salida con lluvia A): con ruedas mecanum no se puede cruzar con más potencia.
- [ ] ESPERAR_PUERTA (de `--salida`) espera sin límite si no ve la primera pareja; el enunciado no deja que el robot pase más de 1 minuto quieto.
