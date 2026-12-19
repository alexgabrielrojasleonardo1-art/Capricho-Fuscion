# Preparación de despliegue

La topología usa un único backend Django/ASGI, Supabase PostgreSQL, Redis compartido para Channels, dos aplicaciones Vite en Vercel y Expo para Android. El repositorio incluye `render.yaml` y archivos `vercel.json`; no contienen credenciales.

## Render

Crear el servicio desde el Blueprint. Configurar en el panel del servicio las variables `SUPABASE_DB_HOST`, `SUPABASE_DB_PORT`, `SUPABASE_DB_NAME`, `SUPABASE_DB_USER`, `SUPABASE_DB_PASSWORD`, `REDIS_URL`, `CORS_ALLOWED_ORIGINS` y `CSRF_TRUSTED_ORIGINS`. El Blueprint genera `DJANGO_SECRET_KEY`; revisar el host permitido de Render y mantener `DJANGO_DEBUG=False`, HTTPS y PostgreSQL.

El arranque aplica migraciones pendientes, registra los 5 roles definitivos, completa la matriz con `seed_role_permissions` y crea el Supervisor inicial con `seed_supervisor` (si `INITIAL_SUPERVISOR_USERNAME` e `INITIAL_SUPERVISOR_PASSWORD` están definidos), de forma aditiva e idempotente. Crear por separado el superusuario técnico controlado si se requiere; el rol Supervisor no lo sustituye.

## Vercel

Crear dos proyectos Vercel con raíz `frontend-web/` y `carta-qr/`. En ambos configurar `VITE_API_URL=https://<host-api>/api`; para el panel también configurar `VITE_WS_URL=wss://<host-api>/ws/comandas/`. Agregar los dos dominios a `CORS_ALLOWED_ORIGINS` y `CSRF_TRUSTED_ORIGINS` del servicio Django.

## Android

Usar `mobile-app/eas.json`; configurar `EXPO_PUBLIC_API_URL=https://<host-api>/api` en el entorno de compilación Expo. El perfil `preview` genera APK interno; `production` genera Android App Bundle.

## Pendiente antes del despliegue

- Credenciales y conectividad aprobadas de Supabase, almacenadas sólo en el proveedor.
- URL interna de Redis compatible con Channels.
- Dominios definitivos de Render y Vercel para hosts, CORS y CSRF.
- Acceso autorizado a Render, Vercel y Expo EAS para publicar.
- Revisar backups, límites de conexiones PostgreSQL y política de retención antes del primer despliegue.
