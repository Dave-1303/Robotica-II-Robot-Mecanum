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
        maq.estima.x = 2
        maq.paso(3, None, pareja(4), None, True)   # 28 nov: otra pareja mas lejos que la recordada: no sirve
        self.assertEqual(maq.estado, "IR_HACIA_PAREJA")
        maq.paso(7, None, pareja(3), None, True)
        self.assertEqual(maq.estado, "CONOS")
        maq.paso(10, None, None, None, True)
        self.assertEqual((maq.estado, maq.otra), ("IR_HACIA_PAREJA", (5, 0)))
        maq.estima.x = 4.9
        maq.paso(11, None, None, None, True)
        self.assertEqual(maq.estado, "BUSCAR")
        self.assertIn("sin confirmacion", maq.activacion)

    def test_pareja_mas_cerca_que_la_recordada_sirve(self):
        # 28 nov: en el F3-03 veia la pareja y seguia hacia el punto recordado
        maq = self.arrancar(seguir=True)
        maq.paso(2, None, pareja(5), None, True)
        self.assertEqual(maq.estado, "IR_HACIA_PAREJA")
        maq.paso(3, None, pareja(2, 0.5), None, True)
        self.assertEqual(maq.estado, "CONOS")

    def test_buscar_deja_de_girar_al_ver_una_pareja_lejana(self):
        # 28 nov: antes seguia girando hasta terminar la vuelta (13 s)
        maq = self.arrancar(seguir=True)
        maq.paso(1 + nav.T_AVANZAR_S, None, None, None, True)
        self.assertEqual(maq.estado, "BUSCAR")
        maq.paso(2 + nav.T_AVANZAR_S, None, pareja(5), None, True)
        self.assertEqual((maq.estado, maq.otra), ("IR_HACIA_PAREJA", (5, 0)))

    def test_buscar_gira_a_tramos_y_se_detiene_a_mirar(self):
        # 28 nov: girando seguido la imagen sale movida y no arma parejas
        maq = self.arrancar(seguir=True)
        t0 = 1 + nav.T_AVANZAR_S
        maq.paso(t0, None, None, None, True)
        self.assertEqual(maq.estado, "BUSCAR")
        self.assertEqual(maq.paso(t0 + 0.1, None, None, None, True)[2], 0)              # primero mira
        self.assertNotEqual(maq.paso(t0 + nav.T_MIRAR_S + 0.1, None, None, None, True)[2], 0)   # despues gira

    def cruzarUna(self, maq):
        maq.paso(2, None, pareja(1), None, True)
        maq.estima.x = 1 + nav.PASAR_M
        maq.paso(3, None, None, None, True)
        self.assertEqual(maq.estado, "BUSCAR")

    def test_giros_dicen_hacia_donde_buscar(self):
        # 28 nov: despues de la segunda pareja giraba a la izquierda y la tercera estaba a la derecha
        maq = self.arrancar(seguir=True)
        maq.giros = [nav.GIROS["der"]]
        self.cruzarUna(maq)
        self.assertEqual(maq.sentidoBuscar, -1)
        self.assertIn("derecha", maq.activacion)

    def test_mapa_dice_hacia_donde_buscar_y_avanzar(self):
        maq = self.arrancar(seguir=True)
        maq.mapa = {"parejas": [(1.0, 0.0), (3.0, -2.0)], "base": (5.0, -2.0)}
        self.cruzarUna(maq)
        self.assertEqual(maq.sentidoBuscar, -1)              # la siguiente esta a la derecha segun el mapa
        self.assertEqual(maq.objetivoMapa(), (3.0, -2.0))
        maq.paso(3.1, None, pareja(2.4, -1.0), None, True)
        self.assertIn("de donde dice el mapa", maq.activacion)

    def test_buscar_gira_por_angulo(self):
        maq = self.arrancar(seguir=True)
        t0 = 1 + nav.T_AVANZAR_S
        maq.paso(t0, None, None, None, True)
        maq.paso(t0 + nav.T_MIRAR_S + 0.1, None, None, None, True)       # empieza a girar
        self.assertEqual(maq.fase, "girar")
        maq.estima.th += nav.PASO_BUSCAR_DEG
        self.assertEqual(maq.paso(t0 + nav.T_MIRAR_S + 0.2, None, None, None, True)[2], 0)   # ya giro: mira
        self.assertEqual(maq.fase, "mirar")

    def test_un_cono_solo_lo_acerca(self):
        maq = self.arrancar(seguir=True)
        cono = {"d": 2.0, "g": (2.08, 0.3)}
        maq.paso(2, None, None, None, True, cono)
        self.assertEqual(maq.estado, "IR_HACIA_PAREJA")
        self.assertIn("cono suelto", maq.activacion)
        self.assertLess(maq.distA(maq.otra), 2.0)             # se queda antes del cono
        maq.paso(3, None, pareja(2.0, 0.0), None, True)       # de cerca ve la pareja
        self.assertEqual(maq.estado, "CONOS")

    def test_pedazo_hacia_el_mapa_lo_acerca(self):
        # 28 nov, F3-03: despues de la puerta solo veia un pedazo de cono y se quedaba girando
        maq = self.arrancar(seguir=True)
        maq.mapa = {"parejas": [(1.0, 0.0), (3.0, 2.0)], "base": (5.0, 2.0)}
        self.cruzarUna(maq)
        rumbo = maq.errorRumbo(3.0, 2.0)
        pedazos = [{"ang": rumbo - 80}, {"ang": rumbo + 5}]
        pedazo = maq.pedazoHaciaMapa(pedazos)
        self.assertEqual(pedazo["ang"], rumbo + 5)                       # el que va hacia el mapa
        self.assertIsNone(maq.pedazoHaciaMapa([{"ang": rumbo - 80}]))    # uno hacia otro lado no sirve
        maq.paso(3.1, None, None, None, True, None, pedazo)
        self.assertEqual(maq.estado, "IR_HACIA_PAREJA")
        self.assertIn("pedazo", maq.activacion)
        self.assertAlmostEqual(maq.distA(maq.otra), nav.D_PEDAZO_M)
        maq.paso(3.2, None, pareja(3.0, 1.0), None, True)                 # de mas cerca ve la pareja
        self.assertEqual(maq.estado, "CONOS")

    def test_pedazos_solo_con_mapa_y_con_limite(self):
        maq = self.arrancar(seguir=True)
        self.assertIsNone(maq.pedazoHaciaMapa([{"ang": 0}]))               # sin --mapa no se usan
        maq.mapa = {"parejas": [(3.0, 0.0)], "base": (5.0, 0.0)}
        maq.nPedazos = nav.N_PEDAZOS
        self.assertIsNone(maq.pedazoHaciaMapa([{"ang": 0}]))               # ya lo intento las veces que tocaba

    def test_pareja_con_un_cono_y_un_pedazo(self):
        maq = self.arrancar(seguir=True)
        d = 2.9
        cono = {"d": d, "ang": math.degrees(math.atan2(0.3, d))}
        pedazos = [{"ang": math.degrees(math.atan2(-0.3, d))}]
        self.assertIsNone(maq.parejaConPedazo([cono], pedazos))           # sin --mapa no se usa
        maq.mapa = {"parejas": [(3.0, 3.0)], "base": (5.0, 3.0)}
        self.assertIsNone(maq.parejaConPedazo([cono], pedazos))           # lejos de donde dice el mapa
        maq.mapa = {"parejas": [(3.0, 0.0)], "base": (5.0, 0.0)}
        par = maq.parejaConPedazo([cono], pedazos)
        self.assertAlmostEqual(par["y"], 0.0)
        maq.paso(2, None, par, None, True)
        self.assertEqual(maq.estado, "CONOS")
        self.assertIn("pedazo", maq.activacion)

    def test_aruco_a_mas_de_3_m(self):
        maq = self.arrancar(seguir=True)
        maq.nParejas = 0
        maq.paso(2, None, None, {"id": 1, "d": 3.5, "ang": 0, "asim": 0}, True)
        self.assertEqual(maq.estado, "ACOPLAR")

    def test_aruco_perdido_gira_solo_hasta_donde_lo_vio(self):
        # 28 nov, F3-03: lo perdio con 22 grados a la derecha, giro 3 s a 45 y se paso hasta -94
        maq = self.arrancar(seguir=True)
        maq.nParejas = 0
        maq.estima.th = 10.8
        maq.paso(2, None, None, {"id": 1, "d": 3.1, "ang": -22, "asim": 0}, True)
        self.assertEqual(maq.estado, "ACOPLAR")
        self.assertEqual(maq.paso(2.1, None, None, None, True)[2], -nav.W_VOLVER_ARUCO)   # gira a la derecha
        maq.estima.th = -8.0                                                            # ya llego al rumbo
        self.assertEqual(maq.paso(2.2, None, None, None, True), (0, 0, 0))              # quieto mirando
        maq.paso(2 + nav.T_PERDIDA_ARUCO_S + 0.1, None, None, None, True)
        self.assertEqual(maq.estado, "EXPLORAR")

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
        self.assertEqual((maq.estado, cmd), ("ARRIMAR", (0, 0, 0)))   # 28 nov: antes LLEGO aqui
        cmd = maq.paso(5, None, None, aruco, True)
        self.assertEqual((maq.estado, cmd[:2]), ("ARRIMAR", (nav.V_ARRIMAR, 0)))
        maq.estima.x += nav.D_ARRIMAR_M + 0.01
        self.assertEqual(maq.paso(6, None, None, None, True), (0, 0, 0))
        self.assertEqual(maq.estado, "LLEGO")
        self.assertIn("por estima", maq.activacion)

    def test_arrimar_termina_cuando_frenan_los_ir(self):
        # 28 nov: frente a la pared lo frenan los IR de la Teensy: eso es llegar
        maq = self.arrancar(seguir=True)
        maq.nParejas = 0
        aruco = {"id": 1, "d": nav.D_ACOPLE_M, "ang": 0, "asim": 0}
        for i in range(nav.N_ALINEADO + 1):
            maq.paso(2 + i * 0.1, None, None, aruco, True)
        self.assertEqual(maq.estado, "ARRIMAR")
        self.assertEqual(maq.paso(3, None, None, None, False), (0, 0, 0))
        self.assertEqual(maq.estado, "LLEGO")
        self.assertIn("IR", maq.activacion)


class PedazosEnLaImagen(unittest.TestCase):
    def test_cono_entero_y_pedazos(self):
        # 28 nov: lo naranja que no pasa como cono entero sale aparte como pedazo
        try:
            import numpy as np
            import vision
        except ImportError:
            self.skipTest("sin OpenCV")
        img = np.zeros((vision.ALTO, vision.ANCHO, 3), np.uint8)
        naranja = (0, 43, 255)                                            # BGR, H = 5 en OpenCV
        vision.cv2.fillPoly(img, [np.array([(300, 200), (285, 260), (315, 260)])], naranja)   # cono entero
        vision.cv2.fillPoly(img, [np.array([(100, 200), (93, 214), (107, 214)])], naranja)    # chico: lejos o tapado
        vision.cv2.rectangle(img, (450, 250), (490, 260), naranja, -1)    # solo la base: mas ancho que alto
        pedazos = []
        conos = vision.buscarConos(img, None, pedazos)
        self.assertEqual(len(conos), 1)
        self.assertEqual(len(pedazos), 2)
        self.assertEqual(vision.buscarConos(img), conos)                  # sin lista de pedazos, igual que antes
