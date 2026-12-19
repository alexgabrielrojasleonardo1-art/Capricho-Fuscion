# Usuarios, Roles y Permisos — Capricho Fuscion

> **Nota histórica:** En las etapas iniciales del diseño se contemplaron 11 roles. La implementación definitiva del sistema utiliza exclusivamente **5 roles funcionales**: `Supervisor`, `Cajero`, `Mozo`, `Cocina` y `Barra`.

## Reglas obligatorias

- `Supervisor` concentra todos los permisos funcionales administrativos y operativos, sin ser automáticamente superusuario Django (`is_superuser=False`).
- `Cajero` administra Caja, pagos y reportes financieros, sin acceso administrativo general a Operación ni modificación de pedidos.
- `Mozo` opera únicamente sus mesas asignadas, atenciones y pedidos autorizados (alcance por fila).
- `Cocina` accede exclusivamente a comandas de la estación `COCINA`.
- `Barra` accede exclusivamente a comandas de la estación `BARRA`.
- No se permite autoasignación de privilegios ni escalada de permisos (`UsuarioRol._validar_actor`).
- Se conserva el historial de operaciones; no se eliminan físicamente usuarios ni registros funcionales.

## Matriz de permisos reales (`ROLE_POLICY`)

| Rol | Catálogo | Operación (Mesas/Atenciones) | Pedidos | Comandas | Caja y Pagos | Usuarios y Roles | Auditoría |
|---|---|---|---|---|---|---|---|
| **Supervisor** | Ver, crear, editar, desactivar | Ver, crear, editar, transicionar, iniciar/anular atención | Ver, crear, editar, anular, aprobar QR, entregar | Ver, avanzar, entregar | Ver, abrir/cerrar caja, registrar/anular pagos, cerrar atención | Ver, crear, editar, asignar/revocar roles | Ver |
| **Cajero** | Ver | — | Ver | — | Ver, abrir/cerrar caja, registrar/anular pagos, cerrar atención | — | — |
| **Mozo** | Ver | Ver (alcance propio), iniciar atención | Ver, crear, editar, anular, aprobar QR, entregar (alcance propio) | Ver, entregar (alcance propio) | — | — | — |
| **Cocina** | — | — | — | Ver y avanzar solo estación `COCINA` | — | — | — |
| **Barra** | — | — | — | Ver y avanzar solo estación `BARRA` | — | — | — |

## Comandos de inicialización

- `python manage.py seed_roles`: registra de forma idempotente los 5 roles en `usuarios_rol`.
- `python manage.py seed_role_permissions`: asigna los permisos Django correspondientes a cada rol según `ROLE_POLICY`.
- `python manage.py seed_supervisor`: crea de forma idempotente el usuario inicial con rol `Supervisor` usando `INITIAL_SUPERVISOR_USERNAME` e `INITIAL_SUPERVISOR_PASSWORD`.
