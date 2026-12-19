# Especificación funcional: Flujo Operación → Pedidos

> **Nota de actualización:** La implementación definitiva del sistema utiliza exclusivamente los **5 roles oficiales** (`Supervisor`, `Cajero`, `Mozo`, `Cocina`, `Barra`), donde `Supervisor` concentra las funciones administrativas asignadas originalmente a `Propietario/Gerente`. Véase [usuarios-roles-permisos.md](usuarios-roles-permisos.md).

**Convenciones:** **[ACORDADO]** indica decisión expresa; **[DERIVADO]**, requisito operativo que necesita aprobación de detalle; **[PENDIENTE]**, decisión ausente. No se hallaron historias originales; las siguientes son propuestas derivadas. Comandas y Caja aparecen sólo como fronteras del flujo: no se especifican ni implementan aquí.

## 1. Objetivo y alcance

Dejar definido el recorrido presencial que empieza al abrir una atención, registra y valida pedidos, los envía a preparación por estación, los entrega, cobra y cierra la atención al alcanzar saldo cero.

Incluye contratos funcionales entre Operación/Mesas y Pedidos, sus actores, autorización, datos compartidos y decisiones abiertas. No introduce servicios separados: el proyecto conserva un solo backend Django/DRF y una base PostgreSQL, consumidos por las aplicaciones cliente.

## 2. Actores

- **Mozo:** inicia atención según el flujo aprobado, registra/consulta/actualiza pedidos dentro de alcance.
- **Propietario/Gerente:** administración funcional conforme a permisos explícitos.
- **Supervisor:** operaciones autorizadas según matriz.
- **Cocina/Barra:** preparan por estación; no acceden a endpoints generales de Pedidos.
- **Cajero/Caja:** procesan cobro en la frontera definida por el flujo; contrato técnico aún no existe.
- **Contador/Auditor:** lectura, sin modificación de operaciones funcionales.
- **Backend:** valida estado y relaciones, lee Catálogo como fuente autoritativa y controla permisos/transiciones.

## 3. Historias de usuario propuestas

### FOP-01 — Iniciar el ciclo presencial

Como Mozo, quiero iniciar una atención asociada a una mesa para empezar a registrar el consumo.

**Criterios propuestos:**

1. La acción crea una atención `ABIERTA` y conserva mesa/mozo.
2. Se deniega si no se resuelve el permiso de escritura de Mozo en Operación; la matriz actual no se lo otorga.
3. La elegibilidad de estados de mesa y transición a `OCUPADA` están pendientes.

### FOP-02 — Registrar y validar consumo

Como Mozo, quiero registrar productos y cantidades para que el backend valide el pedido antes de prepararlo.

**Criterios propuestos:**

1. Pedido pertenece a la atención iniciada.
2. El backend valida disponibilidad y toma precio desde Catálogo.
3. Rechazos de validación no producen pedido parcial; protocolo de respuesta requiere aprobación.
4. Reintentos/concurrencia no duplican el pedido conforme a la política idempotente que se apruebe.

### FOP-03 — Enviar preparación por estación

Como sistema, quiero agrupar el pedido por estación y generar comandas para que Cocina y Barra preparen lo que les corresponde.

**Criterios propuestos:**

1. El grupo de destino se determina en backend; el cliente no elige ni altera la estación.
2. El producto actual no tiene atributo de estación; no se puede verificar agrupación hasta aprobar la fuente de esa clasificación.
3. Los actores Cocina/Barra consultan únicamente la estación propia mediante el futuro módulo Comandas, nunca Pedidos general.

### FOP-04 — Entregar y cobrar

Como Mozo/Cajero, quiero completar la entrega y el cobro para cerrar la atención cuando no quede saldo.

**Criterios propuestos:**

1. El flujo no permite cerrar atención mientras saldo sea distinto de cero **[ACORDADO]**.
2. Actores que confirman entrega, cálculo de saldo, pagos parciales y transición a `PAGADA` requieren definición.
3. Caja es responsable del cobro; su diseño está fuera del alcance documental de esta etapa.

## 4. Reglas de negocio

