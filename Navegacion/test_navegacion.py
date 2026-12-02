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
        # 30 nov: los primeros 0.3 s sin verlo sigue con el ultimo comando (T_HUECO_ARUCO_S)
        self.assertEqual(maq.paso(2.5, None, None, None, True)[2], -nav.W_VOLVER_ARUCO)   # gira a la derecha
        maq.estima.th = -8.0                                                            # ya llego al rumbo
        self.assertEqual(maq.paso(2.6, None, None, None, True), (0, 0, 0))              # quieto mirando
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


class SalidaSinPuertaFrontal(unittest.TestCase):
    # 28 nov (David): si no ve la puerta de frente, que arranque igual
    def arrancar(self):
        maq = nav.Maquina(True, "normal")
        maq.paso(0, None, None, None, True)
        maq.paso(1, calcularEstimulos({90: 999}), None, None, True)
        self.assertEqual(maq.estado, "ESPERAR_PUERTA")
        return maq

    def test_pareja_de_lado_la_toma_despues_de_esperar(self):
        from test_salida import puerta
        maq = self.arrancar()
        conos = puerta(2.0, 1.5)                                   # a ~36 grados: no es frontal
        self.assertIsNone(maq.elegirPareja(conos))
        maq.paso(1 + nav.T_ESPERAR_PUERTA_S - 0.1, None, None, None, True)
        self.assertEqual(maq.estado, "ESPERAR_PUERTA")             # primero intenta
        maq.paso(1 + nav.T_ESPERAR_PUERTA_S, None, None, None, True)
        self.assertEqual(maq.estado, "EXPLORAR")
        self.assertIn("arranca igual", maq.activacion)
        maq.paso(4.1, None, maq.elegirPareja(conos), None, True)  # ahora si sirve
        self.assertEqual(maq.estado, "CONOS")
        ox, oy = maq.objetivoCruce                                # pasa el punto de cruce
        maq.estima.x, maq.estima.y = ox + 0.05 * maq.dirCruce[0], oy + 0.05 * maq.dirCruce[1]
        maq.paso(5, None, None, None, True)
        self.assertEqual(maq.estado, "BUSCAR_SALIDA")              # despues sigue la salida normal

    def test_sin_nada_avanza_y_no_vuelve_a_esperar(self):
        maq = self.arrancar()
        maq.paso(1 + nav.T_ESPERAR_PUERTA_S, None, None, None, True)
        self.assertGreater(maq.paso(4.1, None, None, None, True)[0], 0)   # se mueve
        maq.paso(4.8, calcularEstimulos({90: 40}), None, None, True)
        self.assertEqual(maq.estado, "MIEDO")
        maq.paso(5.6, calcularEstimulos({90: 999}), None, None, True)
        self.assertEqual(maq.estado, "EXPLORAR")                   # no vuelve a ESPERAR_PUERTA

    def test_cono_suelto_antes_de_la_primera(self):
        maq = self.arrancar()
        cono = {"d": 2.0, "ang": 30.0}
        self.assertIsNone(maq.conoSuelto([cono]))                  # esperando la frontal no
        maq.paso(1 + nav.T_ESPERAR_PUERTA_S, None, None, None, True)
        self.assertIsNotNone(maq.conoSuelto([cono]))


class MapaPista(unittest.TestCase):
    def test_los_mapas_dan_los_mismos_lados_que_los_giros(self):
        # 28 nov: el mapa pista es provisional (croquis + laboratorio); que al menos de los lados que vio David
        esperado = {"lab": ["izq", "der", "der"], "pista": ["der", "izq", "izq", "der", "der"]}
        for nombre, lados in esperado.items():
            puntos = [(0.0, 0.0)] + nav.MAPAS[nombre]["parejas"] + [nav.MAPAS[nombre]["base"]]
            for i, lado in enumerate(lados, start=1):
                hx, hy = puntos[i][0] - puntos[i - 1][0], puntos[i][1] - puntos[i - 1][1]
                nx, ny = puntos[i + 1][0] - puntos[i][0], puntos[i + 1][1] - puntos[i][1]
                with self.subTest(mapa=nombre, pareja=i):
                    self.assertEqual(1 if hx * ny - hy * nx > 0 else -1, nav.GIROS[lado])

    def test_pareja_lejana_solo_si_coincide_con_el_mapa(self):
        for mapa, va in (((6.0, 0.0), True), ((6.0, 3.0), False)):
            with self.subTest(mapa=mapa):
                maq = EstadosDeAvance.arrancar(self, seguir=True)
                maq.mapa = {"parejas": [mapa], "base": (9.0, 0.0)}
                maq.paso(2, None, pareja(6.0), None, True)            # a 6 m: mas lejos que D_SEGUIR_M
                self.assertEqual(maq.estado, "IR_HACIA_PAREJA" if va else "EXPLORAR")


