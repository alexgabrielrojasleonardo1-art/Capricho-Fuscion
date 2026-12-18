// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import App from "./App";

describe("Carta QR App", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
    window.history.replaceState({}, "", "/");
  });

  it("muestra catálogo, permite personalizar, calcular total y enviar pedido con Idempotency-Key", async () => {
    window.history.replaceState({}, "", "/?mesa=11111111-1111-4111-8111-111111111111");
    const fetchMock = vi.spyOn(globalThis, "fetch").mockImplementation((url, init) => {
      const u = String(url);
      if (u.includes("/menu/")) {
        return Promise.resolve(new Response(JSON.stringify({
          mesa: { numero: 4, token: "11111111-1111-4111-8111-111111111111" },
          categorias: [{
            id: 1,
            nombre: "Hamburguesas",
            productos: [{
              id: 10,
              nombre: "Clásica",
              descripcion: "Carne a la parrilla",
              ingredientes: "Carne, lechuga",
              precio: "20.00",
              imagen_url: "",
              modalidad_preparacion: "POR_ESTACION",
              opciones: [{ id: 5, nombre: "Queso extra", tipo: "ADICIONAL", precio_adicional: "3.50" }],
            }],
          }],
        }), { status: 200 }));
      }
      if (u.includes("/pedidos/") && init?.method === "POST") {
        return Promise.resolve(new Response(JSON.stringify({ token_seguimiento: "22222222-2222-4222-8222-222222222222" }), { status: 201 }));
      }
      if (u.includes("/seguimiento/")) {
        return Promise.resolve(new Response(JSON.stringify({
          id: 77, estado: "PENDIENTE_APROBACION", mesa: 4, total: "23.50", actualizado_en: "2026-12-18T15:00:00Z",
        }), { status: 200 }));
      }
      return Promise.resolve(new Response("{}", { status: 200 }));
    });

    render(<App />);
    expect(await screen.findByText("Clásica")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Agregar +" }));
    fireEvent.click(screen.getByRole("button", { name: /Queso extra/i }));
    expect(screen.getByText("S/ 23.50")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Enviar pedido" }));
    await waitFor(() => expect(screen.getAllByText(/Esperando confirmación del mozo/i).length).toBeGreaterThan(0));
    const postCall = fetchMock.mock.calls.find((c) => String(c[0]).includes("/pedidos/"));
    expect((postCall?.[1]?.headers as Record<string, string>)["Idempotency-Key"]).toBeTruthy();
  });
});
