import { useEffect, useMemo, useRef, useState } from "react";

type Product = { id: number; nombre: string; descripcion: string; precio: string; modalidad_preparacion: string };
type Category = { id: number; nombre: string; productos: Product[] };
type Menu = { mesa: { numero: number; token: string }; categorias: Category[] };
type CartLine = { producto: Product; cantidad: number; observacion: string };
type Tracking = { id: number; estado: string; mesa: number; total: string; actualizado_en: string };
const statusNames: Record<string, string> = {
  PENDIENTE_APROBACION: "Esperando confirmación del mozo", CONFIRMADO: "Pedido confirmado",
  EN_PREPARACION: "En preparación", PARCIALMENTE_LISTO: "Preparación en curso",
  LISTO: "Listo para entregar", ENTREGADO: "Entregado", ANULADO: "Anulado",
};
const API_BASE = (import.meta.env.VITE_API_URL || "").replace(/\/$/, "");
function uuid() {
  return "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, (c) => {
    const r = Math.floor(Math.random() * 16);
    return (c === "x" ? r : (r & 3) | 8).toString(16);
  });
}
async function getJSON<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, { ...init, headers: { "Content-Type": "application/json", ...init?.headers } });
  const payload = await response.json().catch(() => null);
  if (!response.ok) throw new Error(typeof payload === "object" && payload ? Object.values(payload).flat().join(" ") : "No se pudo completar la solicitud.");
  return payload as T;
}

