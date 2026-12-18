import { useCallback, useEffect, useMemo, useState } from "react";
import type { FormEvent } from "react";
import { Check, CircleAlert, Clock3, Copy, Download, Plus, Printer, QrCode, RefreshCw, Users, X } from "lucide-react";
import QRCode from "qrcode";
import { ApiError, apiList, apiRequest, jsonBody } from "../api/client";
import type { Atencion, Mesa, MozoOption } from "../api/types";
import { useAuth } from "../auth/AuthContext";

const QR_BASE_URL = (import.meta.env.VITE_QR_URL || "https://capricho-fusion-carta-qr.vercel.app").replace(/\/$/, "");
const stateNames: Record<Mesa["estado"], string> = {
  DISPONIBLE: "Disponible", OCUPADA: "Ocupada", RESERVADA: "Reservada", LIMPIEZA: "Limpieza", FUERA_SERVICIO: "Fuera de servicio",
};

export function MesasPage() {
  const { hasAnyRole } = useAuth();
  const canConfigure = hasAnyRole("propietario", "gerente", "supervisor");
  const canCancelAttention = hasAnyRole("propietario", "gerente");
  const isWaiter = hasAnyRole("mozo");
  const [tables, setTables] = useState<Mesa[]>([]);
  const [attentions, setAttentions] = useState<Atencion[]>([]);
  const [waiters, setWaiters] = useState<MozoOption[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState<number | null>(null);
  const [number, setNumber] = useState("");
  const [capacity, setCapacity] = useState("4");
  const [stateFilter, setStateFilter] = useState("TODAS");
  const [qrModalMesa, setQrModalMesa] = useState<Mesa | null>(null);
  const [qrDataUrl, setQrDataUrl] = useState("");

  const load = useCallback(async () => {
    setLoading(true); setError("");
    try {
      const [nextTables, nextAttentions] = await Promise.all([
        apiList<Mesa>("/operacion/mesas/"), apiList<Atencion>("/operacion/atenciones/"),
      ]);
      setTables(nextTables); setAttentions(nextAttentions);
      if (canConfigure) {
        try { setWaiters(await apiList<MozoOption>("/operacion/mesas/mozos-disponibles/")); }
        catch { setWaiters([]); }
      }
    } catch (reason) { setError(messageFor(reason)); }
    finally { setLoading(false); }
  }, [canConfigure]);

  useEffect(() => { void load(); }, [load]);
  useEffect(() => {
    const update = () => void load();
    window.addEventListener("capricho:realtime", update);
    return () => window.removeEventListener("capricho:realtime", update);
  }, [load]);

  const currentAttentionByTable = useMemo(() => {
    const map = new Map<number, Atencion>();
    attentions.filter((attention) => ["ABIERTA", "PENDIENTE_PAGO", "PAGADA"].includes(attention.estado))
      .forEach((attention) => map.set(attention.mesa, attention));
    return map;
  }, [attentions]);
  const visibleTables = tables.filter((table) => stateFilter === "TODAS" || table.estado === stateFilter);
  const counts = Object.keys(stateNames).map((state) => ({ state, count: tables.filter((table) => table.estado === state).length }));

  async function saveTable(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setSaving(true); setError(""); setSuccess("");
    try {
      await apiRequest(editing ? `/operacion/mesas/${editing}/` : "/operacion/mesas/", {
        method: editing ? "PATCH" : "POST", body: jsonBody({ numero: Number(number), capacidad: Number(capacity) }),
      });
      setFormOpen(false); setEditing(null); setNumber(""); setCapacity("4");
      setSuccess(editing ? "Mesa actualizada." : "Mesa registrada."); await load();
    } catch (reason) { setError(messageFor(reason)); }
    finally { setSaving(false); }
  }

  async function assignWaiter(tableId: number, waiterId: number) {
    setError(""); setSuccess("");
    try {
      await apiRequest(`/operacion/mesas/${tableId}/asignar-mozo/`, { method: "POST", body: jsonBody({ mozo_id: waiterId }) });
      setSuccess("Mozo asignado a la mesa."); await load();
    } catch (reason) { setError(messageFor(reason)); }
  }

  async function startAttention(table: Mesa) {
    setError(""); setSuccess("");
    try {
      await apiRequest(`/operacion/mesas/${table.id}/iniciar-atencion/`, { method: "POST", body: "{}" });
      setSuccess(`Atención iniciada para la mesa ${table.numero}.`); await load();
    } catch (reason) { setError(messageFor(reason)); }
  }

  async function transition(table: Mesa, next: string) {
    setError(""); setSuccess("");
    try {
      await apiRequest(`/operacion/mesas/${table.id}/transicionar/`, { method: "POST", body: jsonBody({ estado: next }) });
      setSuccess(`Mesa ${table.numero}: ${stateNames[next as Mesa["estado"]]}.`); await load();
    } catch (reason) { setError(messageFor(reason)); }
  }

  async function cancelAttention(attention: Atencion) {
    if (!window.confirm(`¿Anular la atención de la mesa ${attention.mesa_numero}? Sólo se permite si aún no tiene pedidos ni pagos.`)) return;
    setError(""); setSuccess("");
    try {
      await apiRequest(`/operacion/atenciones/${attention.id}/anular/`, { method: "POST", body: "{}" });
      setSuccess("Atención anulada; mesa enviada a limpieza."); await load();
    } catch (reason) { setError(messageFor(reason)); }
  }

  function editTable(table: Mesa) { setEditing(table.id); setNumber(String(table.numero)); setCapacity(String(table.capacidad)); setFormOpen(true); }

  async function openQrModal(table: Mesa) {
    setQrModalMesa(table);
    const url = `${QR_BASE_URL}/?mesa=${table.qr_token}`;
    const dataUrl = await QRCode.toDataURL(url, { width: 320, margin: 2 });
    setQrDataUrl(dataUrl);
  }

  async function regenerateQr(table: Mesa) {
    if (!window.confirm(`¿Regenerar el código QR de la Mesa ${table.numero}? El QR impreso anterior dejará de funcionar.`)) return;
    setError(""); setSuccess("");
    try {
      const updated = await apiRequest<Mesa>(`/operacion/mesas/${table.id}/regenerar-qr/`, { method: "POST", body: "{}" });
      setSuccess(`QR de Mesa ${table.numero} regenerado.`);
      await load();
      await openQrModal(updated);
    } catch (reason) { setError(messageFor(reason)); }
  }

  async function copyQrLink(table: Mesa) {
    const url = `${QR_BASE_URL}/?mesa=${table.qr_token}`;
    await navigator.clipboard.writeText(url);
    setSuccess(`Enlace QR de Mesa ${table.numero} copiado.`);
  }

  function printQr(table: Mesa) {
    const win = window.open("", "_blank", "width=420,height=520");
    if (!win) return;
    win.document.write(`<html><body style="font-family:sans-serif;text-align:center;padding:24px;"><h2>Capricho Fuscion</h2><h3>Mesa ${table.numero}</h3><img src="${qrDataUrl}" style="width:260px;height:260px;"/><p style="font-size:12px;word-break:break-all;">${QR_BASE_URL}/?mesa=${table.qr_token}</p><script>window.print();</script></body></html>`);
    win.document.close();
  }

  return <>
    <div className="page-heading"><div><div className="eyebrow"><Users size={13} /> SALÓN Y ATENCIÓN</div><h1>Mesas</h1><p>Disponibilidad, asignación de mozos y atenciones abiertas.</p></div>
      {canConfigure && <button className="button button-primary" onClick={() => { setEditing(null); setNumber(""); setCapacity("4"); setFormOpen(true); }}><Plus size={15} /> Registrar mesa</button>}</div>
    {error && <div className="alert alert-error" role="alert">{error}</div>}{success && <div className="alert alert-info">{success}</div>}
    <div className="state-summary">{counts.map(({ state, count }) => <button key={state} className={`state-summary-item ${stateFilter === state ? "summary-active" : ""}`} onClick={() => setStateFilter(stateFilter === state ? "TODAS" : state)}><span className={`state-dot state-${state.toLowerCase()}`} /><span>{stateNames[state as Mesa["estado"]]}</span><strong>{count}</strong></button>)}</div>
    {formOpen && <div className="modal-backdrop"><form className="modal-card modal-card-compact" onSubmit={saveTable}><div className="modal-heading"><div><h2>{editing ? "Configurar mesa" : "Registrar mesa"}</h2><p>El número de mesa debe ser único.</p></div><button className="icon-button" type="button" onClick={() => setFormOpen(false)} aria-label="Cerrar"><X size={18} /></button></div>
      <div className="form-grid"><div className="form-field"><label className="field-label">Número</label><input type="number" required min="1" value={number} onChange={(e) => setNumber(e.target.value)} /></div><div className="form-field"><label className="field-label">Capacidad</label><input type="number" required min="1" value={capacity} onChange={(e) => setCapacity(e.target.value)} /></div></div>
      <div className="form-actions"><button type="button" className="button button-secondary" onClick={() => setFormOpen(false)}>Cancelar</button><button className="button button-primary" disabled={saving}>{saving ? "Guardando…" : "Guardar"}</button></div></form></div>}
    <div className="table-grid">{loading ? <div className="panel table-loading"><div className="loading-line"><span className="spinner" /> Cargando mesas…</div></div> : visibleTables.map((table) => {
      const attention = currentAttentionByTable.get(table.id);
      const transitions = allowedTransitions(table.estado);
      return <article className={`table-card table-card-${table.estado.toLowerCase()}`} key={table.id}>
        <div className="table-card-top"><div><span className="table-number-label">MESA</span><strong className="table-number">{String(table.numero).padStart(2, "0")}</strong></div><span className={`badge ${table.estado === "DISPONIBLE" ? "badge-green" : table.estado === "OCUPADA" ? "badge-accent" : table.estado === "FUERA_SERVICIO" ? "badge-red" : "badge-amber"}`}>{stateNames[table.estado]}</span></div>
        <div className="table-meta"><span>Capacidad <strong>{table.capacidad} personas</strong></span>{table.mozo_asignado_nombre && <span>Mozo <strong>{table.mozo_asignado_nombre}</strong></span>}</div>
        {attention && <div className="attention-chip"><Clock3 size={14} /><span>Atención #{attention.id} · {attention.estado}</span>{canCancelAttention && attention.estado === "ABIERTA" && <button className="button-link" onClick={() => void cancelAttention(attention)}>Anular</button>}</div>}
        <div className="table-card-actions">
          {canConfigure && table.estado !== "OCUPADA" && <button className="button button-secondary button-small" onClick={() => editTable(table)}>Configurar</button>}
          {canConfigure && table.estado !== "OCUPADA" && <select aria-label={`Asignar mozo a mesa ${table.numero}`} className="waiter-select" value={table.mozo_asignado ?? ""} onChange={(e) => e.target.value && void assignWaiter(table.id, Number(e.target.value))}><option value="">Asignar mozo</option>{waiters.map((waiter) => <option key={waiter.id} value={waiter.id}>{waiter.nombre}</option>)}</select>}
          {(isWaiter || canConfigure) && table.estado === "DISPONIBLE" && table.mozo_asignado && <button className="button button-primary button-small" onClick={() => void startAttention(table)}><Check size={13} /> Iniciar atención</button>}
          {table.qr_token && <button className="button button-secondary button-small" onClick={() => void openQrModal(table)}><QrCode size={13} /> QR</button>}
        </div>
        {canConfigure && transitions.length > 0 && <div className="transition-actions">{transitions.map((next) => <button className="button-link" key={next} onClick={() => void transition(table, next)}>{stateNames[next as Mesa["estado"]]}</button>)}</div>}
      </article>;
    })}{!loading && visibleTables.length === 0 && <div className="panel table-empty"><CircleAlert size={20} /><strong>No hay mesas en esta vista</strong>Registra una mesa o cambia el filtro.</div>}</div>
    <section className="panel open-attentions"><div className="panel-heading"><div><h2>Atenciones abiertas</h2><p>El cierre se controla desde Caja al llegar el saldo pendiente a cero.</p></div><span className="badge badge-accent">{attentions.filter((item) => ["ABIERTA", "PENDIENTE_PAGO", "PAGADA"].includes(item.estado)).length} activas</span></div>
      <div className="table-wrap"><table><thead><tr><th>Atención</th><th>Mesa</th><th>Mozo</th><th>Estado</th><th>Inicio</th></tr></thead><tbody>{attentions.filter((item) => ["ABIERTA", "PENDIENTE_PAGO", "PAGADA"].includes(item.estado)).map((item) => <tr key={item.id}><td><strong>#{item.id}</strong></td><td>Mesa {item.mesa_numero}</td><td>{item.mozo_nombre}</td><td><span className="badge badge-green">{item.estado}</span></td><td>{item.iniciada_en ? new Date(item.iniciada_en).toLocaleString("es-PE") : "—"}</td></tr>)}{!loading && !attentions.some((item) => ["ABIERTA", "PENDIENTE_PAGO", "PAGADA"].includes(item.estado)) && <tr><td colSpan={5} className="table-empty">No hay atenciones abiertas.</td></tr>}</tbody></table></div>
    </section>
    {qrModalMesa && (
      <div className="modal-backdrop" onMouseDown={(e) => { if (e.target === e.currentTarget) setQrModalMesa(null); }}>
        <div className="modal-card modal-card-compact" style={{ textAlign: "center" }}>
          <div className="modal-heading">
            <div><h2>QR · Mesa {qrModalMesa.numero}</h2><p>Escanea para abrir la carta de esta mesa.</p></div>
            <button className="icon-button" type="button" onClick={() => setQrModalMesa(null)} aria-label="Cerrar"><X size={18} /></button>
          </div>
          {qrDataUrl && <img src={qrDataUrl} alt={`QR Mesa ${qrModalMesa.numero}`} style={{ width: 220, height: 220, margin: "12px auto", display: "block", borderRadius: 12, border: "1px solid #ede4db" }} />}
          <p className="muted" style={{ fontSize: 12, wordBreak: "break-all", marginBottom: 14 }}>{`${QR_BASE_URL}/?mesa=${qrModalMesa.qr_token}`}</p>
          <div className="form-actions" style={{ justifyContent: "center", flexWrap: "wrap" }}>
            <button type="button" className="button button-secondary button-small" onClick={() => void copyQrLink(qrModalMesa)}><Copy size={13} /> Copiar enlace</button>
            {qrDataUrl && <a className="button button-secondary button-small" href={qrDataUrl} download={`mesa-${qrModalMesa.numero}-qr.png`}><Download size={13} /> Descargar PNG</a>}
            {qrDataUrl && <button type="button" className="button button-secondary button-small" onClick={() => printQr(qrModalMesa)}><Printer size={13} /> Imprimir</button>}
            {canConfigure && <button type="button" className="button button-danger button-small" onClick={() => void regenerateQr(qrModalMesa)}><RefreshCw size={13} /> Regenerar</button>}
          </div>
        </div>
      </div>
    )}
  </>;
}

function allowedTransitions(state: Mesa["estado"]): string[] {
  return ({
    DISPONIBLE: ["RESERVADA", "FUERA_SERVICIO"], RESERVADA: ["DISPONIBLE", "FUERA_SERVICIO"],
    LIMPIEZA: ["DISPONIBLE"], FUERA_SERVICIO: ["DISPONIBLE"], OCUPADA: [],
  })[state];
}

function messageFor(reason: unknown) { return reason instanceof ApiError ? reason.message : "No se pudo completar la operación de mesa."; }
