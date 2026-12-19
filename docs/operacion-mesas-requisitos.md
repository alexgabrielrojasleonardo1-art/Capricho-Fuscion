# Especificación funcional: Operación y Mesas

> **Nota de actualización:** La implementación definitiva del sistema utiliza exclusivamente los **5 roles oficiales** (`Supervisor`, `Cajero`, `Mozo`, `Cocina`, `Barra`), donde `Supervisor` concentra las funciones administrativas asignadas originalmente a `Propietario/Gerente`. Véase [usuarios-roles-permisos.md](usuarios-roles-permisos.md).

**Convenciones:** **[ACORDADO]** indica una decisión expresa del proyecto; **[DERIVADO]**, un requisito verificable que necesita aprobación de detalle; **[PENDIENTE]**, una decisión ausente. Las historias y criterios son propuestas: no hay historias originales documentadas.

## 1. Objetivo y alcance

Especificar el registro y configuración de mesas, su disponibilidad, la asignación de un mozo, el inicio de atenciones y la consulta, finalización o anulación de atenciones.

**Incluye:** mesas y atenciones como conceptos funcionales, sus permisos y la frontera de integración con Pedidos.

**No incluye:** inventario, reservas con calendario, comandas, cobros, cierres de caja, distribución física del salón ni sincronización en tiempo real. Esos comportamientos no están especificados aquí.

## 2. Actores

- **Propietario y Gerente [ACORDADO]:** administración funcional dentro de permisos concedidos; no son superusuarios por el hecho de tener ese rol.
- **Supervisor [ACORDADO]:** consulta, creación y modificación en Operación según la matriz existente.
- **Mozo [ACORDADO + CONFLICTO]:** el flujo presencial indica que inicia atenciones; la matriz vigente no le concede permisos en la aplicación `operacion`.
- **Contador y Auditor [ACORDADO]:** consulta; no modifican operaciones.
- **Cajero [PENDIENTE]:** participa en el cobro en el flujo, pero no tiene permisos de Operación en la matriz. Se debe definir el contrato con Caja sin concederle acceso general a mesas.

## 3. Historias de usuario propuestas

Estas historias traducen el alcance aprobado a formato de historia; no son texto original del repositorio.

### OM-01 — Consultar mesas y disponibilidad

Como usuario con permiso de consulta, quiero listar y consultar mesas con su estado actual para conocer cuáles están disponibles.

**Criterios propuestos:**

1. La API devuelve el identificador funcional y el estado de cada mesa visible para el actor.
2. El estado se limita a `DISPONIBLE`, `OCUPADA`, `RESERVADA`, `LIMPIEZA` o `FUERA_SERVICIO`.
3. Un actor sin permiso de consulta recibe denegación y no obtiene datos.
4. Filtros y alcance por local, salón o área quedan pendientes; esos conceptos no están definidos.

### OM-02 — Registrar y configurar una mesa

Como actor autorizado de Operación, quiero registrar y actualizar la configuración de una mesa para mantener el mapa operativo.

**Criterios propuestos:**

1. Sólo un actor con permisos Django de alta o modificación puede crear o actualizar una mesa.
2. El servidor valida los campos obligatorios que se aprueben y rechaza identificadores duplicados.
3. La eliminación física no se ofrece; la mesa puede marcarse `FUERA_SERVICIO` sólo cuando se defina la transición autorizada.
4. Nombre/número, capacidad, salón y reglas de unicidad están pendientes de decisión.

### OM-03 — Asignar un mozo

Como actor autorizado, quiero asociar un mozo a una mesa o atención para identificar quién la atiende.

**Criterios propuestos:**

1. La asignación referencia a un usuario existente y activo.
2. La API registra la asignación en la atención correspondiente si se decide que pertenece a la atención.
3. Quién asigna, si el mozo puede autoasignarse, si una atención admite varios mozos y cuándo cambiar la asignación quedan pendientes.

### OM-04 — Iniciar una atención

Como mozo, quiero iniciar una atención para comenzar el flujo presencial asociado a una mesa.

**Criterios propuestos:**

1. Una solicitud autorizada crea una atención en estado `ABIERTA` y conserva referencia a mesa y mozo.
2. La solicitud no acepta como estado inicial uno elegido libremente por el cliente.
3. La precondición sobre el estado de la mesa, la concurrencia entre dos inicios y la transición de mesa resultante requieren aprobación.
4. La matriz actual no autoriza al Mozo a escribir en `operacion`; este criterio no puede hacerse efectivo sin resolver el conflicto de permisos.

