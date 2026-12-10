# juego/logica.py  -  Responsable: David Santiago
# El "cerebro" del juego. Aquí NO se importa tkinter: esta capa no dibuja,
# solo calcula. La pantalla se entera de lo que pasa por EVENTOS.
import math
import random
from abc import ABC, abstractmethod

from juego.sistemas import Eventos, FabricaPoderes

ANCHO = 600
ALTO = 660

NIVELES = (
    {"nombre": "TIERRA", "subtitulo": "Roza las balas sin tocarlas: GRAZE + COMBO"},
    {"nombre": "MARTE", "subtitulo": "Agujeros de gusano y asteroides que se parten"},
    {"nombre": "SATURNO", "subtitulo": "Hackea enemigos para que peleen a tu lado"},
    {"nombre": "SOL", "subtitulo": "Esquiva las llamaradas solares"},
    {"nombre": "AGUJERO NEGRO", "subtitulo": "La gravedad curva naves y balas"},
)


# ================================================================ BASE
class Entidad(ABC):
    # Clase ABSTRACTA: todo lo que existe en el espacio es una Entidad.
    def __init__(self, x, y, radio, **kwargs):
        super().__init__(**kwargs)          # super() cooperativo (sigue el MRO)
        self.x = x
        self.y = y
        self.radio = radio
        self.vx = 0.0
        self.vy = 0.0
        self.activa = True

    @abstractmethod
    def actualizar(self, juego):
        """Cada hija decide cómo se comporta en cada cuadro."""

    @staticmethod
    def distancia(a, b):
        return math.hypot(a.x - b.x, a.y - b.y)

    def choca_con(self, otra):
        return Entidad.distancia(self, otra) < self.radio + otra.radio

    def fuera_de_pantalla(self, margen=60):
        return (self.x < -margen or self.x > ANCHO + margen
                or self.y < -margen * 3 or self.y > ALTO + margen)


# ================================================================ BALAS
class Bala(Entidad):
    VELOCIDAD_MAXIMA = 14

    def __init__(self, x, y, vx, vy, enemiga, danio=1, color="#ffffff", radio=4):
        super().__init__(x, y, radio)
        self.vx, self.vy = vx, vy
        self.enemiga = enemiga
        self.danio = danio
        self.color = color
        self.rozada = False                 # cada bala da GRAZE una sola vez
        self.dorada = False                 # honda gravitacional (nivel 5)
        self.espera_portal = 0              # para no rebotar entre portales

    def actualizar(self, juego):
        if self.espera_portal > 0:
            self.espera_portal -= 1
        escala = juego.escala if self.enemiga else 1.0   # la cámara lenta frena al enemigo
        self.x += self.vx * escala
        self.y += self.vy * escala
        if self.fuera_de_pantalla(20):
            self.activa = False

    def volver_dorada(self):
        if not self.dorada and not self.enemiga:
            self.dorada = True
            self.danio *= 2
            self.color = "#ffd54a"

    def limitar_velocidad(self):
        rapidez = math.hypot(self.vx, self.vy)
        if rapidez > Bala.VELOCIDAD_MAXIMA:
            self.vx *= Bala.VELOCIDAD_MAXIMA / rapidez
            self.vy *= Bala.VELOCIDAD_MAXIMA / rapidez


# ================================================================ JUGADOR
class Nave(Entidad):
    TIEMPO_INVULNERABLE = 90
    MAX_DRONES = 2

    def __init__(self, stats):
        super().__init__(ANCHO / 2, ALTO - 80, radio=6)   # solo el centro recibe daño
        self.stats = stats                  # data class con los números de la nave
        self.__vida = stats.vida_max        # ENCAPSULAMIENTO: atributo privado
        self.__invulnerable = 0
        self.__recarga = 0
        self.__triple = 0
        self.escudo = False
        self.drones = 0

    @property
    def vida(self):
        return self.__vida

    @vida.setter
    def vida(self, valor):
        if not isinstance(valor, int):
            raise ValueError("La vida debe ser un número entero")
        self.__vida = max(0, min(valor, self.stats.vida_max))

    @property
    def invulnerable(self):
        return self.__invulnerable > 0

    @property
    def tiempo_triple(self):
        return self.__triple

    def activar_triple(self, cuadros):
        self.__triple = cuadros

    def agregar_dron(self):
        self.drones = min(self.drones + 1, Nave.MAX_DRONES)

    def posiciones_drones(self, cuadro):
        lados = (-34, 34)
        return [(self.x + lados[i], self.y + 14 + 4 * math.sin(cuadro / 8 + i * 3))
                for i in range(self.drones)]

    def mover(self, dx, dy):
        paso = self.stats.velocidad
        self.empujar(dx * paso, dy * paso)

    def empujar(self, dx, dy):
        self.x = max(18, min(ANCHO - 18, self.x + dx))
        self.y = max(70, min(ALTO - 24, self.y + dy))

    def actualizar(self, juego):
        if self.__invulnerable > 0:
            self.__invulnerable -= 1
        if self.__recarga > 0:
            self.__recarga -= 1
        if self.__triple > 0:
            self.__triple -= 1

    def disparar(self, cuadro):
        if self.__recarga > 0:
            return []
        self.__recarga = self.stats.cadencia
        d, c = self.stats.danio, self.stats.color
        balas = [Bala(self.x, self.y - 16, 0, -11, False, d, c)]
        if self.__triple > 0:
            balas.append(Bala(self.x - 8, self.y - 12, -2.2, -10.5, False, d, c))
            balas.append(Bala(self.x + 8, self.y - 12, 2.2, -10.5, False, d, c))
        for x, y in self.posiciones_drones(cuadro):
            balas.append(Bala(x, y - 8, 0, -10, False, 1, "#b388ff", radio=3))
        return balas

    def recibir_danio(self):
        """Devuelve "nada", "escudo" o "golpe"."""
        if self.invulnerable:
            return "nada"
        if self.escudo:
            self.escudo = False
            self.__invulnerable = 40
            return "escudo"
        self.vida -= 1                      # pasa por el setter que valida
        self.__invulnerable = Nave.TIEMPO_INVULNERABLE
        self.drones = max(0, self.drones - 1)
        return "golpe"


