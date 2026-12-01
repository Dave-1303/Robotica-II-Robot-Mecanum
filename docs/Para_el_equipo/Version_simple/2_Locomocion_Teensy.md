# 2. Locomoción: la Teensy 4.1

Archivos: `Locomocion_Final/Locomocion_Final.ino` (el control) y `Locomocion_Final/LocomocionInterrupts.h` (botón, IR y puerto serie). El programa grabado es `30nov_lado_b`: lo contesta con `VERSION?` (línea 330 del `.h`).

## En corto

- Cada 50 ms hace tres pasos: (1) mide la velocidad de cada rueda con su encoder, (2) calcula la velocidad que necesita cada rueda (cinemática inversa) y (3) calcula el PWM con prealimentación más un PI.
- Recibe `vx,vy,w` y devuelve las velocidades del robot medidas (cinemática directa), que la Pi usa para la estima.
- El botón arranca y para el robot; los IR lo frenan por interrupción.

Las ruedas en los arreglos: 0 delantera izquierda, 1 delantera derecha, 2 trasera izquierda, 3 trasera derecha (línea 9).

## El bucle de 50 ms

`Locomocion_Final.ino`, líneas 336–343:
```cpp
void loop() {
  Locomocion::actualizarUSB();                         // punto 3: recepcion y avisos
  const uint32_t ahora = millis();
  if ((uint32_t)(ahora - tAnteriorMs) < TS_MS) return;
  tAnteriorMs += TS_MS;                                // sin acumular error de periodo
  if ((uint32_t)(ahora - tAnteriorMs) >= TS_MS) tAnteriorMs = ahora;  // resincroniza
  bucleTemporizado(ahora);
}
```

`Locomocion_Final.ino`, líneas 288–315:
```cpp
void bucleTemporizado(uint32_t tMs) {
  ...
  long dc[4];
  medirVelocidades(dt, dc);                            // 1)
  calcularObjetivos();                                 // 2)
  ...
  else if (revisarProtecciones(dc)) {
    int u[4];
    for (int i = 0; i < 4; ++i) u[i] = controlar(i, dt);   // 3)
    ...
  }
  cinematicaDirecta();
  ...
  imprimirTelemetria(tMs, du);
}
```

- `loop()` atiende el puerto serie siempre y cada 50 ms (`TS_MS`, línea 51) llama a `bucleTemporizado()`.
- `dt` es el tiempo real del periodo, medido con `micros()` (líneas 289–292).
- Si la Teensy no está habilitada (botón o IR), no controla (línea 303).

## 1) Velocidad de cada rueda

`Locomocion_Final.ino`, líneas 102–103:
```cpp
void contarA(int g) { if (digitalRead(A[g]) == digitalRead(B[g])) ++cuentas[g]; else --cuentas[g]; }
void contarB(int g) { if (digitalRead(A[g]) != digitalRead(B[g])) ++cuentas[g]; else --cuentas[g]; }
```

- Hay una interrupción en cada cambio de A y de B (lectura 4X): 900 cuentas por vuelta de la rueda (`CPR`, línea 48). El sentido sale de comparar A con B.

`Locomocion_Final.ino`, línea 173:
```cpp
    w[i] = SIGNO_ENCODER[i] * DOS_PI * dc[GRUPO_ENCODER[i]] / (CPR * dt);
```

- ω = 2π · Δcuentas / (900 · dt), en rad/s.

## 2) Cinemática inversa del mecanum

`Locomocion_Final.ino`, líneas 179–190:
```cpp
void calcularObjetivos() {
  const Locomocion::Velocidades c = Locomocion::comando();  // ya en m/s y rad/s
  objetivo[0] = (c.vx_m_s - c.vy_m_s - K_GEOMETRICO * c.omega_rad_s) / RADIO;
  objetivo[1] = (c.vx_m_s + c.vy_m_s + K_GEOMETRICO * c.omega_rad_s) / RADIO;
  objetivo[2] = (c.vx_m_s + c.vy_m_s - K_GEOMETRICO * c.omega_rad_s) / RADIO;
  objetivo[3] = (c.vx_m_s - c.vy_m_s + K_GEOMETRICO * c.omega_rad_s) / RADIO;
  deLado = fabsf(c.vy_m_s) >= 0.020f && fabsf(c.vy_m_s) >= fabsf(c.vx_m_s);   // 30 nov
  // Saturacion proporcional: conserva la direccion del movimiento.
  float mayor = 0;
  for (int i = 0; i < 4; ++i) mayor = fmaxf(mayor, fabsf(objetivo[i]));
  if (mayor > W_MAX) for (int i = 0; i < 4; ++i) objetivo[i] *= W_MAX / mayor;
}
```

Con r = 30 mm y K = ℓ + w = 180 mm (líneas 49–50):

```
ω1 = (vx − vy − K·ωz) / r      delantera izquierda
ω2 = (vx + vy + K·ωz) / r      delantera derecha
ω3 = (vx + vy − K·ωz) / r      trasera izquierda
ω4 = (vx − vy + K·ωz) / r      trasera derecha
```

- Ejemplo de lado: vy = 100 mm/s (hacia la izquierda) da −3,33 rad/s en las ruedas 1 y 4 y +3,33 rad/s en la 2 y la 3.
- Si una rueda pide más de 6 rad/s (`W_MAX`, línea 58; 6 × 0,03 = 180 mm/s), las cuatro se escalan por igual: el robot va más lento pero en la misma dirección.

