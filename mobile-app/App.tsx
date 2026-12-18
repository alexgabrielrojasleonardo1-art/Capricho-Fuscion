import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  ActivityIndicator, FlatList, Pressable, SafeAreaView, ScrollView, StatusBar,
  StyleSheet, Text, TextInput, View,
} from "react-native";
import * as SecureStore from "expo-secure-store";

const API = (process.env.EXPO_PUBLIC_API_URL || "http://10.0.2.2:8000/api").replace(/\/$/, "");
type Role = { codigo: string; nombre: string };
type Profile = { username: string; first_name: string; last_name: string; roles: Role[] };
type Mesa = { id: number; numero: number; capacidad: number; estado: string; mozo_asignado: number | null };
type Atencion = { id: number; mesa: number; mesa_numero: number; estado: string; mozo_nombre: string };
type ComandaItem = { id: number; nombre_producto: string; cantidad: number; modificaciones?: string[]; observacion: string };
type Comanda = { id: number; mesa_numero: number; estacion_codigo: string; estado: string; items: ComandaItem[] };
type Pedido = { id: number; atencion: number; mesa_numero: number; origen?: string; estado: string; total: string; lineas: { nombre_producto: string; cantidad: number; modificaciones?: string[]; observacion: string }[] };
type OpcionPersonalizacion = { id: number; nombre: string; tipo: string; precio_adicional: string; activa: boolean };
type CatalogProduct = { id: number; categoria: number; nombre: string; descripcion?: string; ingredientes?: string; descripcion_interna?: string; precio: string; disponible: boolean; modalidad_preparacion: string; estaciones: number[]; opciones?: OpcionPersonalizacion[] };
type CatalogCategory = { id: number; nombre: string; activa: boolean };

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
    throw new Error(body || `Solicitud fallida (${response.status})`);
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}
function rows<T>(data: T[] | { results: T[] }): T[] { return Array.isArray(data) ? data : data.results; }
function Button({ title, onPress, secondary = false, disabled = false }: { title: string; onPress: () => void; secondary?: boolean; disabled?: boolean }) {
  return <Pressable disabled={disabled} onPress={onPress} style={[styles.button, secondary && styles.secondaryButton, disabled && styles.disabled]}><Text style={[styles.buttonText, secondary && styles.secondaryText]}>{title}</Text></Pressable>;
}