# ================================================================ ESTRATEGIAS DE DISPARO
class PatronDisparo(ABC):
    # ESTRATEGIA: cada patrón dispara distinto, pero todos tienen
    # el mismo método disparar(). El jefe puede cambiar de patrón.
    def __init__(self, velocidad=3.2, color="#ff5b8a"):
        self.velocidad = velocidad
        self.color = color

    @abstractmethod
    def disparar(self, x, y, objetivo):
        """Devuelve una lista de balas."""

    def bala(self, x, y, grados):
        rad = math.radians(grados)
        return Bala(x, y, math.cos(rad) * self.velocidad, math.sin(rad) * self.velocidad,
                    True, color=self.color, radio=5)

    @staticmethod
    def angulo_hacia(x, y, objetivo):
        return math.degrees(math.atan2(objetivo.y - y, objetivo.x - x))


class Directo(PatronDisparo):
    def disparar(self, x, y, objetivo):
        return [self.bala(x, y, self.angulo_hacia(x, y, objetivo))]


class Abanico(PatronDisparo):
    def __init__(self, cantidad=5, apertura=60, apuntado=True, **kwargs):
        super().__init__(**kwargs)
        self.cantidad = cantidad
        self.apertura = apertura
        self.apuntado = apuntado

    def disparar(self, x, y, objetivo):
        centro = self.angulo_hacia(x, y, objetivo) if self.apuntado else 90
        paso = self.apertura / (self.cantidad - 1)
        inicio = centro - self.apertura / 2
        return [self.bala(x, y, inicio + i * paso) for i in range(self.cantidad)]


class Espiral(PatronDisparo):
    def __init__(self, brazos=4, giro=13, **kwargs):
        super().__init__(**kwargs)
        self.brazos = brazos
        self.giro = giro
        self.angulo = 0

    def disparar(self, x, y, objetivo):
        self.angulo += self.giro
        return [self.bala(x, y, self.angulo + k * 360 / self.brazos) for k in range(self.brazos)]


class Anillo(PatronDisparo):
    def __init__(self, cantidad=16, **kwargs):
        super().__init__(**kwargs)
        self.cantidad = cantidad
        self.desfase = 0

    def disparar(self, x, y, objetivo):
        self.desfase += 180 / self.cantidad
        return [self.bala(x, y, self.desfase + k * 360 / self.cantidad)
                for k in range(self.cantidad)]


class Lluvia(PatronDisparo):
    def __init__(self, cantidad=4, **kwargs):
        super().__init__(**kwargs)
        self.cantidad = cantidad

    def disparar(self, x, y, objetivo):
        return [self.bala(x + random.uniform(-40, 40), y, random.uniform(65, 115))
                for _ in range(self.cantidad)]


# ================================================================ ENEMIGOS
class Disparador(Entidad):
    # Lo que tiene cualquier cosa que dispara. Usa un PatronDisparo.
    def __init__(self, cadencia=70, patron=None, **kwargs):
        super().__init__(**kwargs)
        self.cadencia = cadencia
        self.patron = patron
        self.__espera = cadencia

    def intentar_disparar(self, juego):
        if self.patron is None:
            return []
        self.__espera -= juego.escala
        if self.__espera > 0:
            return []
        self.__espera = self.cadencia
        return self.patron.disparar(self.x, self.y, juego.nave)


