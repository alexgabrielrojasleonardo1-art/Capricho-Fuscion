import { useState } from "react";
import type { FormEvent } from "react";
import { ArrowRight, ChefHat, Eye, EyeOff, Sparkles } from "lucide-react";
import { Navigate, useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";

export function LoginPage() {
  const { user, login, loading } = useAuth();
  const navigate = useNavigate();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  if (!loading && user) return <Navigate to="/" replace />;

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitting(true);
    setError("");
    try {
      await login(username.trim(), password);
      navigate("/", { replace: true });
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "No se pudo iniciar sesión.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="login-page">
      <div className="login-glow login-glow-one" />
      <div className="login-glow login-glow-two" />
      <section className="login-card">
        <div className="brand-mark login-mark"><ChefHat size={26} strokeWidth={1.8} /></div>
        <div className="eyebrow"><Sparkles size={13} /> ADMINISTRACIÓN DEL RESTAURANTE</div>
        <h1>Bienvenido a<br /><span>Capricho Fuscion</span></h1>
        <p className="muted">Ingresa con tu cuenta de trabajo para continuar.</p>

        <form onSubmit={handleSubmit} className="login-form">
          <label className="field-label" htmlFor="username">Usuario</label>
          <input id="username" autoComplete="username" autoFocus required value={username}
            onChange={(event) => setUsername(event.target.value)} placeholder="Tu usuario" />
          <label className="field-label" htmlFor="password">Contraseña</label>
          <div className="password-field">
            <input id="password" type={showPassword ? "text" : "password"} autoComplete="current-password"
              required value={password} onChange={(event) => setPassword(event.target.value)} placeholder="Tu contraseña" />
            <button type="button" className="icon-button" aria-label={showPassword ? "Ocultar contraseña" : "Mostrar contraseña"}
              onClick={() => setShowPassword((value) => !value)}>
              {showPassword ? <EyeOff size={17} /> : <Eye size={17} />}
            </button>
          </div>
          {error && <div className="form-error" role="alert">{error}</div>}
          <button className="button button-primary login-submit" disabled={submitting}>
            {submitting ? "Validando…" : "Iniciar sesión"}
            {!submitting && <ArrowRight size={17} />}
          </button>
        </form>
        <div className="login-footnote">Acceso protegido · API: {import.meta.env.VITE_API_URL || "http://127.0.0.1:8000/api"}</div>
      </section>
      <div className="login-footer">CAPRICHO FUSCION <span>·</span> SISTEMA OPERATIVO</div>
    </main>
  );
}
