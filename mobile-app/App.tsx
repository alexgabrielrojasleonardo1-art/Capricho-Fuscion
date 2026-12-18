import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  ActivityIndicator, Image, Modal, Pressable, SafeAreaView, ScrollView,
  StatusBar, StyleSheet, Text, TextInput, View,
} from "react-native";
import * as SecureStore from "expo-secure-store";

const API = (process.env.EXPO_PUBLIC_API_URL || "https://capricho-fuscion-api.onrender.com/api").replace(/\/$/, "");
type Role = { codigo: string; nombre: string };
type Profile = { username: string; first_name: string; last_name: string; roles: Role[] };
type Mesa = { id: number; numero: number; capacidad: number; estado: string; mozo_asignado: number | null };
type Atencion = { id: number; mesa: number; mesa_numero: number; estado: string; mozo_nombre: string };
type ComandaItem = { id: number; nombre_producto: string; cantidad: number; modificaciones?: string[]; observacion: string };
type Comanda = { id: number; mesa_numero: number; estacion_codigo: string; estado: string; items: ComandaItem[] };
type Pedido = {
  id: number; atencion: number; mesa_numero: number; origen?: string; estado: string; total: string; creado_en?: string;
  lineas: { nombre_producto: string; cantidad: number; modificaciones?: string[]; observacion: string }[];
};
type OpcionPersonalizacion = { id: number; nombre: string; tipo: string; precio_adicional: string; activa: boolean };
type CatalogProduct = {
  id: number; categoria: number; nombre: string; descripcion?: string; ingredientes?: string;
  descripcion_interna?: string; imagen_url?: string; precio: string; disponible: boolean;
  modalidad_preparacion: string; estaciones: number[]; opciones?: OpcionPersonalizacion[];
};
type CatalogCategory = { id: number; nombre: string; activa: boolean };
type CartEntry = { key: string; producto: CatalogProduct; cantidad: number; opciones_ids: number[]; observacion: string };

const MESA_LABEL: Record<string, string> = {
  DISPONIBLE: "Disponible", OCUPADA: "Ocupada", RESERVADA: "Reservada",
  LIMPIEZA: "Limpieza", FUERA_SERVICIO: "Fuera de servicio",
};
const PEDIDO_LABEL: Record<string, string> = {
  PENDIENTE_APROBACION: "Pendiente QR", CONFIRMADO: "Confirmado", EN_PREPARACION: "En preparación",
  PARCIALMENTE_LISTO: "Parcialmente listo", LISTO: "Listo", ENTREGADO: "Entregado", ANULADO: "Rechazado",
};

async function stored(key: string) { return SecureStore.getItemAsync(key); }
async function request<T>(path: string, options: RequestInit = {}, canRefresh = true): Promise<T> {
  const token = await stored("access");
  const response = await fetch(`${API}${path}`, {
    ...options,
    headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}), ...options.headers },
  });
  if (response.status === 401 && canRefresh) {
    const refresh = await stored("refresh");
    if (refresh) {
      const renewed = await fetch(`${API}/auth/token/refresh/`, {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ refresh }),
      });
      if (renewed.ok) {
        const tokens = await renewed.json();
        await SecureStore.setItemAsync("access", tokens.access);
        return request<T>(path, options, false);
      }
      await SecureStore.deleteItemAsync("access");
      await SecureStore.deleteItemAsync("refresh");
    }
  }
  if (!response.ok) {
    const body = await response.text();
    throw new Error(body || `Error de conexión (${response.status})`);
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}
function rows<T>(data: T[] | { results: T[] }): T[] { return Array.isArray(data) ? data : data.results; }
function Button({ title, onPress, secondary = false, disabled = false }: { title: string; onPress: () => void; secondary?: boolean; disabled?: boolean }) {
  return (
    <Pressable disabled={disabled} onPress={onPress} style={[styles.button, secondary && styles.secondaryButton, disabled && styles.disabled]}>
      <Text style={[styles.buttonText, secondary && styles.secondaryText]}>{title}</Text>
    </Pressable>
  );
}

