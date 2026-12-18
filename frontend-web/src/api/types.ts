export type Rol = { codigo: string; nombre: string };
export type RolItem = { id: number; codigo: string; nombre: string };
export type UsuarioAdmin = {
  id: number;
  username: string;
  first_name: string;
  last_name: string;
  email: string;
  is_active: boolean;
  is_superuser: boolean;
  date_joined: string;
  roles: RolItem[];
};
export type CurrentUser = {
  id: number;
  username: string;
  first_name: string;
  last_name: string;
  is_superuser: boolean;
  roles: Rol[];
};

export type Categoria = {
  id: number;
  nombre: string;
  descripcion: string;
  activa: boolean;
};

export type Estacion = { id: number; codigo: "COCINA" | "BARRA"; nombre: string; activa: boolean };

export type OpcionPersonalizacion = {
  id: number;
  nombre: string;
  tipo: "MODIFICACION" | "ADICIONAL";
  precio_adicional: string;
  habilitada_qr: boolean;
  activa: boolean;
};

export type Producto = {
  id: number;
  categoria: number;
  categoria_nombre: string;
  nombre: string;
  descripcion: string;
  ingredientes: string;
  descripcion_interna: string;
  precio: string;
  disponible: boolean;
  imagen_url: string;
  modalidad_preparacion: "SIN_PREPARACION" | "POR_ESTACION" | null;
  estaciones: number[];
  estaciones_detalle: string[];
  opciones: OpcionPersonalizacion[];
};

export type Mesa = {
  id: number;
  numero: number;
  capacidad: number;
  estado: "DISPONIBLE" | "OCUPADA" | "RESERVADA" | "LIMPIEZA" | "FUERA_SERVICIO";
  mozo_asignado: number | null;
  mozo_asignado_nombre: string | null;
  qr_token: string;
};

export type Atencion = {
  id: number;
  mesa: number;
  mesa_numero: number;
  mozo: number;
  mozo_nombre: string;
  estado: "ABIERTA" | "PENDIENTE_PAGO" | "PAGADA" | "CERRADA" | "ANULADA";
  iniciada_en: string;
};

export type LineaPedido = {
  id: number;
  producto: number;
  nombre_producto: string;
  cantidad: number;
  precio_unitario: string;
  precio_adicional: string;
  modificaciones: string[];
  observacion: string;
  total: string;
};

export type Pedido = {
  id: number;
  atencion: number;
  mesa_numero: number;
  origen: "PRESENCIAL" | "QR";
  estado: "PENDIENTE_APROBACION" | "CONFIRMADO" | "EN_PREPARACION" | "PARCIALMENTE_LISTO" | "LISTO" | "ENTREGADO" | "ANULADO";
  observacion: string;
  lineas: LineaPedido[];
  total: string;
  creado_en: string;
  entregado_en?: string | null;
};

export type Comanda = {
  id: number;
  pedido: number;
  pedido_estado: Pedido["estado"];
  mesa_numero: number;
  estacion: number;
  estacion_codigo: "COCINA" | "BARRA";
  estado: "PENDIENTE" | "EN_PREPARACION" | "LISTA" | "ENTREGADA" | "ANULADA";
  items: Array<{ id: number; nombre_producto: string; cantidad: number; modificaciones: string[]; observacion: string }>;
  creada_en: string;
};

export type MozoOption = { id: number; nombre: string };

export type Caja = {
  id: number;
  estado: "ABIERTA" | "CERRADA";
  abierta_por: number;
  abierta_en: string;
  monto_apertura: string;
  cerrada_en: string | null;
  monto_cierre_declarado: string | null;
  monto_cierre_esperado: string | null;
  diferencia_cierre: string | null;
};

export type SaldoAtencion = {
  atencion_id: number;
  mesa_numero: number;
  mozo_nombre: string;
  estado: string;
  total_consumo: string;
  total_pagado: string;
  saldo_pendiente: string;
};

export type Pago = {
  id: number;
  caja: number;
  atencion_id: number;
  mesa_numero: number;
  monto: string;
  metodo: "EFECTIVO" | "TARJETA" | "TRANSFERENCIA" | "BILLETERA_DIGITAL";
  estado: "REGISTRADO" | "ANULADO";
  registrado_por_nombre: string;
  registrado_en: string;
  motivo_anulacion: string;
};
