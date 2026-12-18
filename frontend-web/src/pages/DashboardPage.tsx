import { useCallback, useEffect, useState } from "react";
import type { ReactNode } from "react";
import { Activity, ArrowUpRight, BookOpen, ClipboardList, Command, RefreshCw, Table2, Utensils } from "lucide-react";
import { Link } from "react-router-dom";
import { apiList, ApiError } from "../api/client";
import type { Atencion, Comanda as ComandaType, Mesa, Pedido } from "../api/types";
import { useAuth } from "../auth/AuthContext";

export function DashboardPage() {
  const { hasAnyRole } = useAuth();
  const [mesas, setMesas] = useState<Mesa[]>([]);
  const [atenciones, setAtenciones] = useState<Atencion[]>([]);
  const [pedidos, setPedidos] = useState<Pedido[]>([]);
  const [comandas, setComandas] = useState<ComandaType[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const canReadOperation = hasAnyRole("propietario", "gerente", "supervisor", "mozo", "contador", "auditor");
  const canReadOrders = hasAnyRole("propietario", "gerente", "supervisor", "mozo", "cajero", "contador", "auditor");
  const canReadCommands = hasAnyRole("propietario", "gerente", "supervisor", "mozo", "cocina", "barra");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    const [mesaResult, attentionResult, orderResult, commandResult] = await Promise.allSettled([
      canReadOperation ? apiList<Mesa>("/operacion/mesas/") : Promise.resolve([]),
      canReadOperation ? apiList<Atencion>("/operacion/atenciones/") : Promise.resolve([]),
      canReadOrders ? apiList<Pedido>("/pedidos/") : Promise.resolve([]),
      canReadCommands ? apiList<ComandaType>("/comandas/") : Promise.resolve([]),
    ]);
    if (mesaResult.status === "fulfilled") setMesas(mesaResult.value);
    else setError((current) => current || messageFor(mesaResult.reason));
    if (attentionResult.status === "fulfilled") setAtenciones(attentionResult.value);
    else setError((current) => current || messageFor(attentionResult.reason));
    if (orderResult.status === "fulfilled") setPedidos(orderResult.value);
    else setError((current) => current || messageFor(orderResult.reason));
    if (commandResult.status === "fulfilled") setComandas(commandResult.value);
    else setError((current) => current || messageFor(commandResult.reason));
    setLoading(false);
  }, [canReadOperation, canReadOrders, canReadCommands]);

  useEffect(() => { void load(); }, [load]);
  useEffect(() => {
    const update = () => void load();
    window.addEventListener("capricho:realtime", update);
    return () => window.removeEventListener("capricho:realtime", update);
  }, [load]);

  const activeAttentions = atenciones.filter((attention) => ["ABIERTA", "PENDIENTE_PAGO", "PAGADA"].includes(attention.estado));
  const openOrders = pedidos.filter((order) => !["ENTREGADO", "ANULADO"].includes(order.estado));
  const pendingCommands = comandas.filter((command) => !["ENTREGADA", "ANULADA"].includes(command.estado));
  const tableCounts = ["DISPONIBLE", "OCUPADA", "RESERVADA", "LIMPIEZA", "FUERA_SERVICIO"].map((state) => ({
    state,
    count: mesas.filter((table) => table.estado === state).length,
  }));
  const orderStatuses = ["CONFIRMADO", "EN_PREPARACION", "PARCIALMENTE_LISTO", "LISTO", "ENTREGADO"].map((state) => ({
    state,
    count: pedidos.filter((order) => order.estado === state).length,
  }));

  return (
    <>
      <div className="page-heading">
        <div><div className="eyebrow"><Activity size={13} /> CENTRO DE OPERACIONES</div>
          <h1>Resumen del restaurante</h1><p>Estado actual de la operación en Capricho Fuscion.</p></div>
        <button className="button button-secondary" onClick={() => void load()} disabled={loading}><RefreshCw size={14} className={loading ? "spin-icon" : ""} /> Actualizar</button>
      </div>
      {error && <div className="alert alert-error">{error}</div>}
      <div className="stats-grid">
        <Stat icon={<Table2 size={17} />} title="Mesas registradas" value={loading ? "—" : mesas.length} foot={`${mesas.filter((table) => table.estado === "DISPONIBLE").length} disponibles`} />
        <Stat icon={<Utensils size={17} />} title="Atenciones abiertas" value={loading ? "—" : activeAttentions.length} foot="Atenciones en curso" />
        <Stat icon={<ClipboardList size={17} />} title="Pedidos activos" value={loading ? "—" : openOrders.length} foot="Pendientes de entrega" />
        <Stat icon={<Command size={17} />} title="Comandas en curso" value={loading ? "—" : pendingCommands.length} foot="Cocina y barra" />
      </div>
      <div className="dashboard-grid">
        <section className="panel">
          <div className="panel-heading"><div><h2>Estado de mesas</h2><p>Disponibilidad actual</p></div><Link to="/mesas" className="button-link">Ver mesas <ArrowUpRight size={13} /></Link></div>
          <div className="panel-content"><div className="status-list">{tableCounts.map(({ state, count }) => (
            <div className="status-row" key={state}><span style={{ width: 110 }}>{humanize(state)}</span><div className="status-track"><div className="status-bar"><span style={{ width: `${mesas.length ? count / mesas.length * 100 : 0}%` }} /></div></div><span className="count-chip">{count}</span></div>
          ))}</div></div>
        </section>
        <section className="panel">
          <div className="panel-heading"><div><h2>Pedidos por estado</h2><p>Seguimiento del servicio</p></div><Link to="/pedidos" className="button-link">Abrir pedidos <ArrowUpRight size={13} /></Link></div>
          <div className="panel-content"><div className="status-list">{orderStatuses.map(({ state, count }) => (
            <div className="status-row" key={state}><span style={{ width: 125 }}>{humanize(state)}</span><div className="status-track"><div className="status-bar"><span style={{ width: `${pedidos.length ? count / pedidos.length * 100 : 0}%` }} /></div></div><span className="count-chip">{count}</span></div>
          ))}</div></div>
        </section>
        <section className="panel">
          <div className="panel-heading"><div><h2>Accesos rápidos</h2><p>Continúa con una tarea</p></div></div>
          <div className="panel-content"><div className="quick-grid">
            {hasAnyRole("propietario", "gerente", "supervisor") && <QuickLink to="/catalogo" icon={<BookOpenIcon />} title="Administrar catálogo" text="Productos y categorías" />}
            {hasAnyRole("propietario", "gerente", "supervisor", "mozo") && <QuickLink to="/mesas" icon={<Table2 size={17} />} title="Abrir una atención" text="Asignar mesa y mozo" />}
            {hasAnyRole("propietario", "gerente", "supervisor", "mozo") && <QuickLink to="/pedidos" icon={<ClipboardList size={17} />} title="Registrar pedido" text="Agregar productos a una atención" />}
            {hasAnyRole("propietario", "gerente", "supervisor", "mozo", "cocina", "barra") && <QuickLink to="/comandas" icon={<ChefHatIcon />} title="Ver comandas" text="Preparación por estación" />}
            {!hasAnyRole("propietario", "gerente", "supervisor", "mozo", "cocina", "barra") && <p className="muted">Tu rol puede consultar los datos disponibles desde el menú.</p>}
          </div></div>
        </section>
        <section className="panel">
          <div className="panel-heading"><div><h2>Comandas pendientes</h2><p>Cola de preparación actual</p></div><Link to="/comandas" className="button-link">Ir a estación <ArrowUpRight size={13} /></Link></div>
          <div className="panel-content">
            {loading ? <div className="loading-line"><span className="spinner" /> Cargando…</div> : pendingCommands.length === 0 ? <div className="table-empty">No hay comandas pendientes.</div> :
              <div className="status-list">{pendingCommands.slice(0, 5).map((command) => <div className="status-row" key={command.id}><span><strong>#{command.id}</strong> · Mesa {command.mesa_numero}</span><span className="badge badge-accent">{command.estacion_codigo}</span><span className="badge">{humanize(command.estado)}</span></div>)}</div>}
          </div>
        </section>
      </div>
    </>
  );
}

function Stat({ icon, title, value, foot }: { icon: ReactNode; title: string; value: number | string; foot: string }) {
  return <article className="stat-card"><div className="stat-top"><span>{title}</span><span className="stat-icon">{icon}</span></div><div className="stat-value">{value}</div><div className="stat-foot">{foot}</div></article>;
}

function QuickLink({ to, icon, title, text }: { to: string; icon: ReactNode; title: string; text: string }) {
  return <Link to={to} className="quick-link"><span className="quick-link-icon">{icon}</span><span><strong>{title}</strong><small>{text}</small></span></Link>;
}

function messageFor(reason: unknown) {
  return reason instanceof ApiError ? reason.message : "No se pudo cargar la información operativa.";
}

function humanize(value: string) { return value.toLowerCase().replaceAll("_", " ").replace(/\b\w/g, (letter) => letter.toUpperCase()); }
function BookOpenIcon() { return <BookOpen size={17} />; }
function ChefHatIcon() { return <Command size={17} />; }
