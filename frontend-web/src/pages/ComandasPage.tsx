import { useCallback, useEffect, useState } from "react";
import type { ReactNode } from "react";
import { Check, ChefHat, RefreshCw, Send, Soup } from "lucide-react";
import { ApiError, apiList, apiRequest, jsonBody } from "../api/client";
import type { Comanda } from "../api/types";
import { useAuth } from "../auth/AuthContext";

export function ComandasPage() {
  const { hasAnyRole } = useAuth();
  const canAdvance = hasAnyRole("propietario", "gerente", "supervisor", "cocina", "barra");
  const canDeliver = hasAnyRole("propietario", "gerente", "supervisor", "mozo");
  const hasBothStations = hasAnyRole("propietario", "gerente", "supervisor") || (hasAnyRole("cocina") && hasAnyRole("barra"));
  const [commands, setCommands] = useState<Comanda[]>([]);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState<number | null>(null);
  const [error, setError] = useState("");
  const [filter, setFilter] = useState("TODAS");
  const [stateFilter, setStateFilter] = useState("ACTIVAS");

  const load = useCallback(async () => {
    setLoading(true); setError("");
    try { setCommands(await apiList<Comanda>("/comandas/")); }
    catch (reason) { setError(messageFor(reason)); }
    finally { setLoading(false); }
  }, []);

  useEffect(() => { void load(); }, [load]);
  useEffect(() => {
    const update = () => void load();
    window.addEventListener("capricho:realtime", update);
    return () => window.removeEventListener("capricho:realtime", update);
  }, [load]);

  const filtered = commands.filter((command) => {
    const stationMatches = filter === "TODAS" || command.estacion_codigo === filter;
    const stateMatches = stateFilter === "TODAS" || (stateFilter === "ACTIVAS" ? !["ENTREGADA", "ANULADA"].includes(command.estado) : command.estado === stateFilter);
    return stationMatches && stateMatches;
  });

  async function advance(command: Comanda) {
    const estado = command.estado === "PENDIENTE" ? "EN_PREPARACION" : "LISTA";
    setBusyId(command.id); setError("");
    try {
      await apiRequest(`/comandas/${command.id}/avanzar/`, { method: "POST", body: jsonBody({ estado }) });
      await load();
    } catch (reason) { setError(messageFor(reason)); }
    finally { setBusyId(null); }
  }

  async function deliver(command: Comanda) {
    setBusyId(command.id); setError("");
    try {
      await apiRequest(`/comandas/${command.id}/entregar/`, { method: "POST", body: "{}" });
      await load();
    } catch (reason) { setError(messageFor(reason)); }
    finally { setBusyId(null); }
  }

  const pending = commands.filter((command) => command.estado === "PENDIENTE").length;
  const preparing = commands.filter((command) => command.estado === "EN_PREPARACION").length;
  const ready = commands.filter((command) => command.estado === "LISTA").length;

  return <>
    <div className="page-heading"><div><div className="eyebrow"><ChefHat size={13} /> PRODUCCIÓN Y ENTREGA</div><h1>Cocina y barra</h1><p>Comandas agrupadas por estación. Cada cambio se registra y se comparte en tiempo real.</p></div>
      <button className="button button-secondary" onClick={() => void load()} disabled={loading}><RefreshCw size={14} /> Actualizar</button></div>
    {error && <div className="alert alert-error" role="alert">{error}</div>}
    <div className="command-summary"><Summary icon={<Soup size={16} />} label="Pendientes" count={pending} tone="amber" /><Summary icon={<ChefHat size={16} />} label="En preparación" count={preparing} tone="accent" /><Summary icon={<Check size={16} />} label="Listas para entregar" count={ready} tone="green" /></div>
    <div className="toolbar command-toolbar"><div className="status-filter-list">{(hasBothStations ? ["TODAS", "COCINA", "BARRA"] : hasAnyRole("cocina") ? ["COCINA"] : hasAnyRole("barra") ? ["BARRA"] : ["TODAS", "COCINA", "BARRA"]).map((station) => <button key={station} className={filter === station ? "filter-pill filter-active" : "filter-pill"} onClick={() => setFilter(station)}>{station === "TODAS" ? "Todas las estaciones" : station}</button>)}</div><select className="command-state-filter" value={stateFilter} onChange={(e) => setStateFilter(e.target.value)}><option value="ACTIVAS">Activas</option><option value="TODAS">Todos los estados</option><option value="PENDIENTE">Pendiente</option><option value="EN_PREPARACION">En preparación</option><option value="LISTA">Lista</option><option value="ENTREGADA">Entregada</option><option value="ANULADA">Anulada</option></select></div>
    {loading ? <div className="panel"><div className="loading-line"><span className="spinner" /> Cargando comandas…</div></div> : filtered.length === 0 ? <div className="panel table-empty"><strong>La estación está al día</strong>No hay comandas para mostrar con este filtro.</div> : <div className="command-grid">{filtered.map((command) => <article className={`command-card command-${command.estado.toLowerCase()}`} key={command.id}>
      <div className="command-card-header"><div className="command-station"><span className={`station-symbol station-${command.estacion_codigo.toLowerCase()}`}>{command.estacion_codigo === "COCINA" ? <ChefHat size={17} /> : <Soup size={17} />}</span><div><span className="command-label">COMANDA #{command.id}</span><h2>{command.estacion_codigo}</h2></div></div><span className={`badge ${command.estado === "LISTA" ? "badge-green" : command.estado === "ANULADA" ? "badge-red" : command.estado === "ENTREGADA" ? "" : "badge-amber"}`}>{command.estado.replaceAll("_", " ")}</span></div>
      <div className="command-meta"><span>Mesa <strong>{command.mesa_numero}</strong></span><span>Pedido <strong>#{command.pedido}</strong></span><span>{new Date(command.creada_en).toLocaleTimeString("es-PE", { hour: "2-digit", minute: "2-digit" })}</span></div>
      <div className="command-items">{command.items.map((item) => <div className="command-item" key={item.id}><span className="command-quantity">{item.cantidad}×</span><div><strong>{item.nombre_producto}</strong>{item.modificaciones && item.modificaciones.length > 0 && <div style={{ display: "flex", flexWrap: "wrap", gap: 4, marginTop: 4 }}>{item.modificaciones.map((mod, idx) => <span key={idx} className="badge badge-amber" style={{ fontSize: 11 }}>{mod}</span>)}</div>}{item.observacion && <small style={{ display: "block", marginTop: 3, color: "#9b2c2c", fontWeight: 600 }}>Obs: {item.observacion}</small>}</div></div>)}</div>
      {(canAdvance && ["PENDIENTE", "EN_PREPARACION"].includes(command.estado) || canDeliver && command.estado === "LISTA") && <div className="command-actions">
        {canAdvance && ["PENDIENTE", "EN_PREPARACION"].includes(command.estado) && <button className="button button-primary" disabled={busyId === command.id} onClick={() => void advance(command)}>{command.estado === "PENDIENTE" ? <><ChefHat size={14} /> Iniciar preparación</> : <><Check size={14} /> Marcar lista</>}</button>}
        {canDeliver && command.estado === "LISTA" && <button className="button button-secondary" disabled={busyId === command.id} onClick={() => void deliver(command)}><Send size={14} /> Confirmar entrega</button>}
      </div>}
    </article>)}</div>}
  </>;
}

function Summary({ icon, label, count, tone }: { icon: ReactNode; label: string; count: number; tone: string }) {
  return <div className={`command-summary-card tone-${tone}`}><span className="summary-icon">{icon}</span><div><span>{label}</span><strong>{count}</strong></div></div>;
}

function messageFor(reason: unknown) { return reason instanceof ApiError ? reason.message : "No se pudo cargar o actualizar la comanda."; }
