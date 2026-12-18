import { useCallback, useEffect, useState } from "react";
import type { FormEvent } from "react";
import { KeyRound, Plus, RefreshCw, Shield, UserCheck, UserX, X } from "lucide-react";
import { ApiError, apiList, apiRequest, jsonBody } from "../api/client";
import type { RolItem, UsuarioAdmin } from "../api/types";
import { useAuth } from "../auth/AuthContext";

export function UsuariosPage() {
  const { user: currentUser, hasAnyRole } = useAuth();
  const canManage = hasAnyRole("supervisor");
  const [users, setUsers] = useState<UsuarioAdmin[]>([]);
  const [roles, setRoles] = useState<RolItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [formOpen, setFormOpen] = useState(false);
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [email, setEmail] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [nextUsers, nextRoles] = await Promise.all([
        apiList<UsuarioAdmin>("/usuarios/usuarios/"),
        apiList<RolItem>("/usuarios/roles/"),
      ]);
      setUsers(nextUsers);
      setRoles(nextRoles);
    } catch (reason) {
      setError(messageFor(reason));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  async function createUser(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true); setError(""); setSuccess("");
    try {
      await apiRequest("/usuarios/usuarios/", {
        method: "POST",
        body: jsonBody({
          username: username.trim(),
          password,
          first_name: firstName.trim(),
          last_name: lastName.trim(),
          email: email.trim(),
        }),
      });
      setFormOpen(false);
      setUsername(""); setPassword(""); setFirstName(""); setLastName(""); setEmail("");
      setSuccess("Usuario creado correctamente.");
      await load();
    } catch (reason) {
      setError(messageFor(reason));
    } finally {
      setBusy(false);
    }
  }

  async function toggleActive(item: UsuarioAdmin) {
    setError(""); setSuccess("");
    try {
      await apiRequest(`/usuarios/usuarios/${item.id}/`, {
        method: "PATCH",
        body: jsonBody({ is_active: !item.is_active }),
      });
      setSuccess(item.is_active ? `Usuario ${item.username} desactivado.` : `Usuario ${item.username} activado.`);
      await load();
    } catch (reason) {
      setError(messageFor(reason));
    }
  }

  async function resetPassword(item: UsuarioAdmin) {
    const nextPassword = window.prompt(`Nueva contraseña para ${item.username} (mínimo 8 caracteres):`);
    if (!nextPassword) return;
    setError(""); setSuccess("");
    try {
      await apiRequest(`/usuarios/usuarios/${item.id}/restablecer-password/`, {
        method: "POST",
        body: jsonBody({ password: nextPassword }),
      });
      setSuccess(`Contraseña de ${item.username} actualizada.`);
    } catch (reason) {
      setError(messageFor(reason));
    }
  }

  async function assignRole(userId: number, roleId: number) {
    setError(""); setSuccess("");
    try {
      await apiRequest(`/usuarios/usuarios/${userId}/asignar-rol/`, {
        method: "POST",
        body: jsonBody({ rol_id: roleId }),
      });
      setSuccess("Rol asignado.");
      await load();
    } catch (reason) {
      setError(messageFor(reason));
    }
  }

  async function revokeRole(userId: number, roleId: number) {
    setError(""); setSuccess("");
    try {
      await apiRequest(`/usuarios/usuarios/${userId}/revocar-rol/`, {
        method: "POST",
        body: jsonBody({ rol_id: roleId }),
      });
      setSuccess("Rol revocado.");
      await load();
    } catch (reason) {
      setError(messageFor(reason));
    }
  }

  return (
    <>
      <div className="page-heading">
        <div>
          <div className="eyebrow"><Shield size={13} /> SEGURIDAD Y EQUIPO</div>
          <h1>Usuarios y roles</h1>
          <p>Administra cuentas de trabajadores y asigna roles operativos sin autoasignación.</p>
        </div>
        <div className="page-actions">
          <button className="button button-secondary" onClick={() => void load()} disabled={loading}>
            <RefreshCw size={14} /> Actualizar
          </button>
          {canManage && (
            <button className="button button-primary" onClick={() => setFormOpen(true)}>
              <Plus size={15} /> Nuevo usuario
            </button>
          )}
        </div>
      </div>

      {error && <div className="alert alert-error" role="alert">{error}</div>}
      {success && <div className="alert alert-info">{success}</div>}

      {formOpen && canManage && (
        <div className="modal-backdrop">
          <form className="modal-card" onSubmit={createUser}>
            <div className="modal-heading">
              <div><h2>Registrar trabajador</h2><p>La cuenta se crea activa; luego asigna sus roles.</p></div>
              <button className="icon-button" type="button" onClick={() => setFormOpen(false)} aria-label="Cerrar"><X size={18} /></button>
            </div>
            <div className="form-grid">
              <div className="form-field"><label className="field-label">Usuario</label><input required value={username} onChange={(e) => setUsername(e.target.value)} /></div>
              <div className="form-field"><label className="field-label">Contraseña</label><input type="password" required minLength={8} value={password} onChange={(e) => setPassword(e.target.value)} /></div>
              <div className="form-field"><label className="field-label">Nombre</label><input value={firstName} onChange={(e) => setFirstName(e.target.value)} /></div>
              <div className="form-field"><label className="field-label">Apellido</label><input value={lastName} onChange={(e) => setLastName(e.target.value)} /></div>
              <div className="form-field field-full"><label className="field-label">Correo electrónico</label><input type="email" value={email} onChange={(e) => setEmail(e.target.value)} /></div>
            </div>
            <div className="form-actions">
              <button type="button" className="button button-secondary" onClick={() => setFormOpen(false)}>Cancelar</button>
              <button className="button button-primary" disabled={busy}>{busy ? "Guardando…" : "Crear usuario"}</button>
            </div>
          </form>
        </div>
      )}

      <div className="data-card">
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Usuario</th>
                <th>Nombre</th>
                <th>Estado</th>
                <th>Roles activos</th>
                {canManage && <th>Asignar rol</th>}
                {canManage && <th>Acciones</th>}
              </tr>
            </thead>
            <tbody>
              {users.map((item) => {
                const assignedIds = new Set(item.roles.map((r) => r.id));
                const availableRoles = roles.filter((r) => !assignedIds.has(r.id));
                const isSelf = currentUser?.id === item.id;
                return (
                  <tr key={item.id}>
                    <td><strong>{item.username}</strong>{item.email && <span className="cell-sub">{item.email}</span>}</td>
                    <td>{[item.first_name, item.last_name].filter(Boolean).join(" ") || "—"}</td>
                    <td>
                      <span className={`badge ${item.is_active ? "badge-green" : "badge-red"}`}>
                        {item.is_active ? "Activo" : "Inactivo"}
                      </span>
                    </td>
                    <td>
                      <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
                        {item.roles.length === 0 && <span className="muted">Sin roles</span>}
                        {item.roles.map((r) => (
                          <span key={r.id} className="badge badge-accent" style={{ display: "inline-flex", alignItems: "center", gap: 4 }}>
                            {r.nombre}
                            {canManage && (
                              <button
                                type="button"
                                className="icon-button"
                                title={`Revocar ${r.nombre}`}
                                onClick={() => void revokeRole(item.id, r.id)}
                                style={{ padding: 0, width: 14, height: 14 }}
                              >
                                <X size={11} />
                              </button>
                            )}
                          </span>
                        ))}
                      </div>
                    </td>
                    {canManage && (
                      <td>
                        <select
                          aria-label={`Asignar rol a ${item.username}`}
                          className="waiter-select"
                          value=""
                          disabled={isSelf || availableRoles.length === 0}
                          onChange={(e) => e.target.value && void assignRole(item.id, Number(e.target.value))}
                        >
                          <option value="">{isSelf ? "No autoasignable" : "Agregar rol"}</option>
                          {availableRoles.map((r) => (
                            <option key={r.id} value={r.id}>{r.nombre}</option>
                          ))}
                        </select>
                      </td>
                    )}
                    {canManage && (
                      <td>
                        <div className="row-actions">
                          <button
                            className="button button-secondary button-small"
                            disabled={isSelf}
                            onClick={() => void toggleActive(item)}
                          >
                            {item.is_active ? <><UserX size={12} /> Desactivar</> : <><UserCheck size={12} /> Activar</>}
                          </button>
                          <button
                            className="button button-secondary button-small"
                            onClick={() => void resetPassword(item)}
                          >
                            <KeyRound size={12} /> Clave
                          </button>
                        </div>
                      </td>
                    )}
                  </tr>
                );
              })}
              {!loading && users.length === 0 && (
                <tr><td colSpan={canManage ? 6 : 4} className="table-empty">No hay usuarios registrados.</td></tr>
              )}
            </tbody>
          </table>
          {loading && <div className="loading-line"><span className="spinner" /> Cargando usuarios…</div>}
        </div>
      </div>
    </>
  );
}

function messageFor(reason: unknown) {
  return reason instanceof ApiError ? reason.message : "No se pudo completar la operación de usuarios.";
}
