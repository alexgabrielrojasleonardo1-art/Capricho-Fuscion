# Especificación funcional: Pedidos

> **Nota de actualización:** La implementación definitiva del sistema utiliza exclusivamente los **5 roles oficiales** (`Supervisor`, `Cajero`, `Mozo`, `Cocina`, `Barra`), donde `Supervisor` concentra las funciones administrativas asignadas originalmente a `Propietario/Gerente`. Véase [usuarios-roles-permisos.md](usuarios-roles-permisos.md).

**Convenciones:** **[ACORDADO]** indica una decisión expresa del proyecto; **[DERIVADO]**, un criterio verificable que requiere aprobación de detalle; **[PENDIENTE]**, un dato ausente que no se debe asumir. No se encontraron historias originales; las HUs siguientes trasladan el alcance aprobado y no son decisiones previas.

## 1. Objetivo y alcance

Especificar el registro, consulta, modificación y anulación lógica de pedidos pertenecientes a una atención; sus líneas de productos, cantidades y observaciones; la validación de precio/disponibilidad por backend; y la generación de comandas por estación como frontera de integración.

El flujo presencial aprobado es: **Mozo inicia atención → registra pedido → backend valida → genera comandas por estación → Cocina/Barra preparan → entrega → Caja cobra → atención se cierra al llegar el saldo a cero.**

Este documento no especifica ni implementa Comandas ni Caja. Tampoco define inventario, recetas, reservas de stock, impuestos, descuentos o carta QR.

## 2. Actores

- **Mozo:** actor operativo principal del pedido, limitado por sus pedidos, mesas y estados.
- **Propietario y Gerente:** administración funcional según permisos explícitos.
- **Supervisor:** consulta, creación, modificación y anulación según la matriz vigente.
- **Contador y Auditor:** consulta solamente, también cuando acumulen otros roles.
- **Cajero:** tiene consulta/creación/modificación/anulación de Caja y consulta/creación/modificación/anulación de Pedidos en la matriz existente; la interacción exacta con el pedido durante cobro no está definida.
- **Cocina y Barra:** no reciben acceso general a Pedidos; consumirán las comandas en el módulo futuro correspondiente.
- **Catálogo/backend:** fuente autoritativa de disponibilidad y precio del producto.

## 3. Historias de usuario propuestas

### PED-01 — Registrar un pedido en una atención

Como Mozo, quiero registrar un pedido dentro de una atención para que el backend valide sus líneas y continúe el flujo de preparación.

**Criterios propuestos:**

1. El pedido siempre referencia una atención existente.
2. El backend valida que cada producto exista y esté disponible y obtiene su precio desde Catálogo; no confía en precio ni disponibilidad enviados por el cliente **[ACORDADO]**.
3. Si una línea falla la validación, no se crea parcialmente el pedido **[DERIVADO; atomicidad y política de error por aprobar]**.
4. Si el pedido se acepta, el flujo solicita generar comandas agrupadas por estación **[ACORDADO]**; la fuente de estación no está definida todavía.
5. Qué estados de atención admiten un pedido y si puede crearse más de un pedido por petición requieren definición.

### PED-02 — Agregar productos y observaciones

Como Mozo, quiero incluir productos, cantidades y observaciones para especificar lo solicitado por el cliente.

**Criterios propuestos:**

1. Cada línea referencia un producto del catálogo y contiene cantidad y observación opcional o requerida según definición pendiente.
2. Cantidad cero o negativa debe rechazarse **[DERIVADO; representación, fracciones y límites requieren aprobación]**.
3. El cliente no puede sobrescribir precio unitario ni el estado de disponibilidad.
4. No está definido si las observaciones se imprimen/envían a Cocina/Barra ni su longitud máxima.

### PED-03 — Consultar pedidos

Como usuario autorizado, quiero consultar pedidos y líneas para dar seguimiento a una atención.

**Criterios propuestos:**

