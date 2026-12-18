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
  ingredientes: string;
  descripcion_interna: string;
  precio: string;
  modalidad_preparacion: "SIN_PREPARACION" | "POR_ESTACION";
  estaciones: number[];
};

const emptyProduct: ProductForm = {
  categoria: "", nombre: "", descripcion: "", ingredientes: "", descripcion_interna: "", precio: "",
  modalidad_preparacion: "SIN_PREPARACION", estaciones: [],
};

export function CatalogPage() {
  const { hasAnyRole } = useAuth();
  const canManage = hasAnyRole("supervisor");
  const [categories, setCategories] = useState<Categoria[]>([]);
  const [products, setProducts] = useState<Producto[]>([]);
  const [stations, setStations] = useState<Estacion[]>([]);
  const [categoryFormOpen, setCategoryFormOpen] = useState(false);
  const [productFormOpen, setProductFormOpen] = useState(false);
  const [categoryDraft, setCategoryDraft] = useState({ nombre: "", descripcion: "" });
  const [draft, setDraft] = useState<ProductForm>(emptyProduct);
  const [imageFile, setImageFile] = useState<File | null>(null);
  const [imagePreview, setImagePreview] = useState<string>("");
  const [removeExistingImage, setRemoveExistingImage] = useState(false);
  const [editing, setEditing] = useState<number | null>(null);
  const [optionName, setOptionName] = useState("");
  const [optionType, setOptionType] = useState<"MODIFICACION" | "ADICIONAL">("MODIFICACION");
  const [optionPrice, setOptionPrice] = useState("0.00");
  const [optionQr, setOptionQr] = useState(true);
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
      ingredientes: draft.ingredientes, descripcion_interna: draft.descripcion_interna,
      precio: draft.precio, modalidad_preparacion: draft.modalidad_preparacion,
      estaciones: draft.modalidad_preparacion === "POR_ESTACION" ? draft.estaciones : [],
    };
    try {
      const saved = await apiRequest<Producto>(editing ? `/catalogo/productos/${editing}/` : "/catalogo/productos/", {
        method: editing ? "PATCH" : "POST", body: jsonBody(payload),
      });
      if (imageFile) {
        const formData = new FormData();
        formData.append("imagen", imageFile);
        await apiRequest(`/catalogo/productos/${saved.id}/imagen/`, { method: "POST", body: formData });
      } else if (editing && removeExistingImage) {
        await apiRequest(`/catalogo/productos/${saved.id}/imagen/`, { method: "DELETE" });
      }
      setProductFormOpen(false); setEditing(null); setImageFile(null); setImagePreview(""); setRemoveExistingImage(false);
      setDraft({ ...emptyProduct, categoria: categories[0] ? String(categories[0].id) : "" });
      setSuccess(editing ? "Producto actualizado. El pedido conserva su precio histórico." : "Producto registrado.");
      await load();
    } catch (reason) { setError(messageFor(reason)); }
    finally { setBusy(false); }
  }

  function startEdit(product: Producto) {
    setEditing(product.id);
    setImageFile(null);
    setImagePreview(product.imagen_url || "");
    setRemoveExistingImage(false);
    setDraft({
      categoria: String(product.categoria), nombre: product.nombre, descripcion: product.descripcion,
      ingredientes: product.ingredientes || "", descripcion_interna: product.descripcion_interna || "",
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
    setImageFile(null);
    setImagePreview("");
    setRemoveExistingImage(false);
    setDraft({ ...emptyProduct, categoria: categories[0] ? String(categories[0].id) : "" });
    setProductFormOpen(true);
  }

  function handleImageSelect(file: File | null) {
    if (!file) return;
    if (!["image/jpeg", "image/png", "image/webp"].includes(file.type)) {
      setError("Formato no permitido. Usa JPG, JPEG, PNG o WEBP.");
      return;
    }
    if (file.size > 5 * 1024 * 1024) {
      setError("La imagen no puede superar los 5 MB.");
      return;
    }
    setError("");
    setImageFile(file);
    setRemoveExistingImage(false);
    setImagePreview(URL.createObjectURL(file));
  }

  async function addOption(productId: number) {
    if (!optionName.trim()) return;
    setBusy(true); setError("");
    try {
      await apiRequest(`/catalogo/productos/${productId}/opciones/`, {
        method: "POST",
        body: jsonBody({
          nombre: optionName.trim(),
          tipo: optionType,
          precio_adicional: optionType === "ADICIONAL" ? optionPrice || "0.00" : "0.00",
          habilitada_qr: optionQr,
        }),
      });
      setOptionName(""); setOptionPrice("0.00");
      await load();
    } catch (reason) { setError(messageFor(reason)); }
    finally { setBusy(false); }
  }

  async function removeOption(productId: number, optionId: number) {
    setBusy(true); setError("");
    try {
      await apiRequest(`/catalogo/productos/${productId}/opciones/${optionId}/`, { method: "DELETE" });
      await load();
    } catch (reason) { setError(messageFor(reason)); }
    finally { setBusy(false); }
  }

  function clearImage() {
    setImageFile(null);
    setImagePreview("");
    setRemoveExistingImage(true);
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
            <div className="form-field field-full"><label className="field-label">Descripción comercial (visible en carta QR)</label><textarea rows={2} maxLength={2000} value={draft.descripcion} onChange={(e) => setDraft({ ...draft, descripcion: e.target.value })} /></div>
            <div className="form-field field-full"><label className="field-label">Ingredientes principales</label><textarea rows={2} maxLength={2000} value={draft.ingredientes} onChange={(e) => setDraft({ ...draft, ingredientes: e.target.value })} placeholder="Ej: Carne artesanal, queso cheddar, lechuga, tomate..." /></div>
            <div className="form-field field-full"><label className="field-label">Descripción interna para mozos (oculta en carta QR)</label><textarea rows={2} maxLength={2000} value={draft.descripcion_interna} onChange={(e) => setDraft({ ...draft, descripcion_interna: e.target.value })} placeholder="Detalles de cocción, alérgenos o recomendación de servicio" /></div>
            {editing && (
              <div className="form-field field-full" style={{ borderTop: "1px solid #ede4db", paddingTop: 12 }}>
                <label className="field-label">Opciones de personalización</label>
                <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginBottom: 8 }}>
                  {(products.find((p) => p.id === editing)?.opciones || []).filter((o) => o.activa).map((op) => (
                    <span key={op.id} className="badge badge-accent" style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
                      {op.nombre}{op.tipo === "ADICIONAL" ? ` (+${money(op.precio_adicional)})` : ""}
                      <button type="button" className="icon-button" style={{ padding: 0, width: 14, height: 14 }} onClick={() => void removeOption(editing, op.id)}><X size={11} /></button>
                    </span>
                  ))}
                </div>
                <div style={{ display: "flex", gap: 8, flexWrap: "wrap", alignItems: "center" }}>
                  <input placeholder="Ej: Sin lechuga, Término medio..." value={optionName} onChange={(e) => setOptionName(e.target.value)} style={{ flex: 1, minWidth: 160 }} />
                  <select value={optionType} onChange={(e) => setOptionType(e.target.value as "MODIFICACION" | "ADICIONAL")}>
                    <option value="MODIFICACION">Sin costo</option>
                    <option value="ADICIONAL">Adicional con costo</option>
                  </select>
                  {optionType === "ADICIONAL" && <input type="number" min="0" step="0.01" value={optionPrice} onChange={(e) => setOptionPrice(e.target.value)} style={{ width: 90 }} />}
                  <label className="filter-check"><input type="checkbox" checked={optionQr} onChange={(e) => setOptionQr(e.target.checked)} /> QR</label>
                  <button type="button" className="button button-secondary button-small" onClick={() => void addOption(editing)} disabled={busy}>Agregar opción</button>
                </div>
              </div>
            )}
            <div className="form-field field-full">
              <label className="field-label">Imagen del producto (JPG, PNG o WEBP, máx. 5 MB)</label>
              <div style={{ display: "flex", alignItems: "center", gap: 12, flexWrap: "wrap" }}>
                {imagePreview && <img src={imagePreview} alt="Vista previa" style={{ width: 72, height: 72, objectFit: "cover", borderRadius: 10, border: "1px solid #e6ddd4" }} />}
                <input type="file" accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp" onChange={(e) => handleImageSelect(e.target.files?.[0] || null)} />
                {imagePreview && <button type="button" className="button button-secondary button-small" onClick={clearImage}>Quitar imagen</button>}
              </div>
            </div>
          </div>
          <div className="form-actions"><button type="button" className="button button-secondary" onClick={() => setProductFormOpen(false)}>Cancelar</button><button className="button button-primary" disabled={busy || !categories.some((category) => category.activa)}>{busy ? "Guardando…" : "Guardar producto"}</button></div>
        </form></div>}

      <div className="toolbar catalog-toolbar"><div className="search-box"><Search size={15} /><input aria-label="Buscar producto" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Buscar producto o categoría" /></div>
        <label className="filter-check"><input type="checkbox" checked={showUnavailable} onChange={(e) => setShowUnavailable(e.target.checked)} /> Incluir no disponibles</label></div>
      <div className="data-card"><div className="table-wrap"><table><thead><tr><th>Producto</th><th>Categoría</th><th>Precio</th><th>Preparación</th><th>Estado</th>{canManage && <th>Acciones</th>}</tr></thead>
        <tbody>{visibleProducts.map((product) => <tr key={product.id}><td><div style={{ display: "flex", alignItems: "center", gap: 10 }}>{product.imagen_url ? <img src={product.imagen_url} alt={product.nombre} style={{ width: 42, height: 42, objectFit: "cover", borderRadius: 8, flexShrink: 0 }} /> : null}<div><strong>{product.nombre}</strong>{product.descripcion && <span className="cell-sub">{product.descripcion}</span>}</div></div></td><td>{product.categoria_nombre}</td><td>{money(product.precio)}</td><td>{product.modalidad_preparacion === "POR_ESTACION" ? product.estaciones_detalle.join(", ") || "Sin estación" : product.modalidad_preparacion === "SIN_PREPARACION" ? "Sin preparación" : "Configurar"}</td><td><span className={`badge ${product.disponible ? "badge-green" : "badge-red"}`}>{product.disponible ? "Disponible" : "No disponible"}</span></td>
          {canManage && <td><div className="row-actions"><button className="button button-secondary button-small" onClick={() => startEdit(product)}><Edit3 size={12} /> Editar</button><button className="icon-button availability-toggle" title={product.disponible ? "Marcar no disponible" : "Marcar disponible"} onClick={() => void toggleAvailability(product)}>{product.disponible ? <ToggleRight size={18} /> : <ToggleLeft size={18} />}</button></div></td>}</tr>)}
          {!loading && visibleProducts.length === 0 && <tr><td colSpan={canManage ? 6 : 5} className="table-empty"><strong>No hay productos para mostrar</strong>Prueba otra búsqueda o agrega un producto.</td></tr>}
        </tbody></table>{loading && <div className="loading-line"><span className="spinner" /> Cargando catálogo…</div>}</div></div>
    </>
  );
}

function messageFor(reason: unknown) { return reason instanceof ApiError ? reason.message : "No se pudo guardar o cargar el catálogo."; }
