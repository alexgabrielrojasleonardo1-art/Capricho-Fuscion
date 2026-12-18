import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react-native";
import * as SecureStore from "expo-secure-store";
import App from "./App";

jest.mock("expo-secure-store", () => {
  const store: Record<string, string> = {};
  return {
    getItemAsync: jest.fn((key: string) => Promise.resolve(store[key] ?? null)),
    setItemAsync: jest.fn((key: string, val: string) => {
      store[key] = val;
      return Promise.resolve();
    }),
    deleteItemAsync: jest.fn((key: string) => {
      delete store[key];
      return Promise.resolve();
    }),
  };
});

class MockWebSocket {
  static instances: MockWebSocket[] = [];
  onopen: (() => void) | null = null;
  onmessage: (() => void) | null = null;
  onclose: (() => void) | null = null;
  onerror: (() => void) | null = null;
  close = jest.fn();
  constructor(public url: string, public protocols?: string[]) {
    MockWebSocket.instances.push(this);
  }
}

const mkRes = (data: unknown, status = 200) => ({
  ok: status >= 200 && status < 300,
  status,
  json: async () => data,
  text: async () => JSON.stringify(data),
}) as unknown as Response;

function setupFetchMock() {
  const fetchMock = jest.fn((url: RequestInfo | URL, init?: RequestInit) => {
    const u = String(url);
    if (u.endsWith("/auth/token/") && init?.body?.toString().includes("bad")) {
      return Promise.resolve(mkRes({ detail: "Invalid" }, 401));
    }
    if (u.endsWith("/auth/token/")) {
      return Promise.resolve(mkRes({ access: "acc", refresh: "ref" }, 200));
    }
    if (u.endsWith("/auth/me/")) {
      return Promise.resolve(mkRes({
        username: "mozo1", first_name: "Luis", last_name: "Díaz", roles: [{ codigo: "mozo", nombre: "Mozo" }],
      }, 200));
    }
    if (u.endsWith("/operacion/mesas/")) {
      return Promise.resolve(mkRes([{ id: 1, numero: 1, capacidad: 4, estado: "DISPONIBLE", mozo_asignado: 1 }], 200));
    }
    if (u.endsWith("/operacion/atenciones/")) {
      return Promise.resolve(mkRes([{ id: 5, mesa: 1, mesa_numero: 1, estado: "ABIERTA", mozo_nombre: "Luis" }], 200));
    }
    if (u.endsWith("/catalogo/categorias/")) {
      return Promise.resolve(mkRes([{ id: 1, nombre: "Hamburguesas", activa: true }], 200));
    }
    if (u.endsWith("/catalogo/productos/")) {
      return Promise.resolve(mkRes([{
        id: 10, categoria: 1, nombre: "Clásica", precio: "20.00", disponible: true,
        modalidad_preparacion: "POR_ESTACION", estaciones: [1],
        opciones: [{ id: 9, nombre: "Sin lechuga", tipo: "MODIFICACION", precio_adicional: "0.00", activa: true }],
      }], 200));
    }
    if (u.endsWith("/pedidos/") && init?.method === "POST") {
      return Promise.resolve(mkRes({ id: 50 }, 201));
    }
    if (u.endsWith("/pedidos/")) {
      return Promise.resolve(mkRes([{
        id: 77, atencion: 5, mesa_numero: 1, origen: "QR", estado: "PENDIENTE_APROBACION", total: "20.00",
        lineas: [{ nombre_producto: "Clásica", cantidad: 1, modificaciones: ["Sin lechuga"], observacion: "" }],
      }], 200));
    }
    if (u.includes("/aprobar/")) {
      return Promise.resolve(mkRes({ id: 77, estado: "CONFIRMADO" }, 200));
    }
    if (u.includes("/anular/")) {
      return Promise.resolve(mkRes({ id: 77, estado: "ANULADO" }, 200));
    }
    if (u.endsWith("/comandas/")) {
      return Promise.resolve(mkRes([{
        id: 88, mesa_numero: 1, estacion_codigo: "COCINA", estado: "PENDIENTE",
        items: [{ id: 1, nombre_producto: "Clásica", cantidad: 1, modificaciones: ["Sin lechuga"], observacion: "" }],
      }], 200));
    }
    return Promise.resolve(mkRes([], 200));
  });
  (global as unknown as { fetch: typeof fetchMock }).fetch = fetchMock;
  return fetchMock;
}

