# 3. Percepción (IdeaBoard) y los comportamientos de la Tarea 8

Archivos: `Percepcion/Percepcion.ino` (IdeaBoard) y `Navegacion/comportamientos.py` (Pi).

## En corto

- La IdeaBoard mueve tres servos juntos ±45°: el ToF mira al frente y hay un Sharp en cada esquina. Lee los tres sensores cada 40 ms y completa una pasada cada 0,72 s (líneas 49–51).
- Cada lectura se pasa al centro del robot y cae en uno de 37 ángulos: 0° derecha, 90° frente, 180° izquierda. El resultado es la «matriz», en cm, con 999 = libre.
- En la Pi, la matriz se convierte en estímulos. Con ellos avanza con DEAMBULAR (Braitenberg 3b) y gira ante un obstáculo con MIEDO (Braitenberg 2a), con los mismos números de la Tarea 8.
- Lo que no empieza con `#` la IdeaBoard se lo pasa a la Teensy.

## De la lectura a la matriz

`Percepcion.ino`, líneas 233–243:
```cpp
void agregarPunto(int i, float phi, float d) {
  float r = R_SENSOR[i] + d;                    // del eje del servo al obstaculo
  float x = EJE_X[i] + r * cos(radians(phi));
  float y = EJE_Y[i] + r * sin(radians(phi));
  float rho = sqrt(x * x + y * y) / 10;         // distancia desde el centro del robot, en cm
  float theta = degrees(atan2(y, x)) + 90;      // 7 nov: angulo de 0 a 180 (90 = frente)
  if (i > 0 && theta > ANG_SOLO_TOF_MIN && theta < ANG_SOLO_TOF_MAX) return;   // 10 nov: Sharp al frente no cuenta
  int k = lround(theta / PASO_MATRIZ);
  if (k < 0 || k >= N_ANGULOS) return;
  unificar(k, rho, 1 / (SIGMA_CM[i] * SIGMA_CM[i]));
}
```

- Cambio de coordenadas: a la posición del eje del servo (`EJE_X`, `EJE_Y`, líneas 43–44) le suma la lectura en la dirección en que apunta el sensor. Después calcula la distancia y el ángulo desde el centro del robot.
- Los Sharp solo cuentan en los costados; entre 45° y 135° manda el ToF (línea 239).
- El ángulo de cada lectura se corrige 4° por el retraso de la medición (`RETRASO_GRADOS`, líneas 53 y 191).

`Percepcion.ino`, líneas 247–258:
```cpp
void unificar(int k, float d, float w) {
  if (sumaW[k] > 0) {
    float actual = sumaWD[k] / sumaW[k];
    if (d > actual + DIFERENCIA_MAX_CM) return;   // mucho mas lejos: no cuenta
    if (d < actual - DIFERENCIA_MAX_CM) {         // mucho mas cerca: se empieza con la nueva
      sumaWD[k] = 0;
      sumaW[k] = 0;
    }
  }
  sumaWD[k] += w * d;
  sumaW[k] += w;
}
```

- Si dos lecturas caen en el mismo ángulo, se promedian con pesos w = 1/σ² (σ de la Tarea 6: ToF 0,5 cm y Sharp 5 cm, línea 79). Se le hace más caso al sensor que varía menos.
- Si difieren más de 15 cm, gana la más cercana, para no chocar.
- Al final de cada pasada, cada ángulo con datos queda con su promedio y los que no tienen datos quedan en 999 (`cerrarPasada()`, líneas 261–268).
- Se manda como `MATRIZ,t_ms,0:dist,5:dist,...,180:dist` (`enviarMatriz()`, líneas 278–284). La Pi la lee con `leerMatriz()` (`navegacion.py`, líneas 1292–1301) y solo la acepta si trae los 37 ángulos.

`Percepcion.ino`, líneas 396–400:
```cpp
  // todo lo demas es para la Teensy (vx,vy,w  t  ESTADO?  IR?)
  // 9 nov: un comando de velocidad manual le quita el control a la autonomia
  if (autonomiaActiva() && strchr(txt, ',') != NULL) apagarAutonomia();
  Serial2.print(txt);
  Serial2.print('\n');
```

