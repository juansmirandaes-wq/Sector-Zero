# interfaz/ventanas.py  -  Responsable: Karen
# Las ventanas del juego: menú, nombre del piloto, selector de nave,
# puntajes y resultado final.
# Aplica clase 11 (Toplevel, ventanas modales, datos de ida y callback de vuelta)
# y clase 12 (UI/UX: estilos consistentes, jerarquía visual, prevenir errores,
# retroalimentación).
import math
import random
import tkinter as tk
from tkinter import ttk, messagebox

from juego.logica import ANCHO, ALTO
from juego.sistemas import NAVES, GestorPuntajes
from interfaz import dibujos
from interfaz.dibujos import mezclar, FONDO
from interfaz.pantalla import PantallaJuego
from interfaz.sonido import GestorSonido
from interfaz.recursos import Recursos

PANEL = "#0d1226"
CIAN = "#38e8ff"
MAGENTA = "#ff3fd8"
BLANCO = "#e8f1ff"
GRIS = "#7f8db0"
ROJO = "#ff3b5c"


def preparar_estilos(raiz):
    # CONSISTENCIA: los estilos se definen UNA vez y se usan en todas las ventanas.
    estilo = ttk.Style(raiz)
    estilo.theme_use("clam")
    estilo.configure("TFrame", background=PANEL)
    estilo.configure("TLabel", background=PANEL, foreground=BLANCO, font=("Consolas", 11))
    estilo.configure("Titulo.TLabel", foreground=CIAN, font=("Consolas", 18, "bold"))
    estilo.configure("Ayuda.TLabel", foreground=GRIS, font=("Consolas", 9))
    estilo.configure("Error.TLabel", foreground=ROJO, font=("Consolas", 9))
    estilo.configure("TButton", background="#14204a", foreground=BLANCO,
                     font=("Consolas", 12, "bold"), padding=8, borderwidth=0)
    estilo.map("TButton", background=[("active", CIAN), ("disabled", "#1a2038")],
               foreground=[("active", FONDO), ("disabled", "#4a5578")])
    estilo.configure("Primario.TButton", background=MAGENTA, foreground=FONDO)
    estilo.map("Primario.TButton", background=[("active", CIAN), ("disabled", "#3a2040")])
    estilo.configure("TEntry", fieldbackground=FONDO, foreground=BLANCO, insertcolor=CIAN)
    estilo.configure("Treeview", background=FONDO, fieldbackground=FONDO,
                     foreground=BLANCO, font=("Consolas", 10), rowheight=24)
    estilo.configure("Treeview.Heading", background="#14204a", foreground=CIAN,
                     font=("Consolas", 10, "bold"))


def centrar(ventana, padre):
    ventana.update_idletasks()
    x = padre.winfo_rootx() + (padre.winfo_width() - ventana.winfo_reqwidth()) // 2
    y = padre.winfo_rooty() + (padre.winfo_height() - ventana.winfo_reqheight()) // 3
    ventana.geometry(f"+{max(x, 0)}+{max(y, 0)}")


class DialogoModal(tk.Toplevel):
    # Base de todas las ventanas secundarias MODALES (DRY: se escribe una vez).
    def __init__(self, padre, titulo):
        super().__init__(padre)
        self.title(titulo)
        self.configure(bg=PANEL)
        self.resizable(False, False)
        self.marco = ttk.Frame(self, padding=22)
        self.marco.pack()

    def mostrar(self, padre):
        centrar(self, padre)
        self.transient(padre)               # queda encima de la principal
        self.grab_set()                     # MODAL: la principal no responde


