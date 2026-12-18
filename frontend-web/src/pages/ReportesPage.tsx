import { useCallback, useEffect, useState } from "react";
import { BarChart3, Banknote, Calendar, RefreshCw } from "lucide-react";
import { ApiError, apiRequest, formatDate, money } from "../api/client";

type ResumenReporte = {
  desde: string;
  hasta: string;
  total_recaudado: string;
  cantidad_pagos: number;
  pagos_por_metodo: { metodo: string; cantidad: number; total: string }[];
  pedidos_por_estado: { estado: string; cantidad: number }[];
  top_productos: { nombre_producto: string; cantidad: number; total: string }[];
  comandas_por_estacion: { estacion: string; estado: string; cantidad: number }[];
  cajas_cerradas: {
    id: number;
    abierta_en: string;
    cerrada_en: string;
    monto_apertura: string;
    monto_esperado: string;
    monto_declarado: string;
    diferencia: string;
  }[];
};

function todayISO() {
  return new Date().toISOString().slice(0, 10);
}

export function ReportesPage() {
  const [desde, setDesde] = useState(todayISO);
  const [hasta, setHasta] = useState(todayISO);
  const [data, setData] = useState<ResumenReporte | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const result = await apiRequest<ResumenReporte>(`/reportes/resumen/?desde=${desde}&hasta=${hasta}`);
      setData(result);
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : "No se pudieron cargar los reportes.");
    } finally {
      setLoading(false);
    }
  }, [desde, hasta]);

  useEffect(() => { void load(); }, [load]);

  return (
    <>
      <div className="page-heading">
        <div>
          <div className="eyebrow"><BarChart3 size={13} /> ANÁLISIS Y CONTROL</div>
          <h1>Reportes</h1>
          <p>Resumen de recaudación, productos vendidos, comandas y cierres de caja.</p>
        </div>
        <div className="page-actions">
          <label className="filter-check"><Calendar size={14} /><input type="date" value={desde} onChange={(e) => setDesde(e.target.value)} /></label>
          <label className="filter-check"><Calendar size={14} /><input type="date" value={hasta} onChange={(e) => setHasta(e.target.value)} /></label>
          <button className="button button-secondary" onClick={() => void load()} disabled={loading}>
            <RefreshCw size={14} className={loading ? "spin-icon" : ""} /> Actualizar
          </button>
        </div>
      </div>

      {error && <div className="alert alert-error" role="alert">{error}</div>}

      {data && (
        <>
          <div className="stats-grid">
            <article className="stat-card">
              <div className="stat-top"><span>Total recaudado</span><span className="stat-icon"><Banknote size={17} /></span></div>
              <div className="stat-value">{money(data.total_recaudado)}</div>
              <div className="stat-foot">{data.cantidad_pagos} pagos registrados</div>
            </article>
            <article className="stat-card">
              <div className="stat-top"><span>Métodos activos</span><span className="stat-icon"><BarChart3 size={17} /></span></div>
              <div className="stat-value">{data.pagos_por_metodo.length}</div>
              <div className="stat-foot">Con movimientos en el rango</div>
            </article>
          </div>

          <div className="dashboard-grid">
            <section className="panel">
              <div className="panel-heading"><div><h2>Pagos por método</h2><p>Distribución de ingresos</p></div></div>
              <div className="panel-content">
                {data.pagos_por_metodo.length === 0 ? <div className="table-empty">Sin pagos en el rango.</div> : (
                  <div className="table-wrap"><table><thead><tr><th>Método</th><th>Pagos</th><th>Total</th></tr></thead><tbody>
                    {data.pagos_por_metodo.map((row) => (
                      <tr key={row.metodo}><td><strong>{row.metodo.replaceAll("_", " ")}</strong></td><td>{row.cantidad}</td><td>{money(row.total)}</td></tr>
                    ))}
                  </tbody></table></div>
                )}
              </div>
            </section>

            <section className="panel">
              <div className="panel-heading"><div><h2>Productos más vendidos</h2><p>Top 10 por cantidad</p></div></div>
              <div className="panel-content">
                {data.top_productos.length === 0 ? <div className="table-empty">Sin ventas en el rango.</div> : (
                  <div className="table-wrap"><table><thead><tr><th>Producto</th><th>Cantidad</th><th>Total</th></tr></thead><tbody>
                    {data.top_productos.map((row) => (
                      <tr key={row.nombre_producto}><td><strong>{row.nombre_producto}</strong></td><td>{row.cantidad}</td><td>{money(row.total)}</td></tr>
                    ))}
                  </tbody></table></div>
                )}
              </div>
            </section>

            <section className="panel">
              <div className="panel-heading"><div><h2>Pedidos por estado</h2><p>Volumen operativo</p></div></div>
              <div className="panel-content">
                {data.pedidos_por_estado.length === 0 ? <div className="table-empty">Sin pedidos en el rango.</div> : (
                  <div className="status-list">{data.pedidos_por_estado.map((row) => (
                    <div className="status-row" key={row.estado}><span>{row.estado.replaceAll("_", " ")}</span><span className="count-chip">{row.cantidad}</span></div>
                  ))}</div>
                )}
              </div>
            </section>

            <section className="panel">
              <div className="panel-heading"><div><h2>Últimos cierres de caja</h2><p>Control de efectivo</p></div></div>
              <div className="panel-content">
                {data.cajas_cerradas.length === 0 ? <div className="table-empty">Aún no hay cajas cerradas.</div> : (
                  <div className="table-wrap"><table><thead><tr><th>Caja</th><th>Cierre</th><th>Esperado</th><th>Declarado</th><th>Diferencia</th></tr></thead><tbody>
                    {data.cajas_cerradas.map((c) => (
                      <tr key={c.id}><td><strong>#{c.id}</strong></td><td>{formatDate(c.cerrada_en)}</td><td>{money(c.monto_esperado)}</td><td>{money(c.monto_declarado)}</td><td>{money(c.diferencia)}</td></tr>
                    ))}
                  </tbody></table></div>
                )}
              </div>
            </section>
          </div>
        </>
      )}
    </>
  );
}