export default function App() {
  const params = new URLSearchParams(window.location.search);
  const mesaToken = params.get("mesa") || "";
  const initialTracking = params.get("mesa") ? "" : params.get("seguimiento") || sessionStorage.getItem("qr-tracking") || "";
  const [menu, setMenu] = useState<Menu | null>(null);
  const [cart, setCart] = useState<Record<number, CartLine>>({});
  const [trackingToken, setTrackingToken] = useState(initialTracking);
  const [tracking, setTracking] = useState<Tracking | null>(null);
  const [loading, setLoading] = useState(true);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");
  const [sent, setSent] = useState(false);
  const [filter, setFilter] = useState("");
  const pendingRequestKey = useRef("");
  const lines = Object.values(cart).filter((line) => line.cantidad > 0);
  const total = useMemo(() => lines.reduce((sum, line) => sum + Number(line.producto.precio) * line.cantidad, 0), [lines]);

  useEffect(() => {
    if (trackingToken) {
      void getJSON<Tracking>(`${API_BASE}/api/qr/seguimiento/${trackingToken}/`).then(setTracking).catch((e) => setError(String(e.message || e)));
      setLoading(false); return;
    }
    if (!mesaToken) { setLoading(false); return; }
    void getJSON<Menu>(`${API_BASE}/api/qr/mesas/${mesaToken}/menu/`).then(setMenu).catch((e) => setError(String(e.message || e))).finally(() => setLoading(false));
  }, [mesaToken, trackingToken]);

  useEffect(() => {
    if (!trackingToken || !tracking) return;
    const timer = window.setInterval(() => {
      void getJSON<Tracking>(`${API_BASE}/api/qr/seguimiento/${trackingToken}/`).then(setTracking).catch(() => undefined);
    }, 12000);
    return () => window.clearInterval(timer);
  }, [trackingToken, tracking?.estado]);

  function setQuantity(product: Product, change: number) {
    pendingRequestKey.current = "";
    setCart((current) => {
      const existing = current[product.id] || { producto: product, cantidad: 0, observacion: "" };
      const quantity = Math.max(0, existing.cantidad + change);
      if (!quantity) { const next = { ...current }; delete next[product.id]; return next; }
      return { ...current, [product.id]: { ...existing, producto: product, cantidad: quantity } };
    });
  }
  function setObservation(productId: number, observation: string) {
    pendingRequestKey.current = "";
    setCart((current) => ({ ...current, [productId]: { ...current[productId], observacion: observation } }));
  }
  async function submit() {
    if (!menu || !lines.length) return;
    setSending(true); setError("");
    try {
      if (!pendingRequestKey.current) pendingRequestKey.current = uuid();
      const response = await getJSON<{ token_seguimiento: string }>(`${API_BASE}/api/qr/mesas/${menu.mesa.token}/pedidos/`, {
        method: "POST", headers: { "Idempotency-Key": pendingRequestKey.current },
        body: JSON.stringify({ lineas: lines.map(({ producto, cantidad, observacion }) => ({ producto: producto.id, cantidad, observacion })) }),
      });
      sessionStorage.setItem("qr-tracking", response.token_seguimiento);
      const next = new URL(window.location.href); next.searchParams.delete("mesa"); next.searchParams.set("seguimiento", response.token_seguimiento);
      window.history.replaceState({}, "", next);
      setCart({}); setSent(true); setTrackingToken(response.token_seguimiento);
      pendingRequestKey.current = "";
    } catch (e) { setError(String(e instanceof Error ? e.message : e)); }
    finally { setSending(false); }
  }
  function newOrder() {
    sessionStorage.removeItem("qr-tracking"); setTrackingToken(""); setTracking(null); setSent(false);
    const next = new URL(window.location.href); next.searchParams.delete("seguimiento");
    if (menu) next.searchParams.set("mesa", menu.mesa.token);
    window.history.replaceState({}, "", next); window.location.reload();
  }

  if (loading) return <main className="page center"><span className="spinner" />Cargando carta…</main>;
  if (trackingToken) return <main className="page"><header className="brand"><span className="brand-mark">CF</span><span>CAPRICHO FUSCION</span></header><section className="tracking-card"><div className="success-icon">✓</div><p className="eyebrow">SEGUIMIENTO DEL PEDIDO</p><h1>{tracking ? statusNames[tracking.estado] || tracking.estado : "Consultando estado…"}</h1>{tracking && <><p>Mesa {tracking.mesa} · Pedido #{tracking.id}</p><div className="tracking-total">S/ {tracking.total}</div><div className="timeline">{["PENDIENTE_APROBACION", "CONFIRMADO", "EN_PREPARACION", "LISTO", "ENTREGADO"].map((state) => <div key={state} className={`timeline-step ${tracking.estado === state ? "current" : ""} ${["LISTO", "ENTREGADO"].includes(tracking.estado) && ["PENDIENTE_APROBACION", "CONFIRMADO", "EN_PREPARACION"].includes(state) ? "done" : ""}`}><span />{statusNames[state]}</div>)}</div></>}{error && <p className="error">{error}</p>}<p className="muted">Esta página se actualizará automáticamente.</p><button className="button secondary" onClick={newOrder}>Volver a la carta</button></section></main>;
  if (!mesaToken || error && !menu) return <main className="page"><header className="brand"><span className="brand-mark">CF</span><span>CAPRICHO FUSCION</span></header><section className="empty-card"><h1>Escanea el código QR de tu mesa</h1><p>El código te llevará directamente a la carta disponible para esa mesa.</p>{error && <p className="error">{error}</p>}</section></main>;
  if (!menu) return null;

  const visibleCategories = menu.categorias.map((category) => ({ ...category, productos: category.productos.filter((product) => `${product.nombre} ${product.descripcion}`.toLowerCase().includes(filter.toLowerCase())) })).filter((category) => category.productos.length);
  return <main className="page menu-page">
    <header className="brand"><span className="brand-mark">CF</span><span>CAPRICHO FUSCION</span><span className="table-pill">MESA {menu.mesa.numero}</span></header>
    <section className="hero"><p className="eyebrow">SABOR PARA COMPARTIR</p><h1>Nuestra carta</h1><p>Elige tus favoritos. El mozo confirmará tu pedido antes de enviarlo a preparación.</p></section>
    <div className="search-box"><span>⌕</span><input value={filter} onChange={(e) => setFilter(e.target.value)} placeholder="Buscar en la carta" /></div>
    {error && <div className="error-banner">{error}</div>}
    {sent && <div className="success-banner">Pedido enviado. Estamos esperando la confirmación del mozo.</div>}
    {visibleCategories.map((category) => <section className="category" key={category.id}><div className="category-heading"><h2>{category.nombre}</h2><span>{category.productos.length} opciones</span></div><div className="product-grid">{category.productos.map((product) => { const line = cart[product.id]; return <article className="product-card" key={product.id}><div className="product-art"><span>CF</span></div><div className="product-info"><h3>{product.nombre}</h3>{product.descripcion && <p>{product.descripcion}</p>}<div className="product-bottom"><strong>S/ {product.precio}</strong>{line ? <div className="quantity-control"><button onClick={() => setQuantity(product, -1)} aria-label="Quitar">−</button><b>{line.cantidad}</b><button onClick={() => setQuantity(product, 1)} aria-label="Agregar">+</button></div> : <button className="add-button" onClick={() => setQuantity(product, 1)}>Agregar +</button>}</div>{line && <input className="observation" maxLength={500} placeholder="Observación (opcional)" value={line.observacion} onChange={(e) => setObservation(product.id, e.target.value)} />}</div></article>; })}</div></section>)}
    {!visibleCategories.length && <section className="empty-card"><h2>No encontramos productos</h2><p>Prueba con otra búsqueda.</p></section>}
    {lines.length > 0 && <div className="cart-bar"><div><strong>{lines.reduce((count, line) => count + line.cantidad, 0)} productos</strong><span>S/ {total.toFixed(2)}</span></div><button className="button" disabled={sending} onClick={() => void submit()}>{sending ? "Enviando…" : "Enviar pedido"}</button></div>}
    <footer>Los precios se validan al registrar la solicitud. El pago se realiza presencialmente en caja.</footer>
  </main>;
}