class MapaLluvia(unittest.TestCase):
    # 28 nov: en lluvia el mapa se cuelga de la pareja 2 donde de verdad se cruzo
    def test_antes_de_la_pareja_2_no_hay_mapa(self):
        maq = nav.Maquina(True)
        maq.mapa = nav.MAPAS["lluviaB"]
        self.assertIsNone(maq.siguienteMapa())
        self.assertIsNone(maq.objetivoMapa())
        maq.cruzadas = [(2.0, 0.0)]
        self.assertIsNone(maq.siguienteMapa())                     # buscando la pareja 2: solo --giros
        self.assertIsNone(maq.pedazoHaciaMapa([{"ang": 0}]))

    def test_despues_de_la_pareja_2_sigue_el_mapa_girado(self):
        p2, p3 = nav.MAPAS["pista"]["parejas"][1:3]
        dx, dy = p3[0] - p2[0], p3[1] - p2[1]      # de la pareja 2 a la puerta en el mapa pista (30 nov: del mapa)
        for nombre, esperado in (("lluviaB", (5.0 - dy, dx)), ("lluviaA", (5.0 - dx, -dy))):
            with self.subTest(mapa=nombre):
                maq = nav.Maquina(True)
                maq.mapa = nav.MAPAS[nombre]
                maq.cruzadas = [(2.0, 0.0), (5.0, 0.0)]              # la pareja 2 se cruzo en (5, 0)
                puerta = maq.siguienteMapa()
                self.assertAlmostEqual(puerta[0], esperado[0])
                self.assertAlmostEqual(puerta[1], esperado[1])
                # cruza la pareja 2 hacia el oeste: en el mapa pista es -90; en la estima, -90 + giro
                rumbo = -90.0 + nav.MAPAS[nombre]["giro"]
                maq.estima.th = rumbo
                maq.estima.x = 5.0 + 0.4 * math.cos(math.radians(rumbo))
                maq.estima.y = 0.4 * math.sin(math.radians(rumbo))
                self.assertGreater(maq.errorRumbo(*puerta), 0)       # la puerta queda a la izquierda