### OM-05 — Consultar atenciones abiertas

Como usuario autorizado, quiero consultar las atenciones abiertas para conocer las mesas que requieren acción.

**Criterios propuestos:**

1. La respuesta incluye mesa, mozo y estado de atención, sujetos al permiso y alcance del actor.
2. La definición de “abierta” (sólo `ABIERTA` o también `PENDIENTE_PAGO`) debe aprobarse antes de fijar el filtro.
3. Mozo sólo puede ver las atenciones que su alcance permita; la matriz menciona límites por pedido, mesa y estado, pero no define si ve atenciones de otros mozos.

### OM-06 — Finalizar o anular una atención

Como actor con autorización, quiero finalizar o anular una atención sin borrar su historial.

**Criterios propuestos:**

1. Finalizar no elimina la atención y sólo permite estado `CERRADA` cuando el saldo es cero **[ACORDADO]**.
2. La transición de origen, cómo se prueba el saldo cero y el momento de registrar `PAGADA` no están definidos.
3. La anulación conserva el registro; sus actores, estados de origen, motivo obligatorio y efectos sobre pedidos o cobros están pendientes.
4. No se expone `DELETE` físico ni se conceden permisos `delete_*` **[ACORDADO]**.

## 4. Reglas de negocio

- **[ACORDADO]** Estados de mesa: `DISPONIBLE`, `OCUPADA`, `RESERVADA`, `LIMPIEZA`, `FUERA_SERVICIO`.
- **[ACORDADO]** Estados de atención: `ABIERTA`, `PENDIENTE_PAGO`, `PAGADA`, `CERRADA`, `ANULADA`.
- **[ACORDADO]** El flujo presencial inicia una atención y la atención se cierra cuando el saldo es cero.
- **[DERIVADO]** El estado se decide y valida en backend; el cliente no debe forzar una transición mediante PATCH genérico.
- **[PENDIENTE]** Qué usuario puede registrar/editar mesas, asignar mozos, iniciar, finalizar y anular.
- **[PENDIENTE]** Si una mesa puede tener una sola atención activa y cuáles estados de mesa permiten iniciarla.
- **[PENDIENTE]** Cómo una reserva se convierte en atención y cuándo una mesa pasa por `LIMPIEZA`.
- **[PENDIENTE]** Qué significa liberar una mesa después de `CERRADA` o `ANULADA`.

## 5. Estados y transiciones

Los nombres son decisiones aprobadas; la lista no implica que toda transición entre ellos esté permitida.

| Entidad | Estados acordados | Transición respaldada | No definido |
|---|---|---|---|
| Mesa | `DISPONIBLE`, `OCUPADA`, `RESERVADA`, `LIMPIEZA`, `FUERA_SERVICIO` | Ninguna transición concreta fue aprobada. | Estado inicial; disponibilidad para iniciar; ocupación/liberación; reserva; limpieza; fuera de servicio y retorno. |
| Atención | `ABIERTA`, `PENDIENTE_PAGO`, `PAGADA`, `CERRADA`, `ANULADA` | El flujo inicia atención; cerrar requiere saldo cero. | Estados de origen/destino intermedios; entrada a pendiente de pago; significado/transición de pagada; reglas de anulación. |

**Transiciones que pueden considerarse respaldadas:** creación de una atención en `ABIERTA` al iniciarla; condición de saldo cero para que pueda cerrarse. El estado de mesa no debe cambiar hasta aprobarse su transición. No se propone un diagrama con flechas adicionales.

## 6. Matriz de permisos

Abreviaturas de la matriz existente: V = consultar, C = crear, M = modificar, A = anular con permiso explícito, F = administrar datos funcionales con permiso explícito. No significa acceso al Django Admin.

| Rol | Operación/Mesas según matriz actual |
|---|---|
| Propietario | V C M A F |
| Gerente | V C M A F |
| Supervisor | V C M |
| Cajero | — |
| Almacenero | V C M |
| Compras | V C M A F |
| Contador | V |
| Auditor | V |
| Mozo | — (**conflicto** con iniciar atención) |
| Cocina | — |
| Barra | — |

Los permisos se asignan individualmente y `RoleModelPermissions` comprueba permisos Django. No se deben crear `delete_*`. Debe aprobarse un permiso limitado de iniciar atención para Mozo o una ubicación alternativa de esa acción; no se debe ampliar el permiso de Operación por inferencia.

## 7. Entidades y relaciones propuestas

No hay modelos de Operación en el código actual. Entidades conceptuales, no esquema aprobado:

- **Mesa:** identificador interno y estado acordado. Número/código visible, capacidad, salón, activo y restricciones únicos están pendientes.
- **Atención:** referencia a Mesa y usuario Mozo; estado acordado; marcas de tiempo de inicio/fin derivadas para historial. El concepto de saldo es una dependencia de Caja, no un dato definido para esta entidad.
- Relación propuesta: Mesa 1:N Atenciones históricas; el máximo de atenciones simultáneas por mesa requiere decisión. Atención N:1 Usuario (mozo); el número de mozos por atención también requiere decisión.

## 8. Endpoints propuestos

Rutas ilustrativas sujetas a revisión. No están implementadas.

| Método y ruta | Uso propuesto | Permiso que debe resolverse |
|---|---|---|
| GET `/api/operacion/mesas/` | Listar/filtrar mesas | `view_mesa` y alcance |
| POST `/api/operacion/mesas/` | Registrar mesa | `add_mesa` |
| GET/PATCH `/api/operacion/mesas/{id}/` | Consultar/configurar mesa | `view_mesa` / `change_mesa` |
| GET `/api/operacion/atenciones/` | Consultar atenciones, incluidas abiertas | permiso de consulta y alcance |
| POST `/api/operacion/mesas/{id}/iniciar-atencion/` | Crear atención `ABIERTA` | Mozo carece hoy de permiso de Operación |
| POST `/api/operacion/atenciones/{id}/finalizar/` | Cerrar si saldo cero | integración con Caja y permiso pendientes |
| POST `/api/operacion/atenciones/{id}/anular/` | Anular preservando historial | permiso y reglas pendientes |

No se propone endpoint DELETE. No se permite asignar estado por un endpoint genérico sin una política de transición aprobada.

## 9. Validaciones y errores

Validaciones derivadas: existencia de mesa y mozo; mozo activo; estado perteneciente al conjunto acordado; permiso y alcance comprobados en cada petición; cierre sólo con saldo cero. Precondiciones para iniciar/anular y campos configurables siguen pendientes.

Como convención técnica propuesta, no como decisión funcional: 400 para datos inválidos, 401 sin autenticación, 403 sin permiso/alcance, 404 para entidad inexistente y 409 para conflicto de estado o concurrencia. Deben aprobarse los códigos y el formato del error API.

## 10. Casos de prueba propuestos

1. Consultar lista/detalle con y sin permiso.
2. Registrar/editar una mesa con datos válidos; rechazar datos requeridos faltantes una vez definidos.
3. Iniciar atención y comprobar estado `ABIERTA`, mesa y mozo relacionados.
4. Dos inicios concurrentes en la misma mesa; resultado esperado pendiente de regla de exclusividad.
5. Consultar atenciones abiertas y comprobar el alcance de Mozo.
6. Rechazar cierre con saldo distinto de cero; permitirlo con saldo cero, conforme al flujo.
7. Anular y comprobar que el registro histórico se conserva; precondiciones pendientes.
8. Comprobar explícitamente que Mozo no puede iniciar por la matriz actual hasta que se apruebe el permiso correspondiente.

## 11. Dependencias

- **Catálogo:** no es dependencia obligatoria para crear una mesa; pedidos y comandas sí dependerán de productos. No hay relación Mesa-Producto en el catálogo.
- **Usuarios:** Mesa/Atención referencian usuarios; se reutilizan `Usuario`, roles, backend de permisos y denegación por defecto. Debe resolverse el permiso del Mozo.
- **Caja:** fuente necesaria para saldo/pago y condición de cierre; no se define API, cálculo ni transacción de Caja en esta especificación.
- **Pedidos:** una atención iniciada es el contenedor del flujo presencial. El detalle de relación debe acordarse y pertenece al contrato con Pedidos.

## 12. Vacíos que requieren definición

1. ¿Mesa pertenece a `operacion` y `Atencion` a `operacion` o a `pedidos`?
2. Campos configurables y unicidad de mesa; local/salón/área y capacidad.
3. Estado inicial y todas las transiciones de Mesa.
4. Exclusividad de atención por mesa, reservas y limpieza.
5. Permisos específicos para Mozo, Cajero y asignación de mozo.
6. Estados de origen para `PENDIENTE_PAGO`, `PAGADA`, `CERRADA` y `ANULADA`; reglas y auditoría de anulación.
7. Fuente autoritativa del saldo y comunicación con Caja.
8. Alcance de lectura/escritura por local, salón, mesa, usuario y atención.