- **[ACORDADO]** Secuencia: Mozo inicia atención → registra pedido → backend valida → genera comandas por estación → Cocina/Barra preparan → entrega → Caja cobra → atención se cierra cuando el saldo es cero.
- **[ACORDADO]** Los estados de Mesa y Atención son los enumerados en `operacion-mesas-requisitos.md`.
- **[ACORDADO]** Pedidos valida producto/precio con backend; anulación conserva historial.
- **[ACORDADO]** Cocina/Barra no obtienen acceso general a Pedidos.
- **[DERIVADO]** Un fallo al validar debe impedir que el flujo continúe hacia Comandas.
- **[DERIVADO]** La fuente de precio y disponibilidad es Catálogo; no confiar en valores del cliente.
- **[PENDIENTE]** Si “preparan → entrega” requiere confirmaciones de estado o sólo representa actividad operacional externa.
- **[PENDIENTE]** Transiciones de Mesa/Atención asociadas a cada hito, incluyendo pago y anulación.

## 5. Estados y transiciones del flujo

No hay una máquina de estados completa aprobada. La secuencia de actividades no equivale a estados persistidos.

| Elemento | Hecho/estado acordado | Transición confirmada | Hueco |
|---|---|---|---|
| Mesa | Estados `DISPONIBLE`, `OCUPADA`, `RESERVADA`, `LIMPIEZA`, `FUERA_SERVICIO` | Ninguna transición concreta | No está aprobado qué estado admite iniciar atención ni cuándo liberar/limpiar. |
| Atención | Estados `ABIERTA`, `PENDIENTE_PAGO`, `PAGADA`, `CERRADA`, `ANULADA` | Iniciar crea atención; cierre sólo si saldo=0 | Orden entre pendiente/pagada/cerrada y orígenes de anulación. |
| Pedido | No se definieron estados | Ninguna | No se conocen estados editables, preparación, entrega, pago o anulación. |
| Comanda | Sólo está acordado que se genera por estación | Ninguna | Estados y eventos pertenecen al módulo futuro, fuera de esta etapa. |

No se propone una flecha entre dos estados salvo creación de Atención en `ABIERTA` y condición de saldo cero para `CERRADA`.

## 6. Matriz de permisos del flujo

La matriz se toma de `usuarios-roles-permisos.md`; no implica que todos los permisos de modelo existan o que las entidades ya estén implementadas.

| Rol | Operación/Mesas | Pedidos | Límite del flujo |
|---|---|---|---|
| Propietario/Gerente | V C M A F | V C M A F | Permisos explícitos; no superusuario automáticamente. |
| Supervisor | V C M | V C M A | Acciones de anulación explícitas. |
| Mozo | — | V C M A* | **Conflicto:** iniciar atención requiere escritura en Operación según flujo, pero no la tiene en matriz. |
| Cajero | — | V C M A | Flujo le asigna cobro en Caja; transición de Atención pendiente. |
| Almacenero | V C M | — | Sin acción de pedido en matriz. |
| Compras | V C M A F | — | Sin acción de pedido en matriz. |
| Contador/Auditor | V | V | Lectura estricta, incluso con otros permisos/roles. |
| Cocina/Barra | — | — | Acceso sólo a comandas propias por estación, futuro y filtrado. |

`A*` para Mozo exige alcance de pedido, mesa y estado. No se asignan `delete_*` ni se borran filas funcionales.

## 7. Entidades y relaciones propuestas

Conceptos, no modelos aprobados:

1. `Mesa` contiene estado operativo.
2. `Atencion` referencia Mesa y Mozo, contiene estado de atención y agrupa Pedidos.
3. `Pedido` pertenece a Atención y contiene líneas.
4. `LineaPedido` referencia `catalogo.Producto`; cantidad y observaciones.
5. El backend deriva estación para producir Comandas. El dato no existe hoy en `Producto` y debe decidirse si pertenece a Catálogo u otra configuración.
6. Caja registra pagos/saldo mediante su propio modelo futuro. La fuente de saldo de Atención aún no está definida.

Cardinalidades propuestas: Mesa 1:N Atenciones históricas; Atención 1:N Pedidos; Pedido 1:N Líneas; Línea N:1 Producto. La exclusividad de una atención activa por mesa no está aprobada.

## 8. Endpoints propuestos

Rutas ilustrativas, no implementadas:

| Paso | Endpoint propuesto | Frontera |
|---|---|---|
| Iniciar atención | `POST /api/operacion/mesas/{id}/iniciar-atencion/` | Operación/Mesas; permiso Mozo pendiente |
| Consultar atención | `GET /api/operacion/atenciones/{id}/` | Operación/Mesas; alcance por actor |
| Registrar pedido | `POST /api/pedidos/` | Atención + líneas; idempotencia propuesta |
| Consultar pedido | `GET /api/pedidos/{id}/` | Alcance por pedido/mesa/estado |
| Modificar pedido | `PATCH /api/pedidos/{id}/` | Sólo estados permitidos por definir |
| Anular pedido | `POST /api/pedidos/{id}/anular/` | Preserva historial |
| Generar comanda | Contrato interno pendiente | Comandas fuera de alcance |
| Cobrar/cerrar | Contrato pendiente | Caja fuera de alcance; cierre con saldo cero |

