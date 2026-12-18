# Carta QR

Cliente React para la carta pública. El QR de cada mesa apunta a la URL de este sitio con `?mesa=<qr_token>`; el backend entrega la carta y registra solicitudes pendientes, sin pagos en línea. El token de seguimiento que devuelve el backend es el único identificador usado para consultar el estado público del pedido.

Para desarrollo, configurar `VITE_API_URL` sólo si se utiliza un backend distinto al proxy local de Vite. Ejecutar `npm install`, luego `npm run dev`. El backend debe estar disponible en `http://127.0.0.1:8000`.