class Enemigo(Entidad):
    TIPO = "basico"
    VIDA = 1
    PUNTOS = 100
    RADIO = 15
    COLOR = "#ff4d6d"
    TIEMPO_ALIADO = 480

    def __init__(self, x, y, velocidad=2.0, **kwargs):
        super().__init__(x=x, y=y, radio=self.RADIO, **kwargs)
        self.vida = self.VIDA
        self.vy = velocidad
        self.bando = "enemigo"              # puede cambiar a "aliado" (HACKEO)
        self.tiempo_aliado = 0
        self.edad = 0

    @property
    def color(self):
        return "#5dff8f" if self.bando == "aliado" else self.COLOR

    def actualizar(self, juego):
        self.edad += 1
        if self.bando == "aliado":
            self.__actuar_como_aliado(juego)
        else:
            self.mover(juego)
            if self.y > ALTO + 40:
                self.activa = False

    def mover(self, juego):                 # GANCHO: las hijas lo sobrescriben
        self.y += self.vy * juego.escala

    def __actuar_como_aliado(self, juego):
        self.tiempo_aliado -= 1
        self.y = max(ALTO * 0.45, self.y - 1.5)
        if self.edad % 14 == 0:
            juego.agregar_balas([Bala(self.x, self.y - 14, 0, -9, False, 1, "#5dff8f", 3)])
        if self.tiempo_aliado <= 0:
            self.activa = False
            juego.eventos.emitir("explosion", x=self.x, y=self.y, color=self.color, grande=False)

    def convertir_en_aliado(self):
        self.bando = "aliado"
        self.tiempo_aliado = Enemigo.TIEMPO_ALIADO

    def recibir_danio(self, cantidad):
        self.vida -= cantidad
        return self.vida <= 0

    def al_morir(self):                     # GANCHO: el asteroide lo sobrescribe
        return []


class EnemigoZigzag(Enemigo):
    TIPO, PUNTOS, COLOR = "zigzag", 150, "#ffb020"

    def __init__(self, x, y, **kwargs):
        super().__init__(x, y, **kwargs)
        self.base_x = x

    def mover(self, juego):                 # SOBRESCRITURA usando super()
        super().mover(juego)
        self.x = self.base_x + 70 * math.sin(self.edad / 22)


class Asteroide(Enemigo):
    TIPO, VIDA, PUNTOS, RADIO, COLOR = "asteroide", 4, 120, 24, "#d0805f"

    def __init__(self, x, y, **kwargs):
        super().__init__(x, y, **kwargs)
        self.vx = random.uniform(-0.8, 0.8)
        self.giro = random.uniform(-3, 3)
        self.angulo = 0.0
        self.forma = [random.uniform(0.75, 1.15) for _ in range(9)]

    def mover(self, juego):
        super().mover(juego)
        self.x += self.vx * juego.escala
        self.angulo += self.giro * juego.escala

    def al_morir(self):                     # se parte en dos pedazos
        return [AsteroideChico(self.x - 10, self.y, velocidad=self.vy + 0.5),
                AsteroideChico(self.x + 10, self.y, velocidad=self.vy + 0.5)]


class AsteroideChico(Asteroide):
    VIDA, PUNTOS, RADIO = 1, 60, 12

    def __init__(self, x, y, **kwargs):
        super().__init__(x, y, **kwargs)
        self.vx = random.choice((-1.6, 1.6))

    def al_morir(self):
        return []


class Cazador(Enemigo, Disparador):
    # HERENCIA MÚLTIPLE: es un Enemigo y además un Disparador.
    TIPO, VIDA, PUNTOS, RADIO, COLOR = "cazador", 3, 250, 17, "#ff3fd8"

    def __init__(self, x, y, **kwargs):
        super().__init__(x, y, cadencia=120, patron=Directo(velocidad=3.8, color="#ff7ae5"), **kwargs)
        self.destino_y = random.randint(90, 230)

    def mover(self, juego):
        if self.y < self.destino_y or self.edad > 600:
            self.y += self.vy * juego.escala
        else:
            self.x += math.sin(self.edad / 40) * 1.6 * juego.escala

    def actualizar(self, juego):
        super().actualizar(juego)
        if self.bando == "enemigo" and self.y > 30:
            juego.agregar_balas(self.intentar_disparar(juego))


# ================================================================ FASES DEL JEFE
class Fase(ABC):
    # ESTADO: el jefe se porta distinto según su fase.
    # Cada fase sabe cuándo pasar a la siguiente.
    NUMERO = 0
    UMBRAL = 0.0                            # % de vida para cambiar de fase

    def entrar(self, jefe):
        jefe.patron = jefe.crear_patron(self.NUMERO)
        jefe.cadencia = jefe.CADENCIAS[self.NUMERO]

    def actualizar(self, jefe, juego):
        if jefe.vida <= jefe.VIDA * self.UMBRAL:
            jefe.cambiar_fase(self.siguiente(), juego)

    @abstractmethod
    def siguiente(self):
        """Devuelve la fase que sigue."""


class FaseCalma(Fase):
    NUMERO, UMBRAL = 0, 0.66

    def siguiente(self):
        return FaseFuria()


class FaseFuria(Fase):
    NUMERO, UMBRAL = 1, 0.33

    def siguiente(self):
        return FaseFinal()


class FaseFinal(Fase):
    NUMERO = 2

    def siguiente(self):
        return self

    def actualizar(self, jefe, juego):      # ya no hay más fases
        pass


