import { useCallback, useEffect, useMemo, useState } from "react";
import type { FormEvent } from "react";
import { Check, Edit3, Plus, Search, ToggleLeft, ToggleRight, X } from "lucide-react";
import { ApiError, apiList, apiRequest, jsonBody, money } from "../api/client";
import type { Categoria, Estacion, Producto } from "../api/types";
import { useAuth } from "../auth/AuthContext";

type ProductForm = {
  categoria: string;
  nombre: string;
  descripcion: string;
  precio: string;
  modalidad_preparacion: "SIN_PREPARACION" | "POR_ESTACION";
  estaciones: number[];
};

const emptyProduct: ProductForm = {
  categoria: "", nombre: "", descripcion: "", precio: "",
  modalidad_preparacion: "SIN_PREPARACION", estaciones: [],
};

export function CatalogPage() {
  const { hasAnyRole } = useAuth();
  const canManage = hasAnyRole("propietario", "gerente");
  const [categories, setCategories] = useState<Categoria[]>([]);
  const [products, setProducts] = useState<Producto[]>([]);
  const [stations, setStations] = useState<Estacion[]>([]);
  const [categoryFormOpen, setCategoryFormOpen] = useState(false);
  const [productFormOpen, setProductFormOpen] = useState(false);
  const [categoryDraft, setCategoryDraft] = useState({ nombre: "", descripcion: "" });
  const [draft, setDraft] = useState<ProductForm>(emptyProduct);
  const [editing, setEditing] = useState<number | null>(null);
  const [query, setQuery] = useState("");
  const [showUnavailable, setShowUnavailable] = useState(false);
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [nextCategories, nextProducts, nextStations] = await Promise.all([
        apiList<Categoria>("/catalogo/categorias/"),
        apiList<Producto>("/catalogo/productos/"),
        apiList<Estacion>("/catalogo/estaciones/"),
      ]);
      setCategories(nextCategories);
      setProducts(nextProducts);
      setStations(nextStations);
      if (!draft.categoria && nextCategories.length) setDraft((current) => ({ ...current, categoria: String(nextCategories[0].id) }));
    } catch (reason) {
      setError(messageFor(reason));
    } finally {
      setLoading(false);
    }
  }, [draft.categoria]);

  useEffect(() => { void load(); }, [load]);

  const visibleProducts = useMemo(() => products.filter((product) => {
    const matchesQuery = `${product.nombre} ${product.categoria_nombre}`.toLowerCase().includes(query.toLowerCase());
    return matchesQuery && (showUnavailable || product.disponible);
  }), [products, query, showUnavailable]);

  async function submitCategory(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true); setError(""); setSuccess("");
    try {
      await apiRequest("/catalogo/categorias/", { method: "POST", body: jsonBody(categoryDraft) });
      setCategoryDraft({ nombre: "", descripcion: "" }); setCategoryFormOpen(false);
      setSuccess("Categoría registrada."); await load();
    } catch (reason) { setError(messageFor(reason)); }
    finally { setBusy(false); }
  }

  async function submitProduct(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (draft.modalidad_preparacion === "POR_ESTACION" && draft.estaciones.length !== 1) {
      setError("Selecciona exactamente una estación. La distribución entre varias estaciones no está definida."); return;
    }
    setBusy(true); setError(""); setSuccess("");
    const payload = {
      categoria: Number(draft.categoria), nombre: draft.nombre, descripcion: draft.descripcion,
      precio: draft.precio, modalidad_preparacion: draft.modalidad_preparacion,
      estaciones: draft.modalidad_preparacion === "POR_ESTACION" ? draft.estaciones : [],
    };
    try {
      await apiRequest(editing ? `/catalogo/productos/${editing}/` : "/catalogo/productos/", {
        method: editing ? "PATCH" : "POST", body: jsonBody(payload),
      });
      setProductFormOpen(false); setEditing(null); setDraft({ ...emptyProduct, categoria: categories[0] ? String(categories[0].id) : "" });
      setSuccess(editing ? "Producto actualizado. El pedido conserva su precio histórico." : "Producto registrado.");
      await load();
    } catch (reason) { setError(messageFor(reason)); }
    finally { setBusy(false); }
  }

  function startEdit(product: Producto) {
    setEditing(product.id);
    setDraft({
      categoria: String(product.categoria), nombre: product.nombre, descripcion: product.descripcion,
      precio: product.precio, modalidad_preparacion: product.modalidad_preparacion ?? "SIN_PREPARACION",
      estaciones: product.estaciones,
    });
    setProductFormOpen(true);
  }

  async function toggleAvailability(product: Producto) {
    setError(""); setSuccess("");
    try {
      await apiRequest(`/catalogo/productos/${product.id}/`, {
        method: "PATCH", body: jsonBody({ disponible: !product.disponible }),
      });
      setSuccess(product.disponible ? "Producto marcado como no disponible." : "Producto disponible nuevamente.");
      await load();
    } catch (reason) { setError(messageFor(reason)); }
  }

  async function toggleCategory(category: Categoria) {
    setError(""); setSuccess("");
    try {
      await apiRequest(`/catalogo/categorias/${category.id}/`, {
        method: "PATCH", body: jsonBody({ activa: !category.activa }),
      });
      setSuccess(category.activa ? "Categoría desactivada; su historial se conserva." : "Categoría activada.");
      await load();
    } catch (reason) { setError(messageFor(reason)); }
  }

  function openNewProduct() {
    setEditing(null);
    setDraft({ ...emptyProduct, categoria: categories[0] ? String(categories[0].id) : "" });
    setProductFormOpen(true);
  }

  return (
    <>
      <div className="page-heading"><div><div className="eyebrow">CARTA Y DISPONIBILIDAD</div><h1>Catálogo</h1><p>Administra categorías, productos y su estación de preparación.</p></div>
        <div className="page-actions">{canManage && <><button className="button button-secondary" onClick={() => setCategoryFormOpen((value) => !value)}><Plus size={15} /> Categoría</button><button className="button button-primary" onClick={openNewProduct}><Plus size={15} /> Producto</button></>}</div></div>
      {error && <div className="alert alert-error" role="alert">{error}</div>}
      {success && <div className="alert alert-info">{success}</div>}
      {categoryFormOpen && canManage && <form className="inline-form" onSubmit={submitCategory}>
        <h3>Nueva categoría</h3><div className="form-grid"><div className="form-field"><label className="field-label">Nombre</label><input required maxLength={100} value={categoryDraft.nombre} onChange={(e) => setCategoryDraft({ ...categoryDraft, nombre: e.target.value })} /></div>
          <div className="form-field"><label className="field-label">Descripción</label><input value={categoryDraft.descripcion} onChange={(e) => setCategoryDraft({ ...categoryDraft, descripcion: e.target.value })} /></div></div>
        <div className="form-actions"><button type="button" className="button button-secondary" onClick={() => setCategoryFormOpen(false)}>Cancelar</button><button className="button button-primary" disabled={busy}>Guardar categoría</button></div>
      </form>}
      <section className="panel category-panel">
        <div className="panel-heading"><div><h2>Categorías</h2><p>{categories.filter((category) => category.activa).length} activas</p></div></div>
        <div className="category-strip">{loading ? <span className="muted">Cargando categorías…</span> : categories.map((category) => <div className="category-chip" key={category.id}>
          <span className={category.activa ? "category-dot" : "category-dot dot-muted"} /><span>{category.nombre}</span><small>{products.filter((product) => product.categoria === category.id).length}</small>
          {canManage && <button className="icon-button category-toggle" title={category.activa ? "Desactivar categoría" : "Activar categoría"} onClick={() => void toggleCategory(category)}>{category.activa ? <ToggleRight size={17} /> : <ToggleLeft size={17} />}</button>}
        </div>)}</div>
      </section>

      {productFormOpen && canManage && <div className="modal-backdrop" onMouseDown={(event) => { if (event.target === event.currentTarget) setProductFormOpen(false); }}>
        <form className="modal-card" onSubmit={submitProduct}><div className="modal-heading"><div><h2>{editing ? "Editar producto" : "Nuevo producto"}</h2><p>El precio se captura en el catálogo y se congela al crear pedidos.</p></div><button className="icon-button" type="button" onClick={() => setProductFormOpen(false)} aria-label="Cerrar"><X size={18} /></button></div>
          <div className="form-grid"><div className="form-field"><label className="field-label">Nombre</label><input required maxLength={150} value={draft.nombre} onChange={(e) => setDraft({ ...draft, nombre: e.target.value })} /></div>
            <div className="form-field"><label className="field-label">Categoría</label><select required value={draft.categoria} onChange={(e) => setDraft({ ...draft, categoria: e.target.value })}>{categories.filter((category) => category.activa).map((category) => <option key={category.id} value={category.id}>{category.nombre}</option>)}</select></div>
            <div className="form-field"><label className="field-label">Precio (PEN)</label><input type="number" required min="0" step="0.01" value={draft.precio} onChange={(e) => setDraft({ ...draft, precio: e.target.value })} /></div>
            <div className="form-field"><label className="field-label">Preparación</label><select value={draft.modalidad_preparacion} onChange={(e) => setDraft({ ...draft, modalidad_preparacion: e.target.value as ProductForm["modalidad_preparacion"], estaciones: [] })}><option value="SIN_PREPARACION">Sin preparación</option><option value="POR_ESTACION">Por estación</option></select></div>
            {draft.modalidad_preparacion === "POR_ESTACION" && <div className="form-field field-full"><label className="field-label">Estación responsable</label><div className="station-select">{stations.map((station) => <label className={`station-option ${draft.estaciones.includes(station.id) ? "station-selected" : ""}`} key={station.id}><input type="radio" name="station" checked={draft.estaciones.includes(station.id)} onChange={() => setDraft({ ...draft, estaciones: [station.id] })} /><span><strong>{station.nombre}</strong><small>Comanda dirigida a {station.nombre.toLowerCase()}</small></span>{draft.estaciones.includes(station.id) && <Check size={16} />}</label>)}</div><small className="helper-text">Productos que requieren dos estaciones quedan bloqueados hasta definir cómo repartir su cantidad.</small></div>}
            <div className="form-field field-full"><label className="field-label">Descripción</label><textarea rows={3} maxLength={2000} value={draft.descripcion} onChange={(e) => setDraft({ ...draft, descripcion: e.target.value })} /></div></div>
          <div className="form-actions"><button type="button" className="button button-secondary" onClick={() => setProductFormOpen(false)}>Cancelar</button><button className="button button-primary" disabled={busy || !categories.some((category) => category.activa)}>{busy ? "Guardando…" : "Guardar producto"}</button></div>
        </form></div>}

      <div className="toolbar catalog-toolbar"><div className="search-box"><Search size={15} /><input aria-label="Buscar producto" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Buscar producto o categoría" /></div>
        <label className="filter-check"><input type="checkbox" checked={showUnavailable} onChange={(e) => setShowUnavailable(e.target.checked)} /> Incluir no disponibles</label></div>
      <div className="data-card"><div className="table-wrap"><table><thead><tr><th>Producto</th><th>Categoría</th><th>Precio</th><th>Preparación</th><th>Estado</th>{canManage && <th>Acciones</th>}</tr></thead>
        <tbody>{visibleProducts.map((product) => <tr key={product.id}><td><strong>{product.nombre}</strong>{product.descripcion && <span className="cell-sub">{product.descripcion}</span>}</td><td>{product.categoria_nombre}</td><td>{money(product.precio)}</td><td>{product.modalidad_preparacion === "POR_ESTACION" ? product.estaciones_detalle.join(", ") || "Sin estación" : product.modalidad_preparacion === "SIN_PREPARACION" ? "Sin preparación" : "Configurar"}</td><td><span className={`badge ${product.disponible ? "badge-green" : "badge-red"}`}>{product.disponible ? "Disponible" : "No disponible"}</span></td>
          {canManage && <td><div className="row-actions"><button className="button button-secondary button-small" onClick={() => startEdit(product)}><Edit3 size={12} /> Editar</button><button className="icon-button availability-toggle" title={product.disponible ? "Marcar no disponible" : "Marcar disponible"} onClick={() => void toggleAvailability(product)}>{product.disponible ? <ToggleRight size={18} /> : <ToggleLeft size={18} />}</button></div></td>}</tr>)}
          {!loading && visibleProducts.length === 0 && <tr><td colSpan={canManage ? 6 : 5} className="table-empty"><strong>No hay productos para mostrar</strong>Prueba otra búsqueda o agrega un producto.</td></tr>}
        </tbody></table>{loading && <div className="loading-line"><span className="spinner" /> Cargando catálogo…</div>}</div></div>
    </>
  );
}

function messageFor(reason: unknown) { return reason instanceof ApiError ? reason.message : "No se pudo guardar o cargar el catálogo."; }
