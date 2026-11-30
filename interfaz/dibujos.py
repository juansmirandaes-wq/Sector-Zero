# interfaz/dibujos.py  -  Responsable: Sebastián
# Funciones que dibujan en el Canvas. Las naves, enemigos, balas, poderes
# y planetas son imágenes PNG (carpeta imagenes/). Los jefes, el agujero
# negro, los portales y las llamaradas se dibujan con figuras del Canvas.
import math
import random

from interfaz.recursos import Recursos

FONDO = "#03040b"
DIN = "dinamico"                            # etiqueta de lo que se redibuja cada cuadro


def mezclar(color1, color2, t):
    """Mezcla dos colores "#rrggbb". t=0 da color1, t=1 da color2."""
    t = max(0.0, min(1.0, t))
    a = [int(color1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(color2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(round(a[k] + (b[k] - a[k]) * t) for k in range(3))


def imagen(lienzo, x, y, nombre, tags=DIN):
    return lienzo.create_image(x, y, image=Recursos().imagen(nombre), tags=tags)


def brillo(lienzo, x, y, r, color, capas=3, extension=0.45, tags=DIN):
    """Halo de luz: varios círculos, del más grande y oscuro al más pequeño."""
    for i in range(capas, 0, -1):
        f = 1 + i * extension
        c = mezclar(FONDO, color, 0.12 + 0.45 * (capas - i + 1) / capas)
        lienzo.create_oval(x - r * f, y - r * f, x + r * f, y + r * f, fill=c, outline="", tags=tags)


def puntos_rotados(x, y, puntos, angulo=0.0, escala=1.0):
    c, s = math.cos(math.radians(angulo)), math.sin(math.radians(angulo))
    plano = []
    for dx, dy in puntos:
        dx, dy = dx * escala, dy * escala
        plano += [x + dx * c - dy * s, y + dx * s + dy * c]
    return plano


def estrella_puntas(puntas, externo, interno):
    pts = []
    for k in range(puntas * 2):
        r = externo if k % 2 == 0 else interno
        a = math.pi * k / puntas
        pts.append((r * math.cos(a), r * math.sin(a)))
    return pts


# ============================================================ FONDOS
PLANETAS = {
    1: [("planetas/luna", 300, 95), ("planetas/tierra", 140, 230)],
    2: [("planetas/fobos", 270, 90), ("planetas/marte", 120, 190)],
    3: [("planetas/saturno", 380, 180)],
    4: [("planetas/sol", 300, -30)],
    5: [],                                  # el agujero negro ya viene en el fondo
}


def dibujar_fondo(lienzo, nivel):
    lienzo.delete("fondo")
    lienzo.create_image(0, 0, image=Recursos().imagen(f"fondos/nivel{nivel}"), anchor="nw", tags="fondo")
    for nombre, x, y in PLANETAS[nivel]:
        imagen(lienzo, x, y, nombre, tags=("fondo", "planeta"))
    lienzo.tag_lower("fondo")               # el fondo queda detrás de todo


def crear_estrellas(lienzo, cantidad, ancho, alto, tags="estrella"):
    estrellas = []
    for _ in range(cantidad):
        vel = random.choice((0.6, 0.6, 1.2, 1.2, 2.4))
        color = mezclar(FONDO, "#dfe8ff", 0.25 + vel * 0.25)
        x, y = random.uniform(0, ancho), random.uniform(0, alto)
        item = lienzo.create_line(x, y, x, y + 1.5, fill=color, width=1 + (vel > 2), tags=tags)
        estrellas.append([item, x, y, vel])
    return estrellas


def mover_estrellas(lienzo, estrellas, alto, warp=0.0):
    for estrella in estrellas:
        item, x, y, vel = estrella
        y += vel * (1 + warp * 14)
        if y > alto:
            y -= alto + 40
        estrella[2] = y
        lienzo.coords(item, x, y, x, y + 1.5 + warp * 45 * vel)


# ============================================================ NAVES Y ENEMIGOS
def nave(lienzo, x, y, nombre_imagen, cuadro):
    imagen(lienzo, x, y + 30, f"naves/llama{(cuadro // 3) % 2}")
    imagen(lienzo, x, y, f"naves/{nombre_imagen}")


def enemigo(lienzo, e, cuadro):
    if e.TIPO == "asteroide":
        grande = "asteroide" if e.RADIO > 20 else "asteroide_chico"
        cuadro_giro = int(e.angulo // 30) % 12
        imagen(lienzo, e.x, e.y, f"enemigos/{grande}_{cuadro_giro:02d}")
        return
    sufijo = "_aliado" if e.bando == "aliado" else ""
    imagen(lienzo, e.x, e.y, f"enemigos/{e.TIPO}{sufijo}")
    if e.bando == "aliado":
        r = e.radio + 8
        lienzo.create_oval(e.x - r, e.y - r, e.x + r, e.y + r, outline="#5dff8f", width=2, dash=(4, 3), tags=DIN)


def jefe(lienzo, j, cuadro):
    color, r = j.color, j.radio
    pulso = 1 + 0.08 * math.sin(cuadro / 6)
    brillo(lienzo, j.x, j.y, r * 0.95 * pulso, color, capas=3, extension=0.35)
    lienzo.create_polygon(puntos_rotados(j.x, j.y, estrella_puntas(j.PUNTAS, 1.3, 0.78), cuadro * 1.2, r),
                          fill=mezclar(FONDO, color, 0.35), outline=color, width=3, tags=DIN)
    lienzo.create_polygon(puntos_rotados(j.x, j.y, estrella_puntas(j.PUNTAS // 2, 0.75, 0.5), -cuadro * 2, r),
                          fill=mezclar(FONDO, color, 0.6), outline="#ffffff", width=1, tags=DIN)
    nucleo = r * 0.26 * pulso
    lienzo.create_oval(j.x - nucleo, j.y - nucleo, j.x + nucleo, j.y + nucleo,
                       fill=mezclar(color, "#ffffff", 0.65), outline="", tags=DIN)
    if j.fase.NUMERO == 2:                  # fase final: anillo de energía
        for k in range(12):
            a = k * math.pi / 6 + cuadro / 15
            px, py = j.x + math.cos(a) * r * 1.6, j.y + math.sin(a) * r * 1.6
            lienzo.create_oval(px - 3, py - 3, px + 3, py + 3, fill=color, outline="", tags=DIN)


# ============================================================ BALAS Y OBJETOS
def bala(lienzo, b):
    tipo = "enemiga" if b.enemiga else "jugador"
    imagen(lienzo, b.x, b.y, f"balas/{tipo}_{b.color[1:]}")


def capsula(lienzo, c, cuadro):
    imagen(lienzo, c.x, c.y + 3 * math.sin(cuadro / 8), f"poderes/{c.poder.IMAGEN}")


def portal(lienzo, p, cuadro):
    brillo(lienzo, p.x, p.y, p.radio * 0.8, p.color, capas=3, extension=0.3)
    lienzo.create_oval(p.x - p.radio * 0.55, p.y - p.radio * 0.55, p.x + p.radio * 0.55, p.y + p.radio * 0.55,
                       fill="#05020f", outline="", tags=DIN)
    for k in range(3):                      # espiral que gira
        r = p.radio * (0.6 + k * 0.25)
        lienzo.create_arc(p.x - r, p.y - r, p.x + r, p.y + r, start=p.giro * (1 + k * 0.4) + k * 120,
                          extent=200, style="arc", outline=mezclar(p.color, "#ffffff", 0.3 * k), width=3, tags=DIN)


def llamarada(lienzo, l, cuadro, alto):
    mitad = l.ANCHO_RAYO / 2
    if l.avisando:
        if (cuadro // 5) % 2:
            lienzo.create_rectangle(l.x - mitad, 0, l.x + mitad, alto, outline="#ff3b30",
                                    width=2, dash=(6, 4), tags=DIN)
            lienzo.create_text(l.x, 90, text="!", fill="#ff3b30", font=("Consolas", 30, "bold"), tags=DIN)
        return
    for f, color in ((1.5, mezclar(FONDO, "#ff6a00", 0.5)), (1.0, "#ff8c1a"), (0.5, "#ffe066"), (0.18, "#ffffff")):
        temblor = random.uniform(-2, 2)
        lienzo.create_rectangle(l.x - mitad * f + temblor, 0, l.x + mitad * f + temblor, alto,
                                fill=color, outline="", tags=DIN)


def agujero(lienzo, a, cuadro):
    # El agujero negro ya está dibujado en la imagen de fondo. Aquí solo se
    # animan chispas de gas que giran en el disco y caen hacia el centro.
    for i in range(24):
        vuelta = (cuadro * 0.004 * (1 + (i % 4) * 0.5) + i / 24) % 1
        angulo = vuelta * 2 * math.pi
        radio = 260 - ((cuadro * 0.6 + i * 37) % 180)       # se van acercando
        px = a.x + math.cos(angulo) * radio
        py = a.y + math.sin(angulo) * radio * 0.11
        if py < a.y and abs(px - a.x) < 62:
            continue                        # detrás del agujero: no se ve
        color = mezclar("#ff7a1a", "#fff3d6", 1 - radio / 260)
        lienzo.create_oval(px - 1.5, py - 1.5, px + 1.5, py + 1.5, fill=color, outline="", tags=DIN)