describe("Mobile App (Mozo y Estaciones)", () => {
  beforeEach(async () => {
    MockWebSocket.instances = [];
    (global as unknown as { WebSocket: typeof MockWebSocket }).WebSocket = MockWebSocket;
    await SecureStore.deleteItemAsync("access");
    await SecureStore.deleteItemAsync("refresh");
    jest.restoreAllMocks();
  });

  it("valida credenciales incorrectas y muestra error de login", async () => {
    setupFetchMock();
    await render(<App />);
    await waitFor(() => expect(screen.getByPlaceholderText("Usuario")).toBeTruthy());
    await fireEvent.changeText(screen.getByPlaceholderText("Usuario"), "mozo1");
    await fireEvent.changeText(screen.getByPlaceholderText("Contraseña"), "bad");
    await fireEvent.press(screen.getByText("Iniciar sesión"));
    await waitFor(() => expect(screen.getByText("Usuario o contraseña incorrectos.")).toBeTruthy());
  }, 10000);

  it("permite al mozo iniciar sesión, seleccionar mesa, personalizar producto con observación y enviar pedido", async () => {
    const fetchMock = setupFetchMock();
    await render(<App />);
    await waitFor(() => expect(screen.getByPlaceholderText("Usuario")).toBeTruthy());
    await fireEvent.changeText(screen.getByPlaceholderText("Usuario"), "mozo1");
    await fireEvent.changeText(screen.getByPlaceholderText("Contraseña"), "mozo123");
    await fireEvent.press(screen.getByText("Iniciar sesión"));
    await waitFor(() => expect(screen.getByText("Hola, Luis")).toBeTruthy());

    await waitFor(() => expect(screen.getByText("Tomar pedido")).toBeTruthy());
    await fireEvent.press(screen.getByText("Tomar pedido"));
    await waitFor(() => expect(screen.getByText("Clásica")).toBeTruthy());
    await fireEvent.press(screen.getByText("Clásica"));
    await waitFor(() => expect(screen.getByText("Sin lechuga")).toBeTruthy());
    await fireEvent.press(screen.getByText("Sin lechuga"));
    await fireEvent.changeText(screen.getByPlaceholderText(/Observaciones/i), "Salsas aparte");
    await fireEvent.press(screen.getByText("Agregar al carrito"));
    await waitFor(() => expect(screen.getByText("Ver carrito")).toBeTruthy());
    await fireEvent.press(screen.getByText("Ver carrito"));
    await waitFor(() => expect(screen.getByText("Confirmar pedido")).toBeTruthy());
    await fireEvent.press(screen.getByText("Confirmar pedido"));
    await waitFor(() => expect(fetchMock).toHaveBeenCalledWith(expect.stringMatching(/\/pedidos\/$/), expect.objectContaining({ method: "POST" })));
  }, 15000);

  it("aprueba y rechaza pedidos QR, recibe actualizaciones WebSocket y cierra sesión", async () => {
    const fetchMock = setupFetchMock();
    await render(<App />);
    await waitFor(() => expect(screen.getByPlaceholderText("Usuario")).toBeTruthy());
    await fireEvent.changeText(screen.getByPlaceholderText("Usuario"), "mozo1");
    await fireEvent.changeText(screen.getByPlaceholderText("Contraseña"), "mozo123");
    await fireEvent.press(screen.getByText("Iniciar sesión"));
    await waitFor(() => expect(screen.getByText("Hola, Luis")).toBeTruthy());

    await fireEvent.press(screen.getByText(/^Pedidos/));
    await waitFor(() => expect(screen.getByText("Aprobar QR")).toBeTruthy());
    await fireEvent.press(screen.getByText("Aprobar QR"));
    await waitFor(() => expect(fetchMock).toHaveBeenCalledWith(expect.stringContaining("/pedidos/77/aprobar/"), expect.anything()));

    await fireEvent.press(screen.getByText("Rechazar"));
    await waitFor(() => expect(fetchMock).toHaveBeenCalledWith(expect.stringContaining("/pedidos/77/anular/"), expect.anything()));

    expect(MockWebSocket.instances.length).toBeGreaterThanOrEqual(1);
    MockWebSocket.instances[0].onopen?.();
    MockWebSocket.instances[0].onmessage?.();

    await fireEvent.press(screen.getByText("Salir"));
    await waitFor(() => expect(screen.getByPlaceholderText("Usuario")).toBeTruthy());
  }, 15000);
});
