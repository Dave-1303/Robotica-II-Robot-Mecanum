# Calibrar el color naranja de los conos (23 nov)
# Camara: Camera Module v2 (IMX219) en la Raspberry Pi 4
# Ventanas: "camara" (imagen + cono detectado), "mascara" (lo que cae en el rango HSV)
# y "controles" (barras para mover el rango).
# Teclas: q = salir, s = guardar foto. Al salir imprime los valores HSV.

import time
import cv2
import numpy as np
from picamera2 import Picamera2
from libcamera import Transform

ANCHO, ALTO = 640, 480
AREA_MIN = 300          # px, para no tomar puntitos sueltos como cono

# Camara: modo 1640x1232 (todo el sensor) achicado a 640x480
cam = Picamera2()
config = cam.create_preview_configuration(
    main={"size": (ANCHO, ALTO), "format": "RGB888"},   # sale en orden BGR, como usa OpenCV
    raw={"size": (1640, 1232)},
    transform=Transform(hflip=1, vflip=1))   # 24 nov: camara de cabeza en el chasis, se voltea 180
cam.configure(config)
cam.start()
time.sleep(1)   # que se ajuste la exposicion

# Barras para el rango HSV (en OpenCV H va de 0 a 179)
def nada(x):
    pass

cv2.namedWindow("controles")
cv2.createTrackbar("H min", "controles", 0, 179, nada)
cv2.createTrackbar("H max", "controles", 20, 179, nada)
cv2.createTrackbar("S min", "controles", 170, 255, nada)   # 25 nov: igual que vision.py (120 dejaba pasar carton)
cv2.createTrackbar("V min", "controles", 80, 255, nada)

kernel = np.ones((3, 3), np.uint8)   # 25 nov: igual que vision.py (5x5 borraba la punta de lejos)
nFoto = 0

while True:
    img = cam.capture_array()
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)

    hMin = cv2.getTrackbarPos("H min", "controles")
    hMax = cv2.getTrackbarPos("H max", "controles")
    sMin = cv2.getTrackbarPos("S min", "controles")
    vMin = cv2.getTrackbarPos("V min", "controles")

    # Mascara: blanco = pixeles naranja
    mascara = cv2.inRange(hsv, (hMin, sMin, vMin), (hMax, 255, 255))
    mascara = cv2.morphologyEx(mascara, cv2.MORPH_OPEN, kernel)   # quita puntitos

    # El contorno mas grande se toma como el cono
    contornos, _ = cv2.findContours(mascara, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if contornos:
        c = max(contornos, key=cv2.contourArea)
        if cv2.contourArea(c) > AREA_MIN:
            x, y, w, h = cv2.boundingRect(c)
            cx = x + w // 2   # centro en x: dice si el cono esta a la izq o a la der
            cv2.rectangle(img, (x, y), (x + w, y + h), (0, 255, 0), 2)
            cv2.putText(img, f"cx={cx} alto={h}px", (x, max(y - 8, 15)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)

    cv2.imshow("camara", img)
    cv2.imshow("mascara", mascara)

    tecla = cv2.waitKey(1) & 0xFF
    if tecla == ord("q"):
        break
    if tecla == ord("s"):
        nFoto += 1
        cv2.imwrite(f"naranja_{nFoto}.jpg", img)
        cv2.imwrite(f"mascara_{nFoto}.jpg", mascara)
        print("Guardadas naranja_%d.jpg y mascara_%d.jpg" % (nFoto, nFoto))

print(f"Rango final: H {hMin}-{hMax}, S >= {sMin}, V >= {vMin}")
cam.stop()
cv2.destroyAllWindows()
