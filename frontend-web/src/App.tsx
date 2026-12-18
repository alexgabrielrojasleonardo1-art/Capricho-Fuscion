import { useEffect, useMemo, useState } from "react";
import type { ReactNode } from "react";
import {
  Activity, BarChart3, Bell, BookOpen, ChefHat, ChevronDown, ClipboardList, Wallet,
  LayoutDashboard, LogOut, Menu, Shield, Utensils, X,
} from "lucide-react";
import { BrowserRouter, Link, Navigate, Outlet, Route, Routes, useLocation } from "react-router-dom";
import { AuthProvider, useAuth } from "./auth/AuthContext";
import { RealtimeBridge } from "./auth/RealtimeBridge";
import { LoginPage } from "./pages/LoginPage";
import { DashboardPage } from "./pages/DashboardPage";
import { CatalogPage } from "./pages/CatalogPage";
import { MesasPage } from "./pages/MesasPage";
import { PedidosPage } from "./pages/PedidosPage";
import { ComandasPage } from "./pages/ComandasPage";
import { CajaPage } from "./pages/CajaPage";
import { UsuariosPage } from "./pages/UsuariosPage";
import { ReportesPage } from "./pages/ReportesPage";

const links = [
  { to: "/", label: "Resumen", icon: LayoutDashboard, roles: [] },
  { to: "/catalogo", label: "Catálogo", icon: BookOpen, roles: ["propietario", "gerente", "supervisor", "cajero", "almacenero", "compras", "contador", "auditor", "mozo"] },
  { to: "/mesas", label: "Mesas y atención", icon: Utensils, roles: ["propietario", "gerente", "supervisor", "mozo", "contador", "auditor"] },
  { to: "/pedidos", label: "Pedidos", icon: ClipboardList, roles: ["propietario", "gerente", "supervisor", "mozo", "cajero", "contador", "auditor"] },
  { to: "/comandas", label: "Cocina y barra", icon: ChefHat, roles: ["propietario", "gerente", "supervisor", "mozo", "cocina", "barra"] },
  { to: "/caja", label: "Caja y pagos", icon: Wallet, roles: ["propietario", "gerente", "supervisor", "cajero", "contador", "auditor"] },
  { to: "/reportes", label: "Reportes", icon: BarChart3, roles: ["propietario", "gerente", "supervisor", "cajero", "contador", "auditor"] },
  { to: "/usuarios", label: "Usuarios y roles", icon: Shield, roles: ["propietario", "gerente"] },
];

function AppRoutes() {
  return (
    <AuthProvider>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route element={<ProtectedShell />}>
          <Route index element={<DashboardPage />} />
          <Route path="catalogo" element={<RoleRoute roles={["propietario", "gerente", "supervisor", "cajero", "almacenero", "compras", "contador", "auditor", "mozo"]}><CatalogPage /></RoleRoute>} />
          <Route path="mesas" element={<RoleRoute roles={["propietario", "gerente", "supervisor", "mozo", "contador", "auditor"]}><MesasPage /></RoleRoute>} />
          <Route path="pedidos" element={<RoleRoute roles={["propietario", "gerente", "supervisor", "mozo", "cajero", "contador", "auditor"]}><PedidosPage /></RoleRoute>} />
          <Route path="comandas" element={<RoleRoute roles={["propietario", "gerente", "supervisor", "mozo", "cocina", "barra"]}><ComandasPage /></RoleRoute>} />
          <Route path="caja" element={<RoleRoute roles={["propietario", "gerente", "supervisor", "cajero", "contador", "auditor"]}><CajaPage /></RoleRoute>} />
          <Route path="reportes" element={<RoleRoute roles={["propietario", "gerente", "supervisor", "cajero", "contador", "auditor"]}><ReportesPage /></RoleRoute>} />
          <Route path="usuarios" element={<RoleRoute roles={["propietario", "gerente"]}><UsuariosPage /></RoleRoute>} />
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </AuthProvider>
  );
}

function RoleRoute({ roles, children }: { roles: string[]; children: ReactNode }) {
  const { hasAnyRole } = useAuth();
  if (!hasAnyRole(...roles)) return <div className="panel access-denied"><h2>Acceso no disponible</h2><p>Tu rol no tiene acceso a este módulo.</p></div>;
  return children;
}