export default function App() {
  const [profile, setProfile] = useState<Profile | null>(null);
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [tab, setTab] = useState("operacion");
  const [tables, setTables] = useState<Mesa[]>([]);
  const [attentions, setAttentions] = useState<Atencion[]>([]);
  const [commands, setCommands] = useState<Comanda[]>([]);
  const [orders, setOrders] = useState<Pedido[]>([]);
  const [categories, setCategories] = useState<CatalogCategory[]>([]);
  const [products, setProducts] = useState<CatalogProduct[]>([]);
  const [selectedAttention, setSelectedAttention] = useState<number | null>(null);
  const [quantities, setQuantities] = useState<Record<number, number>>({});
  const [selectedOptions, setSelectedOptions] = useState<Record<number, number[]>>({});
  const [observations, setObservations] = useState<Record<number, string>>({});
  const pendingOrderKey = useRef("");

  const loadData = useCallback(async () => {
    if (!profile) return;
    const activeRoles = profile.roles.map((r) => r.codigo);
    const canWait = activeRoles.some((r) => ["mozo", "supervisor", "gerente", "propietario"].includes(r));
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
      await request("/auth/me/");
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
    if (!profile.roles.some((role) => ["propietario", "gerente", "supervisor", "mozo", "cocina", "barra"].includes(role.codigo))) return;
    let socket: WebSocket | null = null;
    let retryTimer: ReturnType<typeof setTimeout> | undefined;
    let closed = false;
    let retryDelay = 1000;
    const connect = async () => {
      const token = await stored("access");
      if (!token || closed) return;
      const wsRoot = API.replace(/^http/, "ws").replace(/\/api\/?$/, "");
      socket = new WebSocket(`${wsRoot}/ws/comandas/`, [`bearer.${token}`, "capricho.v1"]);
      socket.onopen = () => { retryDelay = 1000; void loadData(); };
      socket.onmessage = () => { void loadData(); };
      socket.onclose = () => {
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
  async function createOrder() {
    if (!selectedAttention) throw new Error("Selecciona una atención abierta.");
    const lines = Object.entries(quantities).filter(([, quantity]) => quantity > 0).map(([product, quantity]) => ({
      producto: Number(product),
      cantidad: quantity,
      opciones_ids: selectedOptions[Number(product)] || [],
      observacion: observations[Number(product)] || "",
    }));
    if (!lines.length) throw new Error("Agrega al menos un producto.");
    if (!pendingOrderKey.current) pendingOrderKey.current = "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, (char) => {
      const random = Math.floor(Math.random() * 16);
      return (char === "x" ? random : (random & 0x3) | 0x8).toString(16);
    });
    await request("/pedidos/", { method: "POST", headers: { "Idempotency-Key": pendingOrderKey.current }, body: JSON.stringify({ atencion: selectedAttention, lineas: lines }) });
    pendingOrderKey.current = "";
    setQuantities({}); setSelectedOptions({}); setObservations({}); setSelectedAttention(null);
  }
  const roleCodes = profile?.roles.map((r) => r.codigo) || [];
  const canWait = roleCodes.some((r) => ["mozo", "supervisor", "gerente", "propietario"].includes(r));
  const isKitchen = roleCodes.includes("cocina");
  const isBar = roleCodes.includes("barra");
  const canPrepare = isKitchen || isBar || roleCodes.some((r) => ["supervisor", "gerente", "propietario"].includes(r));

  if (loading) return <SafeAreaView style={styles.center}><ActivityIndicator size="large" color="#a35431" /></SafeAreaView>;
  if (!profile) return <SafeAreaView style={styles.screen}><StatusBar barStyle="dark-content" /><View style={styles.loginCard}><Text style={styles.kicker}>CAPRICHO FUSCION</Text><Text style={styles.title}>Operación móvil</Text><Text style={styles.muted}>Ingresa con tu cuenta de trabajador.</Text><TextInput autoCapitalize="none" placeholder="Usuario" value={username} onChangeText={setUsername} style={styles.input} /><TextInput placeholder="Contraseña" secureTextEntry value={password} onChangeText={setPassword} style={styles.input} />{error ? <Text style={styles.error}>{error}</Text> : null}<Button title={busy ? "Ingresando…" : "Iniciar sesión"} onPress={() => void signIn()} disabled={busy || !username || !password} /></View></SafeAreaView>;

  return <SafeAreaView style={styles.screen}>
    <StatusBar barStyle="dark-content" />
    <View style={styles.header}><View><Text style={styles.kicker}>CAPRICHO FUSCION</Text><Text style={styles.title}>Hola, {profile.first_name || profile.username}</Text><Text style={styles.muted}>{profile.roles.map((r) => r.nombre).join(" · ")}</Text></View><Pressable onPress={() => void signOut()}><Text style={styles.link}>Salir</Text></Pressable></View>
    <View style={styles.tabs}>{canWait && <Pressable onPress={() => setTab("operacion")} style={[styles.tab, tab === "operacion" && styles.activeTab]}><Text style={styles.tabText}>Mesas</Text></Pressable>}{canWait && <Pressable onPress={() => setTab("pedidos")} style={[styles.tab, tab === "pedidos" && styles.activeTab]}><Text style={styles.tabText}>Pedidos</Text></Pressable>}{canPrepare && <Pressable onPress={() => setTab("comandas")} style={[styles.tab, tab === "comandas" && styles.activeTab]}><Text style={styles.tabText}>{isBar ? "Barra" : "Comandas"}</Text></Pressable>}</View>
    {error ? <Text style={styles.errorBanner}>{error}</Text> : null}
    <ScrollView contentContainerStyle={styles.content}>
      {tab === "operacion" && canWait && <>
        <View style={styles.sectionHeader}><Text style={styles.heading}>Mesas</Text><Pressable onPress={() => void loadData()}><Text style={styles.link}>Actualizar</Text></Pressable></View>
        {tables.map((table) => <View key={table.id} style={styles.card}><View style={styles.row}><View><Text style={styles.cardTitle}>Mesa {table.numero}</Text><Text style={styles.muted}>Capacidad {table.capacidad} · {table.estado}</Text></View>{table.estado === "DISPONIBLE" && <Button title="Iniciar atención" onPress={() => void run(() => request(`/operacion/mesas/${table.id}/iniciar-atencion/`, { method: "POST", body: "{}" }))} disabled={busy} />}</View></View>)}
        <Text style={styles.heading}>Registrar pedido</Text>
        <Text style={styles.muted}>Atención abierta</Text>
        <View style={styles.chips}>{attentions.map((attention) => <Pressable key={attention.id} onPress={() => { pendingOrderKey.current = ""; setSelectedAttention(attention.id); }} style={[styles.chip, selectedAttention === attention.id && styles.selectedChip]}><Text style={styles.chipText}>Mesa {attention.mesa_numero}</Text></Pressable>)}</View>
        {categories.map((category) => <View key={category.id}><Text style={styles.categoryTitle}>{category.nombre}</Text>{products.filter((p) => p.categoria === category.id).map((product) => <View key={product.id} style={styles.productRow}><View style={{ flex: 1 }}><Text style={styles.productName}>{product.nombre}</Text><Text style={styles.muted}>S/ {product.precio}</Text>{product.ingredientes ? <Text style={styles.muted}>Ing: {product.ingredientes}</Text> : null}{product.descripcion_interna ? <Text style={[styles.muted, { color: "#a35431" }]}>Nota: {product.descripcion_interna}</Text> : null}</View><Pressable onPress={() => { pendingOrderKey.current = ""; setQuantities((q) => ({ ...q, [product.id]: Math.max(0, (q[product.id] || 0) - 1) })); }} style={styles.stepper}><Text>−</Text></Pressable><Text style={styles.quantity}>{quantities[product.id] || 0}</Text><Pressable onPress={() => { pendingOrderKey.current = ""; setQuantities((q) => ({ ...q, [product.id]: (q[product.id] || 0) + 1 })); }} style={styles.stepper}><Text>+</Text></Pressable>{quantities[product.id] > 0 && product.opciones && product.opciones.filter((o) => o.activa).length > 0 && <View style={[styles.chips, { width: "100%", marginVertical: 4 }]}>{product.opciones.filter((o) => o.activa).map((op) => { const active = (selectedOptions[product.id] || []).includes(op.id); return <Pressable key={op.id} onPress={() => { pendingOrderKey.current = ""; setSelectedOptions((prev) => { const cur = prev[product.id] || []; return { ...prev, [product.id]: active ? cur.filter((id) => id !== op.id) : [...cur, op.id] }; }); }} style={[styles.chip, active && styles.selectedChip]}><Text style={styles.chipText}>{op.nombre}{Number(op.precio_adicional) > 0 ? ` (+S/${op.precio_adicional})` : ""}</Text></Pressable>; })}</View>}{quantities[product.id] > 0 && <TextInput maxLength={500} value={observations[product.id] || ""} onChangeText={(text) => { pendingOrderKey.current = ""; setObservations((current) => ({ ...current, [product.id]: text })); }} placeholder="Observación" style={[styles.input, { width: "100%" }]} />}</View>)}</View>)}
        <Button title={busy ? "Enviando…" : "Enviar pedido"} onPress={() => void run(createOrder)} disabled={busy || !selectedAttention} />
      </>}
      {tab === "pedidos" && canWait && <><Text style={styles.heading}>Pedidos recientes</Text>{orders.map((order) => <View key={order.id} style={styles.card}><Text style={styles.cardTitle}>Mesa {order.mesa_numero} · #{order.id}{order.origen === "QR" ? " · QR" : ""}</Text><Text style={styles.muted}>{order.estado} · S/ {order.total}</Text>{order.lineas.map((line, i) => <Text key={i} style={styles.body}>{line.cantidad} × {line.nombre_producto}{line.modificaciones?.length ? ` [${line.modificaciones.join(", ")}]` : ""}{line.observacion ? ` · ${line.observacion}` : ""}</Text>)}{order.origen === "QR" && order.estado === "PENDIENTE_APROBACION" && <View style={styles.row}><Button title="Aprobar QR" onPress={() => void run(() => request(`/pedidos/${order.id}/aprobar/`, { method: "POST", body: "{}" }))} disabled={busy} /><Button secondary title="Rechazar" onPress={() => void run(() => request(`/pedidos/${order.id}/anular/`, { method: "POST", body: JSON.stringify({ motivo: "Rechazado por mozo desde móvil" }) }))} disabled={busy} /></View>}</View>)}</>}
      {tab === "comandas" && canPrepare && <><View style={styles.sectionHeader}><Text style={styles.heading}>Cola {isBar ? "Barra" : isKitchen ? "Cocina" : "de preparación"}</Text><Pressable onPress={() => void loadData()}><Text style={styles.link}>Actualizar</Text></Pressable></View>{commands.map((command) => <View key={command.id} style={styles.card}><Text style={styles.cardTitle}>Mesa {command.mesa_numero} · {command.estado}</Text>{command.items.map((item) => <Text key={item.id} style={styles.body}>{item.cantidad} × {item.nombre_producto}{item.modificaciones?.length ? ` [${item.modificaciones.join(", ")}]` : ""}{item.observacion ? ` · ${item.observacion}` : ""}</Text>)}{command.estado === "PENDIENTE" && <Button title="Comenzar preparación" onPress={() => void run(() => request(`/comandas/${command.id}/avanzar/`, { method: "POST", body: JSON.stringify({ estado: "EN_PREPARACION" }) }))} disabled={busy} />}{command.estado === "EN_PREPARACION" && <Button title="Marcar lista" onPress={() => void run(() => request(`/comandas/${command.id}/avanzar/`, { method: "POST", body: JSON.stringify({ estado: "LISTA" }) }))} disabled={busy} />}</View>)}</>}
      {profile.roles.every((r) => ["cocina", "barra"].includes(r.codigo)) && !canWait && !canPrepare && <Text style={styles.muted}>Tu rol no tiene una pantalla operativa asignada.</Text>}
    </ScrollView>
    <View style={styles.footer}><Button secondary title={busy ? "Sincronizando…" : "Actualizar datos"} onPress={() => void loadData()} disabled={busy} /></View>
  </SafeAreaView>;
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: "#f6f2ec" }, center: { flex: 1, alignItems: "center", justifyContent: "center" },
  loginCard: { margin: 24, marginTop: 90, backgroundColor: "white", padding: 24, borderRadius: 20, gap: 14 },
  header: { paddingHorizontal: 20, paddingTop: 14, paddingBottom: 16, flexDirection: "row", justifyContent: "space-between", alignItems: "center", backgroundColor: "#fff" },
  kicker: { color: "#a35431", fontSize: 11, fontWeight: "800", letterSpacing: 2 }, title: { color: "#31251f", fontSize: 24, fontWeight: "800", marginTop: 5 }, muted: { color: "#81756d", fontSize: 13, marginTop: 4 },
  tabs: { flexDirection: "row", backgroundColor: "white", borderTopWidth: 1, borderColor: "#eee7df" }, tab: { paddingHorizontal: 18, paddingVertical: 14 }, activeTab: { borderBottomWidth: 3, borderBottomColor: "#a35431" }, tabText: { color: "#493b32", fontWeight: "700" },
  content: { padding: 16, paddingBottom: 30 }, sectionHeader: { flexDirection: "row", justifyContent: "space-between", alignItems: "center" }, heading: { fontSize: 19, fontWeight: "800", color: "#31251f", marginVertical: 12 },
  card: { backgroundColor: "white", borderRadius: 14, padding: 15, marginBottom: 10, borderWidth: 1, borderColor: "#ede4db" }, row: { flexDirection: "row", alignItems: "center", justifyContent: "space-between", gap: 10 }, cardTitle: { color: "#31251f", fontSize: 16, fontWeight: "800" }, body: { color: "#5c514a", marginTop: 8 },
  button: { backgroundColor: "#a35431", paddingHorizontal: 15, paddingVertical: 12, borderRadius: 10, alignItems: "center", marginVertical: 5 }, buttonText: { color: "white", fontWeight: "800" }, secondaryButton: { backgroundColor: "#f2e9e0", borderWidth: 1, borderColor: "#dfcfc1" }, secondaryText: { color: "#73432c" }, disabled: { opacity: 0.5 },
  link: { color: "#a35431", fontWeight: "800", padding: 8 }, input: { backgroundColor: "#faf8f5", borderWidth: 1, borderColor: "#e8ddd3", padding: 13, borderRadius: 10, color: "#31251f" }, error: { color: "#a52f24" }, errorBanner: { backgroundColor: "#fff0ed", color: "#a52f24", padding: 12, marginHorizontal: 16, marginTop: 10, borderRadius: 8 },
  chips: { flexDirection: "row", flexWrap: "wrap", gap: 8, marginVertical: 10 }, chip: { padding: 10, borderRadius: 20, backgroundColor: "#eee7df" }, selectedChip: { backgroundColor: "#d9a78e" }, chipText: { color: "#493b32", fontWeight: "700" }, categoryTitle: { marginTop: 15, fontWeight: "800", color: "#73432c", fontSize: 15 },
  productRow: { flexDirection: "row", flexWrap: "wrap", alignItems: "center", backgroundColor: "white", padding: 12, marginTop: 6, borderRadius: 10, gap: 12 }, productName: { fontWeight: "700", color: "#31251f" }, stepper: { width: 34, height: 34, borderRadius: 17, alignItems: "center", justifyContent: "center", backgroundColor: "#f2e9e0" }, quantity: { minWidth: 20, textAlign: "center", fontWeight: "800" }, footer: { padding: 12, backgroundColor: "white", borderTopWidth: 1, borderColor: "#eee7df" },
});