class Esquivar(unittest.TestCase):
    # 30 nov (David): con --lado, ante un obstaculo correrse de lado en vez de girar
    def matriz(self, frente=999, izq=999, der=999):
        m = {a: 999 for a in range(0, 181, 5)}
        m[90] = frente
        for a in range(135, 181, 5):
            m[a] = izq
        for a in range(0, 46, 5):
            m[a] = der
        return calcularEstimulos(m)

    def arrancar(self, lado=True):
        maq = EstadosDeAvance.arrancar(self, seguir=True)
        maq.lado = lado
        return maq

    def test_se_corre_hacia_el_lado_libre(self):
        maq = self.arrancar()
        cmd = maq.paso(2, self.matriz(frente=40, der=20), None, None, True)
        self.assertEqual(maq.estado, "ESQUIVAR")
        self.assertIn("izquierda", maq.activacion)
        self.assertEqual(cmd, (0, nav.V_LADO * nav.SIGNO_VY, 0))         # de lado, sin avanzar ni girar

    def test_vuelve_a_avanzar_cuando_se_despeja(self):
        maq = self.arrancar()
        maq.paso(2, self.matriz(frente=40, der=20), None, None, True)
        maq.paso(2.8, self.matriz(frente=40), None, None, True)
        self.assertEqual(maq.estado, "ESQUIVAR")                           # todavia tapado
        maq.estima.y += nav.D_LADO_MIN_M + 0.05
        maq.paso(3.6, self.matriz(frente=999), None, None, True)
        self.assertEqual(maq.estado, "EXPLORAR")
        self.assertEqual(maq.tSalidaMiedo, 3.6)                            # avanza derecho antes de apuntar

    def test_sin_costado_libre_gira_como_siempre(self):
        maq = self.arrancar()
        maq.paso(2, self.matriz(frente=40, izq=20, der=20), None, None, True)
        self.assertEqual(maq.estado, "MIEDO")

    def test_sin_lado_no_cambia_nada(self):
        maq = self.arrancar(lado=False)
        maq.paso(2, self.matriz(frente=40, der=20), None, None, True)
        self.assertEqual(maq.estado, "MIEDO")

    def test_si_se_tapa_el_costado_o_no_se_despeja_gira(self):
        maq = self.arrancar()
        maq.paso(2, self.matriz(frente=40, der=20), None, None, True)
        maq.paso(2.8, self.matriz(frente=40, izq=25), None, None, True)
        self.assertEqual(maq.estado, "MIEDO")
        self.assertIn("costado", maq.activacion)
        maq = self.arrancar()
        maq.paso(2, self.matriz(frente=40, der=20), None, None, True)
        maq.estima.y += nav.D_LADO_MAX_M + 0.01
        maq.paso(2.1, None, None, None, True)
        self.assertEqual(maq.estado, "MIEDO")

    def test_en_conos_vuelve_a_la_pareja(self):
        maq = self.arrancar()
        maq.paso(2, None, pareja(2.0), None, True)
        self.assertEqual(maq.estado, "CONOS")
        maq.paso(3, self.matriz(frente=40, der=20), None, None, True)
        self.assertEqual(maq.estado, "ESQUIVAR")
        maq.estima.y += 0.3
        maq.paso(3.8, self.matriz(), None, None, True)
        self.assertEqual(maq.estado, "IR_HACIA_PAREJA")                    # vuelve a buscar la pareja

    def test_despues_de_correrse_pasa_derecho_un_momento(self):
        maq = self.arrancar()
        maq.paso(2, None, pareja(2.0), None, True)
        maq.paso(3, self.matriz(frente=40, der=20), None, None, True)
        maq.estima.y += 0.3
        maq.paso(3.8, self.matriz(), None, None, True)                      # sale de ESQUIVAR
        cmd = maq.paso(3.9, None, pareja(1.5, -0.4), None, True)            # ve la pareja de lado
        self.assertEqual(maq.estado, "CONOS")
        self.assertEqual(cmd[2], 0)                                          # todavia no gira hacia ella
        cmd = maq.paso(3.8 + nav.T_PASAR_LADO_S + 0.1, None, pareja(1.5, -0.4), None, True)
        self.assertLess(cmd[2], 0)                                           # despues si


class AcoplarConObstaculos(unittest.TestCase):
    # 30 nov (casa, nav_20261130_111246): ACOPLAR no miraba obstaculos y fue derecho contra las cajas
    def aruco(self, d, ang=0):
        return {"id": 1, "d": d, "ang": ang, "asim": 0}

    def arrancar(self, lado=True, nParejas=0):
        maq = EstadosDeAvance.arrancar(self, seguir=True)
        maq.lado = lado
        maq.nParejas = nParejas
        return maq

    def test_obstaculo_antes_del_aruco_esquiva_y_vuelve(self):
        maq = self.arrancar()
        maq.paso(2, None, None, self.aruco(2.5), True)
        self.assertEqual(maq.estado, "ACOPLAR")
        maq.paso(3, Esquivar.matriz(self, frente=40, der=20), None, self.aruco(2.4), True)
        self.assertEqual(maq.estado, "ESQUIVAR")
        self.assertIn("antes del ArUco", maq.activacion)
        maq.estima.y += nav.D_LADO_MIN_M + 0.05
        maq.paso(3.8, Esquivar.matriz(self), None, None, True)
        self.assertEqual(maq.estado, "EXPLORAR")
        maq.paso(3.9, None, None, self.aruco(2.3), True)
        self.assertEqual(maq.estado, "ACOPLAR")                              # lo vuelve a tomar

    def test_sin_lado_gira_como_siempre(self):
        maq = self.arrancar(lado=False)
        maq.paso(2, None, None, self.aruco(2.5), True)
        maq.paso(3, Esquivar.matriz(self, frente=40), None, self.aruco(2.4), True)
        self.assertEqual(maq.estado, "MIEDO")

    def test_la_pared_del_aruco_no_lo_asusta(self):
        maq = self.arrancar()
        maq.paso(2, None, None, self.aruco(nav.D_ACOPLE_M), True)
        maq.paso(3, Esquivar.matriz(self, frente=45), None, self.aruco(nav.D_ACOPLE_M), True)
        self.assertEqual(maq.estado, "ACOPLAR")              # la pared esta a ~73 cm, aunque el ToF marque 45

    def test_si_falta_una_foto_sigue_igual(self):
        maq = self.arrancar()
        cmd = maq.paso(2, None, None, self.aruco(2.0), True)
        self.assertGreater(cmd[0], 0)
        self.assertEqual(maq.paso(2.1, None, None, None, True), cmd)        # antes se paraba
        self.assertEqual(maq.paso(2.3, None, None, None, True), cmd)
        self.assertEqual(maq.paso(2.5, None, None, None, True), (0, 0, 0))  # despues, como antes

    def test_no_se_salta_la_pareja_por_el_aruco(self):
        maq = self.arrancar(nParejas=1)
        maq.paso(2, None, pareja(1.8), None, True)
        self.assertEqual(maq.estado, "CONOS")
        maq.paso(2 + nav.T_PERDIDA_S + 0.1, None, None, None, True)          # una caja tapa un cono
        self.assertEqual(maq.estado, "IR_HACIA_PAREJA")
        maq.paso(4.5, None, None, self.aruco(3.5), True)
        self.assertEqual(maq.estado, "IR_HACIA_PAREJA")                      # la pareja esta mas cerca
        maq.paso(4.6, None, None, self.aruco(1.2), True)
        self.assertEqual(maq.estado, "ACOPLAR")                              # el ArUco antes que la pareja: si


