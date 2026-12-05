# Evidencia técnica de las pruebas de esta versión

La validación automatizada se efectuó sobre una copia temporal de la base de demostración.

- Login válido y denegación de API sin token.
- Restricción de creación de productos y resolución de conteos a usuarios no administradores (403).
- Existencias iniciales: A=2858; 1B=8785; 2B=4639; total=16282.
- Reservas ficticias: 460 sacos; disponibles 15822.
- 35 posiciones de inventario (incluidos ceros); presentación Gallito 24,5 kg.
- Salida que supera disponibilidad: HTTP 409, sin descontar inventario.
- Nueva reserva y entrega parcial: cantidades consistentes.
- Conteo con diferencia, ajuste autorizado y segundo ajuste rechazado (409).
- Consultas autenticadas de historial, conteos, panel y endpoints de salud.

La interfaz JavaScript superó la comprobación sintáctica. La prueba visual automatizada del navegador no pudo completarse en el entorno de ejecución porque el navegador bloqueó las navegaciones; debe verificarse visualmente en Windows después de instalar, antes de tomar capturas para el Word.
