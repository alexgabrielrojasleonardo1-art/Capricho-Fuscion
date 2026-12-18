# Aplicación móvil de operación

Cliente React Native + Expo para Mozo, Cocina y Barra. Usa el backend común y almacena los JWT en SecureStore. Las comandas se actualizan por WebSocket y se recuperan desde la API al reconectar.

Para Android Emulator, configura `EXPO_PUBLIC_API_URL=http://10.0.2.2:8000/api` en `mobile-app/.env`. En dispositivo físico usa la dirección LAN del backend. No guardes credenciales de usuarios en el cliente.

Comandos: `npm install`, `npm run typecheck`, `npm run android`. Para preparar paquetes Android con EAS, usa los perfiles `preview` (APK interno) o `production` (Android App Bundle) definidos en `eas.json`.