class ParejaPerdidaDeCerca(unittest.TestCase):
    # 30 nov (casa, nav_20261130_113444): perdio la pareja de cerca, llego a su zona sin verla y no la conto;
    # despues volvio hacia uno de sus conos
    def perderYLlegar(self, d):
        maq = EstadosDeAvance.arrancar(self, seguir=True)
        maq.nParejas = 2
        maq.paso(2, None, pareja(d), None, True)
        self.assertEqual(maq.estado, "CONOS")
        maq.paso(2 + nav.T_PERDIDA_S + 0.1, None, None, None, True)       # una caja tapa un cono
        self.assertEqual(maq.estado, "IR_HACIA_PAREJA")
        maq.estima.x = d - 0.05                                            # llega a donde estaba
        maq.paso(5, None, None, None, True)
        return maq

    def test_vista_de_cerca_cuenta_como_cruzada(self):
        maq = self.perderYLlegar(1.5)
        self.assertEqual((maq.estado, len(maq.cruzadas)), ("BUSCAR", 1))
        self.assertIn("cuenta como cruzada", maq.activacion)
        self.assertTrue(maq.yaCruzada(0.3, 0.3))                            # sus conos ya no cuentan

    def test_vista_de_lejos_no(self):
        maq = self.perderYLlegar(3.0)
        self.assertEqual((maq.estado, len(maq.cruzadas)), ("BUSCAR", 0))
        self.assertIn("sin confirmacion", maq.activacion)

    def test_cono_y_pedazo_no_cuenta(self):
        # 30 nov (15:19): una caja tapaba un cono de la pareja 4; con cono y pedazo el centro quedo ~0.6 m corrido
        maq = EstadosDeAvance.arrancar(self, seguir=True)
        maq.nParejas = 2
        maq.paso(2, None, dict(pareja(1.5), conPedazo=True), None, True)
        maq.paso(2 + nav.T_PERDIDA_S + 0.1, None, None, None, True)
        self.assertEqual(maq.estado, "IR_HACIA_PAREJA")
        maq.estima.x = 1.45
        maq.paso(5, None, None, None, True)
        self.assertEqual((maq.estado, len(maq.cruzadas)), ("BUSCAR", 0))


