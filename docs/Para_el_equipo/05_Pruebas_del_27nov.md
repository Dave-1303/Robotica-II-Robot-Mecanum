# 5. Pruebas del 27 nov: el robot navegando solo

## En corto

- Fue la primera vez que el robot hizo un recorrido solo, con la navegación de la Pi. Se probó en el pasillo de la casa con la ruta corta `RUTA_CASA`: una pareja de conos a 1,5 m y la «base» a 3 m (sin ArUco).
- **Funciona:** arranca con el pulsador, ve la pareja, va al centro, la cruza, sigue hacia la base y se detiene al llegar. Con tres cajas en el camino las esquivó sin tocar ninguna.
- En el camino aparecieron cuatro problemas, y los cuatro se arreglaron: conos cortados en la imagen, el ToF descentrado, un cable del ToF suelto y MIEDO entrando tarde.
- Quedan pendientes: probar en el TEC (ruta real y ArUco), el Sharp derecho que ve cosas cerca, la causa de fondo del frente que se ve «una pasada sí y una no» y la batería de 7,4 V.

## 1. Cómo se probó

- **Teensy:** con la versión normal (`Locomocion_Final_26nov_kp.hex`, KP ×4).
- **Pi:** `navegacion.py` con el plan B (ACOPLAR sin movimiento de lado; documento 1).
- **Pasillo:** los conos del profe (los mismos de la presentación), con la pareja a 1,5 m del inicio, y después cajas como obstáculos.
- **Para ver lo que ve la cámara** se agregó la opción `--ver`, que abre una ventana con la imagen marcada (conos, pareja, ArUco y estado). Se corre desde la Terminal del escritorio de la Pi por VNC:

  ```bash
  python3 navegacion.py --seco --casa --ver   # sin mover los motores
  python3 navegacion.py --casa --ver          # moviéndose
  ```

- Cada corrida guarda un `.csv` con una fila cada 0,1 s y fotos en cada cambio de estado (`~/Navegacion/registros/`). Con eso se revisó todo lo de abajo.

## 2. Recorrido sin obstáculos

### Prueba en seco

El robot se queda quieto, pero el programa hace todo lo demás. Resultado:

- llegan la matriz de la IdeaBoard y las velocidades de la Teensy;
- al apretar el pulsador pasa de ESPERA a DEAMBULAR y, en el mismo segundo, a **CONOS** con la pareja a 1,63 m;
- al apretarlo otra vez se detiene, y al volver a apretarlo sigue donde iba;
- cada ciclo tarda 6–13 ms (11–40 ms con la ventana de `--ver`). El límite es 100 ms.

### Primera corrida de verdad: el problema de los conos cortados

Hizo el recorrido completo: CONOS a 150 mm/s, y a 100 mm/s con la pareja a menos de 1 m; cruzó la pareja, siguió en DEAMBULAR y se detuvo en LLEGÓ.

Pero en el registro se vio algo raro: con la pareja a 0,5 m, la distancia a la pareja **subió** de 0,50 a 0,73 m mientras el robot avanzaba, y la estima se corrió 8 cm hacia atrás y 12° de rumbo, sin que el robot girara.

**La causa:** a 0,5 m cada cono ya no cabe entero en la imagen y se sale por el lado. Un cono cortado pierde la punta, se ve más bajito y parece más lejos, y su centro se corre. Con eso, la corrección con la pareja movió la estima para el lado equivocado.

**El arreglo** (`vision.py`, líneas 92–93): los conos que tocan el borde izquierdo o derecho de la imagen no se usan, igual que ya pasaba con los cortados por abajo. El robot deja de ver la pareja a ~0,7 m y la cruza por estima, como ya estaba pensado (documento 2).

### Segunda corrida: con el arreglo

- La distancia a la pareja bajó pareja hasta 0,70 m, y el rumbo se quedó entre −1° y −3°, sin saltos.
- Cruzó la pareja y llegó a LLEGÓ.

**Error de la estima** (sirve para el informe):

