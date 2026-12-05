# ROMERO'S — inventarios, reservas, entregas, historial y conciliación

## Qué contiene

Una copia **independiente** para demostración académica. No reemplaza el proyecto anterior.

- Python + FastAPI + SQLite; HTML/CSS/JS, con logo del gallito.
- Login (JWT/Argon2) con administrador y almacenero.
- Panel ordenado con indicadores de físico, reservado, disponible y pedidos pendientes.
- Gráficos por almacén, distribución de stock y principales productos.
- Inventario y filtros, productos, almacenes, ingresos y salidas.
- Reservas y entregas parciales, actualizando saldos.
- Historial de movimientos con usuario y referencia.
- Conteos físicos, diferencias pendientes y aprobación/descartar por administrador.
- Exportación CSV del inventario, endpoints de salud y script de respaldo SQLite.

## Datos incluidos

Los **totales físicos** del corte enviado son:

| Almacén | Sacos |
| --- | ---: |
| Almacén A | 2.858 |
| Almacén 1B | 8.785 |
| Almacén 2B | 4.639 |
| **Total** | **16.282** |

Se cargaron todos los nombres y cantidades de la tabla, **incluidos los productos con cero sacos**. La fecha del corte no fue proporcionada: no debe atribuirse a una fecha específica ni afirmarse que es la existencia en vivo de la empresa.

Los cinco pedidos con referencias `DEMO-RES-00X` son **simulados**, con un total de 460 sacos reservados, por lo que el inventario arranca con 15.822 disponibles.

**Presentaciones:** únicamente `GALLITO 24.5KG` tiene un peso confirmado en la fuente (24,5 kg). Para las demás marcas el campo indica *Sin especificar*. No se asignó un peso de 49/50 kg arbitrariamente.

## Ejecutar en Windows por primera vez

1. Descomprime esta carpeta en una ubicación independiente, por ejemplo `C:\Users\W10\ROMEROS_DEMO_FINAL`.
2. Ejecuta `INSTALAR_WINDOWS.bat` (requiere Python instalado).
3. Abre una terminal desde la carpeta y ejecuta: `.\.venv\Scripts\python.exe crear_admin.py`. Introduce tu nombre de usuario y una contraseña privada de 10 o más caracteres.
4. Ejecuta `INICIAR_WINDOWS.bat`.
5. Abre `http://127.0.0.1:8000/login` y entra con el usuario creado.
6. Mantén abierta la terminal mientras utilizas la página.

Si el puerto 8000 ya está ocupado por la versión anterior, detén el servidor anterior con `Ctrl+C` antes de abrir esta copia.

## Prueba funcional recomendada

1. Confirma los indicadores iniciales: 16.282 físicos, 460 reservados y 15.822 disponibles.
2. Ve a **Reservas** y registra un pedido de 10 sacos de `GALLITO` en `Almacén 1B`.
3. Comprueba que físico sigue en 16.282, reservado pasa a 470 y disponible a 15.812.
4. Ve a **Entregas** y entrega 4 sacos de ese nuevo pedido.
5. Comprueba que físico pasa a 16.278, reservado a 466 y disponible sigue en 15.812.
6. Ve a **Historial** y revisa la salida por entrega.
7. Ve a **Conciliación** y registra un conteo. Si hay diferencia, no modifica el stock hasta aprobar un ajuste con administrador.
8. Opcional: ejecuta `.\.venv\Scripts\python.exe copia_seguridad.py` para generar un respaldo verificado.

Los resultados cambian si realizaste operaciones previamente.

## Volver a una base de demostración limpia

**Nunca borres tu base anterior.** Si deseas restablecer esta copia, haz primero un respaldo de `romeros.db`, y luego usa una nueva extracción del ZIP que trae la base de corte intacta (sin usuarios). Vuelve a ejecutar `crear_admin.py`.

`cargar_demo.py` sirve para generar una base nueva si instalas el código en una carpeta vacía sin `romeros.db`. Se niega a cargar datos sobre una base que ya contiene movimientos o usuarios.

## Control de versiones y despliegue

El ZIP tiene una base de demostración para uso local, pero `.gitignore` excluye `romeros.db`, `.romeros_jwt_secret` y respaldos de Git. **No subas la base de inventario proporcionada por la empresa a un repositorio público sin autorización.** Tampoco subas claves ni hashes de usuarios. Usa variables de entorno para el secreto en el futuro despliegue y un almacenamiento persistente para la base.

Para el proyecto final aún faltará configurar el despliegue real, monitoreo/alertas, tickets de incidentes, programación automatizada de respaldos, prueba documentada de restauración y plan DRP. Los endpoints `/health/live` y `/health/ready` y `copia_seguridad.py` constituyen la base de esa etapa, **no evidencia de su ejecución automática**.
