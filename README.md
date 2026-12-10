# Sector-Zero
Es un juego arcade de una nave espacial
```mermaid
classDiagram
    class Usuario {
        +String nombre
        +String email
        +iniciarSesion() bool
    }
    class Pedido {
        +int id
        +Date fecha
        +calcularTotal() float
    }
    Usuario "1" --> "*" Pedido : realiza
```