## Cinemática directa

`Locomocion_Final.ino`, líneas 192–196:
```cpp
void cinematicaDirecta() {
  vxEst = RADIO / 4.0f * (w[0] + w[1] + w[2] + w[3]);
  vyEst = RADIO / 4.0f * (-w[0] + w[1] + w[2] - w[3]);
  wzEst = RADIO / (4.0f * K_GEOMETRICO) * (-w[0] + w[1] - w[2] + w[3]);
}
```

- Es el camino inverso: con las cuatro velocidades medidas calcula vx, vy y ωz del robot.
- Con la telemetría 2 (líneas 278–281) las manda a la Pi como `vx:… vx_est:…`, y la Pi las usa en la estima (documento 1).

## 3) PWM: prealimentación más PI con anti-windup

`Locomocion_Final.ino`, líneas 217–237:
```cpp
  const int s = deseado > 0 ? 0 : 1;
  const float magRef = fmaxf(deseado * ref[i], 0.0f);
  const float uff = FF_U0[i][s] + FF_PISO[i] + FF_M[i][s] * magRef   // prealimentacion (26 nov: + piso)
                    + (deLado ? FF_LADO : 0.0f);                     // 30 nov: de lado
  const float e = deseado * (ref[i] - w[i]);           // error de magnitud
  float u;
  if (despegue[i]) {
    ...
  } else {
    const float v = uff + KP[i] * e + integral[i];     // prealimentacion + PI
    u = constrain(v, 0.0f, PWM_MAX);                   // nunca invierte para frenar
    if (deLado) u = fmaxf(u, PISO_LADO);               // 30 nov: que no se pare (va con el anti-windup)
    integral[i] += dt * (KI[i] * e + KAW * (u - v));   // Euler + back-calculation
  }
```

- **Prealimentación (`uff`):** el PWM que necesita la rueda para esa velocidad, de una recta medida para cada rueda y cada sentido, U0 + M·|ω| (líneas 75–78). Se le suma lo extra del piso (`FF_PISO`, línea 82) y, de lado, `FF_LADO` (línea 86). Hace casi todo el trabajo; el PI corrige lo que falta.
- **PI por rueda**, sintonizado con el método lambda (λ = 0,30 s): KP = τ/(K·λ) y KI = 1/(K·λ) (líneas 66–70). El error está en rad/s y la salida en PWM.
- **Anti-windup por back-calculation** (línea 236): cuando el PWM se satura, la diferencia u − v descarga la integral. KAW = 1/λ (línea 71). La integral se actualiza con Euler.
- **Rampa** de la referencia, 4 rad/s² (líneas 214–215): la rueda no recibe saltos de velocidad.
- **Despegue** (líneas 223–231): con la rueda quieta, el PWM sube poco a poco sin integrar hasta que gira; ahí pasa al PI.
- **Batería 2S:** el control trabaja en «PWM de 5 V» y al escribir al pin multiplica por 0,7 (`ESCALA_PWM`, líneas 53–57; `motor()`, línea 142).

## Botón e IR

`LocomocionInterrupts.h`, líneas 196–208:
```cpp
  if (estado == Estado::HABILITADO) {
    permisoMotores = false;
    estado = Estado::DETENIDO_BOTON;
    frenarMotores();
    eventos |= PARADA_BOTON | CAMBIO_ESTADO;
  } else if (estado == Estado::DETENIDO_IR && !irLibreEstable) {
    eventos |= ARRANQUE_BLOQUEADO;
  } else {
    irEnclavados = 0;
    permisoMotores = true; // Permiso logico para el controlador futuro.
    estado = Estado::HABILITADO;
    eventos |= CAMBIO_ESTADO;
  }
```

- **Botón** (`isrBoton`, líneas 163–167; `procesarPulsacion`, líneas 185–209): con el robot habilitado lo para; parado lo habilita, salvo que un IR siga tapado (`ARRANQUE,BLOQUEADO`).
- **IR** (`isrIR1` e `isrIR2`, líneas 176–183): la interrupción marca el IR. Si sigue activo 20 ms (`IR_CONFIRMA_MS`, línea 39), `pararPorIR()` (líneas 147–160) frena los motores y la Teensy avisa `INTERRUMPIDO,IR`.
- La Pi lee esos avisos y pasa a ESPERA; al volver a habilitar la Teensy sigue donde iba (documento 5).

## Si el profe pregunta

- **¿Por qué prealimentación y no solo un PI?** Cada motor necesita ~100–130 de PWM solo para empezar a girar (`FF_U0`). Con solo el PI, la integral tardaba en llegar ahí y la rueda iba a saltos.
- **¿Cómo se sintonizó el PI?** Con el método lambda, usando el modelo de primer orden de cada rueda (ganancia K y constante de tiempo τ medidas). En el piso τ ≈ 0,25 s (`Locomocion_Final.ino`, líneas 67–68).
- **¿Qué protecciones tiene?** Para si una rueda tiene PWM alto y el encoder no cuenta (motor o encoder desconectado), si el encoder cuenta al revés del PWM (`Locomocion_Final.ino`, líneas 243–253) o si un periodo dura más de 75 ms (línea 302).