# ================================================================ JEFES
class Jefe(Enemigo, Disparador):
    # HERENCIA MÚLTIPLE en DIAMANTE: Enemigo y Disparador heredan de Entidad.
    # MRO: Jefe -> Enemigo -> Disparador -> Entidad -> ABC -> object
    TIPO = "jefe"
    NOMBRE = "JEFE"
    VIDA = 90
    PUNTOS = 3000
    RADIO = 44
    PUNTAS = 6
    COLORES = ("#ff4d6d", "#ff9f1c", "#ff1744")
    CADENCIAS = (40, 30, 22)

    def __init__(self, x, y, **kwargs):
        super().__init__(x, y, velocidad=1.4, cadencia=60, patron=None, **kwargs)
        self.entrando = True
        self.t = 0.0
        self.fase = None
        self.cambiar_fase(FaseCalma())

    @property
    def color(self):
        return self.COLORES[self.fase.NUMERO]

    def crear_patron(self, numero):         # cada jefe hijo lo sobrescribe
        return Abanico()

    def cambiar_fase(self, nueva, juego=None):
        self.fase = nueva
        nueva.entrar(self)
        if juego is not None:
            juego.eventos.emitir("jefe_fase", nombre=self.NOMBRE, fase=nueva.NUMERO + 1,
                                 x=self.x, y=self.y, color=self.color)

    def mover(self, juego):
        self.x = ANCHO / 2 + 170 * math.sin(self.t / 90)

    def actualizar(self, juego):
        self.edad += 1
        if self.entrando:
            self.y += self.vy
            self.entrando = self.y < 130
            return
        self.t += juego.escala
        self.mover(juego)
        self.fase.actualizar(self, juego)
        balas = self.intentar_disparar(juego)
        if balas:
            juego.agregar_balas(balas)
            juego.eventos.emitir("disparo_jefe")

    def recibir_danio(self, cantidad):
        if self.entrando:
            return False
        return super().recibir_danio(cantidad)


class Centinela(Jefe):
    NOMBRE, VIDA, PUNTAS = "CENTINELA ORBITAL", 60, 6
    COLORES = ("#4fc3f7", "#ffb020", "#ff1744")
    CADENCIAS = (62, 48, 40)

    def crear_patron(self, numero):
        if numero == 0:
            return Abanico(5, 50, color="#7fd8ff")
        if numero == 1:
            return Abanico(7, 80, color="#ffc46b")
        return Anillo(14, color="#ff6b6b")


class Golem(Jefe):
    NOMBRE, VIDA, PUNTAS = "GÓLEM ROJO", 80, 8
    COLORES = ("#ff7043", "#ff3d00", "#d50000")
    CADENCIAS = (26, 44, 34)

    def crear_patron(self, numero):
        if numero == 0:
            return Lluvia(4, color="#ffab91")
        if numero == 1:
            return Abanico(9, 100, apuntado=False, color="#ff8a65")
        return Anillo(18, color="#ffd180")

    def mover(self, juego):
        self.x = ANCHO / 2 + 150 * math.sin(self.t / 120)

    def actualizar(self, juego):            # SOBRESCRITURA: además lanza asteroides
        super().actualizar(juego)
        if not self.entrando and self.fase.NUMERO >= 1 and self.edad % 120 == 0:
            juego.agregar_enemigo(Asteroide(self.x, self.y + 40, velocidad=2.2))


class Cronos(Jefe):
    NOMBRE, VIDA, PUNTAS = "CRONOS", 100, 10
    COLORES = ("#ffe082", "#b388ff", "#ea80fc")
    CADENCIAS = (11, 40, 9)

    def crear_patron(self, numero):
        if numero == 0:
            return Espiral(3, 14, color="#ffe082")
        if numero == 1:
            return Anillo(20, color="#b388ff")
        return Espiral(5, -11, velocidad=3.0, color="#ea80fc")

    def mover(self, juego):
        self.x = ANCHO / 2 + 190 * math.sin(self.t / 70)


class Helios(Jefe):
    NOMBRE, VIDA, PUNTAS = "HELIOS", 120, 12
    COLORES = ("#ffd54a", "#ff9100", "#ffffff")
    CADENCIAS = (40, 8, 30)

    def crear_patron(self, numero):
        if numero == 0:
            return Abanico(9, 120, color="#7df9ff")
        if numero == 1:
            return Espiral(6, 9, color="#84ffff")
        return Anillo(24, color="#e0f7fa")

    def mover(self, juego):
        self.x = ANCHO / 2 + 120 * math.sin(self.t / 100)
        self.y = 130 + 15 * math.sin(self.t / 30)

    def actualizar(self, juego):            # en la fase final lanza llamaradas
        super().actualizar(juego)
        if not self.entrando and self.fase.NUMERO == 2 and self.edad % 100 == 0:
            juego.crear_llamarada(juego.nave.x)


class Horizonte(Jefe):
    NOMBRE, VIDA, PUNTAS = "HORIZONTE DE SUCESOS", 150, 16
    COLORES = ("#b388ff", "#7c4dff", "#ff4081")
    CADENCIAS = (9, 32, 6)

    def crear_patron(self, numero):
        if numero == 0:
            return Espiral(4, 12, color="#d1c4e9")
        if numero == 1:
            return Anillo(26, color="#b388ff")
        return Espiral(8, -9, velocidad=3.0, color="#ff80ab")

    def mover(self, juego):
        self.x = ANCHO / 2 + 160 * math.sin(self.t / 80)
        self.y = 130 + 40 * math.sin(self.t / 40)