class DialogoNombre(DialogoModal):
    def __init__(self, padre, al_aceptar, nombre_previo=""):
        super().__init__(padre, "Piloto")
        self.al_aceptar = al_aceptar        # CALLBACK: a quién avisar
        self.nombre = tk.StringVar(value=nombre_previo)

        ttk.Label(self.marco, text="IDENTIFÍQUESE, PILOTO", style="Titulo.TLabel").pack(pady=(0, 10))
        entrada = ttk.Entry(self.marco, textvariable=self.nombre, font=("Consolas", 14), width=16)
        entrada.pack(pady=4)
        self.ayuda = ttk.Label(self.marco, text="Entre 1 y 12 caracteres", style="Ayuda.TLabel")
        self.ayuda.pack()
        self.boton = ttk.Button(self.marco, text="CONTINUAR", style="Primario.TButton", command=self.aceptar)
        self.boton.pack(pady=(10, 0), fill="x")
        self.nombre.trace_add("write", lambda *a: self.validar_en_vivo())
        self.bind("<Return>", lambda evento: self.aceptar())
        self.bind("<Escape>", lambda evento: self.destroy())
        self.validar_en_vivo()
        self.mostrar(padre)
        entrada.focus_set()

    def validar_en_vivo(self):
        # PREVENIR ERRORES: el botón se apaga si el nombre no sirve.
        texto = self.nombre.get().strip()
        valido = 0 < len(texto) <= 12
        self.boton.config(state="normal" if valido else "disabled")
        if len(texto) > 12:
            self.ayuda.config(text="Máximo 12 caracteres", style="Error.TLabel")
        else:
            self.ayuda.config(text="Entre 1 y 12 caracteres", style="Ayuda.TLabel")

    def aceptar(self):
        nombre = self.nombre.get().strip()
        if not 0 < len(nombre) <= 12:
            return
        self.destroy()                      # primero se cierra (suelta el teclado)...
        self.al_aceptar(nombre)             # ...y luego avisa a la principal


class SelectorNave(DialogoModal):
    # Muestra las 3 naves (data class) y devuelve la elegida por callback.
    ANCHO_TARJETA = 180

    def __init__(self, padre, al_elegir):
        super().__init__(padre, "Hangar")
        self.al_elegir = al_elegir
        self.indice = 0
        ttk.Label(self.marco, text="ELIGE TU NAVE", style="Titulo.TLabel").pack(pady=(0, 8))
        self.lienzo = tk.Canvas(self.marco, width=self.ANCHO_TARJETA * 3 + 20, height=300,
                                bg=FONDO, highlightthickness=0)
        self.lienzo.pack()
        ttk.Label(self.marco, text="← → para cambiar · ENTER para despegar", style="Ayuda.TLabel").pack(pady=6)
        ttk.Button(self.marco, text="DESPEGAR", style="Primario.TButton", command=self.aceptar).pack(fill="x")
        self.bind("<Left>", lambda e: self.cambiar(-1))
        self.bind("<Right>", lambda e: self.cambiar(1))
        self.bind("<Return>", lambda e: self.aceptar())
        self.dibujar()
        self.mostrar(padre)
        self.focus_set()

    def cambiar(self, paso):
        self.indice = (self.indice + paso) % len(NAVES)
        self.dibujar()

    def elegir_con_clic(self, indice):
        self.indice = indice
        self.dibujar()

    def dibujar(self):
        c = self.lienzo
        c.delete("all")
        for i, nave in enumerate(NAVES):
            x0 = 10 + i * self.ANCHO_TARJETA
            elegida = i == self.indice
            etiqueta = f"tarjeta{i}"
            c.create_rectangle(x0 + 4, 6, x0 + self.ANCHO_TARJETA - 4, 294,
                               fill=mezclar(FONDO, nave.color, 0.15 if elegida else 0.05),
                               outline=nave.color if elegida else "#2a3352", width=3 if elegida else 1,
                               tags=etiqueta)
            centro = x0 + self.ANCHO_TARJETA / 2
            c.create_image(centro, 66, image=Recursos().imagen(f"naves/{nave.imagen}"), tags=etiqueta)
            c.create_text(centro, 128, text=nave.nombre, fill=nave.color if elegida else BLANCO,
                          font=("Consolas", 14, "bold"), tags=etiqueta)
            c.create_text(centro, 152, text=nave.descripcion, fill=GRIS, width=150,
                          font=("Consolas", 8), justify="center", tags=etiqueta)
            barras = (("VIDA", nave.vida_max / 6), ("VELOCIDAD", nave.velocidad / 8),
                      ("DISPARO", (15 - nave.cadencia) / 10), ("ROCE", nave.radio_graze / 42))
            for k, (texto, valor) in enumerate(barras):
                y = 186 + k * 26
                c.create_text(x0 + 16, y, text=texto, anchor="w", fill=GRIS, font=("Consolas", 8), tags=etiqueta)
                c.create_rectangle(x0 + 16, y + 8, x0 + 164, y + 14, fill="#151b33", outline="", tags=etiqueta)
                c.create_rectangle(x0 + 16, y + 8, x0 + 16 + 148 * valor, y + 14,
                                   fill=nave.color, outline="", tags=etiqueta)
            c.tag_bind(etiqueta, "<Button-1>", lambda e, k=i: self.elegir_con_clic(k))

    def aceptar(self):
        nave = NAVES[self.indice]
        self.destroy()
        self.al_elegir(nave)


