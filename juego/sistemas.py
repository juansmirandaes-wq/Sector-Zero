# juego/sistemas.py  -  Responsable: Karen
# Piezas de apoyo del juego:
#   1. Las naves jugables (DATA CLASS inmutable).
#   2. Los poderes (ABSTRACCIÓN + POLIMORFISMO + FÁBRICA).
#   3. Los eventos (OBSERVADOR: suscribirse y avisar con callbacks).
#   4. Los puntajes guardados en un archivo JSON.
import json
import os
import random
from abc import ABC, abstractmethod
from dataclasses import dataclass

CARPETA_PROYECTO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARCHIVO_PUNTAJES = os.path.join(CARPETA_PROYECTO, "datos", "puntajes.json")


# ---------------------------------------------------------------- 1. NAVES
@dataclass(frozen=True)          # data class: Python crea __init__ solo.
class EstadisticasNave:          # frozen=True: no se puede cambiar después.
    nombre: str
    descripcion: str
    vida_max: int
    velocidad: float
    cadencia: int                # cuadros entre disparos (menos = más rápido)
    danio: int
    radio_graze: int             # zona de roce alrededor de la nave
    color: str
    imagen: str                  # nombre del dibujo en imagenes/naves


NAVES = (
    EstadisticasNave("HALCÓN", "Equilibrada. Ideal para empezar.",
                     4, 6.0, 8, 1, 30, "#38e8ff", "halcon"),
    EstadisticasNave("TITÁN", "Mucha vida y balas pesadas. Lenta.",
                     6, 4.6, 13, 2, 24, "#ffb347", "titan"),
    EstadisticasNave("ESPECTRO", "Veloz y con gran zona de roce. Frágil.",
                     3, 7.4, 5, 1, 42, "#c77dff", "espectro"),
)


# ---------------------------------------------------------------- 2. PODERES
class Poder(ABC):
    # Clase ABSTRACTA: no se puede crear un "Poder" a secas.
    NOMBRE = "PODER"
    SIMBOLO = "?"
    COLOR = "#ffffff"
    IMAGEN = ""                     # nombre del dibujo en imagenes/poderes

    @abstractmethod
    def aplicar(self, nave, juego):
        """Cada poder hijo decide qué le hace a la nave o al juego."""


class Escudo(Poder):
    NOMBRE, SIMBOLO, COLOR, IMAGEN = "ESCUDO", "E", "#4fc3f7", "escudo"

    def aplicar(self, nave, juego):
        nave.escudo = True


class DisparoTriple(Poder):
    NOMBRE, SIMBOLO, COLOR, IMAGEN = "TRIPLE", "T", "#ffd54a", "triple"

    def aplicar(self, nave, juego):
        nave.activar_triple(480)            # 8 segundos


class Bomba(Poder):
    NOMBRE, SIMBOLO, COLOR, IMAGEN = "BOMBA", "B", "#ff5252", "bomba"

    def aplicar(self, nave, juego):
        juego.limpiar_balas_enemigas()


class VidaExtra(Poder):
    NOMBRE, SIMBOLO, COLOR, IMAGEN = "+1 VIDA", "+", "#5dff8f", "vida"

    def aplicar(self, nave, juego):
        nave.vida += 1                      # pasa por el setter que valida


class CamaraLenta(Poder):
    NOMBRE, SIMBOLO, COLOR, IMAGEN = "CÁMARA LENTA", "L", "#82b1ff", "lenta"

    def aplicar(self, nave, juego):
        juego.activar_camara_lenta(180)     # 3 segundos


class Dron(Poder):
    NOMBRE, SIMBOLO, COLOR, IMAGEN = "DRON", "D", "#b388ff", "dron"

    def aplicar(self, nave, juego):
        nave.agregar_dron()


class FabricaPoderes:
    # FÁBRICA: el resto del juego pide un poder por nombre y no
    # necesita saber qué clase hay detrás.
    TIPOS = {"escudo": Escudo, "triple": DisparoTriple, "bomba": Bomba,
             "vida": VidaExtra, "lenta": CamaraLenta, "dron": Dron}
    PESOS = {"escudo": 3, "triple": 3, "bomba": 1, "vida": 1, "lenta": 1, "dron": 2}

    @staticmethod
    def crear(nombre):
        return FabricaPoderes.TIPOS[nombre]()

    @staticmethod
    def aleatorio():
        nombres = list(FabricaPoderes.PESOS)
        pesos = list(FabricaPoderes.PESOS.values())
        return FabricaPoderes.crear(random.choices(nombres, weights=pesos)[0])


# ---------------------------------------------------------------- 3. EVENTOS
class Eventos:
    # OBSERVADOR: la lógica "avisa" y los interesados (pantalla, sonido,
    # aliados) reaccionan. La lógica no sabe quién la está escuchando.
    def __init__(self):
        self.__suscriptores = {}            # {"graze": [funcion1, funcion2]}

    def suscribir(self, evento, funcion):
        self.__suscriptores.setdefault(evento, []).append(funcion)

    def desuscribir(self, evento, funcion):
        if funcion in self.__suscriptores.get(evento, []):
            self.__suscriptores[evento].remove(funcion)

    def emitir(self, evento, **datos):
        for funcion in list(self.__suscriptores.get(evento, [])):
            funcion(**datos)                # CALLBACK


# ---------------------------------------------------------------- 4. PUNTAJES
class GestorPuntajes:
    # Guarda los 10 mejores puntajes en datos/puntajes.json
    # para que no se borren al cerrar el juego.
    MAXIMO = 10

    @staticmethod
    def cargar():
        if not os.path.exists(ARCHIVO_PUNTAJES):
            return []
        try:
            with open(ARCHIVO_PUNTAJES, encoding="utf-8") as archivo:
                return json.load(archivo)
        except (json.JSONDecodeError, OSError):
            return []                       # archivo dañado: se empieza de cero

    @staticmethod
    def guardar(nombre, puntos, nave, nivel):
        datos = GestorPuntajes.cargar()
        datos.append({"nombre": nombre, "puntos": puntos, "nave": nave, "nivel": nivel})
        datos.sort(key=lambda fila: fila["puntos"], reverse=True)
        datos = datos[:GestorPuntajes.MAXIMO]
        os.makedirs(os.path.dirname(ARCHIVO_PUNTAJES), exist_ok=True)
        with open(ARCHIVO_PUNTAJES, "w", encoding="utf-8") as archivo:
            json.dump(datos, archivo, ensure_ascii=False, indent=2)
        return datos
