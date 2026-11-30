# interfaz/pantalla.py  -  Responsable: Sebastián
# La pantalla del juego: un Canvas que corre el bucle con after(),
# lee el teclado con bind() y dibuja todo lo que pasa en la lógica.
# Se SUSCRIBE a los eventos del juego (explosiones, jefes, tutorial...)
# para mostrar efectos, tarjetas de ayuda y poner sonidos.
import math
import random
import time
import tkinter as tk

from juego.logica import Juego, ANCHO, ALTO
from interfaz import dibujos
from interfaz.dibujos import mezclar, FONDO, DIN
from interfaz.recursos import Recursos
from interfaz.sonido import GestorSonido
from interfaz.copiloto import Copiloto

BLANCO = "#e8f1ff"
GRIS = "#8e9bc0"
CIAN = "#38e8ff"
ROJO = "#ff3b5c"
VERDE = "#5dff8f"
ORO = "#ffd54a"

HISTORIA = (
    "Año 2087.",
    "Una señal extraña llega desde el centro de la galaxia.",
    "Algo se está tragando los planetas, uno por uno.",
    "Tú eres el último piloto de SECTOR ZERO.",
    "Tu misión: viajar de la Tierra al agujero negro... y detenerlo.",
)

# clave: (título, línea 1, línea 2, color, imagen que acompaña)
TARJETAS = {
    "controles": ("CONTROLES", "FLECHAS o WASD para mover · ESPACIO para disparar",
                  "ESC pausa · M sonido · Solo el punto blanco de tu nave recibe daño", CIAN, None),
    "poderes": ("PODERES", "Toca las cápsulas que sueltan los enemigos.",
                "E escudo · T triple · B bomba · + vida · L cámara lenta · D dron", ORO, "poderes/triple"),
    "graze": ("GRAZE (ROCE)", "Pasa MUY cerca de las balas sin tocarlas.",
              "Cada roce suma puntos y mantiene vivo tu combo.", "#b9f6ff", "balas/enemiga_ff5b8a"),
    "combo": ("COMBO", "Destruye enemigos seguidos para multiplicar tus puntos.",
              "Con combo 12 llegan REFUERZOS: una nave aliada.", ORO, None),
    "refuerzos": ("REFUERZOS", "Una nave aliada dispara a tu lado por un tiempo.",
                  "Cada GRAZE que hagas la deja quedarse más.", VERDE, "naves/aliado"),
    "portales": ("AGUJEROS DE GUSANO", "Entra por un portal y sales por el otro.",
                 "¡Tus balas también los atraviesan! Úsalos para sorprender.", "#38b6ff", None),
    "hackeo": ("HACKEO", "Mantén H cerca de un enemigo durante 1 segundo.",
               "Se vuelve verde y pelea a tu favor.", VERDE, "enemigos/cazador_aliado"),
    "llamaradas": ("LLAMARADAS SOLARES", "Cuando veas una franja roja con «!», ¡muévete!",
                   "Un segundo después, el Sol quema esa columna.", "#ff8c1a", None),
    "gravedad": ("AGUJERO NEGRO", "Su gravedad curva las balas y te atrae. ¡Si lo tocas, te daña!",
                 "Si tu bala pasa cerca, se vuelve DORADA: doble daño.", "#ff8c1a", "balas/jugador_ffd54a"),
    "jefe": ("JEFE", "Tiene 3 fases: cambia de color y de ataque.",
             "Mira su barra de vida arriba. ¡No dejes de moverte!", ROJO, None),
}


