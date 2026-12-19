# Capricho Fuscion

Sistema integral de gestión operativa para restaurante con arquitectura centralizada, comunicación en tiempo real y múltiples interfaces conectadas a una única base de datos.

![Django](https://img.shields.io/badge/Django-5.2-092E20?style=flat-square&logo=django&logoColor=white)
![DRF](https://img.shields.io/badge/DRF-3.16-A30000?style=flat-square)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Supabase-336791?style=flat-square&logo=postgresql&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?style=flat-square&logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?style=flat-square&logo=typescript&logoColor=white)
![Expo](https://img.shields.io/badge/React_Native-Expo-000020?style=flat-square&logo=expo&logoColor=white)
![Channels](https://img.shields.io/badge/WebSockets-Django_Channels-0C4B33?style=flat-square)

---

## 🎬 DEMOSTRACIÓN DEL SISTEMA

> **Acceso directo para evaluadores y revisores:**

- **Ver video de demostración:** [GRUPO_04_DESRROLLO_APLICACIONES_DISTRIBUIDAS.mp4](https://github.com/alexgabrielrojasleonardo1-art/Capricho-Fuscion/blob/master/docs/evidencias/videos/GRUPO_04_DESRROLLO_APLICACIONES_DISTRIBUIDAS.mp4)
- **Carpeta de evidencias:** [docs/evidencias/videos](https://github.com/alexgabrielrojasleonardo1-art/Capricho-Fuscion/tree/master/docs/evidencias/videos)

---

## Tabla de contenidos

- [Características principales](#características-principales)
- [Arquitectura del sistema](#arquitectura-del-sistema)
- [Módulos y plataformas](#módulos-y-plataformas)
- [Estructura del proyecto](#estructura-del-proyecto)
- [Roles del sistema](#roles-del-sistema)
- [Despliegue en la nube](#despliegue-en-la-nube)
- [Instalación y ejecución local](#instalación-y-ejecución-local)
- [Documentación técnica](#documentación-técnica)

---

## Características principales

- **Catálogo comercial y operativo:** categorías, productos, fotografías persistentes en Supabase Storage, ingredientes, notas internas para mozos y opciones de personalización (modificaciones sin costo y adicionales con precio).
- **Gestión de mesas y atenciones:** estados operativos (`DISPONIBLE`, `OCUPADA`, `RESERVADA`, `LIMPIEZA`, `FUERA_SERVICIO`), asignación de mozos, códigos QR únicos por mesa con descarga/impresión PNG.
- **Pedidos presenciales y Carta QR:** registro idempotente (`Idempotency-Key`), aprobación de pedidos QR por el mozo y conservación de historial sin eliminación física.
- **Cocina y Barra en tiempo real:** generación automática de comandas por estación (`COCINA` / `BARRA`) con actualización instantánea vía Django Channels y WebSockets.
- **Caja, pagos y reportes:** apertura y cierre de caja, pagos totales/parciales idempotentes, cierre de atención con saldo cero y reportes operativos/financieros.

---

## Arquitectura del sistema

```mermaid
flowchart LR
    M["App Móvil Android (Mozo)\nReact Native + Expo"] <-->|"REST + JWT + WSS"| API["Backend Central\nDjango + DRF + Channels + Uvicorn"]
    W["Panel Web (Supervisor, Cocina, Barra, Cajero)\nReact + TypeScript + Vite"] <-->|"REST + JWT + WSS"| API
    QR["Carta QR Pública (Cliente)\nReact + Vite"] -->|"REST Público"| API
    API <-->|"Transaction Pooler (6543)"| DB[("PostgreSQL\nSupabase")]
    API <-->|"TLS"| REDIS[("Redis\nUpstash")]
    API <-->|"Storage API"| ST["Supabase Storage\n(Imágenes)"]
```

---

## Módulos y plataformas

| Componente | Carpeta | Tecnología | Producción |
|---|---|---|---|
| **Backend API y WebSockets** | `backend/` | Django 5.2, DRF, Channels, Uvicorn, SimpleJWT | [capricho-fuscion-api.onrender.com](https://capricho-fuscion-api.onrender.com/health/) |
| **Panel Web Administrativo** | `frontend-web/` | React 19, TypeScript, Vite, Tailwind CSS | [capricho-fuscion.vercel.app](https://capricho-fuscion.vercel.app) |
| **Carta QR Pública** | `carta-qr/` | React 19, TypeScript, Vite | [capricho-fusion-carta-qr.vercel.app](https://capricho-fusion-carta-qr.vercel.app) |
| **Aplicación Móvil Android** | `mobile-app/` | React Native, Expo, Expo SecureStore | [Compilación APK vía Expo EAS](https://expo.dev/accounts/capricho-fusion/projects/capricho-fusion/builds/43f25050-e3c4-46ec-a38c-dfb986ba9fd9) |

---

## Estructura del proyecto

```text
Capricho_Fusion/
├── backend/                # API REST, WebSockets, modelos y migraciones Django
│   ├── auditoria/          # Registro inmutable de eventos operativos
│   ├── caja/               # Apertura/cierre de caja y pagos idempotentes
│   ├── catalogo/           # Categorías, productos, opciones e imágenes (Supabase Storage)
│   ├── comandas/           # Comandas por estación y consumidor WebSocket
│   ├── config/             # Configuración Django, ASGI, health check y reportes
│   ├── operacion/          # Mesas, tokens QR y atenciones
│   ├── pedidos/            # Pedidos presenciales, Carta QR y personalizaciones
│   └── usuarios/           # Usuario personalizado, 5 roles y control de acceso
├── frontend-web/           # Panel web administrativo y operativo
├── carta-qr/               # Carta digital pública para clientes
├── mobile-app/             # Aplicación móvil Android para mozos
├── docs/                   # Documentación técnica y evidencias en video
│   └── evidencias/videos/  # Video demostrativo del sistema
├── render.yaml             # Blueprint de despliegue para Render
├── requirements.txt        # Dependencias Python del backend
└── .env.example            # Plantilla segura de variables de entorno
```

---

## Roles del sistema

| Rol | Plataforma principal | Responsabilidades |
|---|---|---|
| **Supervisor** | Panel Web | Administración de usuarios, roles, catálogo, mesas, reportes y supervisión general |
| **Mozo** | App Móvil Android | Gestión de mesas, inicio de atenciones, toma de pedidos, personalizaciones y aprobación QR |
| **Cocina** | Panel Web | Recepción y avance de comandas de alimentos (`PENDIENTE` → `EN_PREPARACION` → `LISTA`) |
| **Barra** | Panel Web | Recepción y avance de comandas de bebidas |
| **Cajero** | Panel Web | Gestión de caja, registro de pagos, consulta de saldos y cierre de atenciones |

---

## Despliegue en la nube

- **Backend (Render):** Blueprint definido en [`render.yaml`](render.yaml) ejecutando `collectstatic`, `migrate`, `seed_roles`, `seed_role_permissions`, `seed_supervisor` y `uvicorn config.asgi:application`.
- **Base de datos y Storage (Supabase):** PostgreSQL vía Transaction Pooler (puerto `6543`, `CONN_MAX_AGE=0`, `DISABLE_SERVER_SIDE_CURSORS=True`) y bucket público `productos` en Supabase Storage.
- **WebSockets (Upstash Redis):** capa de canales compartida para eventos en tiempo real.
- **Frontends (Vercel):** despliegues independientes para `frontend-web/` y `carta-qr/`.

---

## Instalación y ejecución local

### 1. Variables de entorno

Copia `.env.example` como `.env` en la raíz del proyecto y completa tus valores locales (sin subir `.env` a Git):

```powershell
Copy-Item .env.example .env
```

### 2. Backend (Django + ASGI)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r ..\requirements.txt
python manage.py migrate
python manage.py seed_roles
python manage.py seed_role_permissions
uvicorn config.asgi:application --reload --port 8000
```

### 3. Panel Web y Carta QR

```powershell
# Panel Administrativo
cd frontend-web
npm install
npm run dev

# Carta QR
cd carta-qr
npm install
npm run dev
```

### 4. Aplicación Móvil (Expo)

```powershell
cd mobile-app
npm install
npm start
```

---

## Documentación técnica

- [Índice de documentación](docs/README.md)
- [Configuración de Supabase](docs/configuracion-supabase.md)
- [Guía de despliegue](docs/despliegue.md)
- [Evidencia en video](docs/evidencias/videos/README.md)
