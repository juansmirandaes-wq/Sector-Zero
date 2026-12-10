# Sector-Zero
Es un juego arcade de una nave espacial
Ninguno seleccionado

Ir al contenido
Uso de Correo de Fundación Universitaria Internacional del Trópico Americano Unitrópico con lectores de pantalla


```mermaid
classDiagram
    class Main {
        +main()
    }

    class GestorRecursos {
        +cargar_imagenes()
        +cargar_sonidos()
    }

    class GestorSonido {
        +reproducir_musica(pista)
        +reproducir_efecto(efecto)
    }

    class PantallaJuego {
        +dibujar_escena()
        +actualizar_hud()
    }

    class GestorVentanas {
        +mostrar_menu()
        +mostrar_pausa()
        +mostrar_puntajes()
    }

    class Copiloto {
        +actualizar_asistencia()
    }

    class MotorJuego {
        +estado
        +puntaje
        +nivel
        +iniciar()
        +actualizar()
    }

    class SistemasJuego {
        +gestionar_oleadas()
        +aplicar_poderes()
        +verificar_colisiones()
    }

    class RepositorioPuntajes {
        +ruta_json : str
        +cargar_puntajes()
        +guardar_puntaje(nombre, puntos)
    }

    Main --> MotorJuego : inicia
    Main --> GestorVentanas : abre
    MotorJuego --> SistemasJuego : coordina
    MotorJuego --> RepositorioPuntajes : lee / guarda
    PantallaJuego --> GestorRecursos : usa sprites y fondos
    PantallaJuego --> GestorSonido : dispara sonidos
    GestorVentanas --> PantallaJuego : muestra
    PantallaJuego --> Copiloto : integra apoyo
```