Autenticación JWT y un único backend/API son decisiones arquitectónicas existentes. No se propone una API independiente para móvil, web o QR.

## 9. Validaciones y manejo de errores

- Comprobar existencia y estado de Atención antes de crear Pedido; estados admisibles pendientes.
- Comprobar existencia, disponibilidad y precio de Producto en backend.
- Comprobar permiso y alcance del actor en lista, detalle y mutaciones.
- Comprobar idempotencia y atomicidad como solución técnica propuesta.
- Comprobar saldo cero antes de cerrar Atención.
- **Códigos HTTP propuestos, no aprobados:** 400 datos inválidos, 401 no autenticado, 403 sin permiso/alcance, 404 no existe, 409 conflicto concurrente/estado/clave, 422 producto no disponible. Confirmar formato uniforme y códigos.

Los rechazos de Pedidos no deben generar comandas; los fallos de Caja no deben marcar Atención cerrada. Política de reintento/compensación pendiente.

## 10. Casos de prueba propuestos

1. Inicio de atención desde mesa con estado elegible; el estado elegible está pendiente.
2. Verificar atención `ABIERTA`, relación Mesa/Mozo y control de permisos.
3. Intento de inicio concurrente en mesa; decisión de exclusividad pendiente.
4. Crear pedido válido y comprobar línea/producto/precio del servidor.
5. Producto no disponible o inexistente: error y ninguna fila parcial/comanda.
6. Repetición/reintento de la misma clave: no duplicar; contenido distinto con misma clave: conflicto, si se aprueba la estrategia.
7. Mozo intenta consultar pedido ajeno; debe respetar el alcance aprobado.
8. Contador/Auditor leen pero no modifican; Cocina/Barra reciben denegación en Pedidos general.
9. Agrupar líneas por estación; bloqueado hasta que producto tenga fuente de estación acordada.
10. Cobro que deja saldo distinto de cero no cierra Atención; saldo cero permite cierre, cuando Caja esté definida.
11. Anulación conserva Pedido y Líneas y no borra Comandas/Caja; efectos de anulación pendientes.

## 11. Dependencias

- **Catálogo:** referencia y fuente autoritativa de producto, precio y disponibilidad. No hay estación, existencias ni política documentada para categorías inactivas.
- **Usuarios:** usuarios activos, roles, permisos globales y filtros por objeto. Mozo aún carece de permiso de Operación requerido por el flujo.
- **Operación/Mesas:** crea Atención y proporciona Mesa/Mozo para Pedidos. La ubicación de entidades y permiso para iniciar requieren aprobación.
- **Comandas:** dependencia explícita para preparación separada por estación; fuera de implementación y especificación detallada de esta etapa.
- **Caja:** dependencia explícita para cobrar y proporcionar saldo; no se implementa ni define aquí.
- **Canales:** React administrativo, React Native/Expo y React de Carta QR consumen la misma API; interacciones cliente y tiempo real no se especifican.

## 12. Vacíos y contradicciones por resolver

1. **Conflicto de permisos:** Mozo debe iniciar atención según el flujo, pero tiene cero permisos de Operación en la matriz actual.
2. Ubicación y ciclo de vida de Mesa/Atención; relación con el alcance de `operacion` e inventario.
3. Transiciones completas de estados de Mesa/Atención y estados de Pedido.
4. Relación entre preparación/entrega y cambios de estado del pedido.
5. Fuente y administración de estaciones por producto.
6. Precio histórico, cambios de precio y disponibilidad mientras se registra.
7. Idempotencia: clave, alcance, persistencia, retención y comportamiento de reintento.
8. Permisos del Cajero para actualizar Atención desde Caja sin darle acceso general a Operación.
9. Contratos de falla/reintento entre Pedido→Comandas y Caja→Atención.
10. Pago parcial, saldo, moneda, impuestos, descuento y momento exacto de `PAGADA`.
11. Reglas/efectos de anular pedido o atención en preparación y cobro.
12. **Contradicción documental heredada:** la política de usuarios dice “DELETE siempre se deniega”, mientras la documentación y API de Catálogo usan DELETE para baja lógica. El flujo de pedidos debe usar anulación explícita y conservar filas; cualquier excepción HTTP DELETE requiere decisión propia.
