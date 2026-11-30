# interfaz/copiloto.py  -  Responsable: Karen
# ZERO: la IA copiloto sarcástica. Es un OBSERVADOR: se SUSCRIBE a los
# eventos del juego y, cuando pasa algo, elige una frase al azar.
# Tiene una espera para no hablar a cada rato (no saturar al jugador).
import random

FRASES = {
    "nivel": ("Sistemas en línea. Intenta no estrellarte esta vez.",
              "Otro planeta, otros problemas. Me encanta.",
              "Recuerda: las balas enemigas NO son regalos."),
    "danio": ("¿Eso fue a propósito?",
              "Ay, eso dolió... a ti. Yo estoy bien.",
              "Esquivar también es una opción, ¿eh?",
              "Mi abuela pilotea mejor. Y es una tostadora."),
    "jefe_aparece": ("Uy, ese es grande. Yo me escondo.",
                     "Tranquilo, solo es un monstruo gigante. Nada grave.",
                     "Detecto un jefe... y mucho miedo. El miedo es tuyo."),
    "jefe_fase": ("Se puso bravo. Felicitaciones.",
                  "Cambió de color. Eso nunca es buena señal.",
                  "Ahora sí se enojó de verdad."),
    "jefe_muerto": ("¡Lo lograste! Yo nunca dudé... bueno, un poquito.",
                    "¡Eso! Ni yo lo hubiera hecho mejor. Mentira, sí."),
    "poder": ("Uy, un juguete nuevo.",
              "Úsalo bien. No lo desperdicies como tu última vida."),
    "hackeo": ("Hackeado. Ahora trabaja para nosotros, sin sueldo.",
               "Bienvenido al equipo, amigo verde."),
    "portal": ("¡Wiii! Perdón, se me salió.",
               "Entraste por aquí y saliste por allá. Ciencia."),
    "combo": ("¡Combo! Así sí se puede.",
              "Vas en racha. No la vayas a dañar."),
    "graze": ("Pasaste rozando. Mi corazón de silicio casi se para.",
              "Vives al límite, ¿no?"),
    "llamarada": ("El Sol está de mal genio hoy.",
                  "Franja roja significa: ¡muévete!"),
    "refuerzos": ("Llamé a unos amigos. De nada.",),
    "derrota": ("Bueno... la próxima será.",
                "Perdimos la nave. Pero no la dignidad. Bueno, también."),
    "victoria": ("¡Salvaste la galaxia! Ya puedes presumir.",
                 "Misión cumplida. Te invito a un tinto espacial."),
}
IMPORTANTES = ("jefe_aparece", "jefe_muerto", "derrota", "victoria")


class Copiloto:
    ESPERA = 360                            # 6 segundos mínimo entre comentarios
    DURACION = 200                          # cuánto se ve cada mensaje

    def __init__(self, eventos):
        self.mensaje = None
        self.tiempo = 0
        self.__espera = 90
        self.__grazes = 0
        for evento in FRASES:               # SUSCRIPCIONES con callbacks
            eventos.suscribir(evento, lambda evento=evento, **datos: self.comentar(evento))

    def comentar(self, evento):
        if evento == "graze":
            self.__grazes += 1
            if self.__grazes % 30:          # solo comenta cada 30 roces
                return
        if self.__espera > 0 and evento not in IMPORTANTES:
            return
        self.mensaje = random.choice(FRASES[evento])
        self.tiempo = Copiloto.DURACION
        self.__espera = Copiloto.ESPERA

    def actualizar(self):
        self.__espera -= 1
        if self.tiempo > 0:
            self.tiempo -= 1
            if self.tiempo == 0:
                self.mensaje = None

    @property
    def letras_visibles(self):              # efecto de máquina de escribir
        return (Copiloto.DURACION - self.tiempo) * 2