class Alinear(unittest.TestCase):
    # 30 nov (David, --alinear): en la puerta llego inclinado y las ruedas tocaron los conos
    def parejaInclinada(self, x=1.0, y=0.0, inclinacion=30):
        p = pareja(x, y)
        p["linea"] = 90 + inclinacion        # la perpendicular a la linea queda a +inclinacion grados
        return p

    def arrancar(self, alinear=True):
        maq = EstadosDeAvance.arrancar(self, seguir=True)
        maq.usarAlinear = alinear
        maq.nParejas = 2
        maq.paso(2, None, pareja(1.2), None, True)                     # de frente: sin alinear
        self.assertEqual(maq.estado, "CONOS")
        return maq

    def test_gira_se_corre_y_cruza_por_el_eje(self):
        maq = self.arrancar()
        maq.paso(3, None, self.parejaInclinada(), None, True)
        self.assertEqual(maq.estado, "ALINEAR")
        self.assertEqual(maq.paso(3.5, None, self.parejaInclinada(), None, True), (0, 0, 0))   # quieto mirando
        cmd = maq.paso(3 + nav.T_MIRAR_ALINEAR_S + 0.1, None, self.parejaInclinada(), None, True)
        self.assertGreater(cmd[2], 0)                                       # gira a la izquierda (+30)
        maq.estima.th = 30.0
        cmd = maq.paso(4.5, None, None, None, True)
        self.assertEqual(cmd[0], 0)
        self.assertEqual(cmd[1], -nav.V_LADO * nav.SIGNO_VY)               # el eje queda a su derecha
        a = math.radians(30)
        maq.estima.x, maq.estima.y = 1.0 - math.cos(a), -math.sin(a)       # ya en el eje
        maq.paso(5, None, None, None, True)
        self.assertEqual(maq.estado, "CONOS")
        self.assertIn("alineada", maq.activacion)
        self.assertAlmostEqual(maq.dirCruce[0], math.cos(a), places=3)     # cruza por la perpendicular
        maq.paso(5.1, None, self.parejaInclinada(0.9), None, True)
        self.assertEqual(maq.estado, "CONOS")                              # una vez por pareja

    def test_cono_y_pedazo_girando_no_cambia_el_centro(self):
        # 1 dic (16:25 y 16:49): girando vio cono y pedazo mas cerca y el centro se corria ~17 cm
        maq = self.arrancar()
        for t in (3, 3.5, 3 + nav.T_MIRAR_ALINEAR_S + 0.1):
            maq.paso(t, None, self.parejaInclinada(), None, True)
        self.assertEqual(maq.estado, "ALINEAR")
        centro = maq.centro
        maq.paso(4.2, None, dict(pareja(0.85, 0.1), conPedazo=True), None, True)
        self.assertEqual(maq.centro, centro)
        maq.paso(4.3, None, pareja(0.95, 0.05), None, True)                 # la pareja entera si lo cambia
        self.assertNotEqual(maq.centro, centro)

    def test_de_frente_o_sin_opcion_no_se_alinea(self):
        maq = self.arrancar()
        maq.paso(3, None, self.parejaInclinada(inclinacion=8), None, True)
        self.assertEqual(maq.estado, "CONOS")
        maq = self.arrancar(alinear=False)
        maq.paso(3, None, self.parejaInclinada(), None, True)
        self.assertEqual(maq.estado, "CONOS")
        maq = self.arrancar()
        maq.paso(3, None, dict(self.parejaInclinada(), conPedazo=True), None, True)
        self.assertEqual(maq.estado, "CONOS")                              # con pedazo la linea no sirve

    def test_con_caja_cerca_va_al_eje_avanzando(self):
        # 30 nov (David): con una caja cerca no se corre de lado (no ve los costados)
        maq = self.arrancar()
        m = {a: 999 for a in range(0, 181, 5)}
        m[20] = 50                                                          # caja adelante a la derecha
        p = self.parejaInclinada(1.25)
        maq.paso(3, calcularEstimulos(m), p, None, True)
        self.assertEqual(maq.estado, "ALINEAR")
        cmd = maq.paso(3 + nav.T_MIRAR_ALINEAR_S + 0.1, None, p, None, True)
        self.assertIn("avanzando y girando", maq.activacion)
        self.assertEqual(cmd[1], 0)                                         # nada de lado
        self.assertLess(cmd[2], 0)                                          # gira hacia el punto del eje
        a = math.radians(30)
        maq.estima.x, maq.estima.y = 1.25 - nav.D_PREVIA_ALINEAR_M * math.cos(a), -nav.D_PREVIA_ALINEAR_M * math.sin(a)
        cmd = maq.paso(4.5, None, None, None, True)
        self.assertGreater(cmd[2], 0)                                       # ya en el eje: gira a +30
        maq.estima.th = 30.0
        maq.paso(5, None, None, None, True)
        self.assertEqual(maq.estado, "CONOS")
        self.assertIn("alineada avanzando y girando", maq.activacion)


