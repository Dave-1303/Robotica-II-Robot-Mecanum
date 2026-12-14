# Robot Mecanum · Navegación autónoma entre conos

**Robótica II (MT9005) · II semestre de 2026**

El robot atraviesa cinco puertas formadas por pares de conos naranjas y se estaciona frente a un marcador ArUco. Sus cuatro ruedas Mecanum le permiten desplazarse de lado sin cambiar de orientación. Así puede corregir su posición frente a una puerta estrecha antes de cruzarla y centrarse frente a la base al terminar el recorrido.

[Ver demostración en video](https://youtu.be/JDg9J8C5usg) · [Explorar el recorrido paso a paso](docs/Para_el_equipo/Corrida_30nov_1701/Corrida_30nov_1701.md) · [Consultar el manual técnico](docs/Para_el_equipo/Version_STE/0_LEEME.md)

![Recorrido del robot por las cinco puertas hasta la base en el laboratorio F3-03](docs/Para_el_equipo/Corrida_30nov_1701/recorrido.png)

En la prueba del **30 de noviembre a las 17:01**, el robot cruzó las cinco puertas y se estacionó en **220 segundos**. El análisis enlazado arriba incluye 30 fotografías tomadas en los cambios de estado. Esa prueba usó la [primera versión](Versiones_presentacion/1_30nov_1701_funciono/), anterior a la corrección visual con `--corregir`.

## Cómo funciona

| Placa | Función | Código |
| --- | --- | --- |
| Raspberry Pi 4 | Procesa las imágenes y elige la maniobra cada 100 ms. Envía la orden de velocidad cuando cambia y la repite periódicamente. | [Navegación](Navegacion/navegacion.py) |
| IdeaBoard (ESP32) | Combina las lecturas de dos sensores Sharp y un sensor de tiempo de vuelo VL53L1X. Actualiza 37 distancias de 0° a 180° cada 0,72 s y comunica la Pi con la Teensy. | [Percepción](Percepcion/Percepcion.ino) |
| Teensy 4.1 | Calcula la velocidad de cada rueda por cinemática inversa. Cada 50 ms lee los encoders y ajusta el PWM mediante prealimentación y control PI. | [Locomoción](Locomocion_Final/Locomocion_Final.ino) |

La Raspberry Pi envía por USB una línea de texto con tres enteros `vx,vy,w`. La IdeaBoard la reenvía por UART a la Teensy. Los dos primeros valores indican avance y desplazamiento lateral en mm/s. El tercero indica giro en grados/s. La orden `0,0,0` detiene el movimiento.

### De la primera puerta al estacionamiento

1. **Detectar la puerta.** [Visión](Navegacion/vision.py) segmenta el color naranja en HSV y estima la distancia a partir de la altura aparente de los conos. [Parejas](Navegacion/parejas.py) evalúa qué dos conos pueden formar una puerta.
2. **Alinear y cruzar.** Si el robot llega en ángulo, el estado `ALINEAR` aprovecha el movimiento lateral. Con `--corregir`, el robot se detiene, vuelve a observar la puerta y corrige el desplazamiento respecto al centro antes de avanzar.
3. **Buscar la siguiente puerta.** La secuencia de giros indica hacia dónde buscar después de cada cruce. El mapa aporta una referencia aproximada. Si aparece un obstáculo cercano, el estado `MIEDO` da prioridad a la evasión.
4. **Estacionar.** Tras la última puerta, el robot busca el ArUco de la base, se aproxima, se centra lateralmente con `--centrar` y completa el acercamiento final.

[Diagrama de estados](docs/Para_el_equipo/Resumen_presentacion/maquina_de_estados.png) · [Fases de la alineación](docs/Para_el_equipo/Resumen_presentacion/alinear_con_corregir.png) · [Comportamientos de evasión](Navegacion/comportamientos.py)

## Probar la lógica en una computadora

Con Git y Python 3, ejecuta desde una terminal lo siguiente.

```bash
git clone https://github.com/Dave-1303/Robotica-II-Robot-Mecanum.git
cd Robotica-II-Robot-Mecanum/Navegacion
python3 -m unittest discover -v
```

La suite permite probar la máquina de estados sin conectar las placas. Si falta OpenCV, se omite la prueba que procesa una imagen. Para incluirla, instala NumPy y una versión de OpenCV que incluya `cv2.aruco.ArucoDetector`.

## Ejecutar en el robot

### 1. Preparar las placas

- **Teensy 4.1** — Carga [Locomocion_Final.ino](Locomocion_Final/Locomocion_Final.ino) con el soporte de Teensy para Arduino. Conserva [LocomocionInterrupts.h](Locomocion_Final/LocomocionInterrupts.h) en la misma carpeta. La carpeta `LocomocionTeensy41/` corresponde a una etapa anterior.
- **IdeaBoard** — Abre [Percepcion.ino](Percepcion/Percepcion.ino) junto con su pestaña [Comportamiento.ino](Percepcion/Comportamiento.ino). Selecciona **ESP32 Dev Module** e instala la biblioteca **VL53L1X de Pololu**. Conecta la IdeaBoard por UART a la Teensy y por USB a la Raspberry Pi.
- **Raspberry Pi 4** — Conecta la cámara v2 (IMX219). El programa abre el primer puerto `/dev/ttyUSB*` en orden alfabético a 115200 baudios. Si hay varios adaptadores, comprueba cuál corresponde a la IdeaBoard.

### 2. Comprobar la cámara y las dependencias

En Raspberry Pi OS, instala las dependencias y comprueba que el intérprete tenga acceso al detector ArUco.

```bash
sudo apt update
sudo apt install python3-picamera2 python3-opencv python3-numpy python3-serial python3-pil
python3 -c "import cv2, numpy, serial, PIL, picamera2, libcamera; print(cv2.aruco.ArucoDetector)"
```

Si falla la última instrucción por falta de `ArucoDetector`, actualiza OpenCV a una compilación que incluya esa API. Pillow se utiliza para generar el informe en PDF.

Antes de cambiar de pista, revisa los parámetros de [vision.py](Navegacion/vision.py). La calibración corresponde a una cámara invertida, imágenes de 640 × 480 px, distancia focal de 516 px y conos de 24 cm. El marcador de la base pertenece al diccionario `DICT_ARUCO_ORIGINAL`, tiene ID 1 y su cuadrado negro mide 10 cm de lado. Para ajustar el color a otra iluminación, consulta [calibrar_naranja.py](Vision/calibrar_naranja.py).

### 3. Verificar sin mover las ruedas

Desde `Navegacion/` en la Raspberry Pi, ejecuta la ruta con velocidades de salida forzadas a cero.

```bash
python3 navegacion.py --seco --seguir --parejas 5 --giros der,izq,izq,der,der --mapa pista --alinear --corregir --centrar --rapido
```

El modo `--seco` utiliza la cámara y el puerto serie reales. Añade `--ver` si tienes un escritorio gráfico para inspeccionar las detecciones. Finaliza con **Ctrl+C**.

### 4. Recorrer la pista F3-03

> **Este comando permite el movimiento.** Despeja la pista y comprueba que el pulsador de la Teensy esté al alcance. La secuencia de giros corresponde al [croquis del F3-03](Navegacion/croquis_F3-03.png).

```bash
python3 navegacion.py --seguir --parejas 5 --giros der,izq,izq,der,der --mapa pista --alinear --corregir --centrar --rapido
```

Cuando la terminal indique que el sistema está listo, presiona el pulsador de la Teensy para iniciar. Vuelve a presionarlo para detener el robot. Usa **Ctrl+C** para terminar el programa y cerrar el registro.

## Revisar una prueba

Cada ejecución crea una carpeta `Navegacion/registros/nav_AAAAMMDD_HHMMSS/` con el CSV, las fotografías de los cambios de estado y una copia de la terminal con el comando utilizado. Al salir, [informe_corrida.py](Navegacion/informe_corrida.py) intenta generar un PDF en esa carpeta.

Para comparar resultados, identifica primero qué versión se utilizó.

| Versión | Cuándo consultarla |
| --- | --- |
| [1 · Prueba de 220 s](Versiones_presentacion/1_30nov_1701_funciono/) | Para reconstruir el recorrido del 30 de noviembre sin `--corregir`. |
| [2 · Presentación](Versiones_presentacion/2_solo_B/) | Para consultar la versión que coincide con los módulos de [Navegacion/](Navegacion/). Usa la separación medida entre conos para corregir la posición. |
| [3 · Experimental](Versiones_presentacion/3_todos_los_cambios/) | Para estudiar las comprobaciones adicionales de espacio y la maniobra de retroceso. |

También se conservan las [pruebas de motores, encoders y control PI](pruebas/), la [guía breve del sistema](docs/Para_el_equipo/Version_simple/0_LEEME.md) y la [bitácora de pruebas del 30 de noviembre](docs/Para_el_equipo/09_Cambios_y_pruebas_del_30nov.md).
