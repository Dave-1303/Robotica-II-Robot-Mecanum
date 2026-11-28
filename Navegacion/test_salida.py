import math
import unittest

from comportamientos import calcularEstimulos
from navegacion import Maquina, PASAR_M, T_VUELTA_S
from parejas import X_CAM_M


def puerta(x, y, linea=90):
    """Dos detecciones en coordenadas de cámara, a partir de un centro en el marco del robot."""
    a = math.radians(linea)
    conos = []
    for extremo in (-0.3, 0.3):
        profundidad = x + extremo * math.cos(a) - X_CAM_M
        lateral = y + extremo * math.sin(a)
        conos.append({"d": profundidad, "ang": math.degrees(math.atan2(lateral, profundidad))})
    return conos


def ciclo(m, t, conos=(), frente=999, habilitada=True, aruco=None):
    return m.paso(t, calcularEstimulos({90: frente}), m.elegirPareja(conos), aruco, habilitada)


class SalidaEspejo(unittest.TestCase):
    def cruzarPrimera(self, m):
        ciclo(m, 1, puerta(0.9, 0))
        self.assertEqual(m.estado, "CONOS")
        m.estima.x = 0.9 + PASAR_M
        return ciclo(m, 2)

    def test_elige_frontal_antes_de_aplicar_el_lado(self):
        conos = puerta(2.8, 0) + puerta(1.5, 0.5)
        for salida in ("normal", "lluvia"):
            m = Maquina(True, salida)
            for orden in (conos, list(reversed(conos))):
                p = m.elegirPareja(orden)
                self.assertAlmostEqual(p["x"], 2.8)
                self.assertAlmostEqual(p["y"], 0)
            self.assertEqual(ciclo(m, 0, aruco={"d": 1}), (0, 0, 0))
            self.assertEqual(m.estado, "ESPERAR_PUERTA")
            ciclo(m, 1, conos)
            self.assertEqual(m.estado, "CONOS")
            self.assertEqual(m.centro, (2.8, 0))
            # La otra pareja visible no reemplaza a la puerta que se está cruzando.
            self.assertEqual(ciclo(m, 1.1, puerta(1.5, 0.5)), (0, 0, 0))
            self.assertEqual(ciclo(m, 4), (0, 0, 0))
            self.assertEqual(m.estado, "ESPERAR_PUERTA")

    def test_giro_y_eleccion_en_espejo_con_giro_del_robot(self):
        for salida, signo in (("normal", -1), ("lluvia", 1)):
            with self.subTest(salida=salida):
                m = Maquina(True, salida)
                vx, vy, w = self.cruzarPrimera(m)
                self.assertEqual((m.estado, vx, vy), ("BUSCAR_SALIDA", 0, 0))
                self.assertGreater(signo * w, 0)
                conos = puerta(2.6, signo * 0.8) + puerta(1.5, -signo * 0.5)
                self.assertAlmostEqual(m.elegirPareja(conos)["x"], 2.6)
                # Tras girar 90 grados, la puerta del lado correcto está al frente de la cámara.
                m.estima.th = signo * 90
                ciclo(m, 3, puerta(0.9, 0))
                self.assertEqual(m.estado, "CONOS")
                m.estima.y += signo * (0.9 + PASAR_M)
                ciclo(m, 4)
                self.assertFalse(m.enSalida())
                self.assertEqual(m.estado, "BUSCAR")
                ciclo(m, 5, puerta(2, 0))
                self.assertEqual(m.estado, "CONOS")

    def test_descarta_lado_opuesto_y_espera_con_camara_activa(self):
        m = Maquina(True, "lluvia")
        self.cruzarPrimera(m)
        cmd = ciclo(m, 2 + T_VUELTA_S, puerta(1.5, -0.7), aruco={"d": 1})
        self.assertEqual((m.estado, cmd), ("ESPERAR_PUERTA", (0, 0, 0)))
        self.assertEqual(ciclo(m, 50), (0, 0, 0))
        ciclo(m, 51, puerta(2, 0.8))
        self.assertEqual(m.estado, "CONOS")

    def test_eje_de_puerta_oblicua_y_lado_durante_el_seguimiento(self):
        m = Maquina(True, "lluvia")
        ciclo(m, 1, list(reversed(puerta(0.9, 0, linea=115))))
        self.assertAlmostEqual(m.ejeSalida[1], math.sin(math.radians(25)))
        m.estima.x = 0.9 + PASAR_M
        ciclo(m, 2)
        # y positivo en ambos casos, pero solo la primera puerta está a la izquierda del eje oblicuo.
        ciclo(m, 3, puerta(2, 1.6))
        self.assertEqual(m.estado, "CONOS")
        self.assertIsNone(m.elegirPareja(puerta(2, 0.8)))

    def test_paro_y_miedo_conservan_la_salida(self):
        m = Maquina(True, "normal")
        ciclo(m, 1, puerta(2, 0))
        ciclo(m, 2, puerta(2, 0), frente=40)
        self.assertEqual(m.estado, "MIEDO")
        self.assertEqual(ciclo(m, 3), (0, 0, 0))
        self.assertEqual(m.estado, "ESPERAR_PUERTA")
        ciclo(m, 4, puerta(2, 0))
        self.assertEqual(ciclo(m, 5, habilitada=False), (0, 0, 0))
        self.assertEqual(m.estado, "ESPERA")
        self.assertEqual(ciclo(m, 6), (0, 0, 0))
        ciclo(m, 7, puerta(2, 0))
        self.assertEqual(m.estado, "CONOS")

    def test_cruce_cercano_con_estima_congelada(self):
        m = Maquina(True, "normal")
        ciclo(m, 1, puerta(0.9, 0))
        self.assertGreater(ciclo(m, 2)[0], 0)
        self.assertEqual(ciclo(m, 14), (0, 0, 0))
        self.assertEqual((m.estado, m.cruzadas), ("ESPERAR_PUERTA", []))

    def test_empate_y_modos_sin_semilla(self):
        m = Maquina(True, "normal")
        self.cruzarPrimera(m)
        conos = puerta(2.5, -0.6) + puerta(2.0, -1.55)
        self.assertIsNone(m.elegirPareja(conos))
        for seguir in (True, False):
            sinSalida = Maquina(seguir)
            p = sinSalida.elegirPareja(puerta(2.8, 0) + puerta(1.5, 0.5))
            self.assertAlmostEqual(p["x"], 1.5)
        m = Maquina(True, "normal")
        m.nParejas = 1
        self.cruzarPrimera(m)
        self.assertEqual(m.estado, "BUSCAR")
        self.assertFalse(m.enSalida())
