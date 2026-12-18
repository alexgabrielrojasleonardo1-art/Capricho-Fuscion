// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { LoginPage } from "./LoginPage";
import { CatalogPage } from "./CatalogPage";
import { PedidosPage } from "./PedidosPage";
import { CajaPage } from "./CajaPage";
import { UsuariosPage } from "./UsuariosPage";
import { ReportesPage } from "./ReportesPage";

const mockAuth = {
  user: { id: 1, username: "sup", first_name: "Ana", last_name: "López", is_superuser: false, roles: [{ codigo: "supervisor", nombre: "Supervisor" }] },
  loading: false,
  login: vi.fn(),
  logout: vi.fn(),
  hasAnyRole: (...roles: string[]) => roles.includes("supervisor"),
};

vi.mock("../auth/AuthContext", () => ({
  useAuth: () => mockAuth,
}));

describe("Páginas de frontend-web", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("LoginPage valida envío de credenciales y muestra error", async () => {
    mockAuth.user = null as unknown as typeof mockAuth.user;
    mockAuth.login.mockRejectedValueOnce(new Error("Credenciales inválidas"));
    render(<MemoryRouter><LoginPage /></MemoryRouter>);
    fireEvent.change(screen.getByLabelText("Usuario"), { target: { value: "sup" } });
    fireEvent.change(screen.getByLabelText("Contraseña"), { target: { value: "badpass" } });
    fireEvent.click(screen.getByRole("button", { name: /Iniciar sesión/i }));
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toContain("Credenciales inválidas");
    mockAuth.user = { id: 1, username: "sup", first_name: "Ana", last_name: "López", is_superuser: false, roles: [{ codigo: "supervisor", nombre: "Supervisor" }] };
  });

  it("CatalogPage carga categorías, productos y abre modal de nuevo producto", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation((url) => {
      const u = String(url);
      if (u.includes("/catalogo/categorias/")) return Promise.resolve(new Response(JSON.stringify([{ id: 1, nombre: "Hamburguesas", descripcion: "", activa: true }]), { status: 200 }));
      if (u.includes("/catalogo/productos/")) return Promise.resolve(new Response(JSON.stringify([{ id: 10, categoria: 1, categoria_nombre: "Hamburguesas", nombre: "Clásica", descripcion: "Rica", ingredientes: "Carne", descripcion_interna: "4 min", precio: "20.00", disponible: true, imagen_url: "", modalidad_preparacion: "POR_ESTACION", estaciones: [1], estaciones_detalle: ["COCINA"], opciones: [] }]), { status: 200 }));
      if (u.includes("/catalogo/estaciones/")) return Promise.resolve(new Response(JSON.stringify([{ id: 1, codigo: "COCINA", nombre: "Cocina", activa: true }]), { status: 200 }));
      return Promise.resolve(new Response("[]", { status: 200 }));
    });
    render(<MemoryRouter><CatalogPage /></MemoryRouter>);
    expect(await screen.findByText("Clásica")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /Producto/i }));
    expect(screen.getByText("Nuevo producto")).toBeTruthy();
  });

  it("PedidosPage abre personalizador al seleccionar producto", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation((url) => {
      const u = String(url);
      if (u.includes("/operacion/atenciones/")) return Promise.resolve(new Response(JSON.stringify([{ id: 5, mesa: 1, mesa_numero: 1, mozo: 1, mozo_nombre: "Mozo", estado: "ABIERTA", iniciada_en: "2026-12-18T10:00:00Z" }]), { status: 200 }));
      if (u.includes("/catalogo/productos/")) return Promise.resolve(new Response(JSON.stringify([{ id: 10, categoria: 1, categoria_nombre: "Hamburguesas", nombre: "Clásica", descripcion: "Carne", ingredientes: "Lechuga, tomate", descripcion_interna: "Nota", precio: "20.00", disponible: true, imagen_url: "", modalidad_preparacion: "POR_ESTACION", estaciones: [1], estaciones_detalle: ["COCINA"], opciones: [{ id: 99, nombre: "Sin lechuga", tipo: "MODIFICACION", precio_adicional: "0.00", habilitada_qr: true, activa: true }] }]), { status: 200 }));
      return Promise.resolve(new Response("[]", { status: 200 }));
    });
    render(<MemoryRouter><PedidosPage /></MemoryRouter>);
    fireEvent.click(await screen.findByRole("button", { name: /Nuevo pedido/i }));
    fireEvent.click(await screen.findByRole("button", { name: /\+ Clásica/i }));
    expect(await screen.findByText("Sin lechuga")).toBeTruthy();
  });

  it("CajaPage muestra estado de caja y saldos", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation((url) => {
      const u = String(url);
      if (u.includes("/caja/cajas/actual/")) return Promise.resolve(new Response(JSON.stringify({ id: 1, estado: "ABIERTA", abierta_por: 1, abierta_en: "2026-12-18T10:00:00Z", monto_apertura: "100.00" }), { status: 200 }));
      if (u.includes("/caja/pagos/atenciones-abiertas/")) return Promise.resolve(new Response(JSON.stringify([{ atencion_id: 5, mesa_numero: 1, mozo_nombre: "Mozo", estado: "ABIERTA", total_consumo: "20.00", total_pagado: "0.00", saldo_pendiente: "20.00" }]), { status: 200 }));
      return Promise.resolve(new Response("[]", { status: 200 }));
    });
    render(<MemoryRouter><CajaPage /></MemoryRouter>);
    expect(await screen.findByText(/Caja abierta #1/i)).toBeTruthy();
    expect(screen.getByText(/Registrar pago/i)).toBeTruthy();
  });

  it("UsuariosPage renderiza usuarios y roles", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation((url) => {
      const u = String(url);
      if (u.includes("/usuarios/usuarios/")) return Promise.resolve(new Response(JSON.stringify([{ id: 2, username: "mozo1", first_name: "Luis", last_name: "Diaz", email: "", is_active: true, is_superuser: false, date_joined: "2026-12-18T10:00:00Z", roles: [{ id: 3, codigo: "mozo", nombre: "Mozo" }] }]), { status: 200 }));
      if (u.includes("/usuarios/roles/")) return Promise.resolve(new Response(JSON.stringify([{ id: 3, codigo: "mozo", nombre: "Mozo" }]), { status: 200 }));
      return Promise.resolve(new Response("[]", { status: 200 }));
    });
    render(<MemoryRouter><UsuariosPage /></MemoryRouter>);
    expect(await screen.findByText("mozo1")).toBeTruthy();
  });

  it("ReportesPage muestra recaudación y top productos", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(JSON.stringify({
        desde: "2026-12-18", hasta: "2026-12-18", total_recaudado: "150.00", cantidad_pagos: 3,
        pagos_por_metodo: [{ metodo: "EFECTIVO", cantidad: 3, total: "150.00" }],
        pedidos_por_estado: [{ estado: "ENTREGADO", cantidad: 3 }],
        top_productos: [{ nombre_producto: "Lomo Saltado", cantidad: 4, total: "140.00" }],
        comandas_por_estacion: [], cajas_cerradas: [],
      }), { status: 200 }),
    );
    render(<MemoryRouter><ReportesPage /></MemoryRouter>);
    await waitFor(() => expect(screen.getByText("Lomo Saltado")).toBeTruthy());
  });
});
