// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, apiRequest } from "./client";

describe("apiRequest", () => {
  afterEach(() => {
    vi.restoreAllMocks();
    sessionStorage.clear();
  });

  it("renueva el token JWT automáticamente ante 401 y reintenta la petición", async () => {
    sessionStorage.setItem("capricho.access", "expired-token");
    sessionStorage.setItem("capricho.refresh", "valid-refresh");

    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(new Response(null, { status: 401 }))
      .mockResolvedValueOnce(new Response(JSON.stringify({ access: "new-access" }), { status: 200 }))
      .mockResolvedValueOnce(new Response(JSON.stringify({ ok: true }), { status: 200 }));

    const result = await apiRequest<{ ok: boolean }>("/auth/me/");
    expect(result).toEqual({ ok: true });
    expect(sessionStorage.getItem("capricho.access")).toBe("new-access");
    expect(fetchMock).toHaveBeenCalledTimes(3);
  });

  it("lanza ApiError con el detalle de validación del servidor", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(JSON.stringify({ detail: "Credenciales inválidas." }), { status: 400 }),
    );
    await expect(apiRequest("/auth/token/", { method: "POST", body: "{}" })).rejects.toThrow(ApiError);
  });

  it("incluye la URL exacta cuando falla la conexión de red", async () => {
    vi.spyOn(globalThis, "fetch").mockRejectedValueOnce(new TypeError("Failed to fetch"));
    await expect(apiRequest("/auth/token/")).rejects.toThrow(/\/api\/auth\/token\/.*Failed to fetch/);
  });
});