## En la Pi: de la matriz a los estímulos

`comportamientos.py`, líneas 62–70:
```python
        # el punto en cm hacia el costado y hacia adelante; solo cuenta si cae en la franja
        rad = math.radians(ang)
        lateral = d * math.cos(rad)
        adelante = d * math.sin(rad)
        if abs(lateral) < MEDIO_ANCHO_CM and adelante < e.distFrente:
            e.distFrente = adelante

        s = (D_LEJOS_CM - d) / (D_LEJOS_CM - D_CERCA_CM)
        s = min(max(s, 0.0), 1.0) * math.sin(rad)   # pesado por sin: al costado no estorba
```

- **`distFrente`:** lo más cercano dentro de la franja del ancho del robot, ±18 cm (línea 29). Es lo que usa MIEDO.
- **Estímulo `s`:** vale 0 a 100 cm o más y 1 a 50 cm o menos, en línea recta entre medio (líneas 12–13). Se multiplica por sen(ángulo), así que algo justo al costado no estorba. Cada lado se queda con su estímulo más alto (líneas 71–77).

## DEAMBULAR (Braitenberg 3b)

`comportamientos.py`, líneas 81–87:
```python
def deambular(e):
    """Braitenberg 3b. Devuelve (vx en mm/s, w en grados/s)."""
    vIzq = V_MAX_MM_S - K_MM_S * e.sDer
    vDer = V_MAX_MM_S - K_MM_S * e.sIzq
    vx = (vIzq + vDer) / 2
    w = math.degrees((vDer - vIzq) / ANCHO_MM)    # w positivo = gira a la izquierda
    return vx, w
```

- Cruzado e inhibitorio: el estímulo de la derecha frena la rueda izquierda y el de la izquierda frena la derecha. Así, cerca de algo va más lento y se aleja suave.
- V_MAX = 150 mm/s (180 con `--rapido`) y K = 120 mm/s (líneas 16–17).
- `ANCHO_MM` = 360 porque la Teensy usa ℓ + w = 180 mm: la diferencia entre lados es 2 · 180 · ω (línea 18).
- En EXPLORAR e IR_HACIA_PAREJA, a este `w` se le suma la corrección hacia el objetivo (`avanzar()`, documento 5).

## MIEDO (Braitenberg 2a)

`comportamientos.py`, líneas 90–99:
```python
def elegirSentidoMiedo(e):
    """+1 = girar a la izquierda, -1 = a la derecha. Se decide al entrar a MIEDO."""
    if abs(e.sIzq - e.sDer) >= DIF_CLARA:
        return 1 if e.sDer > e.sIzq else -1       # Braitenberg 2a: hacia la rueda lenta
    return 1 if e.libreIzq > e.libreDer else -1   # parejos: hacia la mitad mas libre


def miedo(sentido):
    """Gira en su sitio (vx = 0) para no acercarse mas."""
    return 0.0, math.degrees(sentido * K_MIEDO_MM_S / ANCHO_MM)   # ~29 grados/s
```

- Entra con algo a menos de 50 cm en la franja y sale con más de 60 cm (histéresis, líneas 27–28). Después de 3 s girando le bastan 50 cm (línea 31). La salida está en `revisarSalidaMiedo()` (`navegacion.py`, líneas 387–402).
- El sentido se decide una sola vez, al entrar: hacia el lado con menos estímulo; si están parejos, hacia la mitad más libre. Así no se queda dudando entre izquierda y derecha.
- Gira en su lugar (vx = 0) a ~29°/s.

## Si el profe pregunta

- **¿Por qué la histéresis de 50 y 60 cm?** Para que no entre y salga de MIEDO con cada matriz nueva.
- **¿Por qué el frente se toma de dos matrices?** El frente sale bien en un solo sentido del barrido (una matriz sí y otra no). Se usa el más cercano de las dos últimas (`navegacion.py`, líneas 1528–1532).
- **¿Qué no ve?** Los pies de una persona no los ve el sensor del frente, y de lado solo ve hasta ~35 cm con los Sharp (`SHARP_MAX_CM`, línea 65 de `Percepcion.ino`). Por eso nadie se debe parar en el camino.