class Centrar(unittest.TestCase):
    # 30 nov (David, --centrar): frente al ArUco, correrse de lado hasta su eje antes de arrimar
    def asimPara(self, corrido, d=0.65):
        # el robot mirando al ArUco y corrido a su izquierda: sen(beta) = corrido / (d + camara)
        return nav.ASIM_CERO + nav.K_ASIM_M * corrido / (d + nav.X_CAM_M) / d

    def alinear(self, asim, centrar=True, matriz=None):
        maq = EstadosDeAvance.arrancar(self, seguir=True)
        maq.nParejas = 0
        maq.usarCentrar = centrar
        aruco = {"id": 1, "d": nav.D_ACOPLE_M, "ang": 0, "asim": asim}
        for i in range(nav.N_ALINEADO + 1):
            maq.paso(2 + i * 0.1, matriz if i == nav.N_ALINEADO else None, None, aruco, True)
        return maq, aruco

    def mirar(self, maq, aruco):
        # quieto viendo el ArUco hasta que termina de promediar
        cmd = None
        for k in range(12):
            cmd = maq.paso(2.6 + k * 0.1, None, None, aruco, True)
            if maq.estado != "CENTRAR" or maq.faseCentrar != "mirar":
                break
        return cmd

    def test_corrido_gira_se_corre_y_arrima(self):
        maq, aruco = self.alinear(self.asimPara(0.15))
        self.assertEqual(maq.estado, "CENTRAR")
        cmd = self.mirar(maq, aruco)
        self.assertIn("gira y se corre al centro", maq.activacion)
        self.assertGreater(cmd[2], 0)                                       # gira a la izquierda (beta > 0)
        maq.estima.th = maq.ejePared
        cmd = maq.paso(4.5, None, None, aruco, True)
        self.assertEqual(cmd[1], -nav.V_LADO * nav.SIGNO_VY)               # el eje queda a su derecha
        a = math.radians(maq.ejePared)
        e = maq.ladoDe(maq.arucoGlobal, maq.ejePared)
        self.assertAlmostEqual(e, 0.15, places=2)
        maq.estima.x += e * math.sin(a)
        maq.estima.y -= e * math.cos(a)                                     # ya en el eje
        maq.paso(5, None, None, aruco, True)
        self.assertEqual(maq.estado, "ARRIMAR")
        self.assertIn("centrado frente al ArUco", maq.activacion)

    def test_centrado_o_sin_opcion_arrima_directo(self):
        maq, aruco = self.alinear(nav.ASIM_CERO)
        self.mirar(maq, aruco)
        self.assertEqual(maq.estado, "ARRIMAR")
        self.assertIn("centrado (", maq.activacion)
        maq, aruco = self.alinear(self.asimPara(0.15), centrar=False)
        self.assertEqual(maq.estado, "ARRIMAR")

    def test_con_algo_cerca_no_se_corre(self):
        m = {a: 999 for a in range(0, 181, 5)}
        m[60] = 40                                                          # la cerca, adelante a la derecha
        maq, aruco = self.alinear(self.asimPara(0.15), matriz=calcularEstimulos(m))
        self.assertEqual(maq.estado, "CENTRAR")
        self.mirar(maq, aruco)
        self.assertEqual(maq.estado, "ARRIMAR")
        self.assertIn("no se corre", maq.activacion)


class Rapido(unittest.TestCase):
    # 30 nov (David, --rapido): mas velocidad; sin la opcion no cambia nada
    def test_sube_las_velocidades_y_se_puede_volver(self):
        import comportamientos
        antes = {k: getattr(nav, k) for k in nav.RAPIDO}
        vAntes = comportamientos.V_MAX_MM_S
        try:
            maq = EstadosDeAvance.arrancar(self, seguir=True)
            self.assertEqual(maq.paso(2, None, pareja(2.0), None, True)[0], antes["V_CONOS"])
            nav.aplicarRapido()
            maq = EstadosDeAvance.arrancar(self, seguir=True)
            self.assertEqual(maq.paso(2, None, pareja(2.0), None, True)[0], 180)
            self.assertEqual(comportamientos.deambular(calcularEstimulos({90: 999}))[0], 180)
        finally:
            for k, v in antes.items():
                setattr(nav, k, v)
            comportamientos.V_MAX_MM_S = vAntes