# ================================================================ OBJETOS ESPECIALES
class AgujeroNegro(Entidad):
    FUERZA = 700.0                          # gravedad: fuerza / distancia²

    def __init__(self, x, y):
        super().__init__(x, y, radio=50)
        self.giro = 0.0

    def actualizar(self, juego):
        self.giro += 2 * juego.escala

    def aceleracion(self, otra):
        dx, dy = self.x - otra.x, self.y - otra.y
        d2 = max(dx * dx + dy * dy, 900)    # evita dividir por casi cero
        d = math.sqrt(d2)
        fuerza = self.FUERZA / d2
        return fuerza * dx / d, fuerza * dy / d


class Llamarada(Entidad):
    AVISO = 70                              # primero avisa...
    DURACION = 36                           # ...y luego quema
    ANCHO_RAYO = 46

    def __init__(self, x):
        super().__init__(x, ALTO / 2, radio=0)
        self.tiempo = 0.0

    @property
    def avisando(self):
        return self.tiempo < self.AVISO

    @property
    def peligrosa(self):
        return self.AVISO <= self.tiempo < self.AVISO + self.DURACION

    def actualizar(self, juego):
        self.tiempo += juego.escala
        if self.tiempo >= self.AVISO + self.DURACION:
            self.activa = False

    def alcanza(self, nave):
        return self.peligrosa and abs(nave.x - self.x) < self.ANCHO_RAYO / 2 + nave.radio


class Portal(Entidad):
    # AGUJERO DE GUSANO: los portales vienen en pareja. Lo que entra
    # por uno sale por el otro (la nave y tus balas).
    def __init__(self, x, y, color):
        super().__init__(x, y, radio=28)
        self.color = color
        self.destino = None                 # el otro portal (se conectan después)
        self.base_y = y
        self.edad = 0
        self.giro = 0.0

    @staticmethod
    def conectar(a, b):
        a.destino, b.destino = b, a

    def actualizar(self, juego):
        self.edad += 1
        self.giro += 5 * juego.escala
        self.y = self.base_y + 18 * math.sin(self.edad / 60)


class Capsula(Entidad):
    # COMPOSICIÓN: la cápsula "tiene" un poder adentro.
    def __init__(self, x, y, poder):
        super().__init__(x, y, radio=13)
        self.poder = poder
        self.vy = 1.5
        self.edad = 0

    def actualizar(self, juego):
        self.edad += 1
        self.y += self.vy * juego.escala
        self.x += math.sin(self.edad / 15) * 0.8
        if self.y > ALTO + 20:
            self.activa = False


class Aliado(Entidad):
    # ESCUADRÓN DE RELEVO: llega al hacer combo x12.
    # Se SUSCRIBE al evento "graze": cada roce lo deja quedarse más tiempo.
    DURACION = 540

    def __init__(self, x, eventos):
        super().__init__(x, ALTO + 30, radio=12)
        self.tiempo = Aliado.DURACION
        self.eventos = eventos
        self.edad = 0
        eventos.suscribir("graze", self.al_rozar)

    def al_rozar(self, **datos):
        self.tiempo += 20

    def actualizar(self, juego):
        self.edad += 1
        self.tiempo -= 1
        if self.tiempo > 0:
            self.y = max(ALTO - 170, self.y - 3)
            self.x += math.sin(self.edad / 30) * 1.2
            if self.edad % 10 == 0:
                juego.agregar_balas([Bala(self.x, self.y - 14, 0, -11, False, 1, "#5dff8f", 3)])
        else:
            self.y += 4
            if self.y > ALTO + 40:
                self.retirarse()

    def retirarse(self):
        self.activa = False
        self.eventos.desuscribir("graze", self.al_rozar)


