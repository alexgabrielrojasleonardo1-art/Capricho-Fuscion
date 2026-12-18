import { useCallback, useEffect, useRef, useState } from "react";
import { AlertTriangle, Banknote, Check, Clock3, RefreshCw, Wallet } from "lucide-react";
import { apiList, apiRequest, formatDate, jsonBody, money } from "../api/client";
import type { Caja, Pago, SaldoAtencion } from "../api/types";
import { useAuth } from "../auth/AuthContext";

function idempotencyKey() {
  return "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, (char) => {
    const random = Math.floor(Math.random() * 16);
    return (char === "x" ? random : (random & 3) | 8).toString(16);
  });
}

export function CajaPage() {
  const { hasAnyRole } = useAuth();
  const canWrite = hasAnyRole("propietario", "gerente", "cajero");
  const [cashbox, setCashbox] = useState<Caja | null>(null);
  const [balances, setBalances] = useState<SaldoAtencion[]>([]);
  const [payments, setPayments] = useState<Pago[]>([]);
  const [selected, setSelected] = useState<number | "">("");
  const [amount, setAmount] = useState("");
  const [method, setMethod] = useState<Pago["metodo"]>("EFECTIVO");
  const [openingAmount, setOpeningAmount] = useState("0.00");
  const [countedAmount, setCountedAmount] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const pendingPaymentKey = useRef<{ fingerprint: string; key: string } | null>(null);

  const load = useCallback(async () => {
    setError("");
    const [boxResult, balancesResult, paymentsResult] = await Promise.allSettled([
      apiRequest<Caja>("/caja/cajas/actual/"),
      apiList<SaldoAtencion>("/caja/pagos/atenciones-abiertas/"),
      apiList<Pago>("/caja/pagos/"),
    ]);
    setCashbox(boxResult.status === "fulfilled" ? boxResult.value : null);
    if (balancesResult.status === "fulfilled") setBalances(balancesResult.value);
    else setError(String(balancesResult.reason?.message || "No se pudieron consultar los saldos."));
    if (paymentsResult.status === "fulfilled") setPayments(paymentsResult.value.slice(0, 30));
    else if (!error) setError(String(paymentsResult.reason?.message || "No se pudieron consultar los pagos."));
  }, []);

  useEffect(() => { void load(); }, [load]);

  async function mutate(operation: () => Promise<void>, message: string) {
    setBusy(true); setError(""); setSuccess("");
    try { await operation(); await load(); setSuccess(message); }
    catch (reason) { setError(String(reason instanceof Error ? reason.message : reason)); }
    finally { setBusy(false); }
  }

  function openBox() {
    void mutate(async () => {
      const opened = await apiRequest<Caja>("/caja/cajas/abrir/", { method: "POST", body: jsonBody({ monto_apertura: openingAmount }) });
      setCashbox(opened);
    }, "Caja abierta.");
  }

  function registerPayment() {
    const attention = balances.find((item) => item.atencion_id === Number(selected));
    if (!attention) { setError("Selecciona una atención abierta."); return; }
    const payload = { atencion: attention.atencion_id, monto: amount || attention.saldo_pendiente, metodo: method };
    const fingerprint = JSON.stringify(payload);
    if (!pendingPaymentKey.current || pendingPaymentKey.current.fingerprint !== fingerprint) {
      pendingPaymentKey.current = { fingerprint, key: idempotencyKey() };
    }
    void mutate(async () => {
      await apiRequest("/caja/pagos/", {
        method: "POST", headers: { "Idempotency-Key": pendingPaymentKey.current!.key },
        body: jsonBody(payload),
      });
      pendingPaymentKey.current = null;
      setAmount("");
    }, "Pago registrado y saldo actualizado.");
  }

  function closeAttention(attention: SaldoAtencion) {
    void mutate(async () => {
      await apiRequest("/caja/pagos/cerrar-atencion/", {
        method: "POST", body: jsonBody({ atencion_id: attention.atencion_id }),
      });
      setSelected("");
    }, `Atención de la mesa ${attention.mesa_numero} cerrada.`);
  }

  function cancelPayment(payment: Pago) {
    const reason = window.prompt("Motivo de anulación del pago:");
    if (!reason?.trim()) return;
    void mutate(async () => {
      await apiRequest(`/caja/pagos/${payment.id}/anular/`, { method: "POST", body: jsonBody({ motivo: reason.trim() }) });
    }, "Pago anulado; su historial y saldo se conservaron.");
  }

  function closeBox() {
    if (!cashbox) return;
    void mutate(async () => {
      const closed = await apiRequest<Caja>(`/caja/cajas/${cashbox.id}/cerrar/`, {
        method: "POST", body: jsonBody({ monto_declarado: countedAmount }),
      });
      setCashbox(null);
      setSuccess(`Caja cerrada. Diferencia registrada: ${money(closed.diferencia_cierre || "0")}.`);
    }, "Caja cerrada.");
  }

  const selectedBalance = balances.find((item) => item.atencion_id === Number(selected));
  return <div className="page-stack">
    <div className="page-heading"><div><div className="eyebrow">CONTROL DE PAGOS</div><h1>Caja</h1><p>Consulta consumos, registra pagos presenciales y cierra atenciones con saldo cero.</p></div><button className="button button-secondary" onClick={() => void load()} disabled={busy}><RefreshCw size={15} /> Actualizar</button></div>
    {error && <div className="error-banner"><AlertTriangle size={17} />{error}</div>}
    {success && <div className="success-banner"><Check size={17} />{success}</div>}
    <div className="command-summary-grid">
      <div className="command-summary-card"><span className="summary-icon"><Wallet size={18} /></span><div><span>Estado</span><strong>{cashbox ? "ABIERTA" : "CERRADA"}</strong></div></div>
      <div className="command-summary-card"><span className="summary-icon"><Banknote size={18} /></span><div><span>Saldo por cobrar</span><strong>{money(balances.reduce((sum, item) => sum + Number(item.saldo_pendiente), 0))}</strong></div></div>
      <div className="command-summary-card"><span className="summary-icon"><Clock3 size={18} /></span><div><span>Atenciones activas</span><strong>{balances.filter((item) => Number(item.saldo_pendiente) > 0).length}</strong></div></div>
    </div>

    {!cashbox ? <section className="panel"><div className="panel-heading"><div><h2>Abrir caja</h2><p>El fondo inicial queda registrado en la auditoría.</p></div></div><div className="panel-content"><div className="form-grid"><div className="form-field"><label className="field-label">Monto de apertura</label><input type="number" min="0" step="0.01" value={openingAmount} onChange={(e) => setOpeningAmount(e.target.value)} disabled={!canWrite} /></div><div className="form-field field-full"><button className="button button-primary" onClick={openBox} disabled={!canWrite || busy}>Abrir caja</button></div></div>{!canWrite && <p className="muted">Tu rol puede consultar Caja en modo lectura.</p>}</div></section>
      : <>
        <section className="panel"><div className="panel-heading"><div><h2>Caja abierta #{cashbox.id}</h2><p>Abierta {formatDate(cashbox.abierta_en)} · Fondo inicial {money(cashbox.monto_apertura)}</p></div><span className="badge badge-green">ABIERTA</span></div>
          <div className="panel-content"><div className="form-grid"><div className="form-field"><label className="field-label">Atención para cobrar</label><select value={selected} onChange={(e) => { const id = e.target.value ? Number(e.target.value) : ""; setSelected(id); const match = balances.find((item) => item.atencion_id === Number(id)); setAmount(match?.saldo_pendiente || ""); }} disabled={!canWrite}><option value="">Selecciona mesa</option>{balances.map((item) => <option key={item.atencion_id} value={item.atencion_id}>Mesa {item.mesa_numero} · {item.mozo_nombre} · saldo {money(item.saldo_pendiente)}</option>)}</select></div>
            <div className="form-field"><label className="field-label">Método de pago</label><select value={method} onChange={(e) => setMethod(e.target.value as Pago["metodo"])} disabled={!canWrite}><option value="EFECTIVO">Efectivo</option><option value="TARJETA">Tarjeta</option><option value="TRANSFERENCIA">Transferencia</option><option value="BILLETERA_DIGITAL">Billetera digital</option></select></div>
            <div className="form-field"><label className="field-label">Monto</label><input type="number" min="0.01" step="0.01" value={amount} onChange={(e) => setAmount(e.target.value)} disabled={!canWrite} /></div>
            <div className="form-field field-full"><button className="button button-primary" onClick={registerPayment} disabled={!canWrite || busy || !selectedBalance || Number(selectedBalance.saldo_pendiente) <= 0}>Registrar pago</button></div></div>
            {selectedBalance && <div className="settlement-summary"><span>Consumo <strong>{money(selectedBalance.total_consumo)}</strong></span><span>Pagado <strong>{money(selectedBalance.total_pagado)}</strong></span><span>Saldo <strong>{money(selectedBalance.saldo_pendiente)}</strong></span>{Number(selectedBalance.saldo_pendiente) === 0 && <button className="button button-primary" onClick={() => closeAttention(selectedBalance)} disabled={!canWrite || busy}>Cerrar atención y liberar mesa</button>}</div>}
          </div></section>
        <section className="panel"><div className="panel-heading"><div><h2>Cerrar caja</h2><p>Se registrará el efectivo esperado y la diferencia frente al conteo declarado.</p></div></div><div className="panel-content"><div className="form-grid"><div className="form-field"><label className="field-label">Efectivo contado</label><input type="number" min="0" step="0.01" value={countedAmount} onChange={(e) => setCountedAmount(e.target.value)} disabled={!canWrite} placeholder="Ingresa el conteo final" /></div><div className="form-field field-full"><button className="button button-secondary" onClick={closeBox} disabled={!canWrite || busy || !countedAmount}>Cerrar caja</button></div></div></div></section>
      </>}

    <section className="panel"><div className="panel-heading"><div><h2>Atenciones con saldo</h2><p>Los saldos se calculan con pedidos confirmados y pagos registrados en el servidor.</p></div></div><div className="panel-content"><div className="table-wrap"><table><thead><tr><th>Mesa</th><th>Mozo</th><th>Estado</th><th>Consumo</th><th>Pagado</th><th>Saldo</th><th /></tr></thead><tbody>{balances.map((item) => <tr key={item.atencion_id}><td><strong>{item.mesa_numero}</strong></td><td>{item.mozo_nombre}</td><td>{item.estado}</td><td>{money(item.total_consumo)}</td><td>{money(item.total_pagado)}</td><td><strong>{money(item.saldo_pendiente)}</strong></td><td>{canWrite && Number(item.saldo_pendiente) === 0 && cashbox && <button className="button-link" onClick={() => closeAttention(item)}>Cerrar atención</button>}</td></tr>)}{balances.length === 0 && <tr><td colSpan={7} className="table-empty"><strong>No hay atenciones activas</strong>Las nuevas atenciones aparecerán aquí.</td></tr>}</tbody></table></div></div></section>

    <section className="panel"><div className="panel-heading"><div><h2>Pagos recientes</h2><p>Anular un pago conserva el registro y vuelve a calcular el saldo.</p></div></div><div className="panel-content"><div className="table-wrap"><table><thead><tr><th>Fecha</th><th>Mesa</th><th>Método</th><th>Monto</th><th>Estado</th><th>Registrado por</th><th /></tr></thead><tbody>{payments.map((payment) => <tr key={payment.id}><td>{formatDate(payment.registrado_en)}</td><td>{payment.mesa_numero}</td><td>{payment.metodo.replaceAll("_", " ")}</td><td>{money(payment.monto)}</td><td>{payment.estado}</td><td>{payment.registrado_por_nombre}</td><td>{canWrite && payment.estado === "REGISTRADO" && <button className="button-link danger-link" onClick={() => cancelPayment(payment)}>Anular</button>}</td></tr>)}{payments.length === 0 && <tr><td colSpan={7} className="table-empty"><strong>Aún no hay pagos</strong>Los pagos registrados aparecerán aquí.</td></tr>}</tbody></table></div></div></section>
  </div>;
}