class CruceDeCerca(unittest.TestCase):
    # 30 nov (16:25): alineada en la puerta, de cerca vio un cono cortado y se fue hacia el
    def test_cono_y_pedazo_de_cerca_no_cambia_el_rumbo(self):
        maq = EstadosDeAvance.arrancar(self, seguir=True)
        maq.nParejas = 2
        maq.paso(2, None, pareja(1.2), None, True)
        self.assertEqual(maq.estado, "CONOS")
        cmd = maq.paso(2.1, None, dict(pareja(0.9, 0.3), conPedazo=True), None, True)
        self.assertLess(abs(cmd[2]), 1)                                     # sigue al objetivo, no al pedazo
        self.assertEqual(maq.centro, (1.2, 0))
        cmd = maq.paso(2.2, None, pareja(0.9, 0.3), None, True)             # una pareja entera si cuenta
        self.assertGreater(cmd[2], 5)

    def test_alineada_cruza_por_el_eje_y_no_la_suelta(self):
        maq = EstadosDeAvance.arrancar(self, seguir=True)
        maq.usarAlinear = True
        maq.nParejas = 2
        maq.paso(2, None, pareja(1.2), None, True)
        p = pareja(1.0)
        p["linea"] = 120                                                    # perpendicular a +30 grados
        maq.paso(3, None, p, None, True)
        self.assertEqual(maq.estado, "ALINEAR")
        maq.paso(3.5, None, p, None, True)
        maq.paso(3 + nav.T_MIRAR_ALINEAR_S + 0.1, None, p, None, True)
        maq.estima.th = 30.0
        maq.paso(4.5, None, None, None, True)
        a = math.radians(30)
        maq.estima.x, maq.estima.y = 1.0 - math.cos(a), -math.sin(a)
        maq.paso(5, None, None, None, True)
        self.assertTrue(maq.cruceAlineado)
        cmd = maq.paso(5.1, None, pareja(0.9, 0.3), None, True)             # la ve de lado: no vuelve a apuntar
        self.assertLess(abs(cmd[2]), 1)
        maq.dPareja = 1.5
        maq.paso(5.1 + nav.T_PERDIDA_S + 0.5, None, None, None, True)
        self.assertEqual(maq.estado, "CONOS")                               # no la suelta