export default function App() {
  const [profile, setProfile] = useState<Profile | null>(null);
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [tab, setTab] = useState("mesas");
  const [tables, setTables] = useState<Mesa[]>([]);
  const [attentions, setAttentions] = useState<Atencion[]>([]);
  const [commands, setCommands] = useState<Comanda[]>([]);
  const [orders, setOrders] = useState<Pedido[]>([]);
  const [categories, setCategories] = useState<CatalogCategory[]>([]);
  const [products, setProducts] = useState<CatalogProduct[]>([]);
  const [selectedAttention, setSelectedAttention] = useState<number | null>(null);
  const [selectedCategory, setSelectedCategory] = useState<number | null>(null);
  const [search, setSearch] = useState("");
  const [cart, setCart] = useState<CartEntry[]>([]);
  const [cartOpen, setCartOpen] = useState(false);
  const [customProduct, setCustomProduct] = useState<CatalogProduct | null>(null);
  const [customQty, setCustomQty] = useState(1);
  const [customOptions, setCustomOptions] = useState<number[]>([]);
  const [customObs, setCustomObs] = useState("");
  const [wsConnected, setWsConnected] = useState(false);
  const pendingOrderKey = useRef("");

  const loadData = useCallback(async () => {
    if (!profile) return;
    const activeRoles = profile.roles.map((r) => r.codigo);
    const canWait = activeRoles.some((r) => ["mozo", "supervisor"].includes(r));
    const isPreparation = activeRoles.includes("cocina") || activeRoles.includes("barra");
    const results = await Promise.allSettled([
      canWait ? request<Mesa[] | { results: Mesa[] }>("/operacion/mesas/") : Promise.resolve([] as Mesa[]),
      canWait ? request<Atencion[] | { results: Atencion[] }>("/operacion/atenciones/") : Promise.resolve([] as Atencion[]),
      isPreparation || canWait ? request<Comanda[] | { results: Comanda[] }>("/comandas/") : Promise.resolve([] as Comanda[]),
      canWait ? request<Pedido[] | { results: Pedido[] }>("/pedidos/") : Promise.resolve([] as Pedido[]),
      canWait ? request<CatalogCategory[] | { results: CatalogCategory[] }>("/catalogo/categorias/") : Promise.resolve([] as CatalogCategory[]),
      canWait ? request<CatalogProduct[] | { results: CatalogProduct[] }>("/catalogo/productos/") : Promise.resolve([] as CatalogProduct[]),
    ]);
    const [mesaData, attentionData, commandData, orderData, categoryData, productData] = results;
    if (mesaData.status === "fulfilled") setTables(rows(mesaData.value));
    if (attentionData.status === "fulfilled") setAttentions(rows(attentionData.value).filter((a) => a.estado === "ABIERTA"));
    if (commandData.status === "fulfilled") {
      const station = activeRoles.includes("barra") ? "BARRA" : "COCINA";
      setCommands(rows(commandData.value).filter((c) => isPreparation ? c.estacion_codigo === station : true));
    }
    if (orderData.status === "fulfilled") setOrders(rows(orderData.value));
    if (categoryData.status === "fulfilled") setCategories(rows(categoryData.value).filter((c) => c.activa));
    if (productData.status === "fulfilled") setProducts(rows(productData.value).filter((p) => p.disponible && p.modalidad_preparacion && p.precio));
    const failed = results.find((result) => result.status === "rejected");
    if (failed?.status === "rejected") setError(String(failed.reason?.message || "No se pudo cargar la información."));
    else setError("");
  }, [profile]);

  const restore = useCallback(async () => {
    try {
      const token = await stored("access");
      if (!token) return;
      const me = await request<Profile>("/auth/me/");
      setProfile(me);
    } catch { await SecureStore.deleteItemAsync("access"); await SecureStore.deleteItemAsync("refresh"); }
    finally { setLoading(false); }
  }, []);
  useEffect(() => { void restore(); }, [restore]);
  useEffect(() => { if (profile) void loadData(); }, [profile, loadData]);
  useEffect(() => {
    if (!profile) return;
    if (!profile.roles.some((role) => ["supervisor", "mozo", "cocina", "barra"].includes(role.codigo))) return;
    let socket: WebSocket | null = null;
    let retryTimer: ReturnType<typeof setTimeout> | undefined;
    let closed = false;
    let retryDelay = 1000;
    const connect = async () => {
      const token = await stored("access");
      if (!token || closed) return;
      const wsRoot = API.replace(/^http/, "ws").replace(/\/api\/?$/, "");
      socket = new WebSocket(`${wsRoot}/ws/comandas/`, [`bearer.${token}`, "capricho.v1"]);
      socket.onopen = () => { retryDelay = 1000; setWsConnected(true); void loadData(); };
      socket.onmessage = () => { void loadData(); };
      socket.onclose = () => {
        setWsConnected(false);
        if (closed) return;
        retryTimer = setTimeout(() => { retryDelay = Math.min(retryDelay * 2, 15000); void connect(); }, retryDelay);
      };
      socket.onerror = () => socket?.close();
    };
    void connect();
    return () => { closed = true; if (retryTimer) clearTimeout(retryTimer); socket?.close(); };
  }, [profile, loadData]);

  async function signIn() {
    setBusy(true); setError("");
    try {
      const response = await fetch(`${API}/auth/token/`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ username, password }) });
      if (!response.ok) throw new Error("Usuario o contraseña incorrectos.");
      const tokens = await response.json();
      await SecureStore.setItemAsync("access", tokens.access);
      await SecureStore.setItemAsync("refresh", tokens.refresh);
      setProfile(await request<Profile>("/auth/me/")); setPassword("");
    } catch (e) { setError(e instanceof Error ? e.message : "No se pudo iniciar sesión."); }
    finally { setBusy(false); setLoading(false); }
  }
  async function run(action: () => Promise<unknown>) {
    setBusy(true); setError("");
    try { await action(); await loadData(); }
    catch (e) { setError(e instanceof Error ? e.message : "La operación no se completó."); }
    finally { setBusy(false); }
  }
  async function signOut() { await SecureStore.deleteItemAsync("access"); await SecureStore.deleteItemAsync("refresh"); setProfile(null); }

  function openProductModal(product: CatalogProduct) {
    setCustomProduct(product);
    setCustomQty(1);
    setCustomOptions([]);
    setCustomObs("");
  }
  function addToCart() {
    if (!customProduct) return;
    pendingOrderKey.current = "";
    const entry: CartEntry = {
      key: `${customProduct.id}-${Date.now()}-${Math.random()}`,
      producto: customProduct,
      cantidad: customQty,
      opciones_ids: customOptions,
      observacion: customObs.trim(),
    };
    setCart((prev) => [...prev, entry]);
    setCustomProduct(null);
  }
  function updateCartQty(key: string, delta: number) {
    pendingOrderKey.current = "";
    setCart((prev) => prev.map((item) => item.key === key ? { ...item, cantidad: item.cantidad + delta } : item).filter((item) => item.cantidad > 0));
  }
  const cartTotal = useMemo(() => cart.reduce((sum, item) => {
    const extras = (item.producto.opciones || []).filter((o) => item.opciones_ids.includes(o.id)).reduce((s, o) => s + Number(o.precio_adicional), 0);
    return sum + (Number(item.producto.precio) + extras) * item.cantidad;
  }, 0), [cart]);

  async function submitOrder() {
    if (!selectedAttention) throw new Error("Selecciona una mesa con atención abierta.");
    if (!cart.length) throw new Error("Agrega al menos un producto al carrito.");
    if (!pendingOrderKey.current) pendingOrderKey.current = "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, (char) => {
      const random = Math.floor(Math.random() * 16);
      return (char === "x" ? random : (random & 0x3) | 0x8).toString(16);
    });
    const lineas = cart.map((item) => ({
      producto: item.producto.id,
      cantidad: item.cantidad,
      opciones_ids: item.opciones_ids,
      observacion: item.observacion,
    }));
    await request("/pedidos/", { method: "POST", headers: { "Idempotency-Key": pendingOrderKey.current }, body: JSON.stringify({ atencion: selectedAttention, lineas }) });
    pendingOrderKey.current = "";
    setCart([]);
    setCartOpen(false);
    setTab("pedidos");
  }

  const roleCodes = profile?.roles.map((r) => r.codigo) || [];
  const canWait = roleCodes.some((r) => ["mozo", "supervisor"].includes(r));
  const isKitchen = roleCodes.includes("cocina");
  const isBar = roleCodes.includes("barra");
  const canPrepare = isKitchen || isBar || roleCodes.includes("supervisor");
  const pendingQrCount = orders.filter((o) => o.origen === "QR" && o.estado === "PENDIENTE_APROBACION").length;
  const visibleProducts = products.filter((p) =>
    (!selectedCategory || p.categoria === selectedCategory) &&
    `${p.nombre} ${p.descripcion || ""}`.toLowerCase().includes(search.toLowerCase()),
  );

  if (loading) return <SafeAreaView style={styles.center}><ActivityIndicator size="large" color="#a35431" /></SafeAreaView>;
  if (!profile) {
    return (
      <SafeAreaView style={styles.screen}>
        <StatusBar barStyle="dark-content" />
        <View style={styles.loginCard}>
          <View style={styles.brandBadge}><Text style={styles.brandBadgeText}>CF</Text></View>
          <Text style={styles.kicker}>CAPRICHO FUSCION</Text>
          <Text style={styles.title}>Operación móvil</Text>
          <Text style={styles.muted}>Ingresa con tu cuenta de trabajador.</Text>
          <TextInput autoCapitalize="none" placeholder="Usuario" placeholderTextColor="#9c8f86" value={username} onChangeText={setUsername} style={styles.input} />
          <TextInput placeholder="Contraseña" placeholderTextColor="#9c8f86" secureTextEntry value={password} onChangeText={setPassword} style={styles.input} />
          {error ? <Text style={styles.error}>{error}</Text> : null}
          <Button title={busy ? "Ingresando…" : "Iniciar sesión"} onPress={() => void signIn()} disabled={busy || !username || !password} />
        </View>
      </SafeAreaView>
    );
  }

  return (
    <SafeAreaView style={styles.screen}>
      <StatusBar barStyle="dark-content" />
      <View style={styles.header}>
        <View style={styles.headerLeft}>
          <View style={styles.brandBadgeSmall}><Text style={styles.brandBadgeTextSmall}>CF</Text></View>
          <View>
            <Text style={styles.kicker}>CAPRICHO FUSCION</Text>
            <Text style={styles.headerTitle}>Hola, {profile.first_name || profile.username}</Text>
            <Text style={styles.muted}>{profile.roles.map((r) => r.nombre).join(" · ")} · {wsConnected ? "En vivo" : "Sincronizando"}</Text>
          </View>
        </View>
        <Pressable onPress={() => void signOut()} style={styles.logoutBtn}><Text style={styles.logoutText}>Salir</Text></Pressable>
      </View>

      <View style={styles.tabs}>
        {canWait && <Pressable onPress={() => setTab("mesas")} style={[styles.tab, tab === "mesas" && styles.activeTab]}><Text style={[styles.tabText, tab === "mesas" && styles.activeTabText]}>Mesas</Text></Pressable>}
        {canWait && <Pressable onPress={() => setTab("carta")} style={[styles.tab, tab === "carta" && styles.activeTab]}><Text style={[styles.tabText, tab === "carta" && styles.activeTabText]}>Carta</Text></Pressable>}
        {canWait && <Pressable onPress={() => setTab("pedidos")} style={[styles.tab, tab === "pedidos" && styles.activeTab]}><Text style={[styles.tabText, tab === "pedidos" && styles.activeTabText]}>Pedidos{pendingQrCount > 0 ? ` (${pendingQrCount})` : ""}</Text></Pressable>}
        {canPrepare && <Pressable onPress={() => setTab("comandas")} style={[styles.tab, tab === "comandas" && styles.activeTab]}><Text style={[styles.tabText, tab === "comandas" && styles.activeTabText]}>{isBar ? "Barra" : "Comandas"}</Text></Pressable>}
      </View>

      {error ? <Text style={styles.errorBanner}>{error}</Text> : null}

      <ScrollView contentContainerStyle={styles.content}>
        {tab === "mesas" && canWait && (
          <>
            <View style={styles.sectionHeader}>
              <Text style={styles.heading}>Mesas del salón</Text>
              <Pressable onPress={() => void loadData()}><Text style={styles.link}>Actualizar</Text></Pressable>
            </View>
            <View style={styles.mesaGrid}>
              {tables.map((table) => {
                const openAtt = attentions.find((a) => a.mesa === table.id);
                const isAvail = table.estado === "DISPONIBLE";
                return (
                  <View key={table.id} style={styles.mesaCard}>
                    <View style={styles.rowBetween}>
                      <Text style={styles.mesaNumber}>Mesa {String(table.numero).padStart(2, "0")}</Text>
                      <View style={[styles.pill, isAvail ? styles.pillGreen : styles.pillAmber]}>
                        <Text style={[styles.pillText, isAvail ? styles.pillGreenText : styles.pillAmberText]}>{MESA_LABEL[table.estado] || table.estado}</Text>
                      </View>
                    </View>
                    <Text style={styles.muted}>Capacidad: {table.capacidad} personas</Text>
                    {isAvail && <Button title="Iniciar atención" onPress={() => void run(() => request(`/operacion/mesas/${table.id}/iniciar-atencion/`, { method: "POST", body: "{}" }))} disabled={busy} />}
                    {openAtt && <Button secondary title="Tomar pedido" onPress={() => { setSelectedAttention(openAtt.id); setTab("carta"); }} />}
                  </View>
                );
              })}
            </View>
          </>
        )}

        {tab === "carta" && canWait && (
          <>
            <Text style={styles.heading}>Registrar pedido</Text>
            <Text style={styles.muted}>Mesa con atención abierta:</Text>
            <View style={styles.chips}>
              {attentions.map((att) => (
                <Pressable key={att.id} onPress={() => { pendingOrderKey.current = ""; setSelectedAttention(att.id); }} style={[styles.chip, selectedAttention === att.id && styles.selectedChip]}>
                  <Text style={[styles.chipText, selectedAttention === att.id && styles.selectedChipText]}>Mesa {att.mesa_numero}</Text>
                </Pressable>
              ))}
              {attentions.length === 0 && <Text style={styles.muted}>No hay mesas en atención. Inicia una en Mesas.</Text>}
            </View>

            <TextInput placeholder="Buscar producto…" placeholderTextColor="#9c8f86" value={search} onChangeText={setSearch} style={styles.input} />

            <ScrollView horizontal showsHorizontalScrollIndicator={false} style={{ marginVertical: 10 }}>
              <Pressable onPress={() => setSelectedCategory(null)} style={[styles.chip, !selectedCategory && styles.selectedChip, { marginRight: 8 }]}>
                <Text style={[styles.chipText, !selectedCategory && styles.selectedChipText]}>Todas</Text>
              </Pressable>
              {categories.map((cat) => (
                <Pressable key={cat.id} onPress={() => setSelectedCategory(cat.id)} style={[styles.chip, selectedCategory === cat.id && styles.selectedChip, { marginRight: 8 }]}>
                  <Text style={[styles.chipText, selectedCategory === cat.id && styles.selectedChipText]}>{cat.nombre}</Text>
                </Pressable>
              ))}
            </ScrollView>

            {visibleProducts.map((product) => (
              <Pressable key={product.id} onPress={() => openProductModal(product)} style={styles.productCard}>
                {product.imagen_url ? (
                  <Image source={{ uri: product.imagen_url }} style={styles.productImage} resizeMode="cover" />
                ) : (
                  <View style={styles.productPlaceholder}><Text style={styles.placeholderText}>CF</Text></View>
                )}
                <View style={styles.productBody}>
                  <Text style={styles.productName}>{product.nombre}</Text>
                  {product.descripcion ? <Text numberOfLines={2} style={styles.muted}>{product.descripcion}</Text> : null}
                  {product.ingredientes ? <Text numberOfLines={1} style={styles.ingredientText}>Ing: {product.ingredientes}</Text> : null}
                  <View style={styles.rowBetween}>
                    <Text style={styles.priceText}>S/ {product.precio}</Text>
                    <View style={styles.addChip}><Text style={styles.addChipText}>Agregar +</Text></View>
                  </View>
                </View>
              </Pressable>
            ))}
          </>
        )}

        {tab === "pedidos" && canWait && (
          <>
            <View style={styles.sectionHeader}>
              <Text style={styles.heading}>Pedidos recientes</Text>
              <Pressable onPress={() => void loadData()}><Text style={styles.link}>Actualizar</Text></Pressable>
            </View>
            {orders.map((order) => (
              <View key={order.id} style={styles.card}>
                <View style={styles.rowBetween}>
                  <Text style={styles.cardTitle}>Mesa {order.mesa_numero} · #{order.id}{order.origen === "QR" ? " · QR" : ""}</Text>
                  <Text style={styles.priceText}>S/ {order.total}</Text>
                </View>
                <Text style={styles.muted}>{PEDIDO_LABEL[order.estado] || order.estado}</Text>
                {order.lineas.map((line, i) => (
                  <Text key={i} style={styles.body}>
                    {line.cantidad} × {line.nombre_producto}
                    {line.modificaciones?.length ? ` [${line.modificaciones.join(", ")}]` : ""}
                    {line.observacion ? ` · ${line.observacion}` : ""}
                  </Text>
                ))}
                {order.origen === "QR" && order.estado === "PENDIENTE_APROBACION" && (
                  <View style={styles.rowActions}>
                    <View style={{ flex: 1 }}><Button title="Aprobar QR" onPress={() => void run(() => request(`/pedidos/${order.id}/aprobar/`, { method: "POST", body: "{}" }))} disabled={busy} /></View>
                    <View style={{ flex: 1 }}><Button secondary title="Rechazar" onPress={() => void run(() => request(`/pedidos/${order.id}/anular/`, { method: "POST", body: JSON.stringify({ motivo: "Rechazado por mozo desde móvil" }) }))} disabled={busy} /></View>
                  </View>
                )}
              </View>
            ))}
          </>
        )}

        {tab === "comandas" && canPrepare && (
          <>
            <View style={styles.sectionHeader}>
              <Text style={styles.heading}>Cola {isBar ? "Barra" : isKitchen ? "Cocina" : "de preparación"}</Text>
              <Pressable onPress={() => void loadData()}><Text style={styles.link}>Actualizar</Text></Pressable>
            </View>
            {commands.map((command) => (
              <View key={command.id} style={styles.card}>
                <Text style={styles.cardTitle}>Mesa {command.mesa_numero} · {command.estado}</Text>
                {command.items.map((item) => (
                  <Text key={item.id} style={styles.body}>
                    {item.cantidad} × {item.nombre_producto}
                    {item.modificaciones?.length ? ` [${item.modificaciones.join(", ")}]` : ""}
                    {item.observacion ? ` · ${item.observacion}` : ""}
                  </Text>
                ))}
                {command.estado === "PENDIENTE" && <Button title="Comenzar preparación" onPress={() => void run(() => request(`/comandas/${command.id}/avanzar/`, { method: "POST", body: JSON.stringify({ estado: "EN_PREPARACION" }) }))} disabled={busy} />}
                {command.estado === "EN_PREPARACION" && <Button title="Marcar lista" onPress={() => void run(() => request(`/comandas/${command.id}/avanzar/`, { method: "POST", body: JSON.stringify({ estado: "LISTA" }) }))} disabled={busy} />}
              </View>
            ))}
          </>
        )}
      </ScrollView>

      {cart.length > 0 && canWait && (
        <View style={styles.cartBar}>
          <View>
            <Text style={styles.cartCount}>{cart.reduce((s, i) => s + i.cantidad, 0)} productos</Text>
            <Text style={styles.cartTotal}>S/ {cartTotal.toFixed(2)}</Text>
          </View>
          <Pressable onPress={() => setCartOpen(true)} style={styles.cartBtn}>
            <Text style={styles.cartBtnText}>Ver carrito</Text>
          </Pressable>
        </View>
      )}

      <Modal visible={Boolean(customProduct)} transparent animationType="slide">
        <View style={styles.modalBackdrop}>
          <View style={styles.modalCard}>
            {customProduct && (
              <>
                <View style={styles.rowBetween}>
                  <Text style={styles.cardTitle}>{customProduct.nombre}</Text>
                  <Pressable onPress={() => setCustomProduct(null)}><Text style={styles.link}>Cerrar</Text></Pressable>
                </View>
                <Text style={styles.priceText}>S/ {customProduct.precio}</Text>
                {customProduct.descripcion ? <Text style={styles.body}>{customProduct.descripcion}</Text> : null}
                {customProduct.ingredientes ? <Text style={styles.muted}>Ingredientes: {customProduct.ingredientes}</Text> : null}
                {customProduct.descripcion_interna ? <Text style={styles.noteBox}>Nota para mozo: {customProduct.descripcion_interna}</Text> : null}
                <View style={[styles.rowBetween, { marginVertical: 12 }]}>
                  <Text style={styles.productName}>Cantidad</Text>
                  <View style={styles.qtyRow}>
                    <Pressable onPress={() => setCustomQty((q) => Math.max(1, q - 1))} style={styles.stepper}><Text style={styles.stepperText}>−</Text></Pressable>
                    <Text style={styles.quantity}>{customQty}</Text>
                    <Pressable onPress={() => setCustomQty((q) => q + 1)} style={styles.stepper}><Text style={styles.stepperText}>+</Text></Pressable>
                  </View>
                </View>
                {customProduct.opciones && customProduct.opciones.filter((o) => o.activa).length > 0 && (
                  <View style={styles.chips}>
                    {customProduct.opciones.filter((o) => o.activa).map((op) => {
                      const active = customOptions.includes(op.id);
                      return (
                        <Pressable key={op.id} onPress={() => setCustomOptions((prev) => active ? prev.filter((id) => id !== op.id) : [...prev, op.id])} style={[styles.chip, active && styles.selectedChip]}>
                          <Text style={[styles.chipText, active && styles.selectedChipText]}>{op.nombre}{Number(op.precio_adicional) > 0 ? ` (+S/ ${op.precio_adicional})` : ""}</Text>
                        </Pressable>
                      );
                    })}
                  </View>
                )}
                <TextInput maxLength={500} value={customObs} onChangeText={setCustomObs} placeholder="Observaciones (ej: sin sal, término medio)" placeholderTextColor="#9c8f86" style={styles.input} />
                <Button title="Agregar al carrito" onPress={addToCart} />
              </>
            )}
          </View>
        </View>
      </Modal>

      <Modal visible={cartOpen} transparent animationType="slide">
        <View style={styles.modalBackdrop}>
          <View style={styles.modalCard}>
            <View style={styles.rowBetween}>
              <Text style={styles.cardTitle}>Carrito del pedido</Text>
              <Pressable onPress={() => setCartOpen(false)}><Text style={styles.link}>Cerrar</Text></Pressable>
            </View>
            <ScrollView style={{ maxHeight: 300, marginVertical: 10 }}>
              {cart.map((item) => (
                <View key={item.key} style={styles.cartItem}>
                  <View style={{ flex: 1 }}>
                    <Text style={styles.productName}>{item.producto.nombre}</Text>
                    {item.observacion ? <Text style={styles.muted}>Obs: {item.observacion}</Text> : null}
                  </View>
                  <View style={styles.qtyRow}>
                    <Pressable onPress={() => updateCartQty(item.key, -1)} style={styles.stepper}><Text style={styles.stepperText}>−</Text></Pressable>
                    <Text style={styles.quantity}>{item.cantidad}</Text>
                    <Pressable onPress={() => updateCartQty(item.key, 1)} style={styles.stepper}><Text style={styles.stepperText}>+</Text></Pressable>
                  </View>
                </View>
              ))}
            </ScrollView>
            <View style={styles.rowBetween}>
              <Text style={styles.cardTitle}>Total</Text>
              <Text style={styles.priceText}>S/ {cartTotal.toFixed(2)}</Text>
            </View>
            <Button title={busy ? "Enviando…" : "Confirmar pedido"} onPress={() => void run(submitOrder)} disabled={busy || !selectedAttention} />
          </View>
        </View>
      </Modal>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: "#f7f3ee" },
  center: { flex: 1, alignItems: "center", justifyContent: "center", backgroundColor: "#f7f3ee" },
  loginCard: { margin: 24, marginTop: 70, backgroundColor: "#fff", padding: 24, borderRadius: 20, gap: 12, elevation: 3 },
  brandBadge: { width: 48, height: 48, borderRadius: 14, backgroundColor: "#a35431", alignItems: "center", justifyContent: "center" },
  brandBadgeText: { color: "#fff", fontWeight: "800", fontSize: 18 },
  brandBadgeSmall: { width: 38, height: 38, borderRadius: 10, backgroundColor: "#a35431", alignItems: "center", justifyContent: "center" },
  brandBadgeTextSmall: { color: "#fff", fontWeight: "800", fontSize: 14 },
  header: { paddingHorizontal: 16, paddingVertical: 12, flexDirection: "row", justifyContent: "space-between", alignItems: "center", backgroundColor: "#fff", borderBottomWidth: 1, borderColor: "#ede4db" },
  headerLeft: { flexDirection: "row", alignItems: "center", gap: 10 },
  headerTitle: { color: "#31251f", fontSize: 18, fontWeight: "800" },
  kicker: { color: "#a35431", fontSize: 10, fontWeight: "800", letterSpacing: 1.5 },
  title: { color: "#31251f", fontSize: 24, fontWeight: "800" },
  muted: { color: "#7a6e66", fontSize: 12, marginTop: 2 },
  logoutBtn: { paddingHorizontal: 12, paddingVertical: 6, borderRadius: 8, backgroundColor: "#f4ebe3" },
  logoutText: { color: "#a35431", fontWeight: "700", fontSize: 13 },
  tabs: { flexDirection: "row", backgroundColor: "#fff", borderBottomWidth: 1, borderColor: "#ede4db" },
  tab: { flex: 1, paddingVertical: 12, alignItems: "center" },
  activeTab: { borderBottomWidth: 3, borderBottomColor: "#a35431" },
  tabText: { color: "#6e6158", fontWeight: "700", fontSize: 13 },
  activeTabText: { color: "#a35431" },
  content: { padding: 14, paddingBottom: 90 },
  sectionHeader: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", marginBottom: 8 },
  heading: { fontSize: 18, fontWeight: "800", color: "#31251f", marginVertical: 6 },
  mesaGrid: { flexDirection: "row", flexWrap: "wrap", gap: 10 },
  mesaCard: { width: "48%", backgroundColor: "#fff", borderRadius: 14, padding: 12, borderWidth: 1, borderColor: "#ede4db", gap: 6 },
  mesaNumber: { fontSize: 16, fontWeight: "800", color: "#31251f" },
  pill: { paddingHorizontal: 8, paddingVertical: 3, borderRadius: 999 },
  pillText: { fontSize: 11, fontWeight: "700" },
  pillGreen: { backgroundColor: "#e6f4ea" },
  pillGreenText: { color: "#1e7e34", fontSize: 11, fontWeight: "700" },
  pillAmber: { backgroundColor: "#fef3c7" },
  pillAmberText: { color: "#b45309", fontSize: 11, fontWeight: "700" },
  productCard: { flexDirection: "row", backgroundColor: "#fff", borderRadius: 14, padding: 10, marginBottom: 10, borderWidth: 1, borderColor: "#ede4db", gap: 12 },
  productImage: { width: 84, height: 84, borderRadius: 10, backgroundColor: "#f2e9e0" },
  productPlaceholder: { width: 84, height: 84, borderRadius: 10, backgroundColor: "#f2e9e0", alignItems: "center", justifyContent: "center" },
  placeholderText: { color: "#a35431", fontWeight: "800", fontSize: 18 },
  productBody: { flex: 1, justifyContent: "space-between" },
  productName: { fontWeight: "800", color: "#31251f", fontSize: 15 },
  ingredientText: { color: "#8c7d73", fontSize: 11, marginTop: 2 },
  priceText: { color: "#a35431", fontWeight: "800", fontSize: 15 },
  addChip: { backgroundColor: "#a35431", paddingHorizontal: 10, paddingVertical: 5, borderRadius: 8 },
  addChipText: { color: "#fff", fontWeight: "700", fontSize: 12 },
  card: { backgroundColor: "#fff", borderRadius: 14, padding: 14, marginBottom: 10, borderWidth: 1, borderColor: "#ede4db", gap: 6 },
  cardTitle: { color: "#31251f", fontSize: 16, fontWeight: "800" },
  body: { color: "#4f433c", fontSize: 13, marginTop: 2 },
  rowBetween: { flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
  rowActions: { flexDirection: "row", gap: 8, marginTop: 6 },
  button: { backgroundColor: "#a35431", paddingHorizontal: 14, paddingVertical: 11, borderRadius: 10, alignItems: "center", marginTop: 6 },
  buttonText: { color: "#fff", fontWeight: "800", fontSize: 14 },
  secondaryButton: { backgroundColor: "#f2e9e0", borderWidth: 1, borderColor: "#dfcfc1" },
  secondaryText: { color: "#73432c" },
  disabled: { opacity: 0.5 },
  link: { color: "#a35431", fontWeight: "800", fontSize: 13 },
  input: { backgroundColor: "#fff", borderWidth: 1, borderColor: "#e2d6ca", padding: 12, borderRadius: 10, color: "#31251f", marginTop: 6 },
  error: { color: "#a52f24", fontSize: 13, fontWeight: "600" },
  errorBanner: { backgroundColor: "#fff0ed", color: "#a52f24", padding: 10, marginHorizontal: 14, marginTop: 8, borderRadius: 8, fontSize: 13 },
  chips: { flexDirection: "row", flexWrap: "wrap", gap: 8, marginVertical: 8 },
  chip: { paddingHorizontal: 12, paddingVertical: 8, borderRadius: 999, backgroundColor: "#ede4db" },
  selectedChip: { backgroundColor: "#a35431" },
  chipText: { color: "#493b32", fontWeight: "700", fontSize: 12 },
  selectedChipText: { color: "#fff" },
  cartBar: { position: "absolute", bottom: 0, left: 0, right: 0, backgroundColor: "#31251f", paddingHorizontal: 18, paddingVertical: 12, flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
  cartCount: { color: "#e6d8cc", fontSize: 12 },
  cartTotal: { color: "#fff", fontSize: 18, fontWeight: "800" },
  cartBtn: { backgroundColor: "#a35431", paddingHorizontal: 18, paddingVertical: 10, borderRadius: 10 },
  cartBtnText: { color: "#fff", fontWeight: "800" },
  modalBackdrop: { flex: 1, backgroundColor: "rgba(0,0,0,0.45)", justifyContent: "flex-end" },
  modalCard: { backgroundColor: "#fff", borderTopLeftRadius: 22, borderTopRightRadius: 22, padding: 20, gap: 8 },
  noteBox: { backgroundColor: "#fef3c7", color: "#92400e", padding: 10, borderRadius: 8, fontSize: 12, marginTop: 4 },
  qtyRow: { flexDirection: "row", alignItems: "center", gap: 10 },
  stepper: { width: 34, height: 34, borderRadius: 17, alignItems: "center", justifyContent: "center", backgroundColor: "#f2e9e0" },
  stepperText: { fontSize: 18, fontWeight: "800", color: "#31251f" },
  quantity: { minWidth: 20, textAlign: "center", fontWeight: "800", fontSize: 15 },
  cartItem: { flexDirection: "row", alignItems: "center", paddingVertical: 10, borderBottomWidth: 1, borderColor: "#f0e7de" },
});