function ProtectedShell() {
  const { user, loading, logout, hasAnyRole } = useAuth();
  const location = useLocation();
  const [menuOpen, setMenuOpen] = useState(false);
  const [connection, setConnection] = useState("offline");
  const [notice, setNotice] = useState("");
  const visibleLinks = useMemo(() => links.filter((item) => !item.roles.length || hasAnyRole(...item.roles)), [hasAnyRole, user]);
  const current = visibleLinks.find((item) => item.to === location.pathname) ?? links[0];

  useEffect(() => {
    const state = (event: Event) => setConnection((event as CustomEvent<string>).detail);
    const realtime = (event: Event) => {
      const data = (event as CustomEvent<{ estacion?: string; estado?: string; accion?: string }>).detail;
      setNotice(data.estacion ? `Actualización de ${data.estacion.toLowerCase()}` : "Operación actualizada");
      window.setTimeout(() => setNotice(""), 3200);
    };
    window.addEventListener("capricho:connection", state);
    window.addEventListener("capricho:realtime", realtime);
    return () => {
      window.removeEventListener("capricho:connection", state);
      window.removeEventListener("capricho:realtime", realtime);
    };
  }, []);

  if (loading) return <div className="full-loader"><span className="spinner" /> Preparando tu espacio…</div>;
  if (!user) return <Navigate to="/login" state={{ from: location }} replace />;

  return (
    <div className="app-shell">
      <RealtimeBridge />
      <aside className={`sidebar ${menuOpen ? "sidebar-open" : ""}`}>
        <div className="sidebar-brand">
          <div className="brand-mark"><ChefHat size={23} /></div>
          <div><strong>Capricho</strong><span>FUSCION · OPERACIONES</span></div>
          <button className="icon-button sidebar-close" onClick={() => setMenuOpen(false)} aria-label="Cerrar menú"><X size={18} /></button>
        </div>
        <div className="sidebar-label">RESTAURANTE</div>
        <nav className="sidebar-nav">
          {visibleLinks.map(({ to, label, icon: Icon }) => (
            <Link key={to} to={to} onClick={() => setMenuOpen(false)} className={`nav-link ${location.pathname === to ? "nav-link-active" : ""}`}>
              <Icon size={18} strokeWidth={1.9} /><span>{label}</span>{location.pathname === to && <span className="nav-indicator" />}
            </Link>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="connection-row"><span className={`connection-dot ${connection === "online" ? "is-online" : ""}`} />
            <span>{connection === "online" ? "Tiempo real conectado" : "Conexión en espera"}</span></div>
          <div className="sidebar-user">
            <div className="avatar">{(user.first_name || user.username).slice(0, 1).toUpperCase()}</div>
            <div className="sidebar-user-copy"><strong>{user.first_name ? `${user.first_name} ${user.last_name}` : user.username}</strong>
              <span>{user.roles[0]?.nombre ?? (user.is_superuser ? "Administrador técnico" : "Usuario")}</span></div>
            <button className="icon-button logout-button" onClick={logout} aria-label="Cerrar sesión"><LogOut size={16} /></button>
          </div>
        </div>
      </aside>
      {menuOpen && <button aria-label="Cerrar menú" className="sidebar-backdrop" onClick={() => setMenuOpen(false)} />}
      <main className="main-shell">
        <header className="topbar">
          <button className="icon-button mobile-menu" onClick={() => setMenuOpen(true)} aria-label="Abrir menú"><Menu size={20} /></button>
          <div className="breadcrumb"><span>Capricho Fuscion</span><span className="crumb-separator">/</span><strong>{current.label}</strong></div>
          <div className="topbar-right"><div className="live-status"><span className={`connection-dot ${connection === "online" ? "is-online" : ""}`} />{connection === "online" ? "En vivo" : "Sin conexión"}</div>
            <button className="icon-button notification-button" aria-label="Notificaciones"><Bell size={17} /></button>
            <button className="profile-pill" onClick={logout}><span className="avatar avatar-small">{(user.first_name || user.username).slice(0, 1).toUpperCase()}</span><span>{user.first_name || user.username}</span><ChevronDown size={14} /></button>
          </div>
        </header>
        {notice && <div className="toast"><Activity size={16} /> {notice}</div>}
        <div className="page-content"><Outlet /></div>
        <footer className="app-footer"><span>Capricho Fuscion</span><span>Operaciones protegidas por roles</span></footer>
      </main>
    </div>
  );
}

export default function App() {
  return <BrowserRouter><AppRoutes /></BrowserRouter>;
}
