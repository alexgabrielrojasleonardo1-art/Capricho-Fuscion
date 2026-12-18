import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { FormEvent } from "react";
import { Plus, RefreshCw, Send, Trash2 } from "lucide-react";
import { ApiError, apiList, apiRequest, jsonBody, money } from "../api/client";
import type { Atencion, Comanda, Pedido, Producto } from "../api/types";
import { useAuth } from "../auth/AuthContext";

type DraftLine = { producto: string; cantidad: string; observacion: string };
const emptyLine = (): DraftLine => ({ producto: "", cantidad: "1", observacion: "" });

export function PedidosPage() {
  const { hasAnyRole } = useAuth();
  const canCreate = hasAnyRole("propietario", "gerente", "supervisor", "mozo");
  const canCancel = hasAnyRole("propietario", "gerente", "supervisor", "mozo");
  const canApproveQR = hasAnyRole("propietario", "gerente", "supervisor", "mozo");
  const [attentions, setAttentions] = useState<Atencion[]>([]);
  const [products, setProducts] = useState<Producto[]>([]);
  const [orders, setOrders] = useState<Pedido[]>([]);
  const [commands, setCommands] = useState<Comanda[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [showForm, setShowForm] = useState(false);
  const [attentionId, setAttentionId] = useState("");
  const [observation, setObservation] = useState("");
  const [lines, setLines] = useState<DraftLine[]>([emptyLine()]);
  const [statusFilter, setStatusFilter] = useState("TODOS");
  const pendingOrderKey = useRef("");

  const load = useCallback(async () => {
    setLoading(true); setError("");
    const results = await Promise.allSettled([
      apiList<Atencion>("/operacion/atenciones/"),
      apiList<Producto>("/catalogo/productos/"),
      apiList<Pedido>("/pedidos/"),
      apiList<Comanda>("/comandas/"),
    ]);
    if (results[0].status === "fulfilled") setAttentions(results[0].value);
    if (results[1].status === "fulfilled") setProducts(results[1].value.filter((product) => product.disponible));
    if (results[2].status === "fulfilled") setOrders(results[2].value);
    else setError(messageFor(results[2].reason));
    if (results[3].status === "fulfilled") setCommands(results[3].value);
    setLoading(false);
  }, []);

  useEffect(() => { void load(); }, [load]);
  useEffect(() => {
    const update = () => void load();
    window.addEventListener("capricho:realtime", update);
    return () => window.removeEventListener("capricho:realtime", update);
  }, [load]);

  const activeAttentions = attentions.filter((attention) => attention.estado === "ABIERTA");
  const visibleOrders = useMemo(() => orders.filter((order) => statusFilter === "TODOS" || order.estado === statusFilter), [orders, statusFilter]);
  const totalDraft = lines.reduce((total, line) => {
    const product = products.find((item) => String(item.id) === line.producto);
    return total + Number(product?.precio ?? 0) * Number(line.cantidad || 0);
  }, 0);

  function updateLine(index: number, field: keyof DraftLine, value: string) {
    pendingOrderKey.current = "";
    setLines((current) => current.map((line, lineIndex) => lineIndex === index ? { ...line, [field]: value } : line));
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError(""); setSuccess("");
    const payload = {
      atencion: Number(attentionId), observacion: observation,
      lineas: lines.map((line) => ({ producto: Number(line.producto), cantidad: Number(line.cantidad), observacion: line.observacion })),
    };
    try {
      if (!pendingOrderKey.current) pendingOrderKey.current = crypto.randomUUID();
      await apiRequest("/pedidos/", {
        method: "POST", headers: { "Idempotency-Key": pendingOrderKey.current }, body: jsonBody(payload),
      });
      pendingOrderKey.current = "";
      setSuccess("Pedido registrado. El servidor validó productos, precios y estaciones.");
      setShowForm(false); setLines([emptyLine()]); setObservation(""); await load();
    } catch (reason) { setError(messageFor(reason)); }
    finally { setBusy(false); }
  }

  async function modifyObservation(order: Pedido) {
    const next = window.prompt("Observación del pedido", order.observacion);
    if (next === null || next === order.observacion) return;
    setError(""); setSuccess("");
    try {
      await apiRequest(`/pedidos/${order.id}/`, { method: "PATCH", body: jsonBody({ observacion: next }) });
      setSuccess(`Pedido #${order.id} actualizado.`); await load();
    } catch (reason) { setError(messageFor(reason)); }
  }

  async function cancelOrder(order: Pedido) {
    const reason = window.prompt(`Motivo para anular el pedido #${order.id}`);
    if (!reason?.trim()) return;
    setError(""); setSuccess("");
    try {
      await apiRequest(`/pedidos/${order.id}/anular/`, { method: "POST", body: jsonBody({ motivo: reason.trim() }) });
      setSuccess(`Pedido #${order.id} anulado; su historial se conserva.`); await load();
    } catch (reasonError) { setError(messageFor(reasonError)); }
  }

  async function approveQR(order: Pedido) {
    setError(""); setSuccess("");
    try {
      await apiRequest(`/pedidos/${order.id}/aprobar/`, { method: "POST", body: "{}" });
      setSuccess(`Pedido QR #${order.id} aprobado y enviado a sus estaciones.`); await load();
    } catch (reason) { setError(messageFor(reason)); }
  }

  return <>
    <div className="page-heading"><div><div className="eyebrow">SERVICIO DE SALÓN</div><h1>Pedidos</h1><p>Registra y sigue pedidos asociados a una atención abierta.</p></div>
      <div className="page-actions"><button className="button button-secondary" onClick={() => void load()} disabled={loading}><RefreshCw size={14} /> Actualizar</button>{canCreate && <button className="button button-primary" onClick={() => setShowForm((value) => !value)}><Plus size={15} /> Nuevo pedido</button>}</div></div>
    {error && <div className="alert alert-error" role="alert">{error}</div>}{success && <div className="alert alert-info">{success}</div>}
    {showForm && canCreate && <form className="inline-form order-form" onSubmit={submit}>
      <div className="form-heading-row"><div><h3>Registrar pedido presencial</h3><p>El precio se toma del catálogo; cada reintento debe usar la misma clave.</p></div><button type="button" className="icon-button" onClick={() => setShowForm(false)} aria-label="Cerrar"><Trash2 size={16} /></button></div>
      <div className="form-grid"><div className="form-field"><label className="field-label">Atención abierta</label><select required value={attentionId} onChange={(e) => { pendingOrderKey.current = ""; setAttentionId(e.target.value); }}><option value="">Selecciona una mesa</option>{activeAttentions.map((attention) => <option key={attention.id} value={attention.id}>Mesa {attention.mesa_numero} · Atención #{attention.id} · {attention.mozo_nombre}</option>)}</select></div><div className="form-field"><label className="field-label">Observación general</label><input maxLength={500} value={observation} onChange={(e) => { pendingOrderKey.current = ""; setObservation(e.target.value); }} placeholder="Indicaciones generales" /></div></div>
      <div className="order-lines-heading"><strong>Productos</strong><button type="button" className="button-link" onClick={() => { pendingOrderKey.current = ""; setLines((current) => [...current, emptyLine()]); }}><Plus size={13} /> Agregar línea</button></div>
      {lines.map((line, index) => <div className="order-line-form" key={index}>
        <div className="form-field"><label className="field-label">Producto</label><select required value={line.producto} onChange={(e) => updateLine(index, "producto", e.target.value)}><option value="">Seleccionar</option>{products.map((product) => <option key={product.id} value={product.id}>{product.nombre} · {money(product.precio)}</option>)}</select></div>
        <div className="form-field"><label className="field-label">Cantidad</label><input type="number" required min="1" step="1" value={line.cantidad} onChange={(e) => updateLine(index, "cantidad", e.target.value)} /></div>
        <div className="form-field line-observation"><label className="field-label">Observación</label><input maxLength={500} value={line.observacion} onChange={(e) => updateLine(index, "observacion", e.target.value)} placeholder="Opcional" /></div>
        <button type="button" className="icon-button remove-line" disabled={lines.length === 1} onClick={() => setLines((current) => current.filter((_, lineIndex) => lineIndex !== index))} aria-label="Quitar línea"><Trash2 size={15} /></button>
      </div>)}
      <div className="order-total"><span>Estimado (validado nuevamente por el backend)</span><span>{money(totalDraft)}</span></div>
      <div className="form-actions"><button type="button" className="button button-secondary" onClick={() => setShowForm(false)}>Cancelar</button><button className="button button-primary" disabled={busy || !activeAttentions.length || !products.length}><Send size={14} />{busy ? "Enviando…" : "Registrar pedido"}</button></div>
      {!activeAttentions.length && <div className="alert alert-info">No hay atenciones ABIERTAS dentro de tu alcance. Inicia una desde Mesas.</div>}
    </form>}
    <div className="toolbar"><div className="status-filter-list"><button className={statusFilter === "TODOS" ? "filter-pill filter-active" : "filter-pill"} onClick={() => setStatusFilter("TODOS")}>Todos <span>{orders.length}</span></button>{["CONFIRMADO", "EN_PREPARACION", "PARCIALMENTE_LISTO", "LISTO", "ENTREGADO", "ANULADO"].map((state) => <button key={state} className={statusFilter === state ? "filter-pill filter-active" : "filter-pill"} onClick={() => setStatusFilter(state)}>{state.replaceAll("_", " ")}</button>)}</div></div>
    {loading ? <div className="panel"><div className="loading-line"><span className="spinner" /> Cargando pedidos…</div></div> : visibleOrders.length === 0 ? <div className="panel table-empty"><strong>No hay pedidos en este estado</strong>Los pedidos registrados aparecerán aquí.</div> : <div className="orders-list">
      {visibleOrders.map((order) => {
        const orderCommands = commands.filter((command) => command.pedido === order.id);
        const canEdit = ["CONFIRMADO", "LISTO"].includes(order.estado) && orderCommands.length === 0 && !order.entregado_en;
        const canCancelOrder = canCancel && ["PENDIENTE_APROBACION", "CONFIRMADO", "LISTO"].includes(order.estado) && !order.entregado_en;
        const canApproveOrder = canApproveQR && order.origen === "QR" && order.estado === "PENDIENTE_APROBACION";
        return <article className="order-card" key={order.id}>
          <div className="order-card-header"><div><span className="order-id">PEDIDO #{order.id}</span><h3>Mesa {order.mesa_numero}</h3><small>Atención #{order.atencion} · {new Date(order.creado_en).toLocaleString("es-PE")}</small></div><div className="order-card-status"><span className={`badge ${order.estado === "ENTREGADO" ? "badge-green" : order.estado === "ANULADO" ? "badge-red" : order.estado === "LISTO" ? "badge-amber" : "badge-accent"}`}>{order.estado.replaceAll("_", " ")}</span><strong>{money(order.total)}</strong></div></div>
          {order.observacion && <p className="order-note">{order.observacion}</p>}
          <div className="item-stack">{order.lineas.map((line) => <div className="item-line" key={line.id}><div className="item-line-main"><span className="item-qty">{line.cantidad}×</span><span><strong>{line.nombre_producto}</strong>{line.observacion && <small>{line.observacion}</small>}</span></div><span>{money(line.total)}</span></div>)}</div>
          {orderCommands.length > 0 && <div className="order-command-state">Comandas: {orderCommands.map((command) => <span key={command.id} className="badge">{command.estacion_codigo} · {command.estado}</span>)}</div>}
          {(canEdit || canCancelOrder || canApproveOrder) && <div className="order-actions">{canEdit && <button className="button button-secondary button-small" onClick={() => void modifyObservation(order)}>Modificar observación</button>}{canApproveOrder && <button className="button button-primary button-small" onClick={() => void approveQR(order)}>Aprobar pedido QR</button>}{canCancelOrder && <button className="button button-danger button-small" onClick={() => void cancelOrder(order)}>Anular pedido</button>}</div>}
        </article>;
      })}
    </div>}
  </>;
}

function messageFor(reason: unknown) { return reason instanceof ApiError ? reason.message : "No se pudo cargar o guardar el pedido."; }
