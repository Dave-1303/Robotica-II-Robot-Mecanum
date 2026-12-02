# Manual del código del robot mecanum (formato STE)

**Documento MT9005-PF-MC · Revisión 4 · 1 dic 2026**
Proyecto final MT9005 · Grupo: César, Daniel y David
Redacción: lenguaje técnico simplificado según ASD-STE100, adaptado al español.

## 0.1 Objetivo del manual

Este manual describe el código del robot. Cada capítulo da los términos, el código con sus números de línea y la tarea de cada línea.

Cada sección empieza con una **idea general** en prosa: qué hace esa parte del programa y por qué. Después vienen el código y la tabla línea por línea.

El contenido es el mismo de la carpeta [`Version_simple/`](../Version_simple/0_LEEME.md). La diferencia es la redacción: oraciones cortas, un término para cada cosa y una tabla para cada bloque de código.

## 0.2 Capítulos

| Cap. | Tema | Archivos de código | Estado |
|---|---|---|---|
| 0 | Generalidades y términos de Python | — | Hecho |
| 1 | [Sistema y ciclo principal de la Raspberry Pi](1_Sistema_y_ciclo.md) | `navegacion.py` | Hecho |
| 2 | [Locomoción: la Teensy](2_Locomocion_Teensy.md) | `Locomocion_Final.ino`, `LocomocionInterrupts.h` | Hecho |
| 3 | [Percepción: la IdeaBoard, DEAMBULAR y MIEDO](3_Percepcion_y_Tarea8.md) | `Percepcion.ino`, `comportamientos.py` | Hecho |
| 4 | [Visión: conos, parejas y ArUco](4_Vision.md) | `vision.py`, `parejas.py` | Hecho |
| 5 | [Máquina de estados](5_Maquina_de_estados.md) | `navegacion.py` | Hecho |

## 0.3 Cómo usar este manual

1. Lea la sección 0.6 (términos de Python) antes del capítulo 1.
2. Al inicio de cada capítulo, lea la tabla de términos.
3. En cada sección, lea primero la idea general. No lea el código hasta entender la idea general.
4. Abra el archivo de código al lado del manual.
5. Busque cada número de línea en el archivo. Compare el código con el bloque del manual.
6. Lea la tabla de cada bloque, una fila cada vez.
7. Si no entiende un término, busque el término en las tablas de términos.
8. Al final de cada capítulo, haga el procedimiento «Cómo explicarlo». Diga cada paso en voz alta.

## 0.4 Tipos de recuadros

| Recuadro | Significado |
|---|---|
| **PRECAUCIÓN** | Un error común al explicar el código. El error puede costar puntos. |
| **NOTA** | Información útil. Una nota no da instrucciones. |
| **EXTRA** | Un recurso que no está en las láminas ni en la clase. El grupo tiene que poder explicarlo. |

> **NOTA:** En este manual, «aviso» es un término del código (un mensaje de texto sobre un evento). Por eso los recuadros no se llaman «avisos».

## 0.5 Reglas de redacción (ASD-STE100)

- Una instrucción en cada oración. La instrucción usa el modo imperativo.
- Las oraciones de procedimiento tienen 20 palabras o menos. Las oraciones de descripción tienen 25 palabras o menos.
- El texto usa la voz activa. El texto no usa gerundios.
- Cada término tiene un solo significado. Las tablas de términos dan el significado.
- La condición está primero: «Si …, …».
- Los recuadros están antes del texto al que aplican.

## 0.6 Términos de Python

Los ejemplos son de `Navegacion/navegacion.py`. El número es la línea.

