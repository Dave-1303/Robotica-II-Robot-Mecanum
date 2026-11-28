import math
import unittest

import navegacion as nav
from comportamientos import calcularEstimulos


def pareja(x, y=0):
    return {"x": x, "y": y, "d": math.hypot(x, y),
            "ang": math.degrees(math.atan2(y, x)), "linea": 90}


class EstadosDeAvance(unittest.TestCase):
    def arrancar(self, seguir=False):
        maq = nav.Maquina(seguir)
        self.assertEqual(maq.paso(0, None, None, None, True), (0, 0, 0))
        self.assertEqual(maq.estado, "ESPERA")
        maq.paso(1, calcularEstimulos({90: 999}), None, None, True)
        self.assertEqual(maq.estado, "EXPLORAR" if seguir else "AVANZAR_RUTA")
        return maq

    def test_ruta_busca_antes_de_omitir_y_acepta_confirmacion_en_el_ultimo_ciclo(self):
        for confirma in (False, True):
            with self.subTest(confirma=confirma):
                maq = self.arrancar()
                maq.estima.x = nav.RUTA[0][0] - 0.1
                cmd = maq.paso(2, None, None, None, True)
                self.assertEqual((maq.estado, maq.punto, cmd[:2]), ("BUSCAR", 0, (0, 0)))
                maq.paso(2 + nav.T_VUELTA_S, None, pareja(1) if confirma else None, None, True)
                if confirma:
                    self.assertEqual((maq.estado, maq.punto), ("CONOS", 0))
                else:
                    self.assertEqual((maq.estado, maq.punto), ("AVANZAR_RUTA", 1))
                    self.assertIn("omitido", maq.activacion)

    def test_ruta_sin_progreso_reintenta_el_mismo_punto(self):
        maq = self.arrancar()
        maq.estima.x = 0.15
        maq.paso(7, None, None, None, True)
        maq.paso(14, None, None, None, True)
        self.assertEqual(maq.estado, "AVANZAR_RUTA")
        maq.paso(15, None, None, None, True)
        self.assertIn("sin progreso", maq.activacion)
        self.assertEqual(maq.estado, "BUSCAR")
        maq.paso(15 + nav.T_VUELTA_S, None, None, None, True)
        self.assertEqual((maq.estado, maq.punto), ("AVANZAR_RUTA", 0))

    def test_pareja_recordada_requiere_confirmacion_espacial(self):
        maq = self.arrancar(seguir=True)
        maq.paso(2, None, pareja(5), None, True)
        self.assertEqual(maq.estado, "IR_HACIA_PAREJA")
        maq.paso(3, None, pareja(2), None, True)
        self.assertEqual(maq.estado, "IR_HACIA_PAREJA")
        maq.estima.x = 2
        maq.paso(7, None, pareja(3), None, True)
        self.assertEqual(maq.estado, "CONOS")
        maq.paso(10, None, None, None, True)
        self.assertEqual((maq.estado, maq.otra), ("IR_HACIA_PAREJA", (5, 0)))
        maq.estima.x = 4.9
        maq.paso(11, None, None, None, True)
        self.assertEqual(maq.estado, "BUSCAR")
        self.assertIn("sin confirmacion", maq.activacion)

    def test_busqueda_por_falta_de_progreso_y_por_exploracion(self):
        maq = self.arrancar(seguir=True)
        maq.paso(2, None, pareja(5), None, True)
        maq.paso(3, None, None, None, True)
        maq.paso(3 + nav.T_SIN_PROGRESO_S, None, None, None, True)
        self.assertIn("sin progreso", maq.activacion)
        self.assertIsNone(maq.otra)
        self.assertEqual(maq.estado, "BUSCAR")
        t = maq.tEntrada + nav.T_VUELTA_S
        maq.paso(t, None, None, None, True)
        self.assertEqual(maq.estado, "EXPLORAR")
        maq.paso(t + nav.T_AVANZAR_S, None, None, None, True)
        self.assertEqual(maq.estado, "BUSCAR")

    def test_miedo_y_paro_retoman_el_objetivo(self):
        for avance in ("AVANZAR_RUTA", "IR_HACIA_PAREJA", "EXPLORAR"):
            with self.subTest(avance=avance):
                maq = self.arrancar(seguir=avance != "AVANZAR_RUTA")
                if avance == "IR_HACIA_PAREJA":
                    maq.paso(2, None, pareja(5), None, True)
                maq.paso(3, calcularEstimulos({90: 40}), None, None, True)
                self.assertEqual(maq.estado, "MIEDO")
                maq.paso(4, calcularEstimulos({90: 70}), None, None, True)
                self.assertEqual(maq.estado, avance)
                cmd = maq.paso(5, None, pareja(1), None, False)
                self.assertEqual((maq.estado, cmd), ("ESPERA", (0, 0, 0)))
                maq.paso(6, None, None, None, True)
                self.assertEqual(maq.estado, avance)

    def test_ultima_pareja_y_acople(self):
        maq = self.arrancar(seguir=True)
        maq.nParejas = 1
        maq.paso(2, None, pareja(1), None, True)
        maq.paso(2.1, None, pareja(3), None, True)
        maq.estima.x = 1 + nav.PASAR_M
        maq.paso(3, None, None, None, True)
        self.assertEqual((maq.estado, len(maq.cruzadas), maq.otra), ("BUSCAR", 1, None))
        aruco = {"id": 1, "d": nav.D_ACOPLE_M, "ang": 0, "asim": 0}
        for i in range(nav.N_ALINEADO):
            cmd = maq.paso(4 + i * 0.1, None, pareja(1), aruco, True)
        self.assertEqual((maq.estado, cmd), ("LLEGO", (0, 0, 0)))