class CorregirConCamara(unittest.TestCase):
    # 30 nov (16:49): alineada "a +4 cm", pero la camara veia solo el cono izquierdo: estaba ~22 cm a la izquierda
    def cono(self, x, y):
        d = x - nav.X_CAM_M                       # en el formato de vision.buscarConos
        return {"d": d, "ang": math.degrees(math.atan2(y, d))}

    def alinearHastaElEje(self, corregir=True, sep=None):
        maq = EstadosDeAvance.arrancar(self, seguir=True)
        maq.usarAlinear, maq.usarCorregir, maq.nParejas = True, corregir, 2
        maq.paso(2, None, pareja(1.2), None, True)
        p = pareja(1.0)
        p["linea"] = 120                          # perpendicular a +30 grados
        if sep is not None:
            p["sep"] = sep                        # 1 dic: como la da parejas.candidatas
        maq.paso(3, None, p, None, True)
        maq.paso(3.5, None, p, None, True)
        maq.paso(3 + nav.T_MIRAR_ALINEAR_S + 0.1, None, p, None, True)
        maq.estima.th = 30.0
        maq.paso(4.5, None, None, None, True)     # empieza a correrse a la derecha
        return maq

    def ponerEnElEje(self, maq, e=0.0):
        a = math.radians(30)
        maq.estima.x = 1.0 - math.cos(a) - e * math.sin(a)
        maq.estima.y = -math.sin(a) + e * math.cos(a)

    def mirar(self, maq, conos, t0):
        maq.conosVistos = conos
        cmd = None
        for k in range(1, 7):
            cmd = maq.paso(t0 + k * 0.1, None, None, None, True)
            if maq.estado != "ALINEAR" or maq.faseAlinear != "verificar":
                break
        return cmd

    def test_se_corre_hasta_pasar_el_eje(self):
        maq = self.alinearHastaElEje(corregir=False)
        self.ponerEnElEje(maq, 0.03)              # antes aqui ya paraba (4 cm)
        cmd = maq.paso(4.8, None, None, None, True)
        self.assertEqual(cmd[1], -nav.V_LADO * nav.SIGNO_VY)
        self.ponerEnElEje(maq, -0.003)
        maq.paso(4.9, None, None, None, True)
        self.assertEqual(maq.estado, "CONOS")

    def test_dos_conos_corrige_y_confirma(self):
        maq = self.alinearHastaElEje()
        self.ponerEnElEje(maq)
        maq.paso(5, None, None, None, True)
        self.assertEqual((maq.estado, maq.faseAlinear), ("ALINEAR", "verificar"))
        cmd = self.mirar(maq, [self.cono(1.0, 0.43), self.cono(1.0, -0.23)], 5)   # centro 10 cm a la izquierda
        self.assertIn("los dos conos", maq.activacion)
        self.assertEqual(cmd[1], nav.V_LADO * nav.SIGNO_VY)                     # se corre a la izquierda
        a = math.radians(30)
        maq.estima.x -= 0.10 * math.sin(a)
        maq.estima.y += 0.10 * math.cos(a)
        maq.paso(5.7, None, None, None, True)
        self.assertEqual(maq.faseAlinear, "verificar")                          # vuelve a mirar
        self.mirar(maq, [self.cono(1.0, 0.33), self.cono(1.0, -0.33)], 5.7)
        self.assertEqual(maq.estado, "CONOS")
        self.assertIn("centro a +0 cm", maq.activacion)
        self.assertTrue(maq.cruceAlineado)

    def test_un_cono_solo_como_en_la_puerta(self):
        maq = self.alinearHastaElEje()
        self.ponerEnElEje(maq)
        maq.paso(5, None, None, None, True)
        cmd = self.mirar(maq, [self.cono(0.83, 0.115)], 5)                    # solo el cono izquierdo
        self.assertIn("un cono", maq.activacion)
        self.assertAlmostEqual(maq.corrMeta, 0.115 - nav.SEP_CONOS_M / 2, places=2)
        self.assertEqual(cmd[1], -nav.V_LADO * nav.SIGNO_VY)                    # a la derecha

    def test_sin_conos_cruza_como_antes(self):
        maq = self.alinearHastaElEje()
        self.ponerEnElEje(maq)
        maq.paso(5, None, None, None, True)
        self.mirar(maq, [], 5)
        self.assertEqual(maq.estado, "CONOS")
        self.assertIn("no ve conos", maq.activacion)

    def test_un_cono_enfrente_elige_hacia_donde_se_corria(self):
        # sim: un cono justo enfrente queda a la misma distancia de las dos opciones; se venia corriendo a la derecha
        maq = self.alinearHastaElEje()
        self.ponerEnElEje(maq)
        maq.paso(5, None, None, None, True)
        self.assertEqual(maq.ultimoSentido, -1)
        self.mirar(maq, [self.cono(0.9, -0.02)], 5)
        self.assertLess(maq.corrMeta, 0)                                        # sigue hacia la derecha

    # 1 dic: el instructivo dice 50 cm entre conos; en el F3-03 se midieron 66 cm. --corregir usa la que mide ALINEAR
    def test_un_cono_con_conos_a_50_cm(self):
        maq = self.alinearHastaElEje(sep=0.50)
        self.ponerEnElEje(maq)
        maq.paso(5, None, None, None, True)
        self.mirar(maq, [self.cono(0.83, 0.115)], 5)                         # solo el cono izquierdo
        self.assertIn("un cono", maq.activacion)
        self.assertAlmostEqual(maq.corrMeta, 0.115 - 0.25, places=2)          # con 66 cm fijos daba 8 cm de error

    def test_dos_conos_a_70_cm(self):
        maq = self.alinearHastaElEje(sep=0.70)
        self.ponerEnElEje(maq)
        maq.paso(5, None, None, None, True)
        cmd = self.mirar(maq, [self.cono(1.0, 0.45), self.cono(1.0, -0.25)], 5)   # centro 10 cm a la izquierda
        self.assertIn("los dos conos", maq.activacion)
        self.assertAlmostEqual(maq.corrMeta, 0.10, places=2)
        self.assertEqual(cmd[1], nav.V_LADO * nav.SIGNO_VY)

    def test_la_pareja_trae_su_separacion(self):
        p = nav.buscarPareja([self.cono(1.2, 0.25), self.cono(1.2, -0.25)])
        self.assertAlmostEqual(p["sep"], 0.50, places=2)
