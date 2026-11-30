# interfaz/recursos.py  -  Responsable: Sebastián
# Carga las imágenes PNG del juego. Es un SINGLETON con carga PEREZOSA:
# cada imagen se lee del disco solo la primera vez que se pide,
# y después se reutiliza la misma (se guarda en un diccionario).
import os
import tkinter as tk

CARPETA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "imagenes")


class Recursos:
    _instancia = None

    def __new__(cls):
        if cls._instancia is None:
            cls._instancia = super().__new__(cls)
            cls._instancia.__imagenes = {}
        return cls._instancia

    def imagen(self, nombre):
        """Ejemplo: Recursos().imagen("naves/halcon")"""
        if nombre not in self.__imagenes:
            ruta = os.path.join(CARPETA, *nombre.split("/")) + ".png"
            self.__imagenes[nombre] = tk.PhotoImage(file=ruta)
        return self.__imagenes[nombre]
