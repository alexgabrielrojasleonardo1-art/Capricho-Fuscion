# Catálogo: categorías y productos

## Persistencia y API

- `Categoria`: nombre único, descripción opcional, estado `activa` y marcas de tiempo.
- `Producto`: categoría protegida contra eliminación física, nombre único dentro de su categoría, descripción, precio decimal no negativo, disponibilidad y marcas de tiempo.
- API autenticada: `/api/catalogo/categorias/` y `/api/catalogo/productos/` (GET, POST, PUT, PATCH, DELETE).
- DELETE es baja lógica: desactiva la categoría o marca el producto no disponible. Las filas y relaciones se conservan; no se asignan permisos `delete_*`.
- Lecturas requieren `view_categoria`/`view_producto`; altas `add_*`; cambios y bajas lógicas `change_*`. Los roles reciben solo permisos explícitamente asignados mediante el mecanismo de política de roles.
- No se crean reglas de disponibilidad de cocina/barra: corresponden a futuras funciones de comandas.

## PostgreSQL local y Supabase

Django mantiene un único bloque de configuración PostgreSQL. `DATABASE_TARGET=local` (predeterminado) lee `LOCAL_DB_HOST`, `LOCAL_DB_PORT`, `LOCAL_DB_NAME`, `LOCAL_DB_USER` y `LOCAL_DB_PASSWORD`. Para Supabase, cambiar a `DATABASE_TARGET=supabase`; se leen las variables `SUPABASE_DB_*` y se requiere SSL. Las migraciones Django son la fuente del esquema para ambos destinos.

En Windows, iniciar el servicio instalado `postgresql-x64-14` y disponer de una cuenta PostgreSQL local válida. La aplicación no crea ni adivina contraseñas. La base de desarrollo prevista es `capricho_fusion`.