1. La consulta devuelve atención, líneas, cantidad, observaciones y precio aplicado una vez definida la política de precio.
2. Mozo sólo accede al alcance de pedidos/mesas/estados autorizado; no puede listar pedidos globalmente.
3. Contador y Auditor consultan, sin operaciones de escritura.
4. Cocina y Barra no pueden usar los endpoints generales de Pedidos.

### PED-04 — Modificar un pedido conforme a su estado

Como actor con permiso, quiero corregir un pedido sólo cuando su estado permita la modificación.

**Criterios propuestos:**

1. El backend, y no el cliente, decide si el estado actual admite cambiar líneas, cantidad u observación.
2. La modificación valida nuevamente producto disponible y precio autoritativo.
3. Estados y ventanas de modificación no están definidos; no se debe habilitar modificación ilimitada por ausencia de una regla.
4. Efecto de una modificación sobre comandas ya generadas y sobre el precio histórico pendiente.

### PED-05 — Anular sin borrar historial

Como actor autorizado, quiero anular un pedido conservando el registro y su rastro.

**Criterios propuestos:**

1. Anular conserva pedido y líneas; no existe eliminación física ni permiso `delete_*` **[ACORDADO]**.
2. La anulación exige el permiso de acción `cancel_*` correspondiente **[ACORDADO por matriz de permisos]**.
3. Estados de origen, quién puede anular, motivo obligatorio y efecto sobre comandas, entrega y cobro requieren definición.

### PED-06 — Evitar duplicaciones por concurrencia y reintentos

Como cliente de la API, quiero poder reintentar una creación sin duplicar el pedido si la respuesta se pierde.

**Criterios propuestos para satisfacer el objetivo aprobado:**

1. Repetir una solicitud con la misma clave de idempotencia y mismo contenido devuelve el mismo resultado y no crea otro pedido.
2. Reutilizar la clave con contenido diferente produce conflicto y no altera el primer pedido.
3. Dos solicitudes concurrentes con la misma clave producen un solo pedido.
4. Encabezado `Idempotency-Key`, alcance de unicidad y período de retención son una solución técnica propuesta, pendiente de aprobación.

### PED-07 — Continuar el flujo de preparación y cobro

Como sistema, quiero enviar la selección validada a comandas por estación y exponer el pedido a Caja para que continúe el flujo presencial.

**Criterios propuestos:**

1. El evento de aceptación agrupa líneas por estación **[ACORDADO]**.
2. El modelo actual `Producto` no contiene estación; se debe decidir dónde se mantiene esa asignación antes de implementar el agrupamiento.
3. Contratos con Comandas/Caja, reintentos de integración y resultado visible al Mozo requieren definición.

## 4. Reglas de negocio

- **[ACORDADO]** Todo pedido pertenece a una atención; contiene productos, cantidades y observaciones.
- **[ACORDADO]** El backend valida disponibilidad y precios del catálogo; genera comandas por estación.
- **[ACORDADO]** El pedido se anula conservando historial; nunca se elimina físicamente.
- **[ACORDADO]** Cocina y Barra no tienen acceso general a Pedidos. Sus tareas pasan por Comandas con separación de estación.
- **[ACORDADO]** Contador y Auditor son de sólo lectura, aunque acumulen permisos/roles.
- **[DERIVADO]** La respuesta no debe aceptar un precio calculado por el cliente como precio aplicado.
- **[PROPUESTA TÉCNICA]** Crear pedido y líneas en una transacción; usar clave de idempotencia con restricción única para proteger reintentos concurrentes.
- **[PENDIENTE]** Momento de fijar precio: precio actual al aceptar, precio al entregar, o nueva versión por modificación; si se conserva un snapshot histórico.
- **[PENDIENTE]** Disponibilidad significa `Producto.disponible` solamente o también categoría activa; el catálogo tiene ambos conceptos.
- **[PENDIENTE]** Cantidad entera/decimal, unidad, redondeo, notas, duplicados de la misma línea, descuento, impuestos y moneda.
- **[PENDIENTE]** Política frente a cambios de disponibilidad/precio concurrentes con el envío.
- **[PENDIENTE]** Si existe reserva/descuento de inventario; no hay modelo de existencias documentado.