class DialogoPuntajes(DialogoModal):
    def __init__(self, padre, puntajes, titulo="MEJORES PILOTOS"):
        super().__init__(padre, "Puntajes")
        ttk.Label(self.marco, text=titulo, style="Titulo.TLabel").pack(pady=(0, 10))
        self.agregar_encabezado()
        tabla = ttk.Treeview(self.marco, columns=("pos", "piloto", "nave", "nivel", "puntos"),
                             show="headings", height=8)
        for columna, texto, ancho in (("pos", "#", 36), ("piloto", "PILOTO", 120), ("nave", "NAVE", 90),
                                      ("nivel", "NIVEL", 60), ("puntos", "PUNTOS", 90)):
            tabla.heading(columna, text=texto)
            tabla.column(columna, width=ancho, anchor="center")
        for i, fila in enumerate(puntajes, start=1):
            tabla.insert("", "end", values=(i, fila["nombre"], fila["nave"], fila["nivel"], fila["puntos"]))
        tabla.pack()
        if not puntajes:
            ttk.Label(self.marco, text="Aún no hay partidas.", style="Ayuda.TLabel").pack(pady=6)
        self.botones = ttk.Frame(self.marco)
        self.botones.pack(pady=(12, 0), fill="x")
        self.agregar_botones()
        self.mostrar(padre)

    def agregar_encabezado(self):           # GANCHO: la hija lo sobrescribe
        pass

    def agregar_botones(self):
        ttk.Button(self.botones, text="CERRAR", command=self.destroy).pack(fill="x")


class DialogoFinal(DialogoPuntajes):
    # HERENCIA: es la tabla de puntajes, pero con el resultado de la partida.
    def __init__(self, padre, resultado, puntajes, al_elegir):
        self.resultado = resultado
        self.al_elegir = al_elegir          # CALLBACK: "otra" o "menu"
        titulo = "¡MISIÓN CUMPLIDA!" if resultado["victoria"] else "NAVE DESTRUIDA"
        super().__init__(padre, puntajes, titulo=titulo)
        self.protocol("WM_DELETE_WINDOW", lambda: self.elegir("menu"))

    def agregar_encabezado(self):           # SOBRESCRITURA
        r = self.resultado
        ttk.Label(self.marco, text=f"{r['nombre']} · {r['puntos']} puntos",
                  foreground=MAGENTA, font=("Consolas", 14, "bold")).pack()
        ttk.Label(self.marco, text=f"Nivel {r['nivel']} · Graze {r['grazes']} · Mejor combo {r['mejor_combo']}",
                  style="Ayuda.TLabel").pack(pady=(2, 10))

    def agregar_botones(self):              # SOBRESCRITURA
        ttk.Button(self.botones, text="JUGAR OTRA VEZ", style="Primario.TButton",
                   command=lambda: self.elegir("otra")).pack(fill="x", pady=(0, 6))
        ttk.Button(self.botones, text="MENÚ", command=lambda: self.elegir("menu")).pack(fill="x")

    def elegir(self, opcion):
        self.destroy()
        self.al_elegir(opcion)


