import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { FormEvent } from "react";
import { Plus, RefreshCw, Send, Trash2 } from "lucide-react";
import { ApiError, apiList, apiRequest, jsonBody, money } from "../api/client";
import type { Atencion, Comanda, Pedido, Producto } from "../api/types";
import { useAuth } from "../auth/AuthContext";

type DraftLine = { producto: string; cantidad: string; opciones_ids: number[]; observacion: string };
const emptyLine = (): DraftLine => ({ producto: "", cantidad: "1", opciones_ids: [], observacion: "" });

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
  const [customizingProduct, setCustomizingProduct] = useState<Producto | null>(null);
  const [customQty, setCustomQty] = useState("1");
  const [customOptions, setCustomOptions] = useState<number[]>([]);
  const [customObs, setCustomObs] = useState("");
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
    const extras = (product?.opciones || []).filter((o) => line.opciones_ids.includes(o.id)).reduce((s, o) => s + Number(o.precio_adicional), 0);
    return total + (Number(product?.precio ?? 0) + extras) * Number(line.cantidad || 0);
  }, 0);

  function openCustomizer(product: Producto) {
    setCustomizingProduct(product);
    setCustomQty("1");
    setCustomOptions([]);
    setCustomObs("");
  }

  function confirmCustomization() {
    if (!customizingProduct) return;
    pendingOrderKey.current = "";
    const newLine: DraftLine = {
      producto: String(customizingProduct.id),
      cantidad: customQty || "1",
      opciones_ids: customOptions,
      observacion: customObs.trim(),
    };
    setLines((current) => {
      const cleaned = current.filter((l) => l.producto !== "");
      return [...cleaned, newLine];
    });
    setCustomizingProduct(null);
  }



  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError(""); setSuccess("");
    const payload = {
      atencion: Number(attentionId), observacion: observation,
      lineas: lines.filter((l) => l.producto).map((line) => ({
        producto: Number(line.producto),
        cantidad: Number(line.cantidad),
        opciones_ids: line.opciones_ids,
        observacion: line.observacion,
      })),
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
      <div className="order-lines-heading"><strong>Productos del pedido</strong><span className="muted">Haz clic en un producto para ver su ficha y personalizarlo</span></div>
      <div style={{ display: "flex", flexWrap: "wrap", gap: 8, marginBottom: 12 }}>
        {products.map((product) => (
          <button type="button" key={product.id} className="button button-secondary button-small" onClick={() => openCustomizer(product)}>
            + {product.nombre} ({money(product.precio)})
          </button>
        ))}
      </div>
      {lines.filter((l) => l.producto).map((line, index) => {
        const product = products.find((p) => String(p.id) === line.producto);
        const selectedOps = (product?.opciones || []).filter((o) => line.opciones_ids.includes(o.id));
        return (
          <div className="order-line-form" key={index} style={{ alignItems: "center" }}>
            <div style={{ flex: 1 }}>
              <strong>{line.cantidad}× {product?.nombre}</strong>
              {selectedOps.length > 0 && <div style={{ display: "flex", gap: 4, flexWrap: "wrap", marginTop: 4 }}>{selectedOps.map((op) => <span key={op.id} className="badge badge-amber">{op.nombre}{Number(op.precio_adicional) > 0 ? ` (+${money(op.precio_adicional)})` : ""}</span>)}</div>}
              {line.observacion && <small style={{ display: "block", color: "#73432c" }}>Obs: {line.observacion}</small>}
            </div>
            <button type="button" className="icon-button remove-line" onClick={() => setLines((current) => current.filter((_, lineIndex) => lineIndex !== index))} aria-label="Quitar línea"><Trash2 size={15} /></button>
          </div>
        );
      })}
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
          <div className="item-stack">{order.lineas.map((line) => <div className="item-line" key={line.id}><div className="item-line-main"><span className="item-qty">{line.cantidad}×</span><span><strong>{line.nombre_producto}</strong>{line.modificaciones && line.modificaciones.length > 0 && <div style={{ display: "flex", gap: 4, flexWrap: "wrap", marginTop: 2 }}>{line.modificaciones.map((m, idx) => <span key={idx} className="badge badge-amber" style={{ fontSize: 11 }}>{m}</span>)}</div>}{line.observacion && <small>{line.observacion}</small>}</span></div><span>{money(line.total)}</span></div>)}</div>
          {orderCommands.length > 0 && <div className="order-command-state">Comandas: {orderCommands.map((command) => <span key={command.id} className="badge">{command.estacion_codigo} · {command.estado}</span>)}</div>}
          {(canEdit || canCancelOrder || canApproveOrder) && <div className="order-actions">{canEdit && <button className="button button-secondary button-small" onClick={() => void modifyObservation(order)}>Modificar observación</button>}{canApproveOrder && <button className="button button-primary button-small" onClick={() => void approveQR(order)}>Aprobar pedido QR</button>}{canCancelOrder && <button className="button button-danger button-small" onClick={() => void cancelOrder(order)}>Anular pedido</button>}</div>}
        </article>;
      })}
    </div>}
    {customizingProduct && (
      <div className="modal-backdrop" onMouseDown={(e) => { if (e.target === e.currentTarget) setCustomizingProduct(null); }}>
        <div className="modal-card">
          <div className="modal-heading">
            <div style={{ display: "flex", gap: 12, alignItems: "center" }}>
              {customizingProduct.imagen_url && <img src={customizingProduct.imagen_url} alt={customizingProduct.nombre} style={{ width: 56, height: 56, objectFit: "cover", borderRadius: 10 }} />}
              <div><h2>{customizingProduct.nombre}</h2><p>{money(customizingProduct.precio)}</p></div>
            </div>
            <button type="button" className="icon-button" onClick={() => setCustomizingProduct(null)}>✕</button>
          </div>
          {customizingProduct.descripcion && <p style={{ marginBottom: 8 }}>{customizingProduct.descripcion}</p>}
          {customizingProduct.ingredientes && <p className="muted" style={{ marginBottom: 8 }}><strong>Ingredientes:</strong> {customizingProduct.ingredientes}</p>}
          {customizingProduct.descripcion_interna && <div className="alert alert-info" style={{ marginBottom: 12 }}><strong>Nota interna para mozo:</strong> {customizingProduct.descripcion_interna}</div>}
          <div className="form-grid">
            <div className="form-field"><label className="field-label">Cantidad</label><input type="number" min="1" value={customQty} onChange={(e) => setCustomQty(e.target.value)} /></div>
            {customizingProduct.opciones && customizingProduct.opciones.filter((o) => o.activa).length > 0 && (
              <div className="form-field field-full">
                <label className="field-label">Opciones de personalización</label>
                <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
                  {customizingProduct.opciones.filter((o) => o.activa).map((op) => {
                    const checked = customOptions.includes(op.id);
                    return (
                      <label key={op.id} className="filter-check" style={{ padding: "6px 10px", border: "1px solid #e6ddd4", borderRadius: 8, background: checked ? "#f7ebe2" : "#fff" }}>
                        <input type="checkbox" checked={checked} onChange={() => setCustomOptions((prev) => checked ? prev.filter((id) => id !== op.id) : [...prev, op.id])} />
                        <span>{op.nombre}{Number(op.precio_adicional) > 0 ? ` (+${money(op.precio_adicional)})` : ""}</span>
                      </label>
                    );
                  })}
                </div>
              </div>
            )}
            <div className="form-field field-full"><label className="field-label">Observaciones adicionales</label><input maxLength={500} value={customObs} onChange={(e) => setCustomObs(e.target.value)} placeholder="Ej: Sin sal, salsas aparte, término medio..." /></div>
          </div>
          <div className="form-actions">
            <button type="button" className="button button-secondary" onClick={() => setCustomizingProduct(null)}>Cancelar</button>
            <button type="button" className="button button-primary" onClick={confirmCustomization}>Agregar al pedido</button>
          </div>
        </div>
      </div>
    )}
  </>;
}

function messageFor(reason: unknown) { return reason instanceof ApiError ? reason.message : "No se pudo cargar o guardar el pedido."; }