## 5. Estados y transiciones

No existe una lista acordada de estados de Pedido. No se inventa una enumeración (`BORRADOR`, `ENVIADO`, etc.) ni transiciones.

El proceso aprobado menciona registro, validación, generación de comandas, preparación, entrega, cobro y cierre de atención. Estos son hitos del flujo, no estados de Pedido aprobados. La matriz autoriza acciones de consulta/creación/modificación/anulación, pero no declara cuándo se permiten.

La atención asociada sí tiene estados acordados (`ABIERTA`, `PENDIENTE_PAGO`, `PAGADA`, `CERRADA`, `ANULADA`). Sólo está acordado que se cierra con saldo cero; no se han fijado los cambios de estado provocados por crear/modificar/anular un pedido.

## 6. Matriz de permisos

Abreviaturas de `usuarios-roles-permisos.md`: V = consultar, C = crear, M = modificar, A = anular mediante permiso explícito, F = administrar datos funcionales mediante permiso explícito. No concede `delete_*`.

| Rol | Pedidos según matriz actual |
|---|---|
| Propietario | V C M A F |
| Gerente | V C M A F |
| Supervisor | V C M A |
| Cajero | V C M A |
| Almacenero | — |
| Compras | — |
| Contador | V |
| Auditor | V |
| Mozo | V C M A*, sólo pedidos/mesas/estados de su alcance |
| Cocina | —; acceso futuro sólo a comandas filtradas |
| Barra | —; acceso futuro sólo a comandas filtradas |

La matriz existente también dice que Cocina/Barra no pueden recibir permisos globales de Comandas hasta definir filtros de estación. No se debe habilitarles Pedidos como atajo.

## 7. Entidades y relaciones propuestas

Conceptos para revisar, no modelos aprobados:

- **Pedido:** pertenece a Atención; actor creador; estado aún no definido; marcas de auditoría propuestas.
- **LineaPedido:** pertenece a Pedido; referencia a Producto; cantidad y observación. `precio_unitario_snapshot` es una propuesta para preservar el precio aceptado, no una decisión existente.
- **ClaveIdempotencia:** asociada a la petición de creación; unicidad y retención pendientes.
- **Comanda:** frontera de salida del pedido hacia el módulo futuro, agrupada por estación. No se especifica ni implementa su modelo aquí.
- Relaciones propuestas: Atención 1:N Pedidos; Pedido 1:N Líneas; Línea N:1 Producto. Si se permite editar/anular tras enviar a Comandas, hace falta definir un mecanismo de actualización/compensación.

## 8. Endpoints propuestos

Rutas de diseño, aún no implementadas; nombres y payloads necesitan revisión.

| Método y ruta | Uso propuesto | Regla principal |
|---|---|---|
| POST `/api/pedidos/` | Registrar pedido con atención y líneas | Validación en servidor e idempotencia |
| GET `/api/pedidos/` | Listar | Filtro obligatorio por alcance de Mozo |
| GET `/api/pedidos/{id}/` | Consultar detalle | Verificar permiso y alcance de objeto |
| PATCH `/api/pedidos/{id}/` | Modificar campos/líneas permitidos | Estado debe habilitarlo; no aceptar precio cliente |
| POST `/api/pedidos/{id}/anular/` | Anulación lógica | Permiso `cancel_pedido` y regla de estado |

No se propone DELETE. El canal y contrato para generar comandas se deben definir con ese módulo, fuera del alcance de implementación actual.

## 9. Validaciones y manejo de errores

Validaciones derivadas: existencia de atención y productos; referencia a atención válida; disponibilidad del producto consultada en servidor; precio obtenido del catálogo; cantidad positiva como propuesta; observación dentro de un límite que aún debe definirse; autorización y alcance comprobados en cada endpoint.