class VentanaPrincipal(tk.Tk):
    # La ventana raíz: una sola por programa. Las demás son Toplevel.
    def __init__(self):
        super().__init__()
        self.title("SECTOR ZERO")
        self.configure(bg=FONDO)
        self.resizable(False, False)
        preparar_estilos(self)
        self.sonido = GestorSonido()
        self.ultimo_piloto = ""
        self.ultima_nave = NAVES[0]
        self.animacion = None
        self.protocol("WM_DELETE_WINDOW", self.cerrar)
        self.mostrar_menu()

    def limpiar(self):
        if self.animacion is not None:
            self.after_cancel(self.animacion)
            self.animacion = None
        for widget in self.winfo_children():
            widget.destroy()

    # ------------------------------------------------------------ MENÚ ANIMADO
    def mostrar_menu(self):
        self.limpiar()
        self.lienzo = tk.Canvas(self, width=ANCHO, height=ALTO, bg=FONDO, highlightthickness=0)
        self.lienzo.pack()
        recursos = Recursos()
        self.lienzo.create_image(0, 0, image=recursos.imagen("fondos/nivel3"), anchor="nw")
        self.saturno = self.lienzo.create_image(490, 600, image=recursos.imagen("planetas/saturno"))
        self.luna = self.lienzo.create_image(95, 600, image=recursos.imagen("planetas/luna"))
        self.fugaces = []                   # estrellas fugaces: [x, y, vida]
        self.visitantes = []                # naves que cruzan: [imagen, x, y, vx, vy, edad]
        self.estrellas = dibujos.crear_estrellas(self.lienzo, 110, ANCHO, ALTO)
        self.sombra_titulo = self.lienzo.create_text(ANCHO / 2 + 3, 153, text="SECTOR ZERO", fill=MAGENTA,
                                                     font=("Consolas", 50, "bold"))
        self.titulo = self.lienzo.create_text(ANCHO / 2, 150, text="SECTOR ZERO", fill=CIAN,
                                              font=("Consolas", 50, "bold"))
        self.lienzo.create_text(ANCHO / 2, 205, text="5 MUNDOS · 5 JEFES · 1 PILOTO", fill=BLANCO,
                                font=("Consolas", 12, "bold"))
        self.lienzo.create_text(ANCHO / 2, 228, text="POO II · UNITRÓPICO", fill=GRIS, font=("Consolas", 10))
        texto_sonido = "SONIDO: ON" if self.sonido.activo else "SONIDO: OFF"
        self.boton_sonido = ttk.Button(self.lienzo, text=texto_sonido, command=self.alternar_sonido, width=18)
        for i, (texto, accion, boton) in enumerate((
                ("JUGAR", self.jugar, None), ("PUNTAJES", self.ver_puntajes, None),
                (texto_sonido, self.alternar_sonido, self.boton_sonido), ("SALIR", self.salir, None))):
            if boton is None:
                boton = ttk.Button(self.lienzo, text=texto, command=accion, width=18,
                                   style="Primario.TButton" if i == 0 else "TButton")
            self.lienzo.create_window(ANCHO / 2, 300 + i * 56, window=boton, tags="boton")
        if not self.sonido.disponible:
            self.boton_sonido.config(state="disabled", text="SIN SONIDO")
        ayuda = "FLECHAS mover  ·  ESPACIO disparar  ·  ESC pausa"
        self.lienzo.create_text(ANCHO / 2, 520, text=ayuda, fill=GRIS, font=("Consolas", 9),
                                justify="center")
        self.cuadro = 0
        self.sonido.musica("musica_menu")
        self.animar_menu()

    def animar_menu(self):
        # MENÚ VIVO: el mismo truco del juego, un bucle con after().
        self.cuadro += 1
        c = self.lienzo
        dibujos.mover_estrellas(c, self.estrellas, ALTO)
        brillo = 0.5 + 0.5 * math.sin(self.cuadro / 12)
        c.itemconfig(self.titulo, fill=mezclar(CIAN, "#ffffff", brillo * 0.6))
        c.itemconfig(self.sombra_titulo, fill=mezclar(MAGENTA, "#7c4dff", brillo))
        c.coords(self.saturno, 490, 600 + 6 * math.sin(self.cuadro / 40))     # flotan despacio
        c.coords(self.luna, 95 + 4 * math.sin(self.cuadro / 55), 600)
        c.delete("animado")
        self.animar_fugaces()
        self.animar_visitantes()
        c.tag_raise("boton")                # los botones siempre encima
        self.animacion = self.after(33, self.animar_menu)

    def animar_fugaces(self):
        if random.random() < 0.02:          # de vez en cuando nace una estrella fugaz
            self.fugaces.append([random.randint(100, ANCHO + 100), random.randint(-20, 250), 30])
        for f in self.fugaces:
            f[0] -= 9
            f[1] += 5
            f[2] -= 1
            color = mezclar(FONDO, "#ffffff", f[2] / 30)
            self.lienzo.create_line(f[0], f[1], f[0] + 45, f[1] - 25, fill=color, width=2, tags="animado")
        self.fugaces = [f for f in self.fugaces if f[2] > 0]

    def animar_visitantes(self):
        if self.cuadro % 180 == 60:         # cada 6 segundos pasa alguien
            if random.random() < 0.5:       # una nave amiga sube...
                nave = random.choice(NAVES)
                self.visitantes.append([f"naves/{nave.imagen}", random.randint(80, ANCHO - 80), ALTO + 40, 0, -4, 0])
            else:                           # ...o una formación enemiga baja
                x = random.randint(120, ANCHO - 120)
                for i in range(-1, 2):
                    tipo = random.choice(("basico", "zigzag", "cazador"))
                    self.visitantes.append([f"enemigos/{tipo}", x + i * 45, -40 - abs(i) * 30, 0, 3, 0])
        recursos = Recursos()
        for v in self.visitantes:
            v[5] += 1
            v[1] += math.sin(v[5] / 20) * 1.5
            v[2] += v[4]
            self.lienzo.create_image(v[1], v[2], image=recursos.imagen(v[0]), tags="animado")
        self.visitantes = [v for v in self.visitantes if -80 < v[2] < ALTO + 80]

    def alternar_sonido(self):
        activo = self.sonido.alternar()
        self.boton_sonido.config(text="SONIDO: ON" if activo else "SONIDO: OFF")
        self.sonido.reproducir("menu")

    # ------------------------------------------------------------ FLUJO DEL JUEGO
    def jugar(self):
        self.sonido.reproducir("menu")
        DialogoNombre(self, al_aceptar=self.elegir_nave, nombre_previo=self.ultimo_piloto)

    def elegir_nave(self, nombre):          # callback: llega el nombre
        self.ultimo_piloto = nombre
        SelectorNave(self, al_elegir=self.iniciar_partida)

    def iniciar_partida(self, stats):       # callback: llega la nave elegida
        self.ultima_nave = stats
        self.limpiar()
        PantallaJuego(self, self.ultimo_piloto, stats, al_terminar=self.fin_partida).pack()

    def fin_partida(self, resultado):       # callback: llega el resultado
        puntajes = GestorPuntajes.guardar(resultado["nombre"], resultado["puntos"],
                                          resultado["nave"], resultado["nivel"])
        DialogoFinal(self, resultado, puntajes, al_elegir=self.despues_del_final)

    def despues_del_final(self, opcion):
        if opcion == "otra":
            self.iniciar_partida(self.ultima_nave)
        else:
            self.mostrar_menu()

    def ver_puntajes(self):
        DialogoPuntajes(self, GestorPuntajes.cargar())

    def salir(self):
        if messagebox.askyesno("Salir", "¿Desea salir de SECTOR ZERO?", parent=self):
            self.cerrar()

    def cerrar(self):
        self.sonido.cerrar_todo()           # apaga la música y los sonidos antes de cerrar
        self.destroy()