| Término | Significado | Ejemplo |
|---|---|---|
| Ejecutar | Hacer las instrucciones de un programa o de un bloque. | — |
| Comentario `#` | Texto para las personas. Python no ejecuta los comentarios. | `# rumbo a la mitad del paso` (248) |
| Texto de ayuda `"""…"""` | La descripción de una función, en la primera línea del bloque. Python no la ejecuta. | Línea 247 |
| Variable | Un nombre que guarda un dato. El signo `=` guarda el dato en la variable. | `t = time.time()` (1522) guarda la hora en `t`. |
| Bloque | Las líneas con más sangría debajo de una línea que termina en `:`. El bloque pertenece a esa línea. | Las líneas 1522–1597 son el bloque del `while` de la línea 1521. |
| Función (`def`) | Un bloque con nombre. Recibe datos (argumentos) y puede devolver un resultado. | `def normalizar(ang):` (233) |
| `return` | Termina la función y devuelve el resultado. | `return (ang + 180) % 360 - 180` (235) |
| Llamar una función | Ejecutar la función. Forma: nombre y datos entre paréntesis. | `normalizar(self.th + w * dt)` (251) |
| Biblioteca (`import`) | Código que otras personas escribieron. `import` carga la biblioteca. | `import math` (50): seno, coseno y radianes. |
| Módulo | Otro archivo `.py` del proyecto. `import` también carga un módulo. | `import vision` (1477) carga `vision.py`. |
| Clase (`class`) | Un molde. Junta los datos y las funciones de una misma cosa. | `class Estima:` (239) |
| Objeto | Una variable que Python hace con una clase. | `enlace = Enlace(seco)` (1485) |
| Método | Una función de una clase. Forma: `objeto.método()`. | `enlace.leer()` (1523) |
| Atributo | Un dato de un objeto. Forma: `objeto.dato`. | `maq.estima.x`: la x de la estima de la máquina. |
| `self` | Dentro de un método, `self` es el objeto mismo. | `self.x = 0.0` (242) |
| `__init__` | El método que Python ejecuta cuando hace el objeto. Da los valores iniciales. | Líneas 241–244 |
| `if` / `elif` / `else` | `if`: si la condición es verdadera, ejecuta el bloque. `elif`: «si no, y si…». `else`: «si no». | Líneas 1557 y 1562 |
| `while True:` | Repite el bloque sin fin. | Línea 1521 |
| `for x in lista:` | Repite el bloque una vez para cada elemento de la lista. | Línea 1559 |
| `break` | Sale del `for` o del `while`. | Línea 1378 |
| `continue` | Salta a la repetición siguiente del `for` o del `while`. | Línea 1363 |
| `for … else` | Python ejecuta el bloque `else` solo si el `for` terminó sin `break`. | Líneas 1374–1380 |
| `True`, `False` | Verdadero y falso. | `self.habilitada = False` (1329) |
| `None` | «Sin dato». | `e = None` (1524) |
| `and`, `or`, `not` | y, o, no. | `cmd != self.cmd or t - self.tCmd > 0.5` (1395) |
| Comparaciones | `==` igual, `!=` diferente, `<` menor, `>` mayor, `<=` menor o igual, `>=` mayor o igual. | Línea 1395 |
| Lista `[ ]` | Varios datos en orden. `.append(x)` agrega x al final. | `self.vel = []` (1328), `self.vel.append(v)` (1345) |
| Tupla `( , )` | Varios datos en orden. Una tupla no cambia. | `self.cmd = (0, 0, 0)` (1331) |
| Desempacar | Guardar cada dato de una tupla en su propia variable. | `vx, vy, w = maq.paso(...)` (1550) |
| Diccionario `{clave: valor}` | Datos con nombre. `d["clave"]` lee el valor de esa clave. | La matriz es `{ángulo: distancia}` (1294–1298). `pareja["ang"]` (1281) |
| Texto | Letras entre comillas. | `"0,0,0"` (1401) |
| Texto con formato | `f"{x:.2f}"` escribe x con 2 decimales. `"%d" % n` escribe n como entero. | Líneas 1396 y 1421 |
| `x += a` | Suma a al valor de x. Es igual a `x = x + a`. | Línea 249 |
| `try` / `except` / `finally` | `try` ejecuta un bloque. Si hay un error del tipo de `except`, ejecuta ese bloque. Python ejecuta `finally` siempre, al final. | Líneas 1513, 1598 y 1600 |
| `raise` | Produce un error a propósito. | Línea 1440 |
| Opción de la línea de comandos | Una palabra que usted escribe después del nombre del programa. El programa la lee como `args.nombre`. | `--rapido` (1452) da `args.rapido` (1496) |
| `print` | Escribe un texto en la terminal. | Línea 1515 |

## 0.7 Archivos y versiones

> **PRECAUCIÓN:** Los números de línea son de la versión final del 1 dic, la del repo y la de la Pi. Si un archivo cambia, los números cambian. Compare el md5 antes de usar el manual.

| Archivo | md5 (inicio) |
|---|---|
| `Navegacion/navegacion.py` | `99eebd01` |
| `Navegacion/vision.py` | `9ec51b30` |
| `Navegacion/parejas.py` | `968fba76` |
| `Navegacion/comportamientos.py` | `dc873cae` |
| `Locomocion_Final/Locomocion_Final.ino` | `37892416` (grabado como `30nov_lado_b`) |
| `Locomocion_Final/LocomocionInterrupts.h` | `a02ae5a1` |
| `Percepcion/Percepcion.ino` | `69de6f04` |

## 0.8 Registro de revisiones

| Rev. | Fecha | Cambio |
|---|---|---|
| 0 | 1 dic 2026 | Emisión inicial: capítulos 0 y 1. |
| 1 | 1 dic 2026 | Idea general en prosa al inicio de cada sección del capítulo 1. |
| 2 | 1 dic 2026 | Capítulos 2 a 5, con el mismo formato. |
| 3 | 1 dic 2026 | `navegacion.py` nuevo (`de3254b9`): una carpeta por corrida y la copia de la terminal. Los números de línea no cambian. |
| 4 | 1 dic 2026 | `navegacion.py` `75e5f5e7` y `parejas.py` `968fba76`: `--corregir` usa la separación medida de los conos (50 o 66 cm). Los números de línea no cambian. |
| 5 | 2 dic 2026 | `navegacion.py` `99eebd01`: al salir arma el informe en PDF de la corrida (`informe_corrida.py`). Las líneas nuevas van al final del archivo; los números de línea no cambian. |
