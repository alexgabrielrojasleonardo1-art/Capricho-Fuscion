# Configurar Django con PostgreSQL de Supabase

No se guardan credenciales en el repositorio. `.env.example` contiene solo
nombres de variables vacías; crea `.env` en la raíz del proyecto y completa allí
los valores de conexión.

## Obtener los parámetros

En el panel del proyecto Supabase, abre **Connect** y copia los datos de una
conexión **Direct** o **Session pooler**. Para un backend Django persistente,
usa Direct cuando la red admita IPv6; si solo tienes IPv4, usa Session pooler.
No combines parámetros de modos distintos. Mantén `sslmode=require`, ya
configurado en Django. No uses Transaction pooler para esta configuración con
conexiones persistentes (`CONN_MAX_AGE=60`).

Coloca los valores en el `.env` local, sin comillas ni espacios alrededor del `=`:

```dotenv
SUPABASE_DB_HOST=host-copiado-del-panel
SUPABASE_DB_PORT=puerto-copiado-del-panel
SUPABASE_DB_NAME=postgres
SUPABASE_DB_USER=usuario-copiado-del-panel
SUPABASE_DB_PASSWORD=contraseña-de-la-base
```

Conserva exactamente el usuario y puerto que muestre el panel; el usuario del
pooler puede tener un formato distinto al de una conexión directa. No pegues la
contraseña en Git, en `.env.example` ni en documentación. `.env` está excluido
por `.gitignore`.

## Validar antes de preparar la migración

Desde `backend/`, activa `backend/.venv` y ejecuta primero:

```powershell
python manage.py check
python manage.py shell -c "from django.db import connection; connection.ensure_connection(); print(connection.vendor, connection.pg_version)"
```

El segundo comando comprueba una conexión real. Continúa con `makemigrations`,
revisa los archivos generados, ejecuta `migrate` y luego `python manage.py
seed_roles` solo si la conexión es correcta y la migración revisada contiene
`usuarios.Usuario` como modelo de usuario personalizado.

No ejecutes `flush`, no restablezcas la base y no borres tablas para resolver un
error de conexión o migración.

Referencia: [Conectar a PostgreSQL de Supabase](https://supabase.com/docs/guides/database/connecting-to-postgres).
