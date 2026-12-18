# Política de usuarios, roles y permisos

## Decisiones aplicadas

- `Propietario` no convierte a la cuenta en superusuario. El superusuario técnico
  de Django es una cuenta separada.
- Se permite acumular varios roles; los permisos se combinan. Cada asignación
  requiere autorización y queda registrada.
- Los trabajadores se desactivan (`is_active=False`). No se asignan permisos de
  eliminación física y las operaciones se anulan con permisos explícitos.
- Los permisos se asignan uno por uno a cada rol; no hay herencia implícita entre
  roles.
- `Contador` y `Auditor` son de solo lectura para las aplicaciones funcionales,
  incluso si además tienen otro rol o permisos directos/de grupo. Solo la cuenta
  técnica superusuario conserva el bypass de Django.

## Matriz funcional aprobada

La matriz expresa capacidades por aplicación; cada permiso concreto se agrega
solo cuando Django ya lo haya generado para un modelo real. `V` = consultar,
`C` = crear, `M` = modificar, `A` = anular mediante permiso personalizado
explícito y `F` = administrar datos funcionales mediante permiso personalizado
explícito. `—` = sin acceso. Ningún rol recibe `delete_*`.

| Rol | Catálogo | Operación / inventario | Pedidos | Comandas | Caja | Auditoría |
|---|---|---|---|---|---|---|
| Propietario | V C M A F | V C M A F | V C M A F | V C M A F | V C M A F | V |
| Gerente | V C M A F | V C M A F | V C M A F | V C M A F | V C M A F | V |
| Supervisor | V | V C M | V C M A | V C M A | V | V |
| Cajero | V | — | V C M A | V | V C M A F | — |
| Almacenero | V | V C M | — | — | — | — |
| Compras | V | V C M A F | — | — | — | — |
| Contador | V | V | V | V | V | V |
| Auditor | V | V | V | V | V | V |
| Mozo | V | — | V C M A* | V C M A* | — | — |
| Cocina | — | — | — | V M* | — | — |
| Barra | — | — | — | V M* | — | — |

El sistema ya limita la matriz por aplicación y tipo de acción en
`assign_role_permissions`. Solo se asignan permisos Django existentes indicados
en formato `app_label.codename`; el comando no inventa permisos ni modelos. La
auditoría es de consulta; sus registros se generan por el sistema. Los permisos
de administración funcional son permisos personalizados de modelos, no acceso a
Django Admin ni a la configuración de usuarios, roles o permisos.

`*` Mozo requiere alcance por pedido, mesa y estado. Cocina y Barra deben tener
alcances de estación separados. Como `comandas` todavía no contiene modelos, no
se asignan hoy permisos a esos roles dentro de esa aplicación: el comando los
rechaza hasta que existan permisos y filtros explícitos que separen estaciones.
Los endpoints de lista para Mozo deben usar `ScopedRoleQuerysetMixin`; las
acciones de creación deben declarar `role_create_scope` y las de detalle o
modificación, `role_object_scope`. Sin esos alcances, la API falla cerrada.

## Asignación idempotente

Después de las migraciones y de que existan los modelos/permisos correspondientes,
se inicializan los roles y se asigna cada permiso explícitamente:

```powershell
python manage.py seed_roles
python manage.py assign_role_permissions mozo pedidos.view_pedido pedidos.add_pedido
```

El comando valida el permiso contra Django, aplica la matriz por rol y usa
`ManyToMany.add`, que no duplica relaciones y conserva otros permisos ya
asignados. Repetir el comando es seguro. Nunca acepta permisos `delete_*`;
Contador y Auditor solo aceptan `view_*`. Solo Propietario y Gerente pueden
recibir `usuarios.assign_user_roles` y `usuarios.view_all_user_roles`.

## Protección de la API

DRF exige JWT/autenticación y `RoleModelPermissions` por defecto. GET requiere
`view_<modelo>`, POST `add_<modelo>`, PUT/PATCH `change_<modelo>`. Una acción de
anulación debe declarar su permiso `cancel_*` en `role_action_permissions`; sin
él, se deniega. DELETE siempre se deniega. Los endpoints de escritura de cuentas,
roles, asignaciones, grupos y permisos Django se deniegan por defecto; las
asignaciones usan `UsuarioRol.asignar()` / `revocar()` y validan que el actor no
conceda permisos que no posee.

## Límites por resolver al crear modelos funcionales

- Aún no hay modelos de restaurante en `catalogo`, `operacion`, `pedidos`,
  `comandas`, `caja` ni `auditoria`; por eso la matriz de capacidades no genera
  filas de permisos ni asigna códigos ficticios.
- Se deben crear permisos personalizados de anulación/administración donde
  correspondan, y definir el ciclo de estados que permite anular un pedido,
  pago, cierre o movimiento.
- Los permisos Django son globales por modelo. Los límites por mesa, pedido,
  usuario o estación deben implementarse en filtros y validaciones de objeto de
  cada endpoint; los roles de salón/cocina/barra fallan cerrados sin esos filtros.
- La cuenta técnica superusuario debe gestionarse por un procedimiento
  operativo separado; no debe asignársele uno de los roles de trabajador.