| | Estima | Real |
|---|---|---|
| Avance | 2,84 m | ~2,8 m (con cinta, desde la línea de salida) |
| Giro al final | −12,6° (a la derecha) | ~11–12° a la derecha (medido en una foto desde arriba contra las juntas del piso) |

O sea, unos **4 cm y 1° en 2,8 m**. Es aproximado: la medida con cinta fue a ojo y la pareja corrigió la estima en el camino.

## 3. Con obstáculos

El enunciado (p. 3) dice que en el pasillo y en el laboratorio habrá cajas u objetos de al menos 10 cm que **no están en el croquis**. El robot tiene que esquivarlos solo, sin perder el rumbo hacia la siguiente pareja, y **si choca se penaliza al subgrupo**. Hasta el 27 nov ninguna prueba había tenido obstáculos.

Se pusieron tres cajas:

- **A:** a 0,8 m, en el centro del camino, antes de la pareja;
- **B:** a 2,3 m, después de la pareja, entre el centro y un poco a la izquierda;
- **C:** un poco antes de B, a la derecha, sin tapar el camino.

### Corrida 1: las esquivó, pero MIEDO entró tarde

- No tocó nada. La caja A tapaba un cono, así que arrancó en DEAMBULAR; esquivó A con el Braitenberg, vio la pareja después y la cruzó. Frente a B entró a MIEDO y la pasó.
- **El problema:** MIEDO entró con la caja a 27 cm del centro del robot, cuando el umbral era 40. El frente del robot quedó a unos 12–14 cm de la caja.
- **Lo que mostró el registro:** con el robot quieto y la caja A al centro, la distancia al frente salió 81, 215, 81, 999, 81… O sea, **una matriz sí y otra no**. Además, la caja centrada salía solo del lado izquierdo de la matriz.
- Al frente solo mira el ToF; los Sharp no cuentan entre 45° y 135°. Que la caja saliera a la izquierda quería decir que **el ToF estaba corrido a la derecha**. Se centró el brazo del servo con `#centro` (en miniterm).

### Corrida 2: chocó con la caja A

- Esta vez la distancia al frente salió **999 (libre) en toda la corrida**, incluso quieto frente a la caja. Chocó con A, y frente a B lo frenaron los IR de la Teensy.
- Con `#crudo` se vio que **el ToF no respondía**: al arrancar, la IdeaBoard decía `AVISO,TOF_NO_RESPONDE,SIGO_CON_LOS_SHARP`, y sus columnas daban siempre `-1`.
- **Eran los cables del ToF:** se movieron al centrar el brazo. Se arreglaron y volvió a medir.

### Corrida 3: esquivó todo

- No tocó nada. Frente a A entró a MIEDO con 36 cm, giró hacia el lado correcto (la caja estaba a la izquierda), la rodeó y siguió. Llegó a LLEGÓ.
- Frente a B hizo **zigzag**: entró y salió de MIEDO cuatro veces, cambiando de lado.
- **Dos cosas que se vieron en el registro:**
  1. El frente **sigue saliendo una matriz sí y otra no** (105, 999, 106, 999…), y en las corridas sin cajas pasaba igual con la pared del fondo. O sea que no era solo el ToF descentrado: en uno de los dos sentidos del barrido, lo que mide el ToF no queda en la franja del camino. La causa de fondo está en Percepción y falta medirla con `#crudo`.
  2. El **Sharp derecho ve algo cerca casi siempre**: el estímulo de la derecha estuvo alto en el 65 % de las filas, incluso con el robot quieto (antes era entre 1 y 11 %). Empezó cuando se arregló el ToF; puede ser un cable delante del Sharp o que el Sharp quedó apuntando al piso. Eso hace que el robot vaya más lento (bajó a 37–62 mm/s) y que MIEDO elija mal hacia dónde girar, que es de donde salió el zigzag.

### El parche de MIEDO (sin probar en el robot)

Como el frente se revisa bien solo cada ~1,4 s, en ese rato el robot avanza 10–15 cm. Se hicieron dos cambios:

1. MIEDO entra con menos de **50 cm** y sale con más de **60** (antes 40 y 50; `comportamientos.py`, líneas 25–28).
2. El frente que se usa es el **más cercano de las dos últimas matrices** (`navegacion.py`, líneas 671–678). Así no sale de MIEDO con la pasada que no ve la caja.

Repitiendo con las lecturas reales de las corridas 1 y 3, MIEDO habría entrado a 41 y 49 cm, en vez de 27 y 30. Falta probarlo en el robot.

## 4. Cosas prácticas que se aprendieron

- **Para arrancar el robot se usa el pulsador del robot.** El botón blanco de la Teensy es solo para grabar: si se aprieta con el programa corriendo, la Teensy queda en «modo de grabar», los drivers quedan sin control y una rueda puede girar sola a todo.
- **Antes de correr `navegacion.py`, la Teensy tiene que estar detenida** (LED naranja apagado; el programa dice `ESTADO,DETENIDO,...`). Si ya estaba habilitada, el robot arranca solo apenas llega la primera matriz.
- **No abrir miniterm mientras corre `navegacion.py`**: los dos leen el mismo puerto y el programa se cae con `SerialException`.
- **`#centro`** (en miniterm) deja los servos quietos en el centro: el ToF recto al frente, el Sharp derecho a 45° hacia la derecha y el izquierdo a 45° hacia la izquierda. Sirve para revisar si un brazo se corrió.
- **Cuidar los cables del ToF.** Con cada barrido el cable se dobla; conviene dejarle holgura y amarrarlo al brazo para que no se doble justo en la soldadura. Ya se dañaron dos ToF, y esta vez fue un cable.

## 5. Locomoción (detalle en el documento 1)

- **Prueba del empujón:** de lado, con las ruedas en 255, el robot avanza solo mientras se le empuja. Le falta fuerza también andando, no solo al arrancar: hace falta más voltaje.
- **Adaptadores de las ruedas:** se rompieron dos y se cambiaron por uno hecho a mano. Se encontró por qué se aflojaban (el eje del motor tiene forma de D y el agujero era redondo) y ya están los STL para imprimir repuestos, en dos versiones.

## 6. Pendientes

**En el TEC (F3-03):**

- [ ] Medir dónde está cada pareja y la base, y poner los puntos en `RUTA`.
- [ ] ArUco: tomarle fotos con la cámara del robot, medir el cuadro negro y ver qué ID detecta. Probar ACOPLAR.
- [ ] Revisar el naranja con la luz del laboratorio (con `--seco --ver` se ve directo).
- [ ] Probar el parche de MIEDO con una caja al frente: que entre con unos 50 cm.

**En el robot:**

- [ ] Sharp derecho: con `#centro` y `#crudo`, y nada cerca, debe marcar ~140–450 mV. Si marca 700 o más, buscar qué tiene enfrente o si está torcido.
- [ ] Causa de la alternancia del frente: `#crudo` con una caja al centro a ~60 cm, robot quieto, unas 3 pasadas. Con eso se ve en qué posición del servo aparece la caja en cada sentido.
- [ ] Velocidades mínimas en DEAMBULAR y ACOPLAR (documento 3).
- [ ] Comprar el portapilas y el interruptor; medir VMS; imprimir los adaptadores.
- [ ] Subir al repo el parche de MIEDO y estos documentos.

**Registros de estas pruebas** (en `Navegacion/registros/` del espejo; no se suben al repo):

| Registro | Qué fue |
|---|---|
| `nav_20261127_054722` | Primera corrida, con el problema de los conos cortados |
| `nav_20261127_060342` | Segunda corrida, con el arreglo; medida de la estima |
| `nav_20261127_062707` | Cajas, corrida 1 (MIEDO tarde) |
| `nav_20261127_063945` | Cajas, corrida 2 (ToF sin cables) |
| `nav_20261127_075538` | Cajas, corrida 3 (esquivó todo, zigzag en B) |