# ================================================================ EL JUEGO
class Juego:
    BAJAS_PARA_JEFE = (12, 15, 18, 20, 22)
    JEFES = (Centinela, Golem, Cronos, Helios, Horizonte)
    MAX_BALAS = 420

    def __init__(self, stats):
        self.eventos = Eventos()
        self.nave = Nave(stats)
        self.balas = []
        self.enemigos = []
        self.capsulas = []
        self.aliados = []
        self.llamaradas = []
        self.portales = []
        self.agujero = None
        self.jefe = None
        self.__vistos = set()      # mecánicas que ya se explicaron
        self.__espera_portal = 0
        self.__puntaje = 0
        self.combo = 0
        self.mejor_combo = 0
        self.__tiempo_combo = 0
        self.grazes = 0
        self.nivel = 1
        self.estado = "inicio"     # oleadas, jefe, transicion, victoria, derrota
        self.bajas_nivel = 0
        self.escala = 1.0          # 1 = normal, menos de 1 = cámara lenta
        self.__tiempo_lento = 0
        self.__contador = 0
        self.__espera_enemigo = 90
        self.__oleadas = 0
        self.cuadro = 0
        self.hackeo_objetivo = None
        self.hackeo_progreso = 0.0
        self.terminado = False

    # ---------- propiedades de solo lectura
    @property
    def puntaje(self):
        return self.__puntaje

    @property
    def multiplicador(self):
        return min(1 + self.combo // 5, 8)

    @property
    def tiempo_combo(self):
        return self.__tiempo_combo / 150

    @property
    def tiempo_lento(self):
        return self.__tiempo_lento

    @property
    def progreso_transicion(self):
        """De 0 a 1 mientras se viaja al siguiente nivel."""
        return 1 - self.__contador / 200 if self.estado == "transicion" else 0.0

    @property
    def info_nivel(self):
        return NIVELES[self.nivel - 1]

    # ---------- servicios que usan las entidades y los poderes
    def agregar_balas(self, balas):
        if len(self.balas) < Juego.MAX_BALAS:
            self.balas.extend(balas)

    def agregar_enemigo(self, enemigo):
        self.enemigos.append(enemigo)

    def crear_llamarada(self, x):
        self.llamaradas.append(Llamarada(max(30, min(ANCHO - 30, x))))
        self.eventos.emitir("llamarada")
        self.__avisar("llamaradas")

    def limpiar_balas_enemigas(self):
        for bala in self.balas:
            if bala.enemiga:
                bala.activa = False
        self.eventos.emitir("bomba")

    def activar_camara_lenta(self, cuadros):
        self.__tiempo_lento = cuadros

    # ---------- inicio y niveles
    def iniciar(self):
        self.__empezar_nivel(1)
        self.__avisar("controles")

    def __avisar(self, clave):
        # TUTORIAL: la primera vez que aparece una mecánica, se avisa
        # para que la pantalla muestre una tarjeta que la explica.
        if clave not in self.__vistos:
            self.__vistos.add(clave)
            self.eventos.emitir("tutorial", clave=clave)

    def __empezar_nivel(self, numero):
        self.nivel = numero
        self.estado = "oleadas"
        self.bajas_nivel = 0
        self.jefe = None
        self.llamaradas.clear()
        self.agujero = AgujeroNegro(ANCHO / 2, 250) if numero == 5 else None
        self.portales = []
        if numero == 2:
            azul, naranja = Portal(110, 430, "#38b6ff"), Portal(490, 230, "#ff9f1c")
            Portal.conectar(azul, naranja)
            self.portales = [azul, naranja]
        self.__espera_enemigo = 100
        self.eventos.emitir("nivel", numero=numero, **NIVELES[numero - 1])
        clave = {2: "portales", 3: "hackeo", 5: "gravedad"}.get(numero)
        if clave:
            self.__avisar(clave)

    def saltar_nivel(self):
        # MODO DEMO (tecla N): para mostrar todos los niveles en la exposición.
        if self.estado not in ("oleadas", "jefe"):
            return
        for e in self.enemigos:
            e.activa = False
        for b in self.balas:
            if b.enemiga:
                b.activa = False
        self.jefe = None
        self.llamaradas.clear()
        self.portales = []
        self.__terminar_nivel()

    def __terminar_nivel(self):
        if self.nivel == len(NIVELES):
            self.estado = "victoria"
            self.__contador = 220
            self.__puntaje += self.nave.vida * 1000
            self.eventos.emitir("victoria")
        else:
            self.estado = "transicion"
            self.__contador = 200
            self.eventos.emitir("transicion", siguiente=NIVELES[self.nivel]["nombre"])

    # ---------- el cuadro de juego (se llama 60 veces por segundo)
    def avanzar(self, teclas):
        if self.terminado:
            return
        self.cuadro += 1
        if self.__tiempo_lento > 0:
            self.__tiempo_lento -= 1
            self.escala = 0.5
        else:
            self.escala = 1.0

        if self.estado in ("victoria", "derrota"):
            self.__actualizar_todo()
            self.__limpiar()
            self.__contador -= 1
            self.terminado = self.__contador <= 0
            return

        self.__mover_nave(teclas)
        if self.estado == "transicion":
            self.__actualizar_todo()
            self.__recoger_capsulas()
            self.__limpiar()
            self.__contador -= 1
            if self.__contador <= 0:
                self.__empezar_nivel(self.nivel + 1)
            return

        if teclas.get("disparo"):
            nuevas = self.nave.disparar(self.cuadro)
            if nuevas:
                self.balas.extend(nuevas)
                self.eventos.emitir("disparo")
        self.__hackear(teclas.get("hackeo", False))
        self.__crear_enemigos()
        if self.nivel == 4 and self.cuadro % 150 == 0:
            self.crear_llamarada(random.choice((self.nave.x, random.randint(40, ANCHO - 40))))
        self.__actualizar_todo()
        self.__aplicar_gravedad()
        self.__usar_portales()
        self.__revisar_choques()
        self.__revisar_graze()
        self.__actualizar_combo()
        self.__limpiar()

    def __mover_nave(self, teclas):
        dx = int(bool(teclas.get("derecha"))) - int(bool(teclas.get("izquierda")))
        dy = int(bool(teclas.get("abajo"))) - int(bool(teclas.get("arriba")))
        if dx and dy:                       # en diagonal no va más rápido
            dx *= 0.7071
            dy *= 0.7071
        self.nave.mover(dx, dy)
        self.nave.actualizar(self)

    def __actualizar_todo(self):
        for grupo in (self.balas, self.enemigos, self.capsulas, self.aliados, self.llamaradas, self.portales):
            for entidad in list(grupo):
                entidad.actualizar(self)    # POLIMORFISMO: cada una a su manera
        if self.agujero:
            self.agujero.actualizar(self)

    def __crear_enemigos(self):
        if self.estado != "oleadas":
            return
        if self.bajas_nivel >= Juego.BAJAS_PARA_JEFE[self.nivel - 1]:
            self.__llamar_jefe()
            return
        self.__espera_enemigo -= self.escala
        if self.__espera_enemigo > 0:
            return
        self.__oleadas += 1
        self.__espera_enemigo = max(30, 78 - self.nivel * 8) + random.randint(0, 25)
        velocidad = 1.3 + self.nivel * 0.25 + random.random() * 0.6
        if self.__oleadas % 7 == 0:         # formación en V
            centro = random.randint(150, ANCHO - 150)
            for i in range(-2, 3):
                self.enemigos.append(Enemigo(centro + i * 40, -30 - abs(i) * 30, velocidad=velocidad))
            return
        clase = random.choice(self.__tipos_del_nivel())
        self.enemigos.append(clase(random.randint(90, ANCHO - 90), -30, velocidad=velocidad))

    def __tipos_del_nivel(self):
        return ([Enemigo, Enemigo, Enemigo, EnemigoZigzag],
                [Asteroide, Asteroide, Asteroide, Enemigo, EnemigoZigzag],
                [Cazador, Cazador, EnemigoZigzag, Enemigo, Enemigo],
                [Cazador, EnemigoZigzag, Enemigo, Asteroide],
                [Cazador, Cazador, EnemigoZigzag, Asteroide, Enemigo])[self.nivel - 1]

    def __llamar_jefe(self):
        self.estado = "jefe"
        self.jefe = Juego.JEFES[self.nivel - 1](ANCHO / 2, -60)
        self.enemigos.append(self.jefe)
        self.eventos.emitir("jefe_aparece", nombre=self.jefe.NOMBRE)
        self.__avisar("jefe")

    def __aplicar_gravedad(self):
        if not self.agujero:
            return
        hoyo = self.agujero
        for bala in self.balas:
            ax, ay = hoyo.aceleracion(bala)
            bala.vx += ax
            bala.vy += ay
            bala.limitar_velocidad()
            d = Entidad.distancia(hoyo, bala)
            if d < hoyo.radio:
                bala.activa = False         # se la tragó el agujero
            elif d < 140:
                bala.volver_dorada()        # HONDA GRAVITACIONAL: doble daño
        ax, ay = hoyo.aceleracion(self.nave)
        self.nave.empujar(ax * 10, ay * 10)
        if Entidad.distancia(hoyo, self.nave) < hoyo.radio + 6:     # ¡tocarlo duele!
            self.__danar_nave()
            self.nave.empujar(0, 90)

    def __usar_portales(self):
        if self.__espera_portal > 0:
            self.__espera_portal -= 1
        nave = self.nave
        for portal in self.portales:
            salida = portal.destino
            if self.__espera_portal == 0 and Entidad.distancia(portal, nave) < portal.radio:
                nave.x, nave.y = salida.x, salida.y + 45
                nave.empujar(0, 0)          # que no quede fuera de la pantalla
                self.__espera_portal = 45
                self.eventos.emitir("portal", x=salida.x, y=salida.y, color=salida.color)
            for bala in self.balas:
                if (not bala.enemiga and bala.espera_portal == 0
                        and Entidad.distancia(portal, bala) < portal.radio):
                    bala.x, bala.y = salida.x, salida.y
                    bala.espera_portal = 20

    def __hackear(self, presionando):
        objetivo = None
        if presionando and self.estado in ("oleadas", "jefe"):
            cercanos = [e for e in self.enemigos
                        if e.activa and e.bando == "enemigo"
                        and not isinstance(e, (Jefe, Asteroide))
                        and Entidad.distancia(e, self.nave) < 160]
            if cercanos:
                objetivo = min(cercanos, key=lambda e: Entidad.distancia(e, self.nave))
        if objetivo is None:
            self.hackeo_objetivo, self.hackeo_progreso = None, 0.0
            return
        if objetivo is not self.hackeo_objetivo:
            self.hackeo_objetivo, self.hackeo_progreso = objetivo, 0.0
        self.hackeo_progreso += 1 / 60       # 1 segundo manteniendo H
        if self.hackeo_progreso >= 1:
            objetivo.convertir_en_aliado()
            self.__puntaje += 300
            self.eventos.emitir("hackeo", x=objetivo.x, y=objetivo.y)
            self.hackeo_objetivo, self.hackeo_progreso = None, 0.0

    def __revisar_choques(self):
        nave = self.nave
        for bala in self.balas:
            if not bala.activa:
                continue
            if bala.enemiga:
                if bala.choca_con(nave):
                    bala.activa = False
                    self.__danar_nave()
                continue
            for enemigo in self.enemigos:
                if enemigo.activa and enemigo.bando == "enemigo" and bala.choca_con(enemigo):
                    bala.activa = False
                    if enemigo.recibir_danio(bala.danio):
                        self.__destruir(enemigo)
                    else:
                        self.eventos.emitir("impacto", x=bala.x, y=bala.y, color=enemigo.color)
                    break
        for enemigo in list(self.enemigos):
            if enemigo.activa and enemigo.bando == "enemigo" and enemigo.choca_con(nave):
                self.__danar_nave()
                if enemigo is not self.jefe:
                    enemigo.activa = False
                    self.eventos.emitir("explosion", x=enemigo.x, y=enemigo.y,
                                        color=enemigo.color, grande=False)
        self.__recoger_capsulas()
        for llamarada in self.llamaradas:
            if llamarada.alcanza(nave):
                self.__danar_nave()

    def __recoger_capsulas(self):
        for capsula in self.capsulas:
            if capsula.activa and capsula.choca_con(self.nave):
                capsula.activa = False
                capsula.poder.aplicar(self.nave, self)   # POLIMORFISMO
                self.eventos.emitir("poder", nombre=capsula.poder.NOMBRE,
                                    color=capsula.poder.COLOR, x=capsula.x, y=capsula.y)

    def __revisar_graze(self):
        nave = self.nave
        if nave.invulnerable or nave.vida == 0:
            return
        for bala in self.balas:
            if bala.enemiga and bala.activa and not bala.rozada:
                if Entidad.distancia(bala, nave) < nave.stats.radio_graze:
                    bala.rozada = True
                    self.grazes += 1
                    self.__puntaje += 20 * self.multiplicador
                    if self.combo > 0:
                        self.__tiempo_combo = max(self.__tiempo_combo, 90)
                    self.eventos.emitir("graze", x=bala.x, y=bala.y)
                    self.__avisar("graze")

    def __actualizar_combo(self):
        if self.combo > 0:
            self.__tiempo_combo -= self.escala
            if self.__tiempo_combo <= 0:
                self.eventos.emitir("combo_roto", combo=self.combo)
                self.combo = 0

    def __danar_nave(self):
        resultado = self.nave.recibir_danio()
        if resultado == "escudo":
            self.eventos.emitir("escudo_roto", x=self.nave.x, y=self.nave.y)
        elif resultado == "golpe":
            self.combo = 0
            self.eventos.emitir("danio", vida=self.nave.vida, x=self.nave.x, y=self.nave.y)
            if self.nave.vida == 0:
                self.estado = "derrota"
                self.__contador = 150
                self.eventos.emitir("explosion", x=self.nave.x, y=self.nave.y,
                                    color=self.nave.stats.color, grande=True)
                self.eventos.emitir("derrota")

    def __destruir(self, enemigo):
        enemigo.activa = False
        self.__puntaje += enemigo.PUNTOS * self.multiplicador
        if enemigo is self.jefe:
            self.__jefe_derrotado()
            return
        self.bajas_nivel += 1
        self.combo += 1
        self.mejor_combo = max(self.mejor_combo, self.combo)
        self.__tiempo_combo = 150
        self.eventos.emitir("explosion", x=enemigo.x, y=enemigo.y, color=enemigo.color,
                            grande=isinstance(enemigo, Asteroide) and enemigo.RADIO > 20)
        if self.combo % 5 == 0:
            self.eventos.emitir("combo", combo=self.combo, multiplicador=self.multiplicador)
            self.__avisar("combo")
        if self.combo % 12 == 0:
            x = random.choice((110, ANCHO - 110))
            self.aliados.append(Aliado(x, self.eventos))
            self.eventos.emitir("refuerzos")
            self.__avisar("refuerzos")
        self.enemigos.extend(enemigo.al_morir())
        if random.random() < 0.11:
            self.capsulas.append(Capsula(enemigo.x, enemigo.y, FabricaPoderes.aleatorio()))
            self.__avisar("poderes")

    def __jefe_derrotado(self):
        jefe = self.jefe
        self.jefe = None
        self.eventos.emitir("jefe_muerto", x=jefe.x, y=jefe.y, color=jefe.color, nombre=jefe.NOMBRE)
        for bala in self.balas:
            if bala.enemiga:
                bala.activa = False
        for e in self.enemigos:
            if e.activa and e.bando == "enemigo":
                e.activa = False
                self.eventos.emitir("explosion", x=e.x, y=e.y, color=e.color, grande=False)
        self.llamaradas.clear()
        self.capsulas.append(Capsula(jefe.x, jefe.y, FabricaPoderes.crear("vida")))
        self.__terminar_nivel()

    def __limpiar(self):
        self.balas = [b for b in self.balas if b.activa]
        self.enemigos = [e for e in self.enemigos if e.activa]
        self.capsulas = [c for c in self.capsulas if c.activa]
        self.aliados = [a for a in self.aliados if a.activa]
        self.llamaradas = [l for l in self.llamaradas if l.activa]
        self.portales = [p for p in self.portales if p.activa]
        if self.hackeo_objetivo is not None and not self.hackeo_objetivo.activa:
            self.hackeo_objetivo, self.hackeo_progreso = None, 0.0

```mermaid
classDiagram
    class NombreDeTuClase {
        +tipo atributo
        +metodo() tipoRetorno
    }
```