class PantallaJuego(tk.Canvas):
    MAX_PARTICULAS = 160

    def __init__(self, padre, nombre, stats, al_terminar):
        super().__init__(padre, width=ANCHO, height=ALTO, bg=FONDO, highlightthickness=0)
        self.nombre = nombre
        self.stats = stats
        self.al_terminar = al_terminar      # CALLBACK hacia la ventana principal
        self.juego = Juego(stats)
        self.sonido = GestorSonido()        # el mismo objeto de siempre (Singleton)
        self.teclas = set()
        self.pausado = False
        self.cuadro = 0
        self.particulas = []                # [x, y, vx, vy, vida, vida_max, color]
        self.textos = []                    # [x, y, texto, color, tamaño, vida, vida_max]
        self.sacudida = 0
        self.borde = [0, ROJO]
        self.destello = 0
        self.banner = None                  # [título, subtítulo, color, vida]
        self.warp = 0.0
        self.en_intro = True
        self.intro_cuadro = 0
        self.tarjetas = []                  # cola de tarjetas por mostrar
        self.tarjeta = None
        self.tarjeta_cuadro = 0
        self.destello_salto = False
        self.entrada = 0                    # cuadros de la nave entrando al nivel
        self.ultimo_disparo_jefe = 0
        self.copiloto = Copiloto(self.juego.eventos)   # ZERO escucha los eventos

        dibujos.dibujar_fondo(self, 1)
        self.estrellas = dibujos.crear_estrellas(self, 70, ANCHO, ALTO)
        self.__suscribir_eventos()
        self.bind("<KeyPress>", self.tecla_presionada)
        self.bind("<KeyRelease>", self.tecla_soltada)
        self.focus_set()
        self.sonido.musica("musica_menu")  # música tranquila para la historia
        self.bucle()

    # ------------------------------------------------------------ OBSERVADOR
    def __suscribir_eventos(self):
        eventos = self.juego.eventos
        for nombre, funcion in (("nivel", self.al_empezar_nivel), ("explosion", self.al_explotar),
                                ("impacto", self.al_impactar), ("graze", self.al_rozar),
                                ("poder", self.al_tomar_poder), ("danio", self.al_recibir_danio),
                                ("escudo_roto", self.al_romper_escudo), ("combo", self.al_hacer_combo),
                                ("refuerzos", self.al_llegar_refuerzos), ("hackeo", self.al_hackear),
                                ("bomba", self.al_explotar_bomba), ("portal", self.al_cruzar_portal),
                                ("llamarada", self.al_aparecer_llamarada),
                                ("jefe_aparece", self.al_aparecer_jefe), ("jefe_fase", self.al_cambiar_fase),
                                ("jefe_muerto", self.al_morir_jefe), ("transicion", self.al_despejar_sector),
                                ("victoria", self.al_ganar), ("derrota", self.al_perder),
                                ("disparo", self.al_disparar), ("disparo_jefe", self.al_disparar_jefe),
                                ("tutorial", self.al_pedir_tutorial)):
            eventos.suscribir(nombre, funcion)

    def al_empezar_nivel(self, numero, nombre, subtitulo):
        dibujos.dibujar_fondo(self, numero)
        self.banner = [f"NIVEL {numero} · {nombre}", subtitulo, CIAN, 150]
        self.destello = 10
        self.entrada = 45
        self.sonido.reproducir("nivel")
        self.sonido.musica(f"musica_nivel{numero}" if numero < 5 else "musica_jefe")

    def al_disparar(self):
        self.sonido.disparo()

    def al_disparar_jefe(self):
        if self.cuadro - self.ultimo_disparo_jefe > 14:    # no saturar el oído
            self.ultimo_disparo_jefe = self.cuadro
            self.sonido.disparo_jefe()

    def al_pedir_tutorial(self, clave):
        self.tarjetas.append(clave)

    def al_explotar(self, x, y, color, grande):
        self.chispas(x, y, color, 30 if grande else 12, 6 if grande else 3.5, 45 if grande else 26)
        if grande:
            self.sacudida = max(self.sacudida, 12)
        self.sonido.reproducir("explosion_grande" if grande else "explosion")

    def al_impactar(self, x, y, color):
        self.chispas(x, y, color, 2, 2, 10)

    def al_rozar(self, x, y):
        self.chispas(x, y, "#ffffff", 2, 2.5, 12)

    def al_tomar_poder(self, nombre, color, x, y):
        self.texto(x, y - 20, nombre, color, 14, 60)
        self.chispas(x, y, color, 14, 3, 30)
        self.borde = [10, color]
        self.sonido.reproducir("poder")

    def al_recibir_danio(self, vida, x, y):
        self.sacudida = max(self.sacudida, 12)
        self.borde = [16, ROJO]
        self.chispas(x, y, ROJO, 16, 4, 30)
        self.sonido.reproducir("danio")

    def al_romper_escudo(self, x, y):
        self.chispas(x, y, "#4fc3f7", 20, 4, 30)
        self.sonido.reproducir("escudo")

    def al_hacer_combo(self, combo, multiplicador):
        self.texto(ANCHO / 2, ALTO / 2 - 80, f"COMBO x{multiplicador}", ORO, 20, 45)
        self.sonido.reproducir("combo")

    def al_llegar_refuerzos(self):
        self.texto(ANCHO / 2, ALTO / 2 - 50, "¡REFUERZOS!", VERDE, 20, 60)
        self.sonido.reproducir("refuerzos")

    def al_hackear(self, x, y):
        self.texto(x, y - 26, "¡HACKEADO!", VERDE, 14, 50)
        self.chispas(x, y, VERDE, 20, 3.5, 32)
        self.sonido.reproducir("hackeo")

    def al_explotar_bomba(self):
        self.destello = 10
        self.sacudida = max(self.sacudida, 10)
        self.sonido.reproducir("bomba")

    def al_cruzar_portal(self, x, y, color):
        self.chispas(x, y, color, 20, 4, 30)
        self.borde = [8, color]
        self.sonido.reproducir("portal")

    def al_aparecer_llamarada(self):
        self.sonido.reproducir("llamarada")

    def al_aparecer_jefe(self, nombre):
        self.banner = ["¡ALERTA!", nombre, ROJO, 150]
        self.sonido.reproducir("alerta")
        self.sonido.musica("musica_jefe")

    def al_cambiar_fase(self, nombre, fase, x, y, color):
        self.texto(ANCHO / 2, 150, f"FASE {fase}", color, 24, 60)
        self.chispas(x, y, color, 26, 5, 35)
        self.borde = [14, color]
        self.sacudida = max(self.sacudida, 8)

    def al_morir_jefe(self, x, y, color, nombre):
        for c in (color, "#ffffff", ORO):
            self.chispas(x, y, c, 40, 7, 60)
        self.sacudida = 26
        self.destello = 10
        self.sonido.reproducir("explosion_grande")

    def al_despejar_sector(self, siguiente):
        self.banner = ["SECTOR DESPEJADO", f"Salto al hiperespacio... rumbo a {siguiente}", VERDE, 110]
        self.destello_salto = False
        self.sonido.musica("musica_menu")   # música tranquila durante el viaje
        self.sonido.reproducir("hiperespacio")

    def al_ganar(self):
        self.banner = ["¡MISIÓN CUMPLIDA!", "Cerraste el agujero negro. La galaxia está a salvo.", ORO, 230]
        self.sonido.parar_musica()
        self.sonido.reproducir("victoria")

    def al_perder(self):
        self.banner = ["NAVE DESTRUIDA", "La galaxia necesita otro intento", ROJO, 160]
        self.sonido.parar_musica()
        self.sonido.reproducir("derrota")

    # ------------------------------------------------------------ EFECTOS
    def chispas(self, x, y, color, cantidad, velocidad, vida):
        for _ in range(cantidad):
            if len(self.particulas) >= PantallaJuego.MAX_PARTICULAS:
                return
            angulo = random.uniform(0, 2 * math.pi)
            rapidez = random.uniform(0.3, 1) * velocidad
            v = random.randint(vida // 2, vida)
            self.particulas.append([x, y, math.cos(angulo) * rapidez, math.sin(angulo) * rapidez, v, v, color])

    def texto(self, x, y, texto, color, tamano, vida):
        self.textos.append([x, y, texto, color, tamano, vida, vida])

    # ------------------------------------------------------------ TECLADO
    def tecla_presionada(self, evento):
        tecla = evento.keysym.lower()
        if self.en_intro:
            if tecla in ("space", "return"):
                self.saltar_intro()
            return
        if self.tarjeta is not None:
            if tecla in ("space", "return") and self.tarjeta_cuadro > 25:
                self.tarjeta = None
            return
        if tecla in ("escape", "p"):
            self.pausado = not self.pausado
        elif tecla == "m":
            activo = self.sonido.alternar()
            self.texto(ANCHO / 2, ALTO - 60, "SONIDO " + ("ON" if activo else "OFF"), GRIS, 12, 50)
        elif tecla == "n":
            self.juego.saltar_nivel()
        else:
            self.teclas.add(tecla)

    def tecla_soltada(self, evento):
        self.teclas.discard(evento.keysym.lower())

    def leer_teclas(self):
        t = self.teclas
        return {"izquierda": "left" in t or "a" in t, "derecha": "right" in t or "d" in t,
                "arriba": "up" in t or "w" in t, "abajo": "down" in t or "s" in t,
                "disparo": "space" in t, "hackeo": "h" in t}

    def saltar_intro(self):
        largo_total = sum(len(l) for l in HISTORIA)
        if self.intro_cuadro < largo_total + 30:
            self.intro_cuadro = largo_total + 30    # primero muestra todo el texto
        else:
            self.en_intro = False
            self.juego.iniciar()            # empieza el nivel 1

    # ------------------------------------------------------------ BUCLE
    def bucle(self):
        inicio = time.perf_counter()
        self.cuadro += 1
        if self.en_intro:
            self.intro_cuadro += 1
            dibujos.mover_estrellas(self, self.estrellas, ALTO)
        elif self.tarjeta is None and self.tarjetas:
            self.tarjeta = self.tarjetas.pop(0)
            self.tarjeta_cuadro = 0
            self.teclas.clear()
            self.sonido.reproducir("tarjeta")
        elif self.tarjeta is not None:
            self.tarjeta_cuadro += 1
        elif not self.pausado:
            self.juego.avanzar(self.leer_teclas())
            self.animar()
        self.dibujar()
        if self.juego.terminado:
            self.terminar()
            return
        # after() programa el siguiente cuadro SIN congelar la ventana.
        # Se descuenta lo que tardó este cuadro para ir a ~60 cuadros por segundo.
        gastado = int((time.perf_counter() - inicio) * 1000)
        self.after(max(1, 16 - gastado), self.bucle)

    def animar(self):
        progreso = self.juego.progreso_transicion
        objetivo = 1.0 if 0.1 < progreso < 0.85 else 0.0
        self.warp += (objetivo - self.warp) * 0.05
        if progreso > 0.86 and not self.destello_salto:
            self.destello_salto = True     # destello del salto al hiperespacio
            self.destello = 10
        self.entrada = max(0, self.entrada - 1)
        self.copiloto.actualizar()
        dibujos.mover_estrellas(self, self.estrellas, ALTO, self.warp)
        self.move("planeta", 0, 0.08 + self.warp * 6)     # los planetas se alejan despacio
        for p in self.particulas:
            p[0] += p[2]
            p[1] += p[3]
            p[2] *= 0.95
            p[3] *= 0.95
            p[4] -= 1
        self.particulas = [p for p in self.particulas if p[4] > 0]
        for t in self.textos:
            t[1] -= 0.6
            t[5] -= 1
        self.textos = [t for t in self.textos if t[5] > 0]
        if self.banner:
            self.banner[3] -= 1
            if self.banner[3] <= 0:
                self.banner = None
        self.sacudida = max(0, self.sacudida - 1)
        self.borde[0] = max(0, self.borde[0] - 1)
        self.destello = max(0, self.destello - 1)

    # ------------------------------------------------------------ DIBUJO
    def dibujar(self):
        self.delete(DIN)
        if self.en_intro:
            self.dibujar_intro()
            return
        j = self.juego
        if j.agujero:
            dibujos.agujero(self, j.agujero, self.cuadro)
        for p in j.portales:
            dibujos.portal(self, p, self.cuadro)
        for l in j.llamaradas:
            dibujos.llamarada(self, l, self.cuadro, ALTO)
        for c in j.capsulas:
            dibujos.capsula(self, c, self.cuadro)
        for e in j.enemigos:
            if e is j.jefe:
                dibujos.jefe(self, e, self.cuadro)
            else:
                dibujos.enemigo(self, e, self.cuadro)
        for a in j.aliados:
            dibujos.nave(self, a.x, a.y, "aliado", self.cuadro)
        self.dibujar_hackeo()
        self.dibujar_nave()
        for b in j.balas:
            dibujos.bala(self, b)
        for x, y, _, _, vida, vida_max, color in self.particulas:
            c = mezclar(FONDO, color, 0.3 + 0.7 * vida / vida_max)
            self.create_rectangle(x - 1.5, y - 1.5, x + 1.5, y + 1.5, fill=c, outline="", tags=DIN)
        for x, y, texto, color, tam, vida, vida_max in self.textos:
            c = mezclar(FONDO, color, min(1.0, vida / (vida_max * 0.5)))
            self.create_text(x, y, text=texto, fill=c, font=("Consolas", tam, "bold"), tags=DIN)
        self.dibujar_hud()
        self.dibujar_copiloto()
        self.dibujar_banner()
        self.dibujar_efectos_pantalla()
        if self.sacudida:
            fuerza = self.sacudida / 2
            self.move(DIN, random.uniform(-fuerza, fuerza), random.uniform(-fuerza, fuerza))
        if self.tarjeta is not None:
            self.dibujar_tarjeta()

    def dibujar_intro(self):
        self.create_rectangle(0, ALTO - 300, ANCHO, ALTO, fill=mezclar(FONDO, "#000000", 0.5),
                              outline="", tags=DIN)
        letras = self.intro_cuadro
        y = ALTO - 260
        for linea in HISTORIA:
            visible = linea[:max(0, letras)]
            letras -= len(linea) + 12       # pausa entre líneas
            if visible:
                color = ORO if "SECTOR ZERO" in linea else BLANCO
                self.create_text(ANCHO / 2, y, text=visible, fill=color, font=("Consolas", 13, "bold"),
                                 width=ANCHO - 60, tags=DIN)
            y += 40
        if (self.cuadro // 25) % 2:
            self.create_text(ANCHO / 2, ALTO - 30, text="ESPACIO para continuar", fill=GRIS,
                             font=("Consolas", 10), tags=DIN)

    def dibujar_tarjeta(self):
        titulo, linea1, linea2, color, nombre_imagen = TARJETAS[self.tarjeta]
        entrada = min(1.0, self.tarjeta_cuadro / 10)
        alto = 190
        y0 = ALTO / 2 - alto / 2 + (1 - entrada) * 40
        self.create_rectangle(40, y0, ANCHO - 40, y0 + alto, fill=mezclar(FONDO, "#141b3a", 0.95),
                              outline=color, width=3, tags=DIN)
        self.create_text(ANCHO / 2, y0 + 22, text="NUEVO", fill=GRIS, font=("Consolas", 9, "bold"), tags=DIN)
        self.create_text(ANCHO / 2, y0 + 50, text=titulo, fill=color, font=("Consolas", 22, "bold"), tags=DIN)
        if nombre_imagen:
            dibujos.imagen(self, ANCHO / 2, y0 + 92, nombre_imagen)
        texto_y = y0 + (122 if nombre_imagen else 98)
        self.create_text(ANCHO / 2, texto_y, text=linea1, fill=BLANCO, font=("Consolas", 11),
                         width=ANCHO - 120, tags=DIN)
        self.create_text(ANCHO / 2, texto_y + 24, text=linea2, fill=GRIS, font=("Consolas", 10),
                         width=ANCHO - 120, tags=DIN)
        if self.tarjeta_cuadro > 25 and (self.cuadro // 20) % 2:
            self.create_text(ANCHO / 2, y0 + alto - 14, text="ENTER o ESPACIO para continuar",
                             fill=color, font=("Consolas", 9, "bold"), tags=DIN)

    def dibujar_copiloto(self):
        mensaje = self.copiloto.mensaje
        if not mensaje:
            return
        y = 92                              # arriba, para no tapar la nave
        self.create_rectangle(10, y - 20, 480, y + 20, fill=mezclar(FONDO, "#0b2433", 0.92),
                              outline=CIAN, tags=DIN)
        self.create_oval(18, y - 14, 46, y + 14, fill="#0b3b4f", outline=CIAN, width=2, tags=DIN)
        ojo = CIAN if (self.cuadro // 15) % 8 else "#0b3b4f"          # parpadea
        self.create_oval(27, y - 5, 37, y + 5, fill=ojo, outline="", tags=DIN)
        self.create_text(56, y - 9, text="ZERO · IA COPILOTO", anchor="w", fill=CIAN,
                         font=("Consolas", 8, "bold"), tags=DIN)
        self.create_text(56, y + 8, text=mensaje[:self.copiloto.letras_visibles], anchor="w", fill=BLANCO,
                         font=("Consolas", 9), tags=DIN)

    def dibujar_nave(self):
        n = self.juego.nave
        if n.vida == 0:
            return
        if n.invulnerable and (self.cuadro // 4) % 2:
            return                          # parpadea cuando es invulnerable
        for x, y in n.posiciones_drones(self.cuadro):
            dibujos.brillo(self, x, y, 5, "#b388ff", capas=2)
            self.create_oval(x - 5, y - 5, x + 5, y + 5, fill="#d1b3ff", outline="#ffffff", tags=DIN)
        # SALTO AL HIPERESPACIO: la nave sale disparada hacia arriba y,
        # en el nivel nuevo, entra desde abajo.
        progreso = self.juego.progreso_transicion
        dy = (self.entrada / 45) ** 2 * 260
        if progreso > 0.5:
            dy -= ((progreso - 0.5) / 0.35) ** 2 * 760
            for k in range(1, 5):           # estela del motor
                dibujos.imagen(self, n.x, n.y + dy + 30 + k * 22, f"naves/llama{k % 2}")
        dibujos.nave(self, n.x, n.y + dy, n.stats.imagen, self.cuadro)
        if n.escudo:
            r = 34 + 2 * math.sin(self.cuadro / 5)
            self.create_oval(n.x - r, n.y - r, n.x + r, n.y + r, outline="#4fc3f7", width=3, tags=DIN)
        self.create_oval(n.x - 3, n.y - 3, n.x + 3, n.y + 3, fill="#ffffff", outline=ROJO, tags=DIN)

    def dibujar_hackeo(self):
        j = self.juego
        objetivo = j.hackeo_objetivo
        if objetivo is None:
            return
        self.create_line(j.nave.x, j.nave.y, objetivo.x, objetivo.y, fill=VERDE, dash=(3, 5), tags=DIN)
        r = objetivo.radio + 12
        self.create_arc(objetivo.x - r, objetivo.y - r, objetivo.x + r, objetivo.y + r, start=90,
                        extent=-359.9 * j.hackeo_progreso, style="arc", outline=VERDE, width=4, tags=DIN)

    def dibujar_hud(self):
        j = self.juego
        self.create_rectangle(0, 0, ANCHO, 34, fill=mezclar(FONDO, "#141b3a", 0.85), outline="", tags=DIN)
        self.create_text(12, 17, text=f"{j.puntaje:07d}", anchor="w", fill=BLANCO,
                         font=("Consolas", 15, "bold"), tags=DIN)
        self.create_text(ANCHO / 2, 17, text=f"{j.nivel}/5 · {j.info_nivel['nombre']}", fill=CIAN,
                         font=("Consolas", 11, "bold"), tags=DIN)
        for i in range(j.nave.stats.vida_max):     # vidas como rombos
            x = ANCHO - 16 - i * 17
            lleno = i < j.nave.vida
            self.create_polygon(x, 9, x + 6, 17, x, 25, x - 6, 17, fill=ROJO if lleno else "",
                                outline=ROJO if lleno else GRIS, tags=DIN)
        if j.combo >= 5:
            self.create_text(ANCHO - 12, 56, text=f"x{j.multiplicador}", anchor="e", fill=ORO,
                             font=("Consolas", 20, "bold"), tags=DIN)
            self.create_rectangle(ANCHO - 82, 72, ANCHO - 82 + 70 * j.tiempo_combo, 75,
                                  fill=ORO, outline="", tags=DIN)
        estados = []
        if j.nave.tiempo_triple:
            estados.append(("TRIPLE", j.nave.tiempo_triple / 480, ORO))
        if j.tiempo_lento:
            estados.append(("LENTA", j.tiempo_lento / 180, "#82b1ff"))
        if j.nave.escudo:
            estados.append(("ESCUDO", 1, "#4fc3f7"))
        for i, (nombre, fraccion, color) in enumerate(estados):
            x = 12 + i * 100
            self.create_text(x, ALTO - 26, text=nombre, anchor="w", fill=color, font=("Consolas", 9, "bold"), tags=DIN)
            self.create_rectangle(x, ALTO - 16, x + 85 * fraccion, ALTO - 12, fill=color, outline="", tags=DIN)
        if j.jefe and not j.jefe.entrando:
            jefe = j.jefe
            self.create_text(ANCHO / 2, 46, text=f"{jefe.NOMBRE} · FASE {jefe.fase.NUMERO + 1}",
                             fill=jefe.color, font=("Consolas", 10, "bold"), tags=DIN)
            self.create_rectangle(110, 56, ANCHO - 110, 63, outline=GRIS, tags=DIN)
            self.create_rectangle(111, 57, 111 + (ANCHO - 222) * max(jefe.vida, 0) / jefe.VIDA, 62,
                                  fill=jefe.color, outline="", tags=DIN)
        if self.pausado:
            self.create_rectangle(120, ALTO / 2 - 60, ANCHO - 120, ALTO / 2 + 60,
                                  fill=mezclar(FONDO, "#141b3a", 0.95), outline=CIAN, width=2, tags=DIN)
            self.create_text(ANCHO / 2, ALTO / 2 - 18, text="PAUSA", fill=CIAN, font=("Consolas", 26, "bold"), tags=DIN)
            self.create_text(ANCHO / 2, ALTO / 2 + 22, text="ESC para seguir · N saltar nivel (demo)",
                             fill=GRIS, font=("Consolas", 10), tags=DIN)

    def dibujar_banner(self):
        if not self.banner:
            return
        titulo, subtitulo, color, vida = self.banner
        visible = min(1.0, vida / 30)
        y = ALTO / 2 - 40
        c_titulo = mezclar(FONDO, color, visible)
        if titulo.startswith("¡ALERTA") and (vida // 10) % 2 == 0:
            c_titulo = mezclar(FONDO, "#ffffff", visible)
        self.create_text(ANCHO / 2 + 3, y + 3, text=titulo, fill=mezclar(FONDO, color, visible * 0.35),
                         font=("Consolas", 28, "bold"), tags=DIN)
        self.create_text(ANCHO / 2, y, text=titulo, fill=c_titulo, font=("Consolas", 28, "bold"), tags=DIN)
        self.create_text(ANCHO / 2, y + 38, text=subtitulo, fill=mezclar(FONDO, BLANCO, visible * 0.9),
                         font=("Consolas", 12), width=ANCHO - 60, tags=DIN)

    def dibujar_efectos_pantalla(self):
        if self.juego.tiempo_lento:
            self.create_rectangle(3, 3, ANCHO - 3, ALTO - 3, outline="#82b1ff", width=4, tags=DIN)
        if self.borde[0]:
            self.create_rectangle(0, 0, ANCHO, ALTO, outline=self.borde[1], width=self.borde[0], tags=DIN)
        if self.destello > 6:
            self.create_rectangle(0, 0, ANCHO, ALTO, fill=mezclar(FONDO, "#ffffff", (self.destello - 6) / 4),
                                  outline="", tags=DIN)

    def terminar(self):
        j = self.juego
        self.al_terminar({"nombre": self.nombre, "puntos": j.puntaje, "nave": self.stats.nombre,
                          "nivel": j.nivel, "victoria": j.estado == "victoria",
                          "grazes": j.grazes, "mejor_combo": j.mejor_combo})