Protección contra concurrencia propuesta: transacción atómica, restricción única de clave idempotente y bloqueo de las filas necesarias al leer disponibilidad/precio. Esto no sustituye una política de inventario, que no está definida.

Como convención HTTP propuesta, pendiente de aprobación: 400 datos inválidos, 401 sin autenticación, 403 sin permiso/alcance, 404 recurso inexistente, 409 clave repetida con payload distinto o conflicto concurrente, 422 producto no disponible/estado no admisible. El formato uniforme del error API también está pendiente.

## 10. Casos de prueba propuestos

1. Crear pedido y líneas asociadas a atención/producto válidos.
2. Rechazar atención o producto inexistentes; confirmar que no queda pedido parcial.
3. Rechazar producto no disponible; validar que precio enviado por cliente no cambia el precio usado.
4. Validar cantidad y observación cuando se aprueben sus reglas.
5. Consultar lista/detalle con y sin permiso y probar alcance de Mozo por pedido/mesa/estado.
6. Aceptar/rechazar modificación según estado una vez que se defina la máquina de estados.
7. Anular, consultar después y confirmar que pedido y líneas permanecen.
8. Repetir creación con igual clave/payload; verificar una sola fila; repetir clave con payload distinto y verificar conflicto.
9. Ejecutar creaciones concurrentes con la misma clave y comprobar ausencia de duplicados.
10. Confirmar que Contador/Auditor leen, pero no escriben; Cocina/Barra reciben denegación en endpoints generales de Pedido.
11. Al aceptar, comprobar agrupación por estación cuando exista una fuente aprobada para estación.

## 11. Dependencias

- **Catálogo:** fuente de `Producto`, `Categoria`, `Producto.disponible` y `Producto.precio`. El producto actual no tiene estación ni stock. La política para categoría inactiva y snapshots de precio debe acordarse.
- **Usuarios:** `Usuario`, permisos Django, roles y `RoleModelPermissions`. La política de alcance de Mozo debe implementarse con queryset/objeto, no sólo permisos globales.
- **Operación/Mesas:** Atención es contenedor de Pedido. La matriz vigente no permite a Mozo escribir en `operacion`, aunque el flujo exige que inicie atención; resolver antes de integrar.
- **Comandas (fuera del alcance de esta etapa):** el flujo requiere emisión por estación, pero falta mapa Producto→estación y contrato/reintento.
- **Caja (fuera del alcance de esta etapa):** cobra y suministra el saldo que determina cierre de Atención. Pedido no debe cerrar la atención unilateralmente.
- **Canales móviles/web/QR:** consumirán la misma API; no hay comportamiento de cliente especificado.

## 12. Vacíos que requieren definición

1. Estados de Pedido y transiciones; estados permitidos para crear/modificar/anular.
2. Resolución de Mesa/Atención y permiso de Mozo para iniciar atención.
3. Cantidad, unidad, observación, precios históricos, impuestos/moneda y descuentos.
4. Si producto en categoría inactiva puede pedirse y cómo se maneja un producto desactivado tras aceptar.
5. Estación de preparación del producto y contrato de creación/reintento de Comandas.
6. Si la modificación de pedido enviado a preparación es permitida y cómo sincronizar cambios.
7. Efecto de anulación en comandas, preparación, entrega, cobros y saldo.
8. Contrato entre Pedido y Caja; cobros parciales, pagos duplicados y cálculo del saldo quedan fuera de lo especificado.
9. Clave idempotente: emisor, alcance, expiración y respuesta de repetición.
10. Reglas de visibilidad para supervisor/gerencia y alcance de lectura de Contador/Auditor.
11. **Contradicción documental heredada:** `usuarios-roles-permisos.md` dice que DELETE siempre se deniega; `catalogo-categorias-productos.md` describe DELETE como baja lógica y el catálogo ya tiene una excepción para ello. Para Pedidos se mantiene la regla inequívoca de no borrar físicamente; si se desea DELETE lógico, debe quedar como excepción explícita por modelo y permiso, no asumirse globalmente.
