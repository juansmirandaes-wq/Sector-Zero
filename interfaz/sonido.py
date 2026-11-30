# interfaz/sonido.py  -  Responsable: Sebastián
# Sonidos del juego con winsound (viene con Python en Windows).
# Los efectos y las melodías son del paquete gratuito de Kenney (licencia CC0),
# convertidos a .wav porque winsound solo reproduce .wav.
# GestorSonido es un SINGLETON: en todo el programa existe un solo objeto.
import os
import time
import wave

try:
    import winsound                         # solo existe en Windows
except ImportError:
    winsound = None

try:
    import ctypes                           # para la MÚSICA usamos el reproductor
    _winmm = ctypes.windll.winmm            # MCI de Windows (winmm.dll), porque winsound
except (ImportError, AttributeError):       # suena de a un sonido a la vez
    _winmm = None


def _mci(orden):
    """Le da una orden de texto al reproductor de Windows."""
    if _winmm is not None:
        _winmm.mciSendStringW(orden, None, 0, None)

CARPETA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "sonidos")

# nombre del sonido: prioridad (un sonido importante no lo corta uno menor)
PRIORIDADES = {
    "explosion": 1, "portal": 2, "poder": 2, "escudo": 2, "hackeo": 2, "combo": 2,
    "llamarada": 2, "danio": 3, "explosion_grande": 3, "bomba": 3, "refuerzos": 3,
    "menu": 3, "tarjeta": 4, "hiperespacio": 4, "nivel": 4, "alerta": 5, "victoria": 6, "derrota": 6,
}


class GestorSonido:
    _instancia = None                       # atributo de CLASE

    def __new__(cls):                       # SINGLETON: siempre devuelve el mismo objeto
        if cls._instancia is None:
            cls._instancia = super().__new__(cls)
            cls._instancia.__preparar()
        return cls._instancia

    def __preparar(self):
        self.disponible = winsound is not None
        self.activo = self.disponible
        self.__fin = 0.0
        self.__prioridad = 0
        self.__duraciones = {}
        self.__musica_actual = None
        self.__musica_pedida = None
        self.__canal = 0
        self.__efectos_abiertos = False
        for nombre in PRIORIDADES:          # se mide cuánto dura cada sonido
            ruta = os.path.join(CARPETA, nombre + ".wav")
            if os.path.exists(ruta):
                with wave.open(ruta) as archivo:
                    self.__duraciones[nombre] = archivo.getnframes() / archivo.getframerate()

    def reproducir(self, nombre):
        # winsound suena de a UN sonido a la vez. Por eso hay PRIORIDADES.
        if not self.activo or nombre not in self.__duraciones:
            return
        prioridad = PRIORIDADES[nombre]
        ahora = time.monotonic()
        if ahora < self.__fin and prioridad < self.__prioridad:
            return
        ruta = os.path.join(CARPETA, nombre + ".wav")
        winsound.PlaySound(ruta, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
        self.__fin = ahora + self.__duraciones[nombre]
        self.__prioridad = prioridad

    # ------------------------------------------------------------ DISPAROS
    # Los disparos usan el reproductor MCI (como la música) para sonar
    # AL MISMO TIEMPO que todo lo demás. Hay 3 "canales" para el jugador:
    # así un disparo nuevo no corta al anterior.
    CANALES = 3

    def __abrir_efectos(self):
        if self.__efectos_abiertos or _winmm is None:
            return
        disparo = os.path.join(CARPETA, "disparo.wav")
        for i in range(GestorSonido.CANALES):
            _mci(f'open "{disparo}" type waveaudio alias disparo{i}')
        _mci(f'open "{os.path.join(CARPETA, "disparo_jefe.wav")}" type waveaudio alias disparojefe')
        self.__efectos_abiertos = True

    def disparo(self):
        if self.activo and _winmm is not None:
            self.__abrir_efectos()
            _mci(f"play disparo{self.__canal} from 0")
            self.__canal = (self.__canal + 1) % GestorSonido.CANALES

    def disparo_jefe(self):
        if self.activo and _winmm is not None:
            self.__abrir_efectos()
            _mci("play disparojefe from 0")

    def cerrar_todo(self):
        """Al salir del juego se cierran la música y los canales."""
        _mci("close all")

    # ------------------------------------------------------------ MÚSICA DE FONDO
    def musica(self, nombre):
        """Pone en bucle sonidos/<nombre>.mp3 (o .wav). Ej: musica("musica_nivel1")"""
        self.__musica_pedida = nombre
        if nombre == self.__musica_actual or not self.activo or _winmm is None:
            return
        ruta = None
        for extension in (".mp3", ".wav"):
            posible = os.path.join(CARPETA, nombre + extension)
            if os.path.exists(posible):
                ruta = posible
        if ruta is None:
            return
        self.parar_musica()
        _mci(f'open "{ruta}" type mpegvideo alias musica')
        _mci("setaudio musica volume to 350")   # de 0 a 1000
        _mci("play musica repeat")              # repeat = en bucle
        self.__musica_actual = nombre

    def parar_musica(self):
        if self.__musica_actual is not None:
            _mci("close musica")
            self.__musica_actual = None

    def alternar(self):
        self.activo = self.disponible and not self.activo
        if not self.activo:
            if winsound is not None:
                winsound.PlaySound(None, 0) # calla lo que esté sonando
            self.parar_musica()
        elif self.__musica_pedida:
            self.musica(self.__musica_pedida)
        return self.activo
