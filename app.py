import streamlit as str_lit
import pandas as pd
import gspread
from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build
import datetime
import math
import os
import re
import tempfile
import logging
import requests
import base64
import hashlib
import unicodedata
import qrcode
from fpdf import FPDF
from io import BytesIO
from PIL import Image

# --- CONFIGURACIÓN DE PÁGINA ---
str_lit.set_page_config(page_title="UR V - Servicios Adicionales", layout="wide", page_icon="👮‍♂️")

# --- CONSTANTES DE COLUMNAS (A -> AG) ---
COL_ID_SERV = "ID Servicio"
COL_REGIONAL = "Regional"
COL_DEP = "Dependencia"
COL_FECHA = "Fecha Evento"
COL_TIPO_EV = "Tipo de Evento"
COL_ORGANIZADOR = "Organizador"
COL_UBI = "Ubicación Predio"
COL_HORARIO = "Horario"
COL_ESTADO_CENTRAL = "Estado Central"
COL_ESTADO_ASIST = "Estado Asistencia"
COL_ENLACE_ASIST = "Enlace Asistencia"
COL_OBS = "Observaciones"

REGIONALES_VALIDAS = [
    "Regional Primera",
    "Regional Segunda",
    "Regional Tercera",
    "Regional Quinta",
    "Regional Sexta",
]

DNI_SUPER_ADMIN = "30588807"

# --- ESTILOS VISUALES (DISEÑO ORIGINAL) ---
str_lit.markdown("""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
    
    html, body, [class*="css"] {
        font-family: 'Inter', sans-serif;
        font-size: 14px;
    }
    .stApp { background-color: #f4f7f9; }
    
    .header-container {
        background: linear-gradient(135deg, #001f3f 0%, #003366 100%);
        color: white;
        padding: 1rem;
        border-radius: 10px;
        text-align: center;
        margin-bottom: 1.2rem;
        box-shadow: 0 4px 10px rgba(0,31,63,0.18);
        border-bottom: 3px solid #D4AF37;
    }
    .header-inst { font-size: 1.1rem; font-weight: 700; letter-spacing: 0.8px; text-transform: uppercase; }
    .header-sub { font-size: 0.85rem; font-weight: 500; color: #e2e8f0; margin-top: 2px; }
    .badge-inst {
        background: rgba(212, 175, 55, 0.18);
        border: 1px solid #D4AF37;
        display: inline-block;
        padding: 2px 10px;
        border-radius: 12px;
        font-size: 0.72rem;
        font-weight: 600;
        color: #FFD700;
        letter-spacing: 0.8px;
        margin-top: 4px;
    }
    
    h1, h2, h3, h4 { color: #002060 !important; font-weight: 700 !important; }

    .kpi-card {
        background: white;
        border-radius: 10px;
        padding: 12px 10px;
        box-shadow: 0 2px 6px rgba(0,0,0,0.06);
        border-left: 4px solid #002060;
        text-align: center;
        display: flex;
        flex-direction: column;
        justify-content: center;
        height: 85px;
        margin-bottom: 5px;
    }
    .kpi-title { font-size: 0.65rem; color: #64748b; font-weight: 600; text-transform: uppercase; letter-spacing: 0.4px; }
    .kpi-value { font-size: 1.25rem; font-weight: 700; color: #002060; margin-top: 4px; }
    .kpi-alert { border-left-color: #d9534f; }
    .kpi-alert .kpi-value { color: #d9534f; }

    div[role="radiogroup"] {
        background: white;
        padding: 6px 12px;
        border-radius: 10px;
        box-shadow: 0 2px 6px rgba(0,0,0,0.05);
        margin-bottom: 12px;
    }
    
    input, textarea, select { border-radius: 8px !important; border: 1px solid #cbd5e1 !important; }
    .stButton > button, div.stFormSubmitButton > button {
        border-radius: 8px !important;
        font-weight: 600 !important;
        font-size: 0.85rem !important;
        background-color: #002060 !important;
        color: white !important;
        border: none !important;
        padding: 6px 12px !important;
        box-shadow: 0 2px 4px rgba(0,32,96,0.18) !important;
    }
    .stButton > button:hover, div.stFormSubmitButton > button:hover { background-color: #003366 !important; }

    .monto-box {
        background: #ffffff;
        border-left: 4px solid #28a745;
        padding: 10px 12px;
        border-radius: 8px;
        box-shadow: 0 2px 6px rgba(0,0,0,0.05);
        margin-top: 8px;
        text-align: center;
    }
    .monto-total { font-size: 1.25rem; font-weight: 700; color: #1e7e34; }
    
    .preview-box {
        background: #fffbeb;
        border: 1px solid #fde68a;
        border-left: 4px solid #d97706;
        padding: 12px 14px;
        border-radius: 8px;
        margin: 12px 0;
        font-size: 0.85rem;
        line-height: 1.5;
        color: #1e293b;
    }
    
    div[data-testid="stNotification"] {
        padding: 10px 12px;
        border-radius: 8px;
        font-size: 0.85rem;
    }
    </style>
    
    <div class="header-container">
        <div class="header-inst">👮‍♂️ POLICÍA DE LA PROVINCIA DE LA RIOJA</div>
        <div class="header-sub">SISTEMA PROVINCIAL DE SERVICIOS ADICIONALES</div>
        <div class="badge-inst">GESTIÓN OPERATIVA</div>
    </div>
""", unsafe_allow_html=True)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

SHEET_NAME = "Gestion_Adicionales"
HOJA_SERVICIOS = "Servicios"
HOJA_USUARIOS = "Usuarios"
HOJA_PERSONAL = "Personal_Base"
HOJA_ASISTENCIA = "Asistencia_Digital_Global"
HOJA_CONFIG = "Config"
HOJA_AUDITORIA = "Auditoria"
HOJA_PREDIOS = "Predios"

PRECIO_JEFE_DEFAULT = 33000.0
PRECIO_SUB_DEFAULT = 28000.0
PRECIO_COMBUSTIBLE_DEFAULT = 2499.0
HORAS_POR_MODULO = 4
MAX_MODULOS_PERMITIDOS = 3
TIMEOUT_HTTP = 30

try:
    URL_APPS_SCRIPT = str_lit.secrets["URL_APPS_SCRIPT"]
except (KeyError, FileNotFoundError):
    URL_APPS_SCRIPT = "https://script.google.com/macros/s/AKfycbwh6t07cnZ5n2w1cBFRQo6ZIdIab3nYJ-iASS6VSia5J5ca18-SD11OJSzYnHm-NFTZ/exec"

# --- CONEXIÓN A GOOGLE SHEETS ---
@str_lit.cache_resource
def conectar_google():
    scopes = ["https://www.googleapis.com/auth/spreadsheets", "https://www.googleapis.com/auth/drive"]
    if "gcp_service_account" in str_lit.secrets:
        info = dict(str_lit.secrets["gcp_service_account"])
        credentials = Credentials.from_service_account_info(info, scopes=scopes)
    else:
        ruta = os.path.join(os.path.dirname(__file__), "credenciales.json")
        if not os.path.exists(ruta): ruta = "credenciales.json"
        if not os.path.exists(ruta): raise FileNotFoundError("No se encontró credenciales.json")
        credentials = Credentials.from_service_account_file(ruta, scopes=scopes)
    client = gspread.authorize(credentials)
    drive_service = build("drive", "v3", credentials=credentials, cache_discovery=False)
    return client, drive_service

def abrir_hoja(nombre: str, cabeceras_default: list = None):
    client, _ = conectar_google()
    ss = client.open(SHEET_NAME)
    try:
        return ss.worksheet(nombre)
    except gspread.WorksheetNotFound:
        if cabeceras_default:
            ws = ss.add_worksheet(title=nombre, rows=500, cols=max(10, len(cabeceras_default)))
            ws.append_row(cabeceras_default)
            return ws
        return ss.sheet1

# --- LÓGICA DE AUDITORÍA ---
def registrar_auditoria(usuario, accion, detalle):
    try:
        hoja = abrir_hoja(HOJA_AUDITORIA, ["Fecha Hora", "Usuario", "Accion", "Detalle"])
        if not hoja.get_all_values():
            hoja.append_row(["Fecha Hora", "Usuario", "Accion", "Detalle"])
        fecha = datetime.datetime.now().strftime("%d/%m/%Y %H:%M:%S")
        hoja.append_row([fecha, usuario, accion, detalle])
    except Exception as e:
        logger.error(f"Error auditoría: {e}")

@str_lit.cache_data(ttl=15, show_spinner=False)
def cargar_auditoria_df() -> pd.DataFrame:
    try:
        hoja = abrir_hoja(HOJA_AUDITORIA, ["Fecha Hora", "Usuario", "Accion", "Detalle"])
        return pd.DataFrame(hoja.get_all_records())
    except Exception as e:
        logger.error(f"Error cargando auditoría: {e}")
        return pd.DataFrame()

# --- PARÁMETROS Y TARIFAS CENTRALIZADOS EN CONFIG ---
@str_lit.cache_data(ttl=30, show_spinner=False)
def cargar_parametros_tarifas() -> dict:
    params = {
        "precio_jefe": PRECIO_JEFE_DEFAULT,
        "precio_sub": PRECIO_SUB_DEFAULT,
        "precio_combustible": PRECIO_COMBUSTIBLE_DEFAULT,
    }
    try:
        hoja = abrir_hoja(HOJA_CONFIG, ["clave", "valor"])
        for row in hoja.get_all_records():
            k = str(row.get("clave", "")).strip().lower()
            v = row.get("valor", "")
            if k in params and str(v).strip() != "":
                val_num = _parsear_monto(v, params[k])
                if val_num > 0:
                    params[k] = val_num
    except Exception as e:
        logger.error(f"Error leyendo tarifas de Config: {e}")
    return params

def guardar_parametros_tarifas(precio_jefe: float, precio_sub: float, precio_combustible: float) -> bool:
    try:
        hoja = abrir_hoja(HOJA_CONFIG, ["clave", "valor"])
        datos = hoja.get_all_values()
        if not datos:
            hoja.append_row(["clave", "valor"])
            datos = [["clave", "valor"]]

        mapa_filas = {}
        for idx, fila in enumerate(datos[1:], start=2):
            if fila:
                mapa_filas[str(fila[0]).strip().lower()] = idx

        nuevos = {
            "precio_jefe": float(precio_jefe),
            "precio_sub": float(precio_sub),
            "precio_combustible": float(precio_combustible),
        }
        for clave, val in nuevos.items():
            if clave in mapa_filas:
                hoja.update_cell(mapa_filas[clave], 2, val)
            else:
                hoja.append_row([clave, val])
        str_lit.cache_data.clear()
        return True
    except Exception as e:
        logger.error(f"Error guardando tarifas en Config: {e}")
        return False

# --- CARGAS DE DATOS ---
@str_lit.cache_data(ttl=5, show_spinner=False)
def cargar_servicios_df() -> pd.DataFrame:
    try: 
        hoja = abrir_hoja(HOJA_SERVICIOS)
        datos = hoja.get_all_values()
        if not datos: return pd.DataFrame()
        cabecera = datos[0]
        nuevas_cabeceras = []
        vistos = {}
        for col in cabecera:
            col_limpia = str(col).strip()
            if col_limpia in vistos:
                vistos[col_limpia] += 1
                nuevas_cabeceras.append(f"{col_limpia}_{vistos[col_limpia]}")
            else:
                vistos[col_limpia] = 1
                nuevas_cabeceras.append(col_limpia)
        df = pd.DataFrame(datos[1:], columns=nuevas_cabeceras)
        if COL_REGIONAL not in df.columns:
            df[COL_REGIONAL] = ""
        return df
    except Exception as e: 
        logger.error(f"Error servicios: {e}"); return pd.DataFrame()

@str_lit.cache_data(ttl=60, show_spinner=False)
def cargar_usuarios_df() -> pd.DataFrame:
    try: return pd.DataFrame(abrir_hoja(HOJA_USUARIOS).get_all_records())
    except Exception as e: logger.error(f"Error usuarios: {e}"); return pd.DataFrame()

@str_lit.cache_data(ttl=5, show_spinner=False)
def cargar_asistencia_digital_df() -> pd.DataFrame:
    try: return pd.DataFrame(abrir_hoja(HOJA_ASISTENCIA).get_all_records())
    except Exception as e: logger.error(f"Error asistencia: {e}"); return pd.DataFrame()

@str_lit.cache_data(ttl=5, show_spinner=False)
def verificar_modo_mantenimiento() -> bool:
    try:
        hoja = abrir_hoja(HOJA_CONFIG)
        for row in hoja.get_all_records():
            if str(row.get("clave", "")).strip() == "modo_mantenimiento":
                return str(row.get("valor", "")).strip().upper() == "ACTIVO"
        return False
    except Exception: return False

# --- MEMORIA DE ORGANIZADORES, PAGADORES Y PREDIOS ---
@str_lit.cache_data(ttl=10, show_spinner=False)
def cargar_organizadores_df() -> pd.DataFrame:
    try: 
        df = pd.DataFrame(abrir_hoja("Organizadores", ["dni", "nombre", "cuil"]).get_all_records())
        if not df.empty: df.columns = [str(c).strip().lower() for c in df.columns]
        return df
    except Exception as e: logger.error(f"Error organizadores: {e}"); return pd.DataFrame()

@str_lit.cache_data(ttl=10, show_spinner=False)
def cargar_pagadores_df() -> pd.DataFrame:
    try: 
        df = pd.DataFrame(abrir_hoja("Pagadores", ["dni", "nombre", "cuil"]).get_all_records())
        if not df.empty: df.columns = [str(c).strip().lower() for c in df.columns]
        return df
    except Exception as e: logger.error(f"Error pagadores: {e}"); return pd.DataFrame()

@str_lit.cache_data(ttl=15, show_spinner=False)
def cargar_predios_df() -> pd.DataFrame:
    try:
        hoja = abrir_hoja(HOJA_PREDIOS, ["regional", "dependencia", "predio", "km_ida_vuelta"])
        df = pd.DataFrame(hoja.get_all_records())
        if not df.empty:
            df.columns = [str(c).strip().lower() for c in df.columns]
        return df
    except Exception as e:
        logger.error(f"Error predios: {e}")
        return pd.DataFrame()

def guardar_predio_frecuente(regional: str, dependencia: str, predio: str, km_ida_vuelta: float):
    pred_limpio = str(predio or "").strip()
    if not pred_limpio or km_ida_vuelta <= 0:
        return
    try:
        df_p = cargar_predios_df()
        if not df_p.empty and "predio" in df_p.columns:
            existe = df_p[
                (df_p["predio"].astype(str).str.strip().str.lower() == pred_limpio.lower())
                & (df_p.get("dependencia", pd.Series("", index=df_p.index)).astype(str).str.strip().str.lower() == str(dependencia).strip().lower())
            ]
            if not existe.empty:
                return
        hoja = abrir_hoja(HOJA_PREDIOS, ["regional", "dependencia", "predio", "km_ida_vuelta"])
        hoja.append_row([str(regional).strip(), str(dependencia).strip(), pred_limpio, float(round(km_ida_vuelta, 1))])
    except Exception as e:
        logger.error(f"Error guardando predio frecuente: {e}")

# --- PERSISTENCIA DE SESIÓN EN NAVEGADOR ---
def _generar_token_sesion(dni: str) -> str:
    base = f"{str(dni).strip()}::{URL_APPS_SCRIPT}::URV_2026"
    return hashlib.sha256(base.encode("utf-8")).hexdigest()[:16]

def _intentar_restaurar_sesion():
    if str_lit.session_state.get("autenticado", False):
        return
    try:
        sid = str_lit.query_params.get("sid", "")
        if not sid or ":" not in sid:
            return
        dni_qp, token_qp = sid.split(":", 1)
        if _generar_token_sesion(dni_qp) != token_qp:
            return
        data = cargar_usuarios_df()
        if data.empty:
            return
        data.columns = [str(c).strip().lower() for c in data.columns]
        user = data[data["dni"].astype(str).str.strip() == str(dni_qp).strip()]
        if user.empty:
            return
        u = user.iloc[0]
        rol_raw = str(u.get("rol", "")).strip()
        rol_norm = "Colaborador" if rol_raw.lower() in ("colabrador", "colaborador") else rol_raw
        col_nombre = next((c for c in u.index if "nombre" in str(c).lower()), data.columns[1])
        str_lit.session_state.autenticado = True
        str_lit.session_state.usuario_dni = str(dni_qp).strip()
        str_lit.session_state.regional = str(u.get("regional", "")).strip()
        str_lit.session_state.dependencia = str(u.get("dependencia", "")).strip()
        str_lit.session_state.rol = rol_norm
        str_lit.session_state.nombre_apellido = str(u.get(col_nombre, f"DNI: {dni_qp}")).strip()
    except Exception as e:
        logger.error(f"Error restaurando sesión: {e}")

def cerrar_sesion_completa():
    str_lit.session_state.autenticado = False
    str_lit.session_state.usuario_dni = None
    try:
        if "sid" in str_lit.query_params:
            del str_lit.query_params["sid"]
    except Exception:
        pass
    str_lit.rerun()

def boton_refrescar():
    if str_lit.sidebar.button("🔄 Actualizar Datos"):
        str_lit.cache_data.clear(); str_lit.rerun()

# --- ESTADO DE SESIÓN ---
_defaults = {
    "autenticado": False,
    "usuario_dni": None,
    "regional": None,
    "dependencia": None,
    "rol": None,
    "nombre_apellido": None,
    "cambio_clave_requerido": False,
    "form_counter": 0,
}
for k, v in _defaults.items(): str_lit.session_state.setdefault(k, v)
_intentar_restaurar_sesion()

# --- COMPRESIÓN AUTOMÁTICA DE ARCHIVOS / FOTOS ---
def preparar_archivo_base64(uploaded_file, max_lado: int = 1400, calidad_jpeg: int = 80) -> str:
    raw_bytes = uploaded_file.getvalue()
    mime = str(getattr(uploaded_file, "type", "") or "").lower()
    nombre = str(getattr(uploaded_file, "name", "") or "").lower()

    if "pdf" in mime or nombre.endswith(".pdf"):
        return base64.b64encode(raw_bytes).decode("utf-8")

    try:
        img = Image.open(BytesIO(raw_bytes))
        if img.mode in ("RGBA", "P", "LA"):
            img = img.convert("RGB")
        w, h = img.size
        if max(w, h) > max_lado:
            ratio = max_lado / float(max(w, h))
            img = img.resize((int(w * ratio), int(h * ratio)), Image.Resampling.LANCZOS)
        buffer = BytesIO()
        img.save(buffer, format="JPEG", quality=calidad_jpeg, optimize=True)
        comprimido = buffer.getvalue()
        if len(comprimido) < len(raw_bytes):
            return base64.b64encode(comprimido).decode("utf-8")
    except Exception as e:
        logger.warning(f"No se pudo comprimir imagen ({nombre}), se envía original: {e}")

    return base64.b64encode(raw_bytes).decode("utf-8")

def _extension_y_tipo_envio(uploaded_file) -> tuple[str, str]:
    mime = str(getattr(uploaded_file, "type", "") or "").lower()
    nombre = str(getattr(uploaded_file, "name", "") or "")
    ext = nombre.split(".")[-1].lower() if "." in nombre else "jpg"
    if "pdf" in mime or ext == "pdf":
        return "pdf", "application/pdf"
    return "jpg", "image/jpeg"

# --- FUNCIONES UTILITARIAS ---
def es_super_admin() -> bool:
    return (
        str(str_lit.session_state.get("usuario_dni", "")).strip() == DNI_SUPER_ADMIN
        or (
            str(str_lit.session_state.get("rol", "")).strip() == "Administrador"
            and str(str_lit.session_state.get("regional", "")).strip() == "Regional Quinta"
        )
    )

def validar_cuil(valor: str) -> bool: return bool(re.fullmatch(r"\d{11}", str(valor).strip()))

def calcular_monto_y_modulos(hora_inicio: datetime.time, hora_fin: datetime.time):
    dt_ini = datetime.datetime.combine(datetime.date.today(), hora_inicio)
    dt_fin = datetime.datetime.combine(datetime.date.today(), hora_fin)
    if dt_fin <= dt_ini: dt_fin += datetime.timedelta(days=1)
    horas = (dt_fin - dt_ini).total_seconds() / 3600.0
    return horas, max(1, min(MAX_MODULOS_PERMITIDOS, math.ceil(horas / HORAS_POR_MODULO)))

def calcular_monto_total(jefes_por_mod: list, subs_por_mod: list, precio_jefe: float = None, precio_sub: float = None) -> float:
    if precio_jefe is None or precio_sub is None:
        tarifas = cargar_parametros_tarifas()
        p_j = tarifas["precio_jefe"] if precio_jefe is None else float(precio_jefe)
        p_s = tarifas["precio_sub"] if precio_sub is None else float(precio_sub)
    else:
        p_j, p_s = float(precio_jefe), float(precio_sub)
    return sum(((j * p_j) + (s * p_s)) * i for i, (j, s) in enumerate(zip(jefes_por_mod, subs_por_mod), start=1))

def _parsear_monto(valor, por_defecto: float = 0.0) -> float:
    if valor is None or valor == "":
        return por_defecto
    try:
        if isinstance(valor, (int, float)):
            return float(valor)
        limpio = str(valor).replace("$", "").replace(".", "").replace(",", ".").strip()
        return float(limpio) if limpio else por_defecto
    except Exception:
        return por_defecto

def calcular_monto_combustible(cant_moviles: int, km_recorridos: float, precio_litro: float) -> dict:
    moviles = max(0, int(cant_moviles or 0))
    km = max(0.0, float(km_recorridos or 0.0))
    precio = max(0.0, float(precio_litro or 0.0))

    litros_totales = moviles * (km / 5.0)
    monto_combustible = litros_totales * precio

    return {
        "cant_moviles": moviles,
        "km_recorridos": km,
        "precio_litro": precio,
        "litros_totales": litros_totales,
        "monto_combustible": monto_combustible,
    }

def _obtener_desglose_economico(fila: pd.Series) -> dict:
    monto_total_hoja = _parsear_monto(fila.get("Monto Total", 0), 0.0)
    monto_comb = _parsear_monto(fila.get("Monto Combustible", 0), 0.0)
    if "Monto Adicionales" in fila and str(fila.get("Monto Adicionales", "")).strip() != "":
        monto_adic = _parsear_monto(fila.get("Monto Adicionales"), 0.0)
    else:
        monto_adic = max(0.0, monto_total_hoja - monto_comb)
    total_unificado = monto_adic + monto_comb
    return {
        "adicionales": monto_adic,
        "combustible": monto_comb,
        "total": total_unificado,
    }

def _render_asignacion_recursos(counter, km_sugerido: float = 0.0, precio_combustible_default: float = None) -> dict:
    tarifas = cargar_parametros_tarifas()
    p_comb_def = float(tarifas["precio_combustible"] if precio_combustible_default is None else precio_combustible_default)

    str_lit.markdown("---")
    str_lit.markdown("### 🚓 Asignación de Recursos Logísticos")
    str_lit.caption("Combustible de unidad móvil: 1 litro de Infinia Diesel cada 5 km recorridos (contemplar recorrido total ida y vuelta).")

    key_km = f"mov_km_{counter}"
    key_km_sync = f"mov_km_sync_{counter}"
    if km_sugerido > 0 and str_lit.session_state.get(key_km_sync) != km_sugerido:
        str_lit.session_state[key_km] = float(km_sugerido)
        str_lit.session_state[key_km_sync] = float(km_sugerido)

    cant_moviles = str_lit.number_input(
        "1. Cantidad de móviles",
        min_value=0,
        step=1,
        value=0,
        key=f"mov_cant_{counter}",
    )
    km_recorridos = str_lit.number_input(
        "2. Distancia total en kilómetros (ida y vuelta)",
        min_value=0.0,
        step=1.0,
        value=float(km_sugerido) if km_sugerido > 0 else 0.0,
        format="%.1f",
        help="Ingresá la suma total de kilómetros del recorrido completo (ida + vuelta).",
        key=key_km,
    )
    precio_litro = str_lit.number_input(
        "3. Valor del combustible ($ / litro Infinia Diesel)",
        min_value=0.0,
        step=10.0,
        value=p_comb_def,
        format="%.2f",
        key=f"mov_precio_{counter}",
    )

    calc = calcular_monto_combustible(cant_moviles, km_recorridos, precio_litro)

    str_lit.markdown(
        f"""
        <div class="monto-box" style="margin-top: 8px; margin-bottom: 10px; border-left-color: #003366;">
            <div style="font-size: 0.72rem; color: #64748b; font-weight: 600;">⛽ COMBUSTIBLE UNIDAD MÓVIL</div>
            <div style="font-size: 1.15rem; font-weight: 700; color: #002060;">${calc["monto_combustible"]:,.2f}</div>
            <div style="font-size: 0.73rem; color: #475569; margin-top: 2px;">
                Móviles: {calc["cant_moviles"]} | Recorrido (ida y vuelta): {calc["km_recorridos"]:.1f} km | Litros: {calc["litros_totales"]:.2f} L
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    return calc

def existe_servicio_duplicado(df_existente: pd.DataFrame, dependencia: str, fecha_str: str, horario_str: str, predio_str: str) -> str | None:
    if df_existente.empty:
        return None
    dep_n = str(dependencia).strip().lower()
    fec_n = str(fecha_str).strip()
    hor_n = str(horario_str).strip().lower()
    pre_n = str(predio_str).strip().lower()

    for _, r in df_existente.iterrows():
        est = str(r.get(COL_ESTADO_CENTRAL, "")).strip()
        if est.startswith("🔴"):
            continue
        if (
            str(r.get(COL_DEP, "")).strip().lower() == dep_n
            and str(r.get(COL_FECHA, "")).strip() == fec_n
            and str(r.get(COL_HORARIO, "")).strip().lower() == hor_n
            and str(r.get(COL_UBI, "")).strip().lower() == pre_n
        ):
            return str(r.get(COL_ID_SERV, "existente"))
    return None

def obtener_saludo(nombre_completo: str) -> str:
    hora_actual = datetime.datetime.now().hour
    nombre_str = str(nombre_completo).strip() if nombre_completo else "Efectivo"
    if 6 <= hora_actual < 13: return f"🌅 Buen día, {nombre_str}"
    elif 13 <= hora_actual < 20: return f"☀️ Buenas tardes, {nombre_str}"
    else: return f"🌙 Buenas noches, {nombre_str}"

def _post_apps_script(payload: dict) -> dict:
    try:
        r = requests.post(URL_APPS_SCRIPT, json=payload, timeout=TIMEOUT_HTTP)
        r.raise_for_status(); return r.json()
    except Exception as e: return {"status": "error", "message": str(e)}

def limpiar_texto_archivo(texto):
    texto = unicodedata.normalize('NFKD', str(texto)).encode('ASCII', 'ignore').decode('utf-8')
    texto = re.sub(r'[^a-zA-Z0-9\s]', '', texto)
    return " ".join(texto.split()).strip()

def _codigo_regional(regional: str) -> str:
    reg = str(regional).strip().lower()
    if "primera" in reg: return "R1"
    if "segunda" in reg: return "R2"
    if "tercera" in reg: return "R3"
    if "quinta" in reg: return "R5"
    if "sexta" in reg: return "R6"
    return "RX"

def generar_id_corto(regional, dependencia, fecha_str, df_existente):
    reg_code = _codigo_regional(regional)
    dep_code = limpiar_texto_archivo(dependencia)[:4].upper() or "DEP"
    try:
        partes = fecha_str.split("/")
        fecha_code = f"{partes[0]}{partes[1]}{partes[2][-2:]}"
    except:
        fecha_code = datetime.date.today().strftime("%d%m%y")
    base_id = f"{reg_code}-{dep_code}-{fecha_code}"
    correlativo = 1
    if not df_existente.empty and COL_ID_SERV in df_existente.columns:
        ids_existentes = df_existente[COL_ID_SERV].astype(str).tolist()
        coincidencias = [i for i in ids_existentes if i.startswith(base_id)]
        if coincidencias:
            numeros = []
            for c in coincidencias:
                try: numeros.append(int(c.split("-")[-1].split("_")[0]))
                except: pass
            if numeros: correlativo = max(numeros) + 1
    return f"{base_id}-{correlativo:02d}"

def _parsear_fechas_columna(serie_fechas: pd.Series) -> pd.Series:
    def extraer(texto):
        fechas = []
        for match in re.findall(r"\d{2}/\d{2}/\d{4}", str(texto)):
            try:
                fechas.append(datetime.datetime.strptime(match, "%d/%m/%Y").date())
            except ValueError:
                pass
        return fechas
    return serie_fechas.apply(extraer)

def filtrar_por_rango_fecha(df: pd.DataFrame, col_fecha: str, rango) -> pd.DataFrame:
    if df.empty or col_fecha not in df.columns or not rango:
        return df
    if isinstance(rango, (list, tuple)):
        if len(rango) == 0:
            return df
        f_desde = rango[0]
        f_hasta = rango[1] if len(rango) > 1 else rango[0]
    else:
        f_desde = f_hasta = rango

    fechas_por_fila = _parsear_fechas_columna(df[col_fecha])
    mask = fechas_por_fila.apply(lambda lista: any(f_desde <= f <= f_hasta for f in lista))
    return df[mask]

def _agrupar_eventos_multidia_df(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or df.empty or COL_ID_SERV not in df.columns:
        return df
    df_c = df.copy()
    df_c["_id_base"] = df_c[COL_ID_SERV].astype(str).str.strip().apply(lambda x: re.sub(r'_D\d+$', '', x))
    filas_unif = []
    for id_b, grupo in df_c.groupby("_id_base", sort=False):
        if len(grupo) == 1:
            fila = grupo.iloc[0].drop(labels=["_id_base"]).astype(object).copy()
            filas_unif.append(fila)
        else:
            grupo = grupo.sort_values(by=COL_ID_SERV)
            primera = grupo.iloc[0].drop(labels=["_id_base"]).astype(object).copy()
            primera[COL_ID_SERV] = str(id_b)
            primera[COL_FECHA] = " y ".join(dict.fromkeys(grupo[COL_FECHA].astype(str).str.strip().tolist()))
            primera[COL_TIPO_EV] = " / ".join(dict.fromkeys(grupo[COL_TIPO_EV].astype(str).str.strip().tolist()))
            if COL_HORARIO in grupo.columns:
                primera[COL_HORARIO] = " / ".join(dict.fromkeys(grupo[COL_HORARIO].astype(str).str.strip().tolist()))
            for col_sum in ["Cant Jefes", "Cant Subalternos", "Cant Moviles", "Km Movil", "Litros Combustible", "Monto Adicionales", "Monto Combustible", "Monto Total"]:
                if col_sum in grupo.columns:
                    total_col = sum(_parsear_monto(v, 0.0) for v in grupo[col_sum])
                    val_num = int(total_col) if col_sum in ("Cant Jefes", "Cant Subalternos", "Cant Moviles") else round(total_col, 2)
                    primera[col_sum] = str(val_num)
            filas_unif.append(primera)
    return pd.DataFrame(filas_unif).reset_index(drop=True)

def _buscar_fila_por_id_o_base(df: pd.DataFrame, id_objetivo: str) -> pd.Series:
    id_limpio = str(id_objetivo).strip()
    exacta = df[df[COL_ID_SERV].astype(str).str.strip() == id_limpio]
    if not exacta.empty:
        return exacta.iloc[0]
    hermanas = df[df[COL_ID_SERV].astype(str).str.strip().str.startswith(id_limpio + "_D")]
    if not hermanas.empty:
        return hermanas.sort_values(by=COL_ID_SERV).iloc[0]
    return df.iloc[0]

# --- LOGIN ---
def _validar_credenciales(dni, clave):
    try:
        data = cargar_usuarios_df()
        if data.empty: return False, "No se pudo cargar la base de datos."
        data.columns = [str(c).strip().lower() for c in data.columns]
        user = data[data["dni"].astype(str).str.strip() == str(dni).strip()]
        if user.empty: return False, "DNI no registrado."
        u = user.iloc[0]
        clave_pers = str(u.get("clave personal", u.get("clave_personal", ""))).strip()
        clave_temp = str(u.get("clave", u.get("clave_temporal", ""))).strip()
        requiere_cambio = (clave_pers == "" or clave_pers == str(dni).strip() or (clave_temp != "" and clave == clave_temp))
        if requiere_cambio:
            if clave == clave_temp or clave == str(dni).strip() or clave == clave_pers:
                str_lit.session_state.cambio_clave_requerido = True
                str_lit.session_state.dni_temp = str(dni).strip()
                return True, "cambio"
            return False, "Contraseña temporal incorrecta."
        if clave == clave_pers:
            rol_raw = str(u.get("rol", "")).strip()
            rol_norm = "Colaborador" if rol_raw.lower() in ("colabrador", "colaborador") else rol_raw
            dni_clean = str(dni).strip()
            str_lit.session_state.autenticado = True
            str_lit.session_state.usuario_dni = dni_clean
            str_lit.session_state.regional = str(u.get("regional", "")).strip()
            str_lit.session_state.dependencia = str(u.get("dependencia", "")).strip()
            str_lit.session_state.rol = rol_norm
            col_nombre = next((c for c in u.index if "nombre" in str(c).lower()), data.columns[1])
            str_lit.session_state.nombre_apellido = str(u.get(col_nombre, f"DNI: {dni_clean}")).strip()
            try:
                str_lit.query_params["sid"] = f"{dni_clean}:{_generar_token_sesion(dni_clean)}"
            except Exception:
                pass
            return True, "ok"
        return False, "Contraseña incorrecta."
    except Exception as e: return False, f"Error de conexión: {e}"

def pantalla_cambio_clave():
    str_lit.subheader("🔐 Definir Nueva Contraseña Personal")
    str_lit.warning("Primer ingreso detectado. Debés cambiar tu contraseña temporal.")
    nueva = str_lit.text_input("Nueva Contraseña", type="password")
    confirm = str_lit.text_input("Confirmar Nueva Contraseña", type="password")
    if str_lit.button("Guardar Nueva Contraseña"):
        if not nueva or nueva != confirm: str_lit.error("Las contraseñas no coinciden o están vacías."); return
        try:
            hoja = abrir_hoja(HOJA_USUARIOS)
            cell = hoja.find(str(str_lit.session_state.dni_temp))
            hoja.update_cell(cell.row, 7, nueva)
            hoja.update_cell(cell.row, 6, "")
            str_lit.success("Contraseña actualizada.")
            str_lit.session_state.cambio_clave_requerido = False
            str_lit.session_state.dni_temp = None
            str_lit.cache_data.clear()
            str_lit.rerun()
        except Exception as e: str_lit.error(f"Error al actualizar: {e}")

def login():
    str_lit.markdown("### 🔐 Acceso al Sistema de Adicionales")
    with str_lit.form("form_login"):
        dni = str_lit.text_input("DNI / Usuario")
        clave = str_lit.text_input("Contraseña", type="password")
        submitted = str_lit.form_submit_button("Ingresar al Sistema")
    if submitted:
        if not dni or not clave: str_lit.error("Complete DNI y contraseña."); return
        with str_lit.spinner("Verificando credenciales..."):
            exito, msg = _validar_credenciales(dni, clave)
            if exito: str_lit.rerun()
            else: str_lit.error(msg)

# --- GENERADORES DE PDF Y EXCEL ---
def _cabecera_pdf(pdf, titulo, subtitulo, regional_txt="SISTEMA PROVINCIAL DE ADICIONALES"):
    pdf.set_fill_color(0, 32, 96); pdf.rect(0, 0, 210, 20, 'F')
    pdf.set_text_color(255, 255, 255); pdf.set_font("helvetica", "B", 10)
    reg_upper = str(regional_txt).upper() if regional_txt else "DIRECCIÓN GENERAL DE SEGURIDAD"
    pdf.set_xy(5, 6); pdf.cell(200, 6, f"POLICÍA DE LA PROVINCIA DE LA RIOJA - {reg_upper}", ln=True, align="center")
    pdf.set_text_color(0, 0, 0); pdf.ln(12)
    pdf.set_font("helvetica", "B", 14); pdf.cell(0, 7, titulo, ln=True, align="center")
    pdf.set_font("helvetica", "I", 9); pdf.set_text_color(90, 90, 90)
    pdf.cell(0, 5, subtitulo, ln=True, align="center")
    pdf.set_text_color(0, 0, 0); pdf.ln(5)

def generar_pdf_suspension(row: pd.Series, motivo: str) -> str:
    pdf = FPDF(); pdf.add_page()
    _cabecera_pdf(pdf, "INFORME DE SUSPENSIÓN DE SERVICIO", f"ID de Servicio: {row.get(COL_ID_SERV, '')}", str(row.get(COL_REGIONAL, '')))
    
    pdf.set_fill_color(200, 35, 51); pdf.set_text_color(255, 255, 255)
    pdf.set_font("helvetica", "B", 24); pdf.cell(0, 20, "EVENTO SUSPENDIDO", ln=True, align="center", fill=True)
    
    pdf.ln(5); pdf.set_text_color(0, 0, 0); pdf.set_font("helvetica", "B", 12)
    pdf.cell(0, 10, f"Motivo: {motivo}", ln=True, align="center"); pdf.ln(10)
    
    def fila_completa(lbl, val, w_lbl=45, w_val=145):
        pdf.set_font("helvetica", "B", 10); pdf.set_fill_color(240, 244, 248)
        pdf.cell(w_lbl, 8, f" {lbl}", 1, 0, 'L', True)
        pdf.set_font("helvetica", "", 10); pdf.cell(w_val, 8, f" {val}", 1, 1, 'L')

    def seccion_titulo(titulo):
        pdf.ln(4); pdf.set_font("helvetica", "B", 11); pdf.set_fill_color(0, 32, 96)
        pdf.set_text_color(255, 255, 255); pdf.cell(190, 8, f"  {titulo}", 1, 1, 'L', True)
        pdf.set_text_color(0, 0, 0)

    seccion_titulo("DATOS DEL EVENTO ORIGINAL")
    fila_completa("Regional", str(row.get(COL_REGIONAL, '')))
    fila_completa("Dependencia", str(row.get(COL_DEP, '')))
    fila_completa("Tipo de Evento", str(row.get(COL_TIPO_EV, '')))
    fila_completa("Fecha Original", str(row.get(COL_FECHA, '')))
    fila_completa("Horario", str(row.get(COL_HORARIO, '')))
    fila_completa("Ubicación / Predio", str(row.get(COL_UBI, '')))
    fila_completa("Organizador", str(row.get(COL_ORGANIZADOR, '')))
    desglose = _obtener_desglose_economico(row)
    fila_completa("Subtotal Adicionales", f"${desglose['adicionales']:,.2f}")
    fila_completa("Combustible Móvil", f"${desglose['combustible']:,.2f}")
    fila_completa("Monto Total", f"${desglose['total']:,.2f}")

    pdf.ln(15); pdf.set_font("helvetica", "", 10)
    pdf.cell(0, 10, "_________________________________________________", ln=True, align="center")
    pdf.cell(0, 5, "Firma y Aclaración del Administrador", ln=True, align="center")
    
    fecha_emision = datetime.datetime.now().strftime("%d/%m/%Y %H:%M")
    pdf.ln(5); pdf.cell(0, 5, f"Reporte generado el: {fecha_emision}", ln=True, align="center")

    tmp_pdf = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
    pdf.output(tmp_pdf.name)
    return tmp_pdf.name

def descargar_imagen_drive(url_or_id):
    if not url_or_id: return None
    try:
        file_id = str(url_or_id).strip()
        if file_id.startswith("data:image"):
            try:
                header, encoded = file_id.split(",", 1)
                img = Image.open(BytesIO(base64.b64decode(encoded)))
                out = BytesIO(); img.convert("RGB").save(out, format="JPEG", quality=50)
                return BytesIO(out.getvalue())
            except: return None
        if file_id.startswith("http"):
            match = re.search(r'/d/([a-zA-Z0-9-_]+)', file_id)
            if match: file_id = match.group(1)
            else:
                match = re.search(r'id=([a-zA-Z0-9-_]+)', file_id)
                if match: file_id = match.group(1)
                else: return None
        download_url = f"https://drive.google.com/thumbnail?id={file_id}&sz=w1000"
        response = requests.get(download_url, stream=True, timeout=10)
        if response.status_code == 200:
            try:
                img = Image.open(BytesIO(response.content)); img.verify() 
                return BytesIO(response.content)
            except: return None
        return None
    except: return None

def generar_pdf_servicio(row: pd.Series, df_todos: pd.DataFrame = None) -> str:
    pdf = FPDF(); pdf.add_page(); pdf.set_auto_page_break(auto=True, margin=15)
    id_actual = str(row.get(COL_ID_SERV, '')).strip()
    id_base = re.sub(r'_D\d+$', '', id_actual)

    filas_evento = [row]
    if df_todos is not None and not df_todos.empty and COL_ID_SERV in df_todos.columns and "_D" in id_actual:
        hermanos = df_todos[df_todos[COL_ID_SERV].astype(str).str.strip().str.startswith(id_base + "_D")]
        if len(hermanos) > 1:
            hermanos = hermanos.sort_values(by=COL_ID_SERV)
            filas_evento = [r for _, r in hermanos.iterrows()]

    es_multidia = len(filas_evento) > 1
    titulo_sub = f"ID de Solicitud: {id_base} ({len(filas_evento)} Jornadas)" if es_multidia else f"ID de Solicitud: {id_actual}"
    _cabecera_pdf(pdf, "INFORME DE SERVICIO ADICIONAL", titulo_sub, str(row.get(COL_REGIONAL, '')))

    def fila_tabla(lbl1, val1, lbl2, val2, w1=40, w2=55, w3=45, w4=50):
        pdf.set_font("helvetica", "B", 9); pdf.set_fill_color(240, 244, 248)
        pdf.cell(w1, 6, f" {lbl1}", 1, 0, 'L', True)
        pdf.set_font("helvetica", "", 9); pdf.cell(w2, 6, f" {val1}", 1, 0, 'L')
        pdf.set_font("helvetica", "B", 9); pdf.set_fill_color(240, 244, 248)
        pdf.cell(w3, 6, f" {lbl2}", 1, 0, 'L', True)
        pdf.set_font("helvetica", "", 9); pdf.cell(w4, 6, f" {val2}", 1, 1, 'L')

    def fila_completa(lbl, val, w_lbl=45, w_val=145):
        pdf.set_font("helvetica", "B", 9); pdf.set_fill_color(240, 244, 248)
        pdf.cell(w_lbl, 6, f" {lbl}", 1, 0, 'L', True)
        pdf.set_font("helvetica", "", 9); pdf.cell(w_val, 6, f" {val}", 1, 1, 'L')

    def seccion_titulo(titulo):
        pdf.ln(2); pdf.set_font("helvetica", "B", 10); pdf.set_fill_color(0, 32, 96)
        pdf.set_text_color(255, 255, 255); pdf.cell(190, 6, f"  {titulo}", 1, 1, 'L', True)
        pdf.set_text_color(0, 0, 0)

    def _montos_reales_fila(r_fila):
        desg = _obtener_desglose_economico(r_fila)
        m_adic_col = _parsear_monto(r_fila.get('Monto Adicionales', 0), 0.0)
        m_comb_col = _parsear_monto(r_fila.get('Monto Combustible', 0), 0.0)
        m_tot_col = _parsear_monto(r_fila.get('Monto Total', 0), 0.0)
        if m_adic_col > 0:
            adic = m_adic_col
            comb = m_comb_col
        elif m_tot_col > 0:
            comb = m_comb_col
            adic = max(0.0, m_tot_col - comb)
        else:
            adic = desg['adicionales']
            comb = desg['combustible']
        return adic, comb, adic + comb

    seccion_titulo("1. DATOS GENERALES DEL EVENTO")
    fechas_unidas = " y ".join(dict.fromkeys(str(r.get(COL_FECHA, '')).strip() for r in filas_evento if str(r.get(COL_FECHA, '')).strip()))
    horarios_unidos = " / ".join(dict.fromkeys(str(r.get(COL_HORARIO, '')).strip() for r in filas_evento if str(r.get(COL_HORARIO, '')).strip()))
    eventos_unidos = " / ".join(dict.fromkeys(str(r.get(COL_TIPO_EV, '')).strip() for r in filas_evento if str(r.get(COL_TIPO_EV, '')).strip()))
    fila_tabla("Regional", str(row.get(COL_REGIONAL, '')), "Dependencia", str(row.get(COL_DEP, '')))
    fila_tabla("Fecha(s)", fechas_unidas, "Horario(s)", horarios_unidos)
    fila_completa("Tipo de Evento", eventos_unidos)
    fila_completa("Ubicación / Predio", str(row.get(COL_UBI, '')))
    fila_completa("Organizador", str(row.get(COL_ORGANIZADOR, '')))

    seccion_titulo("2. RECURSOS HUMANOS (MÓDULOS ASIGNADOS)")
    total_adic_evento = 0.0
    total_comb_evento = 0.0
    total_moviles_ev = 0
    total_km_ev = 0.0
    total_litros_ev = 0.0
    max_mod_ev = 1

    for idx_dia, r_dia in enumerate(filas_evento, start=1):
        adic_d, comb_d, _ = _montos_reales_fila(r_dia)
        total_adic_evento += adic_d
        total_comb_evento += comb_d
        total_moviles_ev += int(_parsear_monto(r_dia.get('Cant Moviles', 0), 0))
        total_km_ev += _parsear_monto(r_dia.get('Km Movil', 0), 0.0)
        total_litros_ev += _parsear_monto(r_dia.get('Litros Combustible', 0), 0.0)
        try:
            max_mod_ev = max(max_mod_ev, int(float(r_dia.get('Módulos', 1) or 1)))
        except Exception:
            pass

        if es_multidia:
            pdf.set_font("helvetica", "B", 9); pdf.set_fill_color(226, 232, 240)
            pdf.cell(
                190, 6,
                f" DÍA {idx_dia}: {r_dia.get(COL_FECHA, '')} ({r_dia.get(COL_HORARIO, '')}) - {r_dia.get(COL_ID_SERV, '')} | Adicionales: ${adic_d:,.2f}",
                1, 1, 'L', True
            )

        js_simple = int(float(r_dia.get('Jefes Simples', 0) or 0))
        subs_simple = int(float(r_dia.get('Subalternos Simples', 0) or 0))
        js_doble = int(float(r_dia.get('Jefes Dobles', 0) or 0))
        subs_doble = int(float(r_dia.get('Subalternos Dobles', 0) or 0))
        js_triple = int(float(r_dia.get('Jefes Triples', 0) or 0))
        subs_triple = int(float(r_dia.get('Subalternos Triples', 0) or 0))

        pdf.set_font("helvetica", "B", 9); pdf.set_fill_color(240, 244, 248)
        pdf.cell(65, 6, " Módulo (Orden Mayor a Menor)", 1, 0, 'L', True)
        pdf.cell(60, 6, " Jefes", 1, 0, 'L', True)
        pdf.cell(65, 6, " Subalternos", 1, 1, 'L', True)

        pdf.set_font("helvetica", "", 9)
        if js_triple > 0 or subs_triple > 0:
            pdf.cell(65, 6, " Triple (12h)", 1, 0, 'L'); pdf.cell(60, 6, f" {js_triple}", 1, 0, 'L'); pdf.cell(65, 6, f" {subs_triple}", 1, 1, 'L')
        if js_doble > 0 or subs_doble > 0:
            pdf.cell(65, 6, " Doble (8h)", 1, 0, 'L'); pdf.cell(60, 6, f" {js_doble}", 1, 0, 'L'); pdf.cell(65, 6, f" {subs_doble}", 1, 1, 'L')
        if js_simple > 0 or subs_simple > 0:
            pdf.cell(65, 6, " Simple (4h)", 1, 0, 'L'); pdf.cell(60, 6, f" {js_simple}", 1, 0, 'L'); pdf.cell(65, 6, f" {subs_simple}", 1, 1, 'L')

    fila_tabla("Módulos (Max)", str(max_mod_ev), "Subtotal Adicionales", f"${total_adic_evento:,.2f}")

    tiene_logistica = (total_moviles_ev > 0 or total_comb_evento > 0)
    num_sec = 3

    if tiene_logistica:
        seccion_titulo(f"{num_sec}. RECURSOS LOGÍSTICOS (UNIDAD MÓVIL Y COMBUSTIBLE)")
        num_sec += 1
        if es_multidia:
            for idx_dia, r_dia in enumerate(filas_evento, start=1):
                _, comb_d, _ = _montos_reales_fila(r_dia)
                mov_d = int(_parsear_monto(r_dia.get('Cant Moviles', 0), 0))
                km_d = _parsear_monto(r_dia.get('Km Movil', 0), 0.0)
                lit_d = _parsear_monto(r_dia.get('Litros Combustible', 0), 0.0)
                if mov_d > 0 or comb_d > 0:
                    fila_tabla(
                        f"Día {idx_dia} ({r_dia.get(COL_FECHA, '')})",
                        f"{mov_d} móvil(es) | {km_d:.1f} km",
                        f"Consumo: {lit_d:.2f} L",
                        f"${comb_d:,.2f}",
                    )
            fila_tabla("Total Móviles / Km", f"{total_moviles_ev} mov. | {total_km_ev:.1f} km", "Subtotal Combustible", f"${total_comb_evento:,.2f}")
        else:
            fila_tabla("Móviles Asignados", f"{total_moviles_ev}", "Recorrido (ida y vuelta)", f"{total_km_ev:.1f} km")
            fila_tabla("Consumo (1L / 5km)", f"{total_litros_ev:.2f} L Infinia Diesel", "Subtotal Combustible", f"${total_comb_evento:,.2f}")

    pdf.ln(2)
    pdf.set_font("helvetica", "B", 10); pdf.set_fill_color(232, 245, 233)
    lbl_total_pdf = " MONTO TOTAL UNIFICADO" if tiene_logistica else " MONTO TOTAL DEL SERVICIO"
    pdf.cell(65, 7, lbl_total_pdf, 1, 0, 'L', True)
    pdf.cell(125, 7, f" ${(total_adic_evento + total_comb_evento):,.2f}", 1, 1, 'L', True)

    seccion_titulo(f"{num_sec}. DATOS DE FACTURACIÓN Y PAGO")
    num_sec += 1
    fila_completa("Pagado por", str(row.get('Pagador', '')))
    fila_completa("CUIL / CUIT Facturación", str(row.get('CUIL Pagador', '')))

    seccion_titulo(f"{num_sec}. DOCUMENTACIÓN ADJUNTA (GOOGLE DRIVE)")
    col_hab = next((c for c in row.index if "Enlace Habilitación" in str(c)), "Enlace Habilitación")
    col_comp = next((c for c in row.index if "Enlace Comprobante" in str(c)), "Enlace Comprobante")
    col_cont = next((c for c in row.index if "Enlace Contrato" in str(c)), "Enlace Contrato")

    url_hab = str(row.get(col_hab, "")); url_comp = str(row.get(col_comp, "")); url_cont = str(row.get(col_cont, ""))

    def link_pdf(etiqueta, url):
        pdf.set_fill_color(240, 244, 248); pdf.set_font("helvetica", "B", 9)
        pdf.cell(45, 6, f" {etiqueta}", 1, 0, 'L', True); pdf.set_font("helvetica", "", 9)
        if url.startswith("http"):
            pdf.set_text_color(0, 102, 204); pdf.cell(145, 6, " [ Ver Documento ]", 1, 1, 'L', link=url)
            pdf.set_text_color(0, 0, 0)
        else:
            pdf.set_text_color(120, 120, 120); pdf.cell(145, 6, " No adjuntado", 1, 1, 'L')
            pdf.set_text_color(0, 0, 0)

    link_pdf("Habilitación Municipal", url_hab)
    link_pdf("Comprobante de Pago", url_comp)
    link_pdf("Contrato", url_cont)

    def incrustar_imagen(titulo, url):
        if not url or not str(url).startswith("http"): return
        img_data = descargar_imagen_drive(url)
        if not img_data: return
        try:
            img = Image.open(img_data)
            if img.mode in ("RGBA", "P"): img = img.convert("RGB")
            pdf.add_page(); pdf.set_font("helvetica", "B", 12); pdf.set_text_color(0, 32, 96)
            pdf.cell(0, 10, f"ANEXO: {titulo.upper()}", ln=True, align="center"); pdf.ln(5)
            ancho_max = 190; ancho_img, alto_img = img.size; proporcion = alto_img / ancho_img
            alto_render = ancho_max * proporcion
            if alto_render > 250: alto_render = 250; ancho_max = alto_render / proporcion
            x = (210 - ancho_max) / 2
            tmp_img = tempfile.NamedTemporaryFile(delete=False, suffix=".jpg"); img.save(tmp_img.name, format="JPEG")
            pdf.image(tmp_img.name, x=x, y=pdf.get_y(), w=ancho_max, h=alto_render); os.unlink(tmp_img.name)
        except Exception as e:
            logger.error(f"Error incrustando imagen: {e}")
            pdf.set_font("helvetica", "I", 10); pdf.cell(0, 10, " [ No se pudo incrustar la imagen ] ", ln=True, align="center")

    if url_comp.startswith("http"): incrustar_imagen("Comprobante de Pago", url_comp)
    if url_hab.startswith("http"): incrustar_imagen("Habilitación Municipal", url_hab)
    if url_cont.startswith("http"): incrustar_imagen("Contrato", url_cont)

    tmp_pdf = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
    pdf.output(tmp_pdf.name)
    return tmp_pdf.name
def generar_excel_consolidado(df_servicios: pd.DataFrame) -> bytes:
    df_ord = _ordenar_df_por_fecha_asc(df_servicios, COL_FECHA).reset_index(drop=True)
    filas_resumen = []
    filas_rrhh = []
    filas_log = []

    for _, r in df_ord.iterrows():
        desg = _obtener_desglose_economico(r)
        cant_mov = int(_parsear_monto(r.get("Cant Moviles", 0), 0))
        km_mov = _parsear_monto(r.get("Km Movil", 0), 0.0)
        precio_l = _parsear_monto(r.get("Precio Litro Combustible", 0), 0.0)
        litros = _parsear_monto(r.get("Litros Combustible", 0), 0.0)

        filas_resumen.append({
            "ID Servicio": r.get(COL_ID_SERV, ""),
            "Regional": r.get(COL_REGIONAL, ""),
            "Dependencia": r.get(COL_DEP, ""),
            "Fecha": r.get(COL_FECHA, ""),
            "Horario": r.get(COL_HORARIO, ""),
            "Evento": r.get(COL_TIPO_EV, ""),
            "Predio": r.get(COL_UBI, ""),
            "Organizador": r.get(COL_ORGANIZADOR, ""),
            "Pagador": r.get("Pagador", ""),
            "CUIL Pagador": r.get("CUIL Pagador", ""),
            "Subtotal Adicionales ($)": round(desg["adicionales"], 2),
            "Subtotal Combustible ($)": round(desg["combustible"], 2),
            "Total Unificado ($)": round(desg["total"], 2),
            "Estado": r.get(COL_ESTADO_CENTRAL, ""),
        })

        filas_rrhh.append({
            "ID Servicio": r.get(COL_ID_SERV, ""),
            "Dependencia": r.get(COL_DEP, ""),
            "Fecha": r.get(COL_FECHA, ""),
            "Evento": r.get(COL_TIPO_EV, ""),
            "Jefes Triples (12h)": int(_parsear_monto(r.get("Jefes Triples", 0), 0)),
            "Subalt. Triples (12h)": int(_parsear_monto(r.get("Subalternos Triples", 0), 0)),
            "Jefes Dobles (8h)": int(_parsear_monto(r.get("Jefes Dobles", 0), 0)),
            "Subalt. Dobles (8h)": int(_parsear_monto(r.get("Subalternos Dobles", 0), 0)),
            "Jefes Simples (4h)": int(_parsear_monto(r.get("Jefes Simples", 0), 0)),
            "Subalt. Simples (4h)": int(_parsear_monto(r.get("Subalternos Simples", 0), 0)),
            "Total Jefes": int(_parsear_monto(r.get("Cant Jefes", 0), 0)),
            "Total Subalternos": int(_parsear_monto(r.get("Cant Subalternos", 0), 0)),
            "Subtotal Adicionales ($)": round(desg["adicionales"], 2),
        })

        filas_log.append({
            "ID Servicio": r.get(COL_ID_SERV, ""),
            "Dependencia": r.get(COL_DEP, ""),
            "Fecha": r.get(COL_FECHA, ""),
            "Evento": r.get(COL_TIPO_EV, ""),
            "Predio": r.get(COL_UBI, ""),
            "Cantidad Móviles": cant_mov,
            "Recorrido Ida y Vuelta (km)": round(km_mov, 1),
            "Valor Litro ($)": round(precio_l, 2),
            "Litros Totales (L)": round(litros, 2),
            "Subtotal Combustible ($)": round(desg["combustible"], 2),
        })

    df_res = pd.DataFrame(filas_resumen)
    df_rh = pd.DataFrame(filas_rrhh)
    df_lg = pd.DataFrame(filas_log)

    if not df_res.empty:
        df_res.loc[len(df_res)] = {
            "ID Servicio": "TOTALES",
            "Regional": "",
            "Dependencia": "",
            "Fecha": "",
            "Horario": "",
            "Evento": f"{len(filas_resumen)} servicios",
            "Predio": "",
            "Organizador": "",
            "Pagador": "",
            "CUIL Pagador": "",
            "Subtotal Adicionales ($)": round(df_res["Subtotal Adicionales ($)"].sum(), 2),
            "Subtotal Combustible ($)": round(df_res["Subtotal Combustible ($)"].sum(), 2),
            "Total Unificado ($)": round(df_res["Total Unificado ($)"].sum(), 2),
            "Estado": "",
        }

    out = BytesIO()
    with pd.ExcelWriter(out, engine="openpyxl") as writer:
        df_res.to_excel(writer, index=False, sheet_name="Resumen")
        df_rh.to_excel(writer, index=False, sheet_name="Recursos Humanos")
        df_lg.to_excel(writer, index=False, sheet_name="Combustible")
    return out.getvalue()

def _pdf_safe(valor) -> str:
    txt = "" if valor is None else str(valor)
    txt = (
        txt.replace("🟢", "[OK] ")
        .replace("🟡", "[PEND] ")
        .replace("🔴", "[SUSP] ")
    )
    return txt.encode("latin-1", errors="replace").decode("latin-1")

def _ordenar_df_por_fecha_asc(df: pd.DataFrame, col_fecha: str) -> pd.DataFrame:
    if df.empty or col_fecha not in df.columns:
        return df

    def _clave_fecha(val):
        matches = re.findall(r"\d{2}/\d{2}/\d{4}", str(val))
        fechas_validas = []
        for m in matches:
            try:
                fechas_validas.append(datetime.datetime.strptime(m, "%d/%m/%Y").date())
            except ValueError:
                pass
        if fechas_validas:
            return (0, min(fechas_validas))
        return (1, datetime.date.max)

    df_copia = df.copy()
    df_copia["_orden_fecha"] = df_copia[col_fecha].apply(_clave_fecha)
    df_copia = df_copia.sort_values(by="_orden_fecha", ascending=True, kind="mergesort").drop(columns=["_orden_fecha"])
    return df_copia

def _alto_multilinea(pdf: FPDF, texto: str, ancho: float, alto_linea: float) -> float:
    txt = _pdf_safe(texto).strip()
    if not txt:
        return alto_linea
    lineas = pdf.multi_cell(ancho, alto_linea, txt, dry_run=True, output="LINES")
    return max(alto_linea, len(lineas) * alto_linea)

def _celda_ajustada(pdf: FPDF, x: float, y: float, ancho: float, alto_fila: float, alto_linea: float, texto: str, align: str = "L", fill: bool = False):
    if fill:
        pdf.rect(x, y, ancho, alto_fila, "F")
    pdf.rect(x, y, ancho, alto_fila, "D")
    pdf.set_xy(x + 1, y + 0.8)
    pdf.multi_cell(max(1.0, ancho - 2), alto_linea, _pdf_safe(texto), border=0, align=align)

def _resolver_encabezado_consolidado(df_servicios: pd.DataFrame, titulo_filtro: str = "", regional_usuario: str = "") -> str:
    reg_usr = str(regional_usuario or "").strip()
    if reg_usr and reg_usr.lower() not in ("todas", "todas las regionales", "observador", "central"):
        return reg_usr.upper()
    if df_servicios is not None and not df_servicios.empty and COL_REGIONAL in df_servicios.columns:
        regs = sorted({str(x).strip() for x in df_servicios[COL_REGIONAL].dropna().tolist() if str(x).strip()})
        if len(regs) == 1:
            return regs[0].upper()
        if len(regs) > 1:
            return "OFICINA DE ADICIONALES"
    if titulo_filtro and "todas las regionales" not in str(titulo_filtro).lower():
        primera_parte = str(titulo_filtro).split("|")[0].strip()
        if primera_parte and primera_parte.lower() != "filtrado":
            return primera_parte.upper()
    return "OFICINA DE ADICIONALES"

def generar_pdf_consolidado(
    df_servicios: pd.DataFrame,
    df_asist: pd.DataFrame = None,
    incluir_comprobantes: bool = True,
    incluir_asistencias: bool = True,
    titulo_filtro: str = "",
    regional_usuario: str = "",
) -> str:
    df_servicios = _ordenar_df_por_fecha_asc(df_servicios, COL_FECHA)

    pdf = FPDF(orientation="L", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=12)

    conteo_asist = {}
    if df_asist is not None and not df_asist.empty and COL_ID_SERV in df_asist.columns:
        conteo_asist = df_asist.groupby(COL_ID_SERV).size().to_dict()

    col_comp = next((c for c in df_servicios.columns if "Enlace Comprobante" in str(c)), "Enlace Comprobante")
    col_est_cent = next((c for c in df_servicios.columns if "Estado Central" in str(c)), "Estado Central")

    pdf.set_margins(10, 10, 10)
    pdf.add_page(orientation="L")
    reg_cab = _pdf_safe(_resolver_encabezado_consolidado(df_servicios, titulo_filtro, regional_usuario))
    pdf.set_fill_color(0, 32, 96)
    pdf.rect(0, 0, 297, 16, "F")
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("helvetica", "B", 10)
    pdf.set_xy(10, 5)
    pdf.cell(277, 6, f"POLICIA DE LA PROVINCIA DE LA RIOJA - {reg_cab}", ln=True, align="C")
    pdf.set_text_color(0, 0, 0)
    pdf.ln(8)
    pdf.set_font("helvetica", "B", 13)
    pdf.cell(0, 7, "PLANILLA DE CONTROL DE SERVICIOS (PARA TACHAR)", ln=True, align="C")
    pdf.set_font("helvetica", "I", 9)
    pdf.set_text_color(90, 90, 90)
    pdf.cell(0, 5, _pdf_safe(f"Filtro: {titulo_filtro or 'Seleccion actual'}  |  Total: {len(df_servicios)} servicios"), ln=True, align="C")
    pdf.set_text_color(0, 0, 0)
    pdf.ln(4)

    anchos_h1 = [11, 36, 22, 38, 90, 20, 20, 22, 18]
    headers_h1 = ["[ ]", "ID Servicio", "Fecha", "Dependencia", "Evento / Predio", "Adic.", "Comb.", "Total", "Asist."]
    aligs_h1 = ["C", "L", "L", "L", "L", "R", "R", "R", "C"]

    pdf.set_font("helvetica", "B", 8)
    pdf.set_fill_color(0, 32, 96)
    pdf.set_text_color(255, 255, 255)
    for w_col, h_txt, al in zip(anchos_h1, headers_h1, aligs_h1):
        pdf.cell(w_col, 7, f" {h_txt}" if al == "L" else h_txt, 1, 0, al, True)
    pdf.ln(7)
    pdf.set_text_color(0, 0, 0)

    pdf.set_font("helvetica", "", 8)
    alto_lin_h1 = 4.5
    acum_adic = 0.0
    acum_comb = 0.0
    acum_total = 0.0

    for _, r in df_servicios.iterrows():
        id_s = str(r.get(COL_ID_SERV, ""))
        fec_s = str(r.get(COL_FECHA, ""))
        dep_s = str(r.get(COL_DEP, ""))
        ev_txt = f"{r.get(COL_TIPO_EV, '')} - {r.get(COL_UBI, '')}".strip(" -")
        n_asist = int(conteo_asist.get(str(r.get(COL_ID_SERV, "")).strip(), 0))
        asist_txt = f"{n_asist} ef." if n_asist > 0 else "Pend."

        desglose_r = _obtener_desglose_economico(r)
        acum_adic += desglose_r["adicionales"]
        acum_comb += desglose_r["combustible"]
        acum_total += desglose_r["total"]

        vals_fila = [
            "[  ]",
            id_s,
            fec_s,
            dep_s,
            ev_txt,
            f"${desglose_r['adicionales']:,.0f}",
            f"${desglose_r['combustible']:,.0f}",
            f"${desglose_r['total']:,.0f}",
            asist_txt,
        ]
        alto_fila = max(
            7.0,
            max(_alto_multilinea(pdf, v, w_c - 2, alto_lin_h1) + 1.6 for v, w_c in zip(vals_fila, anchos_h1))
        )

        if pdf.get_y() + alto_fila > pdf.h - 16:
            pdf.add_page(orientation="L")
            pdf.set_font("helvetica", "B", 8)
            pdf.set_fill_color(0, 32, 96)
            pdf.set_text_color(255, 255, 255)
            for w_col, h_txt, al in zip(anchos_h1, headers_h1, aligs_h1):
                pdf.cell(w_col, 7, f" {h_txt}" if al == "L" else h_txt, 1, 0, al, True)
            pdf.ln(7)
            pdf.set_text_color(0, 0, 0)
            pdf.set_font("helvetica", "", 8)

        x_curr = pdf.get_x()
        y_curr = pdf.get_y()
        for v, w_col, al in zip(vals_fila, anchos_h1, aligs_h1):
            _celda_ajustada(pdf, x_curr, y_curr, w_col, alto_fila, alto_lin_h1, v, align=al, fill=False)
            x_curr += w_col
        pdf.set_xy(10, y_curr + alto_fila)

    pdf.set_font("helvetica", "B", 8)
    pdf.set_fill_color(232, 245, 233)
    pdf.cell(sum(anchos_h1[:5]), 7.5, f" TOTALES GENERALES ({len(df_servicios)} SERVICIOS)", 1, 0, "R", True)
    pdf.cell(anchos_h1[5], 7.5, f"${acum_adic:,.0f}", 1, 0, "R", True)
    pdf.cell(anchos_h1[6], 7.5, f"${acum_comb:,.0f}", 1, 0, "R", True)
    pdf.cell(anchos_h1[7], 7.5, f"${acum_total:,.0f}", 1, 0, "R", True)
    pdf.cell(anchos_h1[8], 7.5, "-", 1, 1, "C", True)

    pdf.set_margins(10, 10, 10)
    for _, row in df_servicios.iterrows():
        pdf.add_page(orientation="P")
        id_full = _pdf_safe(str(row.get(COL_ID_SERV, "")))
        id_raw = str(row.get(COL_ID_SERV, "")).strip()
        reg_fila = _pdf_safe(str(row.get(COL_REGIONAL, "")).strip() or reg_cab)
        _cabecera_pdf(pdf, "DETALLE DE SERVICIO Y COMPROBANTE", f"ID: {id_full}", reg_fila)

        pdf.set_font("helvetica", "B", 10)
        pdf.cell(0, 7, "[  ] MARCAR COMO TRATADO / LISTO", ln=True)
        pdf.ln(1)

        def fila_d(lbl, val):
            w_lbl = 42.0
            w_val = 148.0
            alto_lin = 5.0
            pdf.set_font("helvetica", "B", 9)
            alt_l = _alto_multilinea(pdf, lbl, w_lbl - 2, alto_lin) + 1.6
            pdf.set_font("helvetica", "", 9)
            alt_v = _alto_multilinea(pdf, val, w_val - 2, alto_lin) + 1.6
            alto_fila = max(6.5, alt_l, alt_v)

            if pdf.get_y() + alto_fila > pdf.h - 14:
                pdf.add_page(orientation="P")

            x_ini = pdf.get_x()
            y_ini = pdf.get_y()

            pdf.set_font("helvetica", "B", 9)
            pdf.set_fill_color(240, 244, 248)
            _celda_ajustada(pdf, x_ini, y_ini, w_lbl, alto_fila, alto_lin, lbl, align="L", fill=True)

            pdf.set_font("helvetica", "", 9)
            _celda_ajustada(pdf, x_ini + w_lbl, y_ini, w_val, alto_fila, alto_lin, val, align="L", fill=False)

            pdf.set_xy(10, y_ini + alto_fila)

        desglose_row = _obtener_desglose_economico(row)
        cant_mov_row = int(_parsear_monto(row.get("Cant Moviles", 0), 0))
        km_mov_row = _parsear_monto(row.get("Km Movil", 0), 0.0)
        litros_row = _parsear_monto(row.get("Litros Combustible", 0), 0.0)

        fila_d("Regional / Dependencia", f"{row.get(COL_REGIONAL, '')} - {row.get(COL_DEP, '')}")
        fila_d("Fecha / Horario", f"{row.get(COL_FECHA, '')}  |  {row.get(COL_HORARIO, '')}")
        fila_d("Evento / Ubicacion", f"{row.get(COL_TIPO_EV, '')}  |  {row.get(COL_UBI, '')}")
        fila_d("Organizador", row.get(COL_ORGANIZADOR, ""))
        fila_d("Pagador / CUIL", f"{row.get('Pagador', '')}  ({row.get('CUIL Pagador', '')})")
        fila_d(
            "Recursos Humanos",
            f"Jefes: {row.get('Cant Jefes', 0)} | Subalt.: {row.get('Cant Subalternos', 0)}  |  Subtotal Adic.: ${desglose_row['adicionales']:,.2f}",
        )
        fila_d(
            "Recursos Logisticos",
            f"Moviles: {cant_mov_row} | Km (ida y vuelta): {km_mov_row:.1f} | Litros: {litros_row:.2f} L  |  Subtotal Comb.: ${desglose_row['combustible']:,.2f}",
        )
        fila_d("MONTO TOTAL UNIFICADO", f"${desglose_row['total']:,.2f}")
        fila_d("Estado Central", row.get(col_est_cent, ""))

        url_comp = str(row.get(col_comp, "")).strip()
        fila_d("Link Comprobante", url_comp if url_comp.startswith("http") else "No adjuntado")

        if incluir_asistencias:
            pdf.ln(3)
            pdf.set_font("helvetica", "B", 9)
            pdf.set_fill_color(0, 32, 96)
            pdf.set_text_color(255, 255, 255)
            pdf.cell(190, 6, f"  PLANILLA DE ASISTENCIA CARGADA ({id_full})", 1, 1, "L", True)
            pdf.set_text_color(0, 0, 0)

            df_ev_asist = pd.DataFrame()
            if df_asist is not None and not df_asist.empty and COL_ID_SERV in df_asist.columns:
                df_ev_asist = df_asist[df_asist[COL_ID_SERV].astype(str).str.strip() == id_raw]

            if df_ev_asist.empty:
                pdf.set_font("helvetica", "I", 8)
                pdf.cell(190, 6, " Sin personal registrado en Asistencia Digital para este servicio.", 1, 1, "L")
            else:
                anchos_a = [42, 26, 38, 64, 20]
                headers_a = ["Puesto", "DNI", "Jerarquia", "Nombre y Apellido", "Firma"]
                aligs_a = ["L", "L", "L", "L", "C"]

                pdf.set_font("helvetica", "B", 8)
                pdf.set_fill_color(230, 235, 245)
                for w_c, h_t, al in zip(anchos_a, headers_a, aligs_a):
                    pdf.cell(w_c, 6, f" {h_t}" if al == "L" else h_t, 1, 0, al, True)
                pdf.ln(6)

                pdf.set_font("helvetica", "", 8)
                for _, a_row in df_ev_asist.iterrows():
                    puesto_txt = str(a_row.get("Puesto Asignado", ""))
                    dni_txt = str(a_row.get("DNI", ""))
                    jer_txt = str(a_row.get("Jerarquía", a_row.get("Jerarquia", "")))
                    nom_txt = str(a_row.get("Nombre y Apellido", ""))
                    firma_val = str(a_row.get("Enlace Firma", "")).strip()
                    firma_txt = "Si" if (firma_val.startswith("data:image") or firma_val.startswith("http")) else "-"

                    vals_a = [puesto_txt, dni_txt, jer_txt, nom_txt, firma_txt]
                    alt_a = max(
                        6.0,
                        max(_alto_multilinea(pdf, v, w_c - 2, 4.5) + 1.6 for v, w_c in zip(vals_a, anchos_a))
                    )
                    if pdf.get_y() + alt_a > pdf.h - 14:
                        pdf.add_page(orientation="P")

                    x_a = pdf.get_x()
                    y_a = pdf.get_y()
                    for v, w_c, al in zip(vals_a, anchos_a, aligs_a):
                        _celda_ajustada(pdf, x_a, y_a, w_c, alt_a, 4.5, v, align=al, fill=False)
                        x_a += w_c
                    pdf.set_xy(10, y_a + alt_a)

        if incluir_comprobantes and url_comp.startswith("http"):
            img_data = descargar_imagen_drive(url_comp)
            if img_data:
                try:
                    img = Image.open(img_data)
                    if img.mode in ("RGBA", "P"):
                        img = img.convert("RGB")
                    pdf.ln(4)
                    pdf.set_font("helvetica", "B", 10)
                    pdf.set_text_color(0, 32, 96)
                    pdf.cell(0, 7, f"COMPROBANTE DE PAGO - {id_full}", ln=True, align="C")
                    pdf.set_text_color(0, 0, 0)
                    pdf.ln(2)

                    y_actual = pdf.get_y()
                    alto_disponible = max(60, 275 - y_actual)
                    ancho_max = 180
                    w_img, h_img = img.size
                    ratio = h_img / w_img
                    alto_render = ancho_max * ratio
                    if alto_render > alto_disponible:
                        alto_render = alto_disponible
                        ancho_max = alto_render / ratio
                    x_pos = (210 - ancho_max) / 2

                    tmp_img = tempfile.NamedTemporaryFile(delete=False, suffix=".jpg")
                    img.save(tmp_img.name, format="JPEG", quality=60)
                    pdf.image(tmp_img.name, x=x_pos, y=y_actual, w=ancho_max, h=alto_render)
                    os.unlink(tmp_img.name)
                except Exception as e:
                    logger.error(f"Error adjuntando comprobante en consolidado: {e}")
                    pdf.ln(4)
                    pdf.set_font("helvetica", "I", 9)
                    pdf.cell(0, 7, "No se pudo incrustar la imagen del comprobante (ver link arriba).", ln=True)

    tmp_pdf = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
    pdf.output(tmp_pdf.name)
    return tmp_pdf.name

def _parsear_fecha_corta(valor) -> datetime.date | None:
    if isinstance(valor, datetime.datetime):
        return valor.date()
    if isinstance(valor, datetime.date):
        return valor
    txt = str(valor or "")
    matches = re.findall(r"\d{2}/\d{2}/\d{4}", txt)
    for m in matches:
        try:
            return datetime.datetime.strptime(m, "%d/%m/%Y").date()
        except ValueError:
            pass
    return None

def _bloque_consolidado_ui(
    df_filtrado: pd.DataFrame,
    df_asist: pd.DataFrame,
    rango_txt: str,
    prefijo_key: str,
    df_total: pd.DataFrame = None,
):
    base_filtrados = df_filtrado if df_filtrado is not None else pd.DataFrame()

    key_hist = f"hist_cons_{prefijo_key}"
    if key_hist not in str_lit.session_state:
        str_lit.session_state[key_hist] = pd.DataFrame()

    if not base_filtrados.empty:
        hist_prev = str_lit.session_state[key_hist]
        if hist_prev.empty:
            str_lit.session_state[key_hist] = base_filtrados.copy()
        else:
            combinado = pd.concat([hist_prev, base_filtrados], ignore_index=True)
            if COL_ID_SERV in combinado.columns:
                combinado = combinado.drop_duplicates(subset=[COL_ID_SERV], keep="last")
            else:
                combinado = combinado.drop_duplicates()
            str_lit.session_state[key_hist] = combinado

    if df_total is not None and not df_total.empty:
        base_amplia = df_total.copy()
    elif not str_lit.session_state[key_hist].empty:
        base_amplia = str_lit.session_state[key_hist].copy()
    else:
        base_amplia = base_filtrados.copy()

    if base_filtrados.empty and base_amplia.empty:
        return

    def _uid_fila(r: pd.Series, pos: int) -> str:
        id_v = str(r.get(COL_ID_SERV, "")).strip()
        fec_v = str(r.get(COL_FECHA, "")).strip()
        ev_v = str(r.get(COL_TIPO_EV, "")).strip()
        dep_v = str(r.get(COL_DEP, "")).strip()
        return f"{id_v}__{fec_v}__{ev_v}__{dep_v}__{pos}"

    with str_lit.expander("🖨️ Generar Reporte Consolidado (PDF o Excel)"):
        df_todo_ord = _ordenar_df_por_fecha_asc(base_amplia, COL_FECHA).reset_index(drop=True)

        mapa_todos = {}
        for pos, r in df_todo_ord.iterrows():
            id_val = str(r.get(COL_ID_SERV, "")).strip()
            fec_val = str(r.get(COL_FECHA, "")).strip()
            ev_val = str(r.get(COL_TIPO_EV, "")).strip()
            ubi_val = str(r.get(COL_UBI, "")).strip()
            dep_val = str(r.get(COL_DEP, "")).strip()
            detalle_ev = f"{ev_val} - {ubi_val}".strip(" -")
            texto_item = f"{fec_val} | {id_val} | {detalle_ev} ({dep_val})"
            uid = _uid_fila(r, pos)
            clave_chk = f"chk_anexo_{prefijo_key}_{uid}"
            mapa_todos[uid] = {
                "clave_chk": clave_chk,
                "texto": texto_item,
                "fila": r,
            }

        key_reset_lista = f"reset_claves_{prefijo_key}"
        claves_a_resetear = str_lit.session_state.pop(key_reset_lista, None)
        if claves_a_resetear:
            for c_reset in claves_a_resetear:
                str_lit.session_state[c_reset] = False

        fechas_validas = [
            d for d in (_parsear_fecha_corta(v) for v in df_todo_ord.get(COL_FECHA, []))
            if d is not None
        ]
        min_f = min(fechas_validas) if fechas_validas else datetime.date.today()
        max_f = max(fechas_validas) if fechas_validas else datetime.date.today()
        limite_min = min(min_f - datetime.timedelta(days=60), datetime.date(2024, 1, 1))
        limite_max = max(max_f + datetime.timedelta(days=60), datetime.date.today() + datetime.timedelta(days=30))

        key_fecha_activa = f"fecha_cons_activa_{prefijo_key}"
        if key_fecha_activa not in str_lit.session_state:
            str_lit.session_state[key_fecha_activa] = False

        str_lit.markdown("**1. Elegí un día puntual o un rango de fechas:**")
        c_f1, c_f2 = str_lit.columns(2)
        with c_f1:
            f_desde = str_lit.date_input(
                "Desde",
                value=min_f,
                min_value=limite_min,
                max_value=limite_max,
                key=f"f_desde_cons_{prefijo_key}",
            )
        with c_f2:
            f_hasta = str_lit.date_input(
                "Hasta",
                value=min_f,
                min_value=limite_min,
                max_value=limite_max,
                key=f"f_hasta_cons_{prefijo_key}",
            )

        if f_desde > f_hasta:
            str_lit.warning("La fecha 'Desde' no puede ser mayor que 'Hasta'.")
            return

        if str_lit.button("🔍 Mostrar servicios de esta fecha / rango", key=f"btn_ver_fecha_{prefijo_key}"):
            str_lit.session_state[key_fecha_activa] = True

        key_last_rango = f"last_rango_cons_{prefijo_key}"
        rango_actual = (f_desde, f_hasta)
        if str_lit.session_state.get(key_last_rango) != rango_actual:
            str_lit.session_state[key_last_rango] = rango_actual
            if f"init_rango_{prefijo_key}" in str_lit.session_state:
                str_lit.session_state[key_fecha_activa] = True
            else:
                str_lit.session_state[f"init_rango_{prefijo_key}"] = True

        mostrar_servicios = bool(str_lit.session_state.get(key_fecha_activa, False))

        if mostrar_servicios:
            filas_visibles = []
            for pos, r in df_todo_ord.iterrows():
                d_fila = _parsear_fecha_corta(r.get(COL_FECHA, ""))
                if d_fila is not None and f_desde <= d_fila <= f_hasta:
                    uid = _uid_fila(r, pos)
                    filas_visibles.append((uid, mapa_todos[uid]["texto"]))

            titulo_cons = (
                f"Fecha {f_desde.strftime('%d/%m/%Y')}"
                if f_desde == f_hasta
                else f"Rango {f_desde.strftime('%d/%m/%Y')} al {f_hasta.strftime('%d/%m/%Y')}"
            )

            str_lit.markdown(f"**2. Servicios encontrados ({titulo_cons}):**")

            if not filas_visibles:
                str_lit.info("No hay servicios cargados para esa fecha o rango.")
            else:
                b1, b2 = str_lit.columns(2)
                with b1:
                    if str_lit.button("☑️ Marcar todos de este tramo", key=f"btn_marcar_tramo_{prefijo_key}"):
                        for uid, _ in filas_visibles:
                            str_lit.session_state[mapa_todos[uid]["clave_chk"]] = True
                        str_lit.rerun()
                with b2:
                    if str_lit.button("⬜ Desmarcar este tramo", key=f"btn_desmarcar_tramo_{prefijo_key}"):
                        str_lit.session_state[key_reset_lista] = [
                            mapa_todos[uid]["clave_chk"] for uid, _ in filas_visibles
                        ]
                        str_lit.rerun()

                for uid, texto_item in filas_visibles:
                    clave_chk = mapa_todos[uid]["clave_chk"]
                    if clave_chk not in str_lit.session_state:
                        str_lit.session_state[clave_chk] = False
                    str_lit.checkbox(texto_item, key=clave_chk)

        uids_anexados = [
            uid for uid, info in mapa_todos.items()
            if bool(str_lit.session_state.get(info["clave_chk"], False))
        ]

        if uids_anexados:
            str_lit.markdown("---")
            c_res1, c_res2 = str_lit.columns([3, 1])
            with c_res1:
                str_lit.markdown(f"**📌 Servicios anexados para el informe ({len(uids_anexados)}):**")
            with c_res2:
                if str_lit.button("🗑️ Limpiar selección", key=f"btn_limpiar_todo_{prefijo_key}"):
                    str_lit.session_state[key_reset_lista] = [
                        info["clave_chk"] for info in mapa_todos.values()
                    ]
                    str_lit.rerun()

            filas_sel = []
            for uid in uids_anexados:
                info = mapa_todos[uid]
                str_lit.caption(f"• {info['texto']}")
                filas_sel.append(info["fila"])
            df_para_pdf = pd.DataFrame(filas_sel).reset_index(drop=True)
            titulo_final = f"Selección anexada ({len(df_para_pdf)} servicios)"
        else:
            df_para_pdf = pd.DataFrame()
            titulo_final = rango_txt

        if not df_para_pdf.empty:
            c_opt1, c_opt2 = str_lit.columns(2)
            with c_opt1:
                incluir_comp = str_lit.checkbox("Incluir comprobante de pago", value=True, key=f"chk_comp_{prefijo_key}")
            with c_opt2:
                incluir_asist = str_lit.checkbox("Incluir planillas de asistencia", value=True, key=f"chk_asist_{prefijo_key}")

            col_dl1, col_dl2 = str_lit.columns(2)
            with col_dl1:
                if str_lit.button("📄 Armar PDF Consolidado", key=f"btn_armar_{prefijo_key}"):
                    reg_usuario_actual = str(str_lit.session_state.get("regional", "") or "").strip()
                    with str_lit.spinner("Armando PDF consolidado..."):
                        ruta_pdf = generar_pdf_consolidado(
                            df_para_pdf,
                            df_asist=df_asist,
                            incluir_comprobantes=incluir_comp,
                            incluir_asistencias=incluir_asist,
                            titulo_filtro=titulo_final,
                            regional_usuario=reg_usuario_actual,
                        )
                        with open(ruta_pdf, "rb") as f:
                            bytes_pdf = f.read()
                        os.unlink(ruta_pdf)

                        nombre_cons = f"Consolidado_Servicios_{datetime.date.today().strftime('%Y%m%d')}.pdf"
                        str_lit.download_button(
                            label=f"⬇️ Descargar {nombre_cons}",
                            data=bytes_pdf,
                            file_name=nombre_cons,
                            mime="application/pdf",
                            key=f"dl_pdf_{prefijo_key}",
                        )
            with col_dl2:
                try:
                    excel_bytes = generar_excel_consolidado(df_para_pdf)
                    nombre_xlsx = f"Rendicion_Adicionales_{datetime.date.today().strftime('%Y%m%d')}.xlsx"
                    str_lit.download_button(
                        label=f"📊 Descargar Excel ({nombre_xlsx})",
                        data=excel_bytes,
                        file_name=nombre_xlsx,
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        key=f"dl_xlsx_{prefijo_key}",
                    )
                except Exception as e:
                    str_lit.caption(f"Excel no disponible: {e}")

def generar_reporte_html(df_asistentes, id_servicio, tipo_evento, fecha_evento, horario_evento, ubicacion_evento, regional_evento=""):
    url_qr = f"{URL_APPS_SCRIPT}?action=liquidar_qr&id_servicio={requests.utils.quote(str(id_servicio))}"
    qr_img = qrcode.make(url_qr)
    buf_qr = BytesIO()
    qr_img.save(buf_qr, format="PNG")
    qr_b64 = base64.b64encode(buf_qr.getvalue()).decode("utf-8")

    html = "<html><head><meta charset='utf-8'>"
    html += "<style>"
    html += "body { font-family: Arial, sans-serif; padding: 20px; background: #f4f7f9; }"
    html += ".card { background: white; padding: 20px; border-radius: 10px; box-shadow: 0 2px 8px rgba(0,0,0,0.1); max-width: 800px; margin: auto; }"
    html += ".header { display: flex; justify-content: space-between; align-items: center; text-align: left; border-bottom: 3px solid #002060; padding-bottom: 10px; margin-bottom: 20px; }"
    html += ".header h1 { color: #002060; font-size: 18px; margin: 0; }"
    html += ".header h2 { color: #b71c1c; font-size: 14px; margin: 5px 0; }"
    html += ".info { background: #f8f9fa; padding: 15px; border-radius: 6px; margin-bottom: 20px; border-left: 4px solid #002060; font-size: 14px; }"
    html += ".seccion-box { border: 1px solid #cbd5e1; border-radius: 8px; padding: 15px; margin-bottom: 20px; background: #ffffff; }"
    html += ".seccion-titulo { color: white; padding: 8px 12px; border-radius: 5px; font-weight: bold; margin-bottom: 10px; font-size: 14px; letter-spacing: 0.5px; }"
    html += ".bg-triple { background: #4a148c; }"
    html += ".bg-doble { background: #003366; }"
    html += ".bg-simple { background: #1e7e34; }"
    html += "table { width: 100%; border-collapse: collapse; }"
    html += "th { background: #002060; color: white; padding: 10px; text-align: left; font-size: 13px; }"
    html += "td { padding: 10px; border-bottom: 1px solid #e2e8f0; font-size: 13px; vertical-align: middle; }"
    html += ".dni { font-family: monospace; font-weight: bold; font-size: 14px; background: #e9ecef; padding: 4px 8px; border-radius: 4px; user-select: all; color: #000; }"
    html += ".firma { max-width: 150px; max-height: 70px; }"
    html += "@media print { body { background: white; padding: 0; } .card { box-shadow: none; } button { display: none; } }"
    html += "</style></head><body>"

    reg_subtitulo = str(regional_evento).upper() if regional_evento else "POLICÍA DE LA PROVINCIA DE LA RIOJA"
    html += "<div class='card'>"
    html += "<div style='text-align: right;'><button onclick='window.print()' style='padding: 8px 16px; background: #002060; color: white; border: none; border-radius: 5px; cursor: pointer; font-weight: bold;'>🖨️ Imprimir / Guardar PDF</button></div>"
    html += "<div class='header'>"
    html += "<div>"
    html += "<h1>POLICÍA DE LA PROVINCIA DE LA RIOJA</h1>"
    html += f"<h2>{reg_subtitulo}</h2>"
    html += "<p>Planilla de Asistencia - Servicio Adicional</p>"
    html += "</div>"
    html += f"<div style='text-align:center;'><img src='data:image/png;base64,{qr_b64}' style='width:105px; height:105px; border:1px solid #cbd5e1; border-radius:6px; padding:3px;' alt='QR Liquidación'><div style='font-size:10px; color:#555; margin-top:2px;'>Escanear para liquidar</div></div>"
    html += "</div>"

    html += "<div class='info'>"
    html += f"<b>Evento:</b> {tipo_evento} &nbsp; | &nbsp; <b>Fecha:</b> {fecha_evento} &nbsp; | &nbsp; <b>Horario:</b> {horario_evento}<br>"
    html += f"<b>Ubicación:</b> {ubicacion_evento} &nbsp; | &nbsp; <b>ID Servicio:</b> {id_servicio}"
    html += "</div>"

    if df_asistentes.empty or 'Puesto Asignado' not in df_asistentes.columns:
        html += "<div style='text-align: center; padding: 40px; border: 2px dashed #ccc; border-radius: 8px; margin-top: 20px;'>"
        html += "<h3 style='color: #666;'>No hay asistentes cargados en esta planilla todavía.</h3>"
        html += "</div></div></body></html>"
        return html

    df_triples = df_asistentes[df_asistentes['Puesto Asignado'].astype(str).str.contains("Triple", case=False, na=False)]
    df_dobles = df_asistentes[df_asistentes['Puesto Asignado'].astype(str).str.contains("Doble", case=False, na=False)]
    df_simples = df_asistentes[df_asistentes['Puesto Asignado'].astype(str).str.contains("Simple", case=False, na=False)]
    df_otros = df_asistentes[
        ~df_asistentes['Puesto Asignado'].astype(str).str.contains("Triple", case=False, na=False) &
        ~df_asistentes['Puesto Asignado'].astype(str).str.contains("Doble", case=False, na=False) &
        ~df_asistentes['Puesto Asignado'].astype(str).str.contains("Simple", case=False, na=False)
    ]

    def armar_tabla(df_seccion):
        tabla = "<table><tr><th>Puesto</th><th>DNI</th><th>Jerarquía</th><th>Nombre y Apellido</th><th>Firma</th></tr>"
        for _, row in df_seccion.iterrows():
            tabla += "<tr>"
            tabla += f"<td>{row.get('Puesto Asignado', '')}</td>"
            tabla += f"<td><span class='dni'>{row.get('DNI', '')}</span></td>"
            tabla += f"<td>{row.get('Jerarquía', '')}</td>"
            tabla += f"<td>{row.get('Nombre y Apellido', '')}</td>"
            firma_val = str(row.get("Enlace Firma", ""))
            if firma_val.startswith("data:image"): tabla += f"<td><img src='{firma_val}' class='firma' alt='Firma'></td>"
            elif firma_val.startswith("http"): tabla += f"<td><a href='{firma_val}' target='_blank'>Ver Firma</a></td>"
            else: tabla += "<td>(Sin firma)</td>"
            tabla += "</tr>"
        return tabla + "</table>"

    if not df_triples.empty:
        html += f"<div class='seccion-box'><div class='seccion-titulo bg-triple'>TURNO TRIPLE (12h)</div>{armar_tabla(df_triples)}</div>"
    if not df_dobles.empty:
        html += f"<div class='seccion-box'><div class='seccion-titulo bg-doble'>TURNO DOBLE (8h)</div>{armar_tabla(df_dobles)}</div>"
    if not df_simples.empty:
        html += f"<div class='seccion-box'><div class='seccion-titulo bg-simple'>TURNO SIMPLE (4h)</div>{armar_tabla(df_simples)}</div>"
    if not df_otros.empty:
        html += f"<div class='seccion-box'><div class='seccion-titulo' style='background: #555;'>OTROS PUESTOS</div>{armar_tabla(df_otros)}</div>"

    html += "</div></body></html>"
    return html

def _render_modulos(max_modulos: int, counter: int, dia_num: int = 1):
    labels_base = ["Simple (4h)", "Doble (8h)", "Triple (12h)"]
    labels_ordenados = labels_base[:max_modulos][::-1]
    jefes_dict, subs_dict = {}, {}
    if dia_num > 1: str_lit.markdown(f"##### Cantidades para el Día {dia_num}")
    for label in labels_ordenados:
        str_lit.markdown(f"**Turno {label}**")
        c1, c2 = str_lit.columns(2)
        with c1: j = str_lit.number_input(f"Jefes ({label}) - Día {dia_num}", 0, step=1, key=f"j_{label}_{counter}_{dia_num}")
        with c2: s = str_lit.number_input(f"Subalternos ({label}) - Día {dia_num}", 0, step=1, key=f"s_{label}_{counter}_{dia_num}")
        if "Simple" in label: jefes_dict[0] = int(j); subs_dict[0] = int(s)
        elif "Doble" in label: jefes_dict[1] = int(j); subs_dict[1] = int(s)
        elif "Triple" in label: jefes_dict[2] = int(j); subs_dict[2] = int(s)
    return [jefes_dict.get(i, 0) for i in range(3)], [subs_dict.get(i, 0) for i in range(3)]

# --- VISTA DE COLABORADOR ---
def vista_colaborador():
    nombre_efectivo = str_lit.session_state.get("nombre_apellido", "Personal Policial")
    regional_usuario = str(str_lit.session_state.get("regional", "")).strip()
    dep_usuario = str(str_lit.session_state.get("dependencia", "")).strip()
    saludo = obtener_saludo(nombre_efectivo)
    tarifas = cargar_parametros_tarifas()
    
    str_lit.sidebar.markdown(f"👤 **{nombre_efectivo}**")
    str_lit.sidebar.caption(f"📍 {regional_usuario} | {dep_usuario}")
    boton_refrescar()
    if str_lit.sidebar.button("🚪 Cerrar Sesión"): cerrar_sesion_completa()

    str_lit.markdown(f"### {saludo}")
    seccion_col = str_lit.radio(
        "Navegación",
        ["🟢 Nuevo", "📲 Enlaces", "⏳ Escaneos", "📜 Historial"],
        horizontal=True,
        label_visibility="collapsed",
        key="nav_col",
    )
    counter = str_lit.session_state.form_counter

    df_all_serv = cargar_servicios_df()
    df_asist = cargar_asistencia_digital_df()
    if not df_all_serv.empty:
        df_propio = df_all_serv.copy()
        if COL_REGIONAL in df_propio.columns and regional_usuario:
            df_propio = df_propio[df_propio[COL_REGIONAL].astype(str).str.strip() == regional_usuario]
        if COL_DEP in df_propio.columns and dep_usuario.lower() not in ("", "regional", "todas"):
            df_propio = df_propio[df_propio[COL_DEP].astype(str).str.strip() == dep_usuario]
    else:
        df_propio = pd.DataFrame()

    if seccion_col == "🟢 Nuevo":
        str_lit.subheader("Solicitud de Servicio Adicional")
        str_lit.info(
            f"**Regional:** {regional_usuario} | **Dependencia:** {dep_usuario}  \n"
            f"Tarifas vigentes: Jefe **${tarifas['precio_jefe']:,.0f}** | Subalterno **${tarifas['precio_sub']:,.0f}** (por módulo de 4h)"
        )
        
        if dep_usuario.lower() in ("", "regional", "todas"):
            dep_a_cargar = str_lit.text_input("Dependencia del Servicio", key=f"dep_manual_{counter}")
        else:
            dep_a_cargar = dep_usuario

        if f"fecha_elegida_{counter}" not in str_lit.session_state: str_lit.session_state[f"fecha_elegida_{counter}"] = False
        with str_lit.form(f"form_fecha_{counter}"):
            tipo_cant_dias = str_lit.radio("Modalidad de días:", ["1 Día único", "2 Días específicos"], horizontal=True, key=f"tipo_dias_{counter}")
            if tipo_cant_dias == "1 Día único":
                fec_inicio = str_lit.date_input("Fecha del Evento", value=datetime.date.today(), key=f"fec_ini_{counter}")
                fec_fin = fec_inicio
            else:
                col_f1, col_f2 = str_lit.columns(2)
                with col_f1: fec_inicio = str_lit.date_input("Fecha Día 1", value=datetime.date.today(), key=f"fec_ini_{counter}")
                with col_f2: fec_fin = str_lit.date_input("Fecha Día 2", value=datetime.date.today(), key=f"fec_fin_{counter}")
            btn_confirmar_fecha = str_lit.form_submit_button("Confirmar Fechas y Continuar")
        if btn_confirmar_fecha: str_lit.session_state[f"fecha_elegida_{counter}"] = True

        if str_lit.session_state.get(f"fecha_elegida_{counter}", False):
            cant_dias = 1 if (tipo_cant_dias == "1 Día único" or fec_inicio == fec_fin) else 2
            
            if cant_dias == 2:
                col_te1, col_te2 = str_lit.columns(2)
                with col_te1: tipo_evento_d1 = str_lit.text_input("Tipo de evento (Día 1)", key=f"tipo_d1_{counter}")
                with col_te2: tipo_evento_d2 = str_lit.text_input("Tipo de evento (Día 2)", key=f"tipo_d2_{counter}")
                tipo_evento = tipo_evento_d1 if tipo_evento_d1.strip() and tipo_evento_d2.strip() else ""
            else:
                tipo_evento = str_lit.text_input("Tipo de evento", key=f"tipo_{counter}")
                tipo_evento_d1 = tipo_evento_d2 = tipo_evento

            if tipo_evento.strip():
                df_orgs = cargar_organizadores_df()
                dni_organizador = str_lit.text_input("DNI Organizador", key=f"dni_org_{counter}")
                
                if dni_organizador.strip() and not df_orgs.empty:
                    match = df_orgs[df_orgs["dni"].astype(str).str.strip() == dni_organizador.strip()]
                    if not match.empty:
                        if str_lit.session_state.get(f"org_nombre_auto_{counter}", "") != str(match.iloc[0].get("nombre", "")):
                            str_lit.session_state[f"org_nombre_auto_{counter}"] = str(match.iloc[0].get("nombre", ""))
                            str_lit.session_state[f"org_cuil_auto_{counter}"] = str(match.iloc[0].get("cuil", ""))
                            str_lit.session_state[f"org_reconocido_{counter}"] = True
                            str_lit.rerun()

                if str_lit.session_state.get(f"org_reconocido_{counter}", False):
                    str_lit.info(f"Organizador reconocido: {str_lit.session_state.get(f'org_nombre_auto_{counter}', '')} | CUIL: {str_lit.session_state.get(f'org_cuil_auto_{counter}', '')}")

                nombre_default = str_lit.session_state.get(f"org_nombre_auto_{counter}", "")
                cuil_default_org = str_lit.session_state.get(f"org_cuil_auto_{counter}", "")
                nombre_organizador = str_lit.text_input("Nombre Organizador", value=nombre_default, key=f"nom_org_{counter}")
                
                if nombre_organizador.strip() and dni_organizador.strip():
                    es_mismo_pagador = str_lit.checkbox("El organizador es la misma persona que paga", value=True, key=f"mismo_pag_{counter}")
                    if es_mismo_pagador:
                        pagado_por = f"{nombre_organizador} (DNI: {dni_organizador})"
                        cuil_pagado_por = str_lit.text_input("CUIL / CUIT del Organizador", value=cuil_default_org, key=f"cuil_org_{counter}")
                        dni_pagador, nombre_pagador = dni_organizador, nombre_organizador
                    else:
                        df_pags = cargar_pagadores_df()
                        dni_pagador = str_lit.text_input("DNI del Pagador", key=f"dni_pag_{counter}")
                        
                        if dni_pagador.strip() and not df_pags.empty:
                            match_pag = df_pags[df_pags["dni"].astype(str).str.strip() == dni_pagador.strip()]
                            if not match_pag.empty:
                                if str_lit.session_state.get(f"pag_nombre_auto_{counter}", "") != str(match_pag.iloc[0].get("nombre", "")):
                                    str_lit.session_state[f"pag_nombre_auto_{counter}"] = str(match_pag.iloc[0].get("nombre", ""))
                                    str_lit.session_state[f"pag_cuil_auto_{counter}"] = str(match_pag.iloc[0].get("cuil", ""))
                                    str_lit.session_state[f"pag_reconocido_{counter}"] = True
                                    str_lit.rerun()
                        
                        if str_lit.session_state.get(f"pag_reconocido_{counter}", False):
                            str_lit.info(f"Pagador reconocido: {str_lit.session_state.get(f'pag_nombre_auto_{counter}', '')} | CUIL: {str_lit.session_state.get(f'pag_cuil_auto_{counter}', '')}")
                        
                        nombre_pag_default = str_lit.session_state.get(f"pag_nombre_auto_{counter}", "")
                        cuil_pag_default = str_lit.session_state.get(f"pag_cuil_auto_{counter}", "")
                        col_pag1, col_pag2 = str_lit.columns(2)
                        with col_pag1: nombre_pagador = str_lit.text_input("Nombre del Pagador", value=nombre_pag_default, key=f"nom_pag_{counter}")
                        with col_pag2: cuil_pagado_por = str_lit.text_input("CUIL / CUIT a Facturar", value=cuil_pag_default, key=f"cuil_pag_{counter}")
                        pagado_por = f"{nombre_pagador} (DNI: {dni_pagador})"
                else:
                    pagado_por = ""; cuil_pagado_por = ""

                if pagado_por.strip() and cuil_pagado_por.strip():
                    df_predios = cargar_predios_df()
                    km_sugerido_predio = 0.0
                    predios_dep = pd.DataFrame()
                    if not df_predios.empty and "predio" in df_predios.columns:
                        predios_dep = df_predios[
                            df_predios.get("dependencia", pd.Series("", index=df_predios.index))
                            .astype(str).str.strip().str.lower() == str(dep_a_cargar).strip().lower()
                        ]

                    if not predios_dep.empty:
                        lista_p = ["✍️ Ingresar otro predio / ubicación..."] + [
                            f"{r.get('predio', '')} ({_parsear_monto(r.get('km_ida_vuelta', 0), 0):.1f} km ida y vuelta)"
                            for _, r in predios_dep.iterrows()
                        ]
                        sel_predio = str_lit.selectbox("Predio frecuente (autocompleta km ida y vuelta)", options=lista_p, key=f"sel_pred_{counter}")
                        if sel_predio != "✍️ Ingresar otro predio / ubicación...":
                            idx_p = lista_p.index(sel_predio) - 1
                            fila_p = predios_dep.iloc[idx_p]
                            ubicacion_predio = str(fila_p.get("predio", "")).strip()
                            km_sugerido_predio = _parsear_monto(fila_p.get("km_ida_vuelta", 0), 0.0)
                        else:
                            ubicacion_predio = str_lit.text_input("Ubicación / Predio", key=f"ubi_{counter}")
                    else:
                        ubicacion_predio = str_lit.text_input("Ubicación / Predio", key=f"ubi_{counter}")

                    if ubicacion_predio.strip():
                        if cant_dias == 2:
                            str_lit.markdown("---")
                            str_lit.markdown(f"### 📅 Jornada 1 — {fec_inicio.strftime('%d/%m/%Y')} ({tipo_evento_d1})")
                            col_h1_d1, col_h2_d1 = str_lit.columns(2)
                            with col_h1_d1: hora_ini_d1 = str_lit.time_input("Hora Inicio (Día 1)", value=datetime.time(15, 0), key=f"h_ini_d1_{counter}")
                            with col_h2_d1: hora_fin_d1 = str_lit.time_input("Hora Fin (Día 1)", value=datetime.time(19, 0), key=f"h_fin_d1_{counter}")
                            _, max_mod_d1 = calcular_monto_y_modulos(hora_ini_d1, hora_fin_d1)
                            jefes_d1, subs_d1 = _render_modulos(max_mod_d1, counter, dia_num=1)
                            res_comb_d1 = _render_asignacion_recursos(f"{counter}_d1", km_sugerido=km_sugerido_predio, precio_combustible_default=tarifas["precio_combustible"])

                            str_lit.markdown("---")
                            str_lit.markdown(f"### 📅 Jornada 2 — {fec_fin.strftime('%d/%m/%Y')} ({tipo_evento_d2})")
                            col_h1_d2, col_h2_d2 = str_lit.columns(2)
                            with col_h1_d2: hora_ini_d2 = str_lit.time_input("Hora Inicio (Día 2)", value=datetime.time(15, 0), key=f"h_ini_d2_{counter}")
                            with col_h2_d2: hora_fin_d2 = str_lit.time_input("Hora Fin (Día 2)", value=datetime.time(19, 0), key=f"h_fin_d2_{counter}")
                            _, max_mod_d2 = calcular_monto_y_modulos(hora_ini_d2, hora_fin_d2)
                            jefes_d2, subs_d2 = _render_modulos(max_mod_d2, counter, dia_num=2)
                            res_comb_d2 = _render_asignacion_recursos(f"{counter}_d2", km_sugerido=km_sugerido_predio, precio_combustible_default=tarifas["precio_combustible"])

                            monto_adic_d1 = calcular_monto_total(jefes_d1, subs_d1, tarifas["precio_jefe"], tarifas["precio_sub"])
                            monto_adic_d2 = calcular_monto_total(jefes_d2, subs_d2, tarifas["precio_jefe"], tarifas["precio_sub"])
                            monto_comb_d1 = res_comb_d1["monto_combustible"]
                            monto_comb_d2 = res_comb_d2["monto_combustible"]
                            sub_tot_d1 = monto_adic_d1 + monto_comb_d1
                            sub_tot_d2 = monto_adic_d2 + monto_comb_d2

                            total_jefes = sum(jefes_d1) + sum(jefes_d2)
                            total_subalternos = sum(subs_d1) + sum(subs_d2)
                            monto_adicionales = monto_adic_d1 + monto_adic_d2
                            monto_combustible = monto_comb_d1 + monto_comb_d2
                            monto_total = sub_tot_d1 + sub_tot_d2
                            total_moviles = res_comb_d1["cant_moviles"] + res_comb_d2["cant_moviles"]
                            total_km = res_comb_d1["km_recorridos"] + res_comb_d2["km_recorridos"]
                            total_litros = res_comb_d1["litros_totales"] + res_comb_d2["litros_totales"]

                            horario_d1_str = f"{hora_ini_d1.strftime('%H:%M')} a {hora_fin_d1.strftime('%H:%M')}"
                            horario_d2_str = f"{hora_ini_d2.strftime('%H:%M')} a {hora_fin_d2.strftime('%H:%M')}"

                            html_monto = f"""
                                <div class="monto-box">
                                    <div style="font-size: 0.72rem; color: #64748b; font-weight: 600; margin-bottom: 6px;">RESUMEN ECONÓMICO UNIFICADO (PAGO ÚNICO)</div>
                                    <div style="display: flex; justify-content: space-around; margin-bottom: 6px; border-bottom: 1px solid #e2e8f0; padding-bottom: 6px;">
                                        <div>
                                            <div style="font-size: 0.72rem; color: #64748b;">Día 1 ({fec_inicio.strftime('%d/%m')})</div>
                                            <div style="font-size: 0.95rem; font-weight: 700; color: #1e7e34;">${sub_tot_d1:,.2f}</div>
                                            <div style="font-size: 0.68rem; color: #64748b;">{sum(jefes_d1)}J + {sum(subs_d1)}S | {res_comb_d1['cant_moviles']} mov.</div>
                                        </div>
                                        <div>
                                            <div style="font-size: 0.72rem; color: #64748b;">Día 2 ({fec_fin.strftime('%d/%m')})</div>
                                            <div style="font-size: 0.95rem; font-weight: 700; color: #1e7e34;">${sub_tot_d2:,.2f}</div>
                                            <div style="font-size: 0.68rem; color: #64748b;">{sum(jefes_d2)}J + {sum(subs_d2)}S | {res_comb_d2['cant_moviles']} mov.</div>
                                        </div>
                                    </div>
                                    <div style="font-size: 0.85rem; color: #1e293b; font-weight: 600;">Subtotal Adicionales (2 días): ${monto_adicionales:,.2f}</div>
                                    <div style="font-size: 0.85rem; color: #002060; font-weight: 600;">⛽ Combustible Total ({total_litros:.2f} L): ${monto_combustible:,.2f}</div>
                                    <div style="font-size: 1.25rem; font-weight: 700; color: #14532d; margin-top: 4px;">TOTAL UNIFICADO: ${monto_total:,.2f}</div>
                                    <div style="font-size: 0.72rem; color: #64748b; margin-top: 3px;">Total Efectivos: {total_jefes} Jefes y {total_subalternos} Subalternos | Móviles: {total_moviles}</div>
                                </div>
                            """
                            detalle_preview = (
                                f"- <b>Día 1 ({fec_inicio.strftime('%d/%m/%Y')} · {horario_d1_str}):</b> {sum(jefes_d1)} Jefe(s), {sum(subs_d1)} Subalt., {res_comb_d1['cant_moviles']} Móvil(es) — <b>${sub_tot_d1:,.2f}</b><br>"
                                f"- <b>Día 2 ({fec_fin.strftime('%d/%m/%Y')} · {horario_d2_str}):</b> {sum(jefes_d2)} Jefe(s), {sum(subs_d2)} Subalt., {res_comb_d2['cant_moviles']} Móvil(es) — <b>${sub_tot_d2:,.2f}</b><br>"
                            )
                        else:
                            col_h1, col_h2 = str_lit.columns(2)
                            with col_h1: hora_inicio = str_lit.time_input("Hora Inicio", value=datetime.time(15, 0), key=f"h_ini_{counter}")
                            with col_h2: hora_fin = str_lit.time_input("Hora Fin", value=datetime.time(19, 0), key=f"h_fin_{counter}")
                            _, max_mod_d1 = calcular_monto_y_modulos(hora_inicio, hora_fin)
                            jefes_d1, subs_d1 = _render_modulos(max_mod_d1, counter, dia_num=1)
                            res_comb_d1 = _render_asignacion_recursos(counter, km_sugerido=km_sugerido_predio, precio_combustible_default=tarifas["precio_combustible"])

                            monto_adic_d1 = calcular_monto_total(jefes_d1, subs_d1, tarifas["precio_jefe"], tarifas["precio_sub"])
                            monto_comb_d1 = res_comb_d1["monto_combustible"]
                            total_jefes = sum(jefes_d1); total_subalternos = sum(subs_d1)
                            monto_adicionales = monto_adic_d1
                            monto_combustible = monto_comb_d1
                            monto_total = monto_adicionales + monto_combustible
                            total_moviles = res_comb_d1["cant_moviles"]
                            total_km = res_comb_d1["km_recorridos"]
                            total_litros = res_comb_d1["litros_totales"]
                            horario_d1_str = f"{hora_inicio.strftime('%H:%M')} a {hora_fin.strftime('%H:%M')}"

                            html_monto = f"""
                                <div class="monto-box">
                                    <div style="font-size: 0.72rem; color: #64748b; font-weight: 600;">TOTAL ESTIMADO</div>
                                    <div style="font-size: 0.85rem; color: #1e293b; font-weight: 600; margin-top: 4px;">Subtotal Adicionales: ${monto_adicionales:,.2f}</div>
                                    <div style="font-size: 0.85rem; color: #002060; font-weight: 600;">⛽ Combustible Móvil ({total_litros:.2f} L): ${monto_combustible:,.2f}</div>
                                    <div class="monto-total" style="margin-top: 4px;">TOTAL UNIFICADO: ${monto_total:,.2f}</div>
                                    <div style="font-size: 0.72rem; color: #64748b; margin-top: 3px;">Jefes: {total_jefes} | Subalternos: {total_subalternos} | Móviles: {total_moviles}</div>
                                </div>
                            """
                            detalle_preview = (
                                f"- <b>Fecha y Horario:</b> {fec_inicio.strftime('%d/%m/%Y')} ({horario_d1_str})<br>"
                                f"- <b>Recursos Humanos:</b> {total_jefes} Jefe(s) y {total_subalternos} Subalterno(s) — <b>${monto_adicionales:,.2f}</b><br>"
                                f"- <b>Recursos Logísticos:</b> {total_moviles} Móvil(es) · {total_km:.1f} km · {total_litros:.2f} L — <b>${monto_combustible:,.2f}</b><br>"
                            )

                        str_lit.markdown(html_monto, unsafe_allow_html=True)

                        str_lit.markdown(
                            f"""
                            <div class="preview-box">
                                <div style="font-weight: 700; color: #92400e; margin-bottom: 4px;">📋 Resumen previo al envío</div>
- <b>Evento:</b> {tipo_evento} | <b>Predio:</b> {ubicacion_predio}<br>
{detalle_preview}
- <b>Total a Facturar (Comprobante Único):</b> <b>${monto_total:,.2f}</b> ({pagado_por})
                            </div>
                            """,
                            unsafe_allow_html=True,
                        )

                        with str_lit.form(f"form_envio_{counter}"):
                            file_comp = str_lit.file_uploader("Comprobante de Pago Único (Obligatorio)", type=["png", "jpg", "jpeg", "pdf"], key=f"comp_{counter}")
                            file_hab = str_lit.file_uploader("Habilitación Municipal (Opcional)", type=["png", "jpg", "jpeg", "pdf"], key=f"hab_{counter}")
                            file_cont = str_lit.file_uploader("Contrato (Opcional)", type=["png", "jpg", "jpeg", "pdf"], key=f"cont_{counter}")
                            submitted = str_lit.form_submit_button("🚀 Enviar Solicitud Definitiva")

                        if submitted:
                            df_actual = cargar_servicios_df()
                            dup_id = existe_servicio_duplicado(
                                df_actual,
                                dep_a_cargar,
                                fec_inicio.strftime('%d/%m/%Y'),
                                horario_d1_str,
                                ubicacion_predio,
                            )

                            err_comb_d1 = res_comb_d1["cant_moviles"] > 0 and (res_comb_d1["km_recorridos"] <= 0 or res_comb_d1["precio_litro"] <= 0)
                            err_comb_d2 = cant_dias == 2 and res_comb_d2["cant_moviles"] > 0 and (res_comb_d2["km_recorridos"] <= 0 or res_comb_d2["precio_litro"] <= 0)

                            if not str(dep_a_cargar).strip(): str_lit.error("Debe indicar la Dependencia.")
                            elif dup_id:
                                str_lit.error(f"Ya existe un servicio activo ({dup_id}) cargado para {dep_a_cargar} el {fec_inicio.strftime('%d/%m/%Y')} en {ubicacion_predio} ({horario_d1_str}). Revisá el Historial antes de volver a enviarlo.")
                            elif (sum(jefes_d1) + sum(subs_d1)) == 0:
                                str_lit.error("Asigne al menos un efectivo para el Día 1.")
                            elif cant_dias == 2 and (sum(jefes_d2) + sum(subs_d2)) == 0:
                                str_lit.error("Asigne al menos un efectivo para el Día 2.")
                            elif err_comb_d1 or err_comb_d2:
                                str_lit.error("Complete la distancia total (ida y vuelta) en km y el valor por litro de Infinia Diesel para los móviles asignados.")
                            elif not file_comp: str_lit.error("Debe subir el Comprobante de Pago.")
                            elif not validar_cuil(cuil_pagado_por): str_lit.error("El CUIL / CUIT es inválido.")
                            else:
                                try:
                                    if df_orgs.empty or df_orgs[df_orgs["dni"].astype(str).str.strip() == dni_organizador.strip()].empty:
                                        abrir_hoja("Organizadores", ["dni", "nombre", "cuil"]).append_row([dni_organizador.strip(), nombre_organizador.strip(), cuil_default_org])
                                    if not es_mismo_pagador:
                                        if df_pags.empty or df_pags[df_pags["dni"].astype(str).str.strip() == dni_pagador.strip()].empty:
                                            abrir_hoja("Pagadores", ["dni", "nombre", "cuil"]).append_row([dni_pagador.strip(), nombre_pagador.strip(), cuil_pagado_por.strip()])
                                    if res_comb_d1["km_recorridos"] > 0:
                                        guardar_predio_frecuente(regional_usuario, dep_a_cargar, ubicacion_predio, res_comb_d1["km_recorridos"])
                                    str_lit.cache_data.clear()
                                except Exception as e: logger.error(f"Error memoria: {e}")

                                base_id = generar_id_corto(regional_usuario, dep_a_cargar, fec_inicio.strftime('%d/%m/%Y'), df_actual)
                                ext_c, type_c = _extension_y_tipo_envio(file_comp)
                                b64_c = preparar_archivo_base64(file_comp)
                                ext_h, type_h = _extension_y_tipo_envio(file_hab) if file_hab else ("", "")
                                b64_h = preparar_archivo_base64(file_hab) if file_hab else ""
                                ext_ct, type_ct = _extension_y_tipo_envio(file_cont) if file_cont else ("", "")
                                b64_ct = preparar_archivo_base64(file_cont) if file_cont else ""

                                def enviar_payload(id_para_enviar, fecha_para_enviar, tipo_para_enviar, horario_dia, max_mod_dia, jefes_dia, subs_dia, res_comb_dia, monto_adic_dia):
                                    t_jefes_dia = sum(jefes_dia)
                                    t_subs_dia = sum(subs_dia)
                                    m_comb_dia = res_comb_dia["monto_combustible"]
                                    m_tot_dia = monto_adic_dia + m_comb_dia
                                    payload = {
                                        "action": "crear_servicio",
                                        "id_servicio": id_para_enviar,
                                        "regional": str(regional_usuario),
                                        "dependencia": str(dep_a_cargar).strip(),
                                        "fecha_evento": fecha_para_enviar,
                                        "tipo_evento": tipo_para_enviar,
                                        "organizador": f"{nombre_organizador} (DNI: {dni_organizador})",
                                        "ubicacion": str(ubicacion_predio),
                                        "horario": horario_dia,
                                        "cant_jefes": int(t_jefes_dia),
                                        "cant_subalternos": int(t_subs_dia),
                                        "modulos": int(max_mod_dia),
                                        "cant_moviles": int(res_comb_dia["cant_moviles"]),
                                        "km_movil": float(res_comb_dia["km_recorridos"]),
                                        "precio_litro_combustible": float(res_comb_dia["precio_litro"]),
                                        "litros_combustible": float(round(res_comb_dia["litros_totales"], 2)),
                                        "monto_adicionales": float(monto_adic_dia),
                                        "monto_combustible": float(round(m_comb_dia, 2)),
                                        "monto_total": float(round(m_tot_dia, 2)),
                                        "jefes_simples": int(jefes_dia[0]),
                                        "subalternos_simples": int(subs_dia[0]),
                                        "jefes_dobles": int(jefes_dia[1]),
                                        "subalternos_dobles": int(subs_dia[1]),
                                        "jefes_triples": int(jefes_dia[2]),
                                        "subalternos_triples": int(subs_dia[2]),
                                        "pagado_por": str(pagado_por),
                                        "cuil_pagado_por": str(cuil_pagado_por),
                                        "estado_central": "🟡 Pendiente",
                                        "file_comp_base64": b64_c,
                                        "name_comp": f"{id_para_enviar}_comprobante.{ext_c}",
                                        "type_comp": type_c,
                                        "file_hab_base64": b64_h,
                                        "name_hab": f"{id_para_enviar}_habilitacion.{ext_h}" if file_hab else "",
                                        "type_hab": type_h,
                                        "file_cont_base64": b64_ct,
                                        "name_cont": f"{id_para_enviar}_contrato.{ext_ct}" if file_cont else "",
                                        "type_cont": type_ct,
                                    }
                                    return _post_apps_script(payload)

                                with str_lit.spinner("Procesando adjuntos y enviando solicitud..."):
                                    ids_creados = []
                                    if cant_dias == 2:
                                        id_d1 = f"{base_id}_D1"; id_d2 = f"{base_id}_D2"
                                        res1 = enviar_payload(id_d1, fec_inicio.strftime('%d/%m/%Y'), tipo_evento_d1, horario_d1_str, max_mod_d1, jefes_d1, subs_d1, res_comb_d1, monto_adic_d1)
                                        res2 = enviar_payload(id_d2, fec_fin.strftime('%d/%m/%Y'), tipo_evento_d2, horario_d2_str, max_mod_d2, jefes_d2, subs_d2, res_comb_d2, monto_adic_d2)
                                        if res1.get("status") == "success" and res2.get("status") == "success":
                                            str_lit.success(f"🎉 ¡Solicitudes enviadas! (IDs: {id_d1} y {id_d2} — Total Unificado: ${monto_total:,.2f})")
                                            ids_creados = [id_d1, id_d2]
                                        else:
                                            str_lit.error("Hubo un error al guardar uno de los días.")
                                    else:
                                        res = enviar_payload(base_id, fec_inicio.strftime('%d/%m/%Y'), tipo_evento, horario_d1_str, max_mod_d1, jefes_d1, subs_d1, res_comb_d1, monto_adic_d1)
                                        if res.get("status") == "success":
                                            str_lit.success(f"🎉 ¡Solicitud enviada! (ID: {base_id})")
                                            ids_creados = [base_id]
                                        else:
                                            str_lit.error(f"Error: {res.get('message')}")

                                    if ids_creados:
                                        registrar_auditoria(nombre_efectivo, "Carga de Servicio", f"IDs: {', '.join(ids_creados)}")
                                        if str_lit.button("➕ Cargar otro servicio"):
                                            str_lit.session_state[f"fecha_elegida_{counter}"] = False
                                            str_lit.session_state.form_counter += 1
                                            str_lit.cache_data.clear()
                                            str_lit.rerun()

    if seccion_col == "📲 Enlaces":
        str_lit.subheader("Enviar Enlace de Asistencia al Jefe a Cargo del Evento")
        if not df_propio.empty:
            col_c1, col_c2 = str_lit.columns(2)
            with col_c1:
                filtro_env_col = str_lit.radio("Estado enlace:", ["Todas", "🟡 Pendientes", "🟢 Enviadas"], horizontal=True, key="filtro_env_col")
            with col_c2:
                rango_env_col = str_lit.date_input("Filtrar por fecha (o rango):", value=[], key="rango_env_col")

            df_env_col = df_propio.copy()
            col_enlace_real = next((c for c in df_env_col.columns if "Enlace Asistencia" in str(c)), "Enlace Asistencia")
            if filtro_env_col == "🟡 Pendientes" and col_enlace_real in df_env_col.columns:
                df_env_col = df_env_col[df_env_col[col_enlace_real].astype(str).str.strip() == ""]
            elif filtro_env_col == "🟢 Enviadas" and col_enlace_real in df_env_col.columns:
                df_env_col = df_env_col[df_env_col[col_enlace_real].astype(str).str.strip() != ""]

            df_env_col = filtrar_por_rango_fecha(df_env_col, COL_FECHA, rango_env_col)
            str_lit.dataframe(df_env_col[[COL_ID_SERV, COL_DEP, COL_TIPO_EV, COL_FECHA, col_enlace_real]], use_container_width=True)

            opciones_env = [f"{r.get(COL_ID_SERV, '')} | {r.get(COL_TIPO_EV, 'Evento')} ({r.get(COL_FECHA, '')})" for _, r in df_env_col.iterrows()]
            if opciones_env:
                elegido_env = str_lit.selectbox("Seleccionar servicio para enviar enlace", options=opciones_env, key="sel_env_col")
                if elegido_env:
                    id_sel_env = elegido_env.split(" | ")[0]
                    row_data_env = df_propio[df_propio[COL_ID_SERV].astype(str) == id_sel_env].iloc[0]
                    link_formulario_limpio = f"{URL_APPS_SCRIPT}?id_servicio={id_sel_env}"
                    str_lit.markdown("---")
                    mensaje_wa = f"Hola, te envío el enlace para cargar la planilla de asistencia del servicio *{id_sel_env}* ({row_data_env.get(COL_TIPO_EV, '')}):\n\n{link_formulario_limpio}"
                    url_wa_directo = f"https://api.whatsapp.com/send?text={requests.utils.quote(mensaje_wa)}"
                    str_lit.markdown(f'<a href="{url_wa_directo}" target="_blank" style="text-decoration:none;"><button style="background-color: #25D366; color: white; border: none; padding: 12px 20px; font-size: 0.95rem; font-weight: bold; border-radius: 8px; cursor: pointer; width: 100%; margin-bottom: 10px;">📲 Enviar Formulario por WhatsApp al Jefe del Evento</button></a>', unsafe_allow_html=True)
                    with str_lit.expander("Ver enlace en texto"): str_lit.code(link_formulario_limpio, language="text")
                    if str_lit.button("✅ Marcar Enlace como Enviado", key="btn_marcar_env_col"):
                        try:
                            hoja_serv = abrir_hoja(HOJA_SERVICIOS)
                            cell = hoja_serv.find(str(id_sel_env))
                            if cell:
                                cabecera = hoja_serv.row_values(1)
                                col_index = next((idx + 1 for idx, val in enumerate(cabecera) if "Enlace Asistencia" in str(val)), -1)
                                if col_index != -1:
                                    hoja_serv.update_cell(cell.row, col_index, "🟢 Enviado")
                                    str_lit.success("¡Enlace marcado como enviado!")
                                    registrar_auditoria(nombre_efectivo, "Envío de Enlace (Colaborador)", f"ID: {id_sel_env}")
                                    str_lit.cache_data.clear(); str_lit.rerun()
                                else: str_lit.error("No se encontró la columna 'Enlace Asistencia'.")
                        except Exception as e: str_lit.error(f"Error: {e}")
        else:
            str_lit.info("No hay servicios registrados para esta dependencia.")

    elif seccion_col == "⏳ Escaneos":
        str_lit.subheader("Servicios Pendientes de Planilla de Asistencia")
        if not df_propio.empty:
            col_a1 = next((c for c in df_propio.columns if "asistencia día 1" in str(c).lower() or "asistencia 1" in str(c).lower()), None)
            col_a2 = next((c for c in df_propio.columns if "asistencia día 2" in str(c).lower() or "asistencia 2" in str(c).lower()), None)
            col_gen = next((c for c in df_propio.columns if "enlace asistencia" in str(c).lower()), None)
            col_est_asist = next((c for c in df_propio.columns if "estado asistencia" in str(c).lower()), None)

            ids_con_asist_digital = set()
            if not df_asist.empty and COL_ID_SERV in df_asist.columns:
                ids_con_asist_digital = set(df_asist[COL_ID_SERV].astype(str).str.strip().tolist())

            def esta_pendiente(r):
                id_r = str(r.get(COL_ID_SERV, "")).strip()
                if id_r in ids_con_asist_digital:
                    return False
                if col_est_asist and "cargada" in str(r.get(col_est_asist, "")).lower():
                    return False
                if not col_a1 and not col_gen:
                    return False
                fec = str(r.get(COL_FECHA, ""))
                a1_val = str(r.get(col_a1, r.get(col_gen, ""))).strip()
                a2_val = str(r.get(col_a2, "")).strip()
                return (a1_val == "" or a2_val == "") if " y " in fec else (a1_val == "")

            df_pend = df_propio[df_propio.apply(esta_pendiente, axis=1)]
            if df_pend.empty: str_lit.success("🎉 ¡Sin planillas pendientes!")
            else:
                for _, row in df_pend.iterrows():
                    id_serv = row.get(COL_ID_SERV) or row.iloc[0]
                    fec_ev = str(row.get(COL_FECHA) or '')
                    with str_lit.expander(f"📌 {id_serv} | Fecha: {fec_ev}"):
                        with str_lit.form(f"form_asist_1_{id_serv}"):
                            file_a1 = str_lit.file_uploader("Planilla Asistencia (Escaneada / Foto)", type=["png", "jpg", "jpeg", "pdf"], key=f"f1_{id_serv}")
                            sub_a1 = str_lit.form_submit_button("📤 Subir Archivo al Expediente")
                        if sub_a1 and file_a1:
                            ext_a, type_a = _extension_y_tipo_envio(file_a1)
                            payload = {
                                "action": "subir_asistencia",
                                "id_servicio": str(id_serv),
                                "dia_num": 1,
                                "file_asist_base64": preparar_archivo_base64(file_a1),
                                "name_asist": f"{id_serv}_asistencia.{ext_a}",
                                "type_asist": type_a,
                            }
                            with str_lit.spinner("Procesando y subiendo archivo..."):
                                res = _post_apps_script(payload)
                                if res.get("status") == "success":
                                    str_lit.success("✅ ¡Planilla cargada!")
                                    str_lit.cache_data.clear(); str_lit.rerun()
                                else: str_lit.error(f"Error: {res.get('message')}")
        else:
            str_lit.info("No hay servicios registrados.")

    elif seccion_col == "📜 Historial":
        str_lit.subheader("Historial General")
        if not df_propio.empty:
            rango_hist = str_lit.date_input("Filtrar historial por fecha (o rango):", value=[], key="rango_hist_col")
            df_hist_mostrar = filtrar_por_rango_fecha(df_propio, COL_FECHA, rango_hist)
            str_lit.dataframe(_agrupar_eventos_multidia_df(df_hist_mostrar), use_container_width=True)

            str_lit.markdown("### 📄 Expedientes y Planillas Individuales")
            df_hist_ord = _ordenar_df_por_fecha_asc(df_hist_mostrar, COL_FECHA).iloc[::-1]

            for _, row in df_hist_ord.iterrows():
                id_s = str(row.get(COL_ID_SERV, "")).strip()
                fec_s = str(row.get(COL_FECHA, "")).strip()
                ev_s = str(row.get(COL_TIPO_EV, "")).strip()
                est_c = str(row.get(COL_ESTADO_CENTRAL, "")).strip()

                with str_lit.expander(f"📌 {id_s} | {fec_s} | {ev_s} ({est_c})"):
                    c1, c2 = str_lit.columns(2)
                    with c1:
                        if str_lit.button("📄 Preparar Informe PDF (Unificado)", key=f"prep_pdf_hist_{id_s}"):
                            ruta_pdf = generar_pdf_servicio(row, df_todos=df_propio)
                            with open(ruta_pdf, "rb") as f:
                                bytes_pdf = f.read()
                            os.unlink(ruta_pdf)
                            id_base_dl = re.sub(r'_D\d+$', '', id_s)
                            str_lit.download_button(
                                label="⬇️ Descargar Informe PDF",
                                data=bytes_pdf,
                                file_name=f"Informe_{id_base_dl}.pdf",
                                mime="application/pdf",
                                key=f"dl_pdf_hist_{id_s}",
                            )
                    with c2:
                        df_asist_ev = pd.DataFrame()
                        if not df_asist.empty and COL_ID_SERV in df_asist.columns:
                            df_asist_ev = df_asist[df_asist[COL_ID_SERV].astype(str).str.strip() == id_s]

                        if not df_asist_ev.empty:
                            html_rep = generar_reporte_html(
                                df_asist_ev,
                                id_s,
                                ev_s,
                                fec_s,
                                str(row.get(COL_HORARIO, "")),
                                str(row.get(COL_UBI, "")),
                                regional_evento=str(row.get(COL_REGIONAL, "")),
                            )
                            str_lit.download_button(
                                label=f"📋 Planilla Asistencia ({len(df_asist_ev)} ef.)",
                                data=html_rep.encode("utf-8"),
                                file_name=f"Asistencia_{id_s}.html",
                                mime="text/html",
                                key=f"dl_asist_hist_{id_s}",
                            )
                        else:
                            str_lit.caption("⏳ Sin asistencia digital cargada aún para esta jornada.")
        else:
            str_lit.info("No hay registros disponibles.")

# --- VISTA DEL OBSERVADOR (SOLO LECTURA GLOBAL) ---
def vista_observador():
    nombre_efectivo = str_lit.session_state.get("nombre_apellido", "Observador")
    saludo = obtener_saludo(nombre_efectivo)
    
    str_lit.sidebar.markdown(f"👁️ **{nombre_efectivo}**")
    str_lit.sidebar.caption("Rol: Observador (Solo lectura)")
    boton_refrescar()
    if str_lit.sidebar.button("🚪 Cerrar Sesión"): cerrar_sesion_completa()

    str_lit.markdown(f"### {saludo}")
    str_lit.markdown("#### Panel Provincial de Consulta y Descarga")
    
    data = cargar_servicios_df()
    df_asist = cargar_asistencia_digital_df()

    regionales_disponibles = ["Todas las Regionales"] + sorted(list(set(REGIONALES_VALIDAS + (data[COL_REGIONAL].dropna().unique().tolist() if not data.empty and COL_REGIONAL in data.columns else []))))
    regional_sel = str_lit.selectbox("Filtrar por Unidad Regional:", options=regionales_disponibles, key="reg_obs")

    data_vista = data.copy()
    if not data_vista.empty and regional_sel != "Todas las Regionales" and COL_REGIONAL in data_vista.columns:
        data_vista = data_vista[data_vista[COL_REGIONAL].astype(str).str.strip() == regional_sel]

    total_servicios = len(data_vista) if not data_vista.empty else 0
    total_monto = 0.0
    pendientes_asist = 0
    
    if not data_vista.empty:
        for _, r in data_vista.iterrows():
            total_monto += _obtener_desglose_economico(r)["total"]
        if not df_asist.empty and COL_ID_SERV in df_asist.columns:
            ids_asist_cargados = set(df_asist[COL_ID_SERV].astype(str).unique())
            ids_serv_vista = set(data_vista[COL_ID_SERV].astype(str).unique())
            pendientes_asist = len(ids_serv_vista - ids_asist_cargados)
        else:
            pendientes_asist = len(data_vista)

    c1, c2, c3 = str_lit.columns(3)
    with c1:
        str_lit.markdown(f'<div class="kpi-card"><div class="kpi-title">Total Servicios</div><div class="kpi-value">{total_servicios}</div></div>', unsafe_allow_html=True)
    with c2:
        str_lit.markdown(f'<div class="kpi-card"><div class="kpi-title">Monto Facturado</div><div class="kpi-value">${total_monto:,.0f}</div></div>', unsafe_allow_html=True)
    with c3:
        str_lit.markdown(f'<div class="kpi-card kpi-alert"><div class="kpi-title">Pendientes Asist.</div><div class="kpi-value">{pendientes_asist}</div></div>', unsafe_allow_html=True)
    
    str_lit.markdown("<br>", unsafe_allow_html=True)

    seccion_obs = str_lit.radio(
        "Sección Observador",
        ["📄 Expedientes", "📊 Planillas de Asistencia"],
        horizontal=True,
        label_visibility="collapsed",
        key="nav_obs",
    )

    if seccion_obs == "📄 Expedientes":
        str_lit.subheader("Listado de Expedientes")
        if not data_vista.empty:
            c_b1, c_b2 = str_lit.columns(2)
            with c_b1:
                busqueda = str_lit.text_input("🔍 Buscar por ID, Evento, Organizador o Dependencia:", key="busq_obs")
            with c_b2:
                rango_fecha_obs = str_lit.date_input("📅 Filtrar por fecha (o rango):", value=[], key="rango_obs")
            
            df_filtrado = data_vista.copy()
            df_filtrado = filtrar_por_rango_fecha(df_filtrado, COL_FECHA, rango_fecha_obs)

            if busqueda:
                mask = (
                    df_filtrado[COL_ID_SERV].astype(str).str.contains(busqueda, case=False, na=False) |
                    df_filtrado[COL_REGIONAL].astype(str).str.contains(busqueda, case=False, na=False) |
                    df_filtrado[COL_DEP].astype(str).str.contains(busqueda, case=False, na=False) |
                    df_filtrado[COL_TIPO_EV].astype(str).str.contains(busqueda, case=False, na=False) |
                    df_filtrado[COL_ORGANIZADOR].astype(str).str.contains(busqueda, case=False, na=False)
                )
                df_filtrado = df_filtrado[mask]

            df_filtrado_agrup = _agrupar_eventos_multidia_df(df_filtrado)
            str_lit.dataframe(df_filtrado_agrup, use_container_width=True)

            rango_obs_txt = f"{regional_sel} | {rango_fecha_obs}" if rango_fecha_obs else regional_sel
            _bloque_consolidado_ui(df_filtrado, df_asist, rango_obs_txt, "obs", df_total=data_vista)
            
            opciones = [f"{r.get(COL_ID_SERV, '')} - {r.get(COL_REGIONAL, '')} / {r.get(COL_DEP, '')} ({r.get(COL_FECHA, '')})" for _, r in df_filtrado_agrup.iterrows()]
            if opciones:
                elegido = str_lit.selectbox("Seleccionar servicio para descargar PDF", options=opciones, key="sel_obs")
                if elegido:
                    id_sel = elegido.split(" - ")[0]
                    row_data = _buscar_fila_por_id_o_base(data, id_sel)
                    str_lit.markdown("---")
                    
                    if str_lit.button("🖨️ Generar PDF con Constancias"):
                        with str_lit.spinner("Generando PDF..."):
                            pdf_path = generar_pdf_servicio(row_data, df_todos=data)
                            with open(pdf_path, "rb") as f: pdf_bytes = f.read()
                            os.unlink(pdf_path)
                            
                            nombre_ev = limpiar_texto_archivo(row_data.get(COL_TIPO_EV, ""))
                            fec_sel = str(row_data.get(COL_FECHA, ""))
                            try:
                                partes_fecha = fec_sel.split("/")
                                fecha_formateada = f"{partes_fecha[0].zfill(2)}{partes_fecha[1].zfill(2)}{partes_fecha[2][-2:]}" if len(partes_fecha) == 3 else fec_sel.replace("/", "")
                            except: fecha_formateada = fec_sel.replace("/", "")
                            
                            nombre_archivo = f"Contratacion_Servicio_Adicional_{nombre_ev}_{fecha_formateada}.pdf".replace(" ", "_")
                            str_lit.download_button(label=f"⬇️ Descargar {nombre_archivo}", data=pdf_bytes, file_name=nombre_archivo, mime="application/pdf")

    elif seccion_obs == "📊 Planillas de Asistencia":
        str_lit.subheader("Listado de Planillas de Asistencia")
        if not df_asist.empty and COL_ID_SERV in df_asist.columns:
            df_agrupado = df_asist.groupby(COL_ID_SERV).agg(Efectivos_Cargados=("DNI", "count")).reset_index()
            if COL_ID_SERV in data_vista.columns:
                df_resumen = pd.merge(df_agrupado, data_vista, on=COL_ID_SERV, how="inner")
            else:
                df_resumen = pd.DataFrame()

            if not df_resumen.empty:
                c_a1, c_a2 = str_lit.columns(2)
                with c_a1:
                    busqueda_asist = str_lit.text_input("🔍 Buscar evento por nombre:", key="busq_asist_obs")
                with c_a2:
                    rango_asist_obs = str_lit.date_input("📅 Filtrar por fecha (o rango):", value=[], key="rango_asist_obs")

                df_resumen = filtrar_por_rango_fecha(df_resumen, COL_FECHA, rango_asist_obs)
                if busqueda_asist:
                    df_resumen = df_resumen[df_resumen[COL_TIPO_EV].astype(str).str.contains(busqueda_asist, case=False, na=False)]

                cols_a_mostrar = [COL_ID_SERV, COL_REGIONAL, COL_DEP, COL_TIPO_EV, COL_FECHA, "Efectivos_Cargados"]
                str_lit.dataframe(df_resumen[cols_a_mostrar], use_container_width=True)
                str_lit.markdown("---")
                
                opciones_eventos = [f"{r.get(COL_ID_SERV, '')} | {r.get(COL_TIPO_EV, 'Evento')} - {r.get(COL_FECHA, '')} ({r.get(COL_UBI, '')})" for _, r in df_resumen.iterrows()]
                evento_elegido = str_lit.selectbox("Seleccioná el evento para descargar la planilla:", options=opciones_eventos, key="sel_asist_obs")
                
                if evento_elegido:
                    id_sel_asist = evento_elegido.split(" | ")[0]
                    df_filtrado_evento = df_asist[df_asist[COL_ID_SERV].astype(str) == id_sel_asist]
                    row_serv_asist = df_resumen[df_resumen[COL_ID_SERV].astype(str) == id_sel_asist].iloc[0]
                    
                    if str_lit.button("🖨️ Generar Reporte Web (HTML)"):
                        with str_lit.spinner("Generando reporte..."):
                            html_content = generar_reporte_html(
                                df_filtrado_evento, id_sel_asist, str(row_serv_asist.get(COL_TIPO_EV, "")), 
                                str(row_serv_asist.get(COL_FECHA, "")), str(row_serv_asist.get(COL_HORARIO, "")),
                                str(row_serv_asist.get(COL_UBI, "")), str(row_serv_asist.get(COL_REGIONAL, ""))
                            )
                            
                            nombre_ev = limpiar_texto_archivo(row_serv_asist.get(COL_TIPO_EV, ""))
                            fec_sel = str(row_serv_asist.get(COL_FECHA, ""))
                            nombre_archivo = f"Asistencia_{nombre_ev}_{fec_sel.replace('/','-')}.html"
                            
                            str_lit.download_button(
                                label=f"⬇️ Descargar {nombre_archivo}", data=html_content, file_name=nombre_archivo,
                                mime="text/html", help="Descargá este archivo para enviarlo o imprimirlo."
                            )
            else:
                str_lit.info("No hay planillas de asistencia para el filtro seleccionado.")
        else:
            str_lit.info("Aún no hay registros de asistencia.")

# --- PANEL DE ADMINISTRACIÓN ---
def vista_admin():
    nombre_efectivo = str_lit.session_state.get("nombre_apellido", "Administrador")
    regional_admin = str(str_lit.session_state.get("regional", "")).strip()
    super_admin = es_super_admin()
    saludo = obtener_saludo(nombre_efectivo)

    etiqueta_rol = "👑 Super Administrador" if super_admin else f"🛡️ Administrador ({regional_admin})"
    str_lit.sidebar.markdown(f"👤 **{nombre_efectivo}**")
    str_lit.sidebar.caption(etiqueta_rol)

    modo_mant_actual = verificar_modo_mantenimiento()

    if super_admin:
        str_lit.sidebar.markdown("---")
        str_lit.sidebar.subheader("🛠️ Control de Sistema")
        nuevo_modo_toggle = str_lit.sidebar.toggle("Modo Mantenimiento", value=modo_mant_actual)
        
        if nuevo_modo_toggle != modo_mant_actual:
            estado_str = "ACTIVO" if nuevo_modo_toggle else "INACTIVO"
            with str_lit.spinner("Actualizando..."):
                res = _post_apps_script({"action": "set_mantenimiento", "estado": estado_str})
                if res.get("status") == "success":
                    registrar_auditoria(nombre_efectivo, "Modo Mantenimiento", estado_str)
                    str_lit.cache_data.clear(); str_lit.success(f"Modo: {estado_str}"); str_lit.rerun()
                else: str_lit.error("No se pudo actualizar el mantenimiento.")

    boton_refrescar()
    if str_lit.sidebar.button("🚪 Cerrar Sesión"): cerrar_sesion_completa()

    str_lit.markdown(f"### {saludo}")
    str_lit.markdown("#### Resumen General")
    
    data_total = cargar_servicios_df()
    df_asist = cargar_asistencia_digital_df()

    if super_admin:
        regionales_disp = ["Todas las Regionales"] + sorted(list(set(REGIONALES_VALIDAS + (data_total[COL_REGIONAL].dropna().unique().tolist() if not data_total.empty and COL_REGIONAL in data_total.columns else []))))
        regional_filtro = str_lit.selectbox("Filtrar vista por Regional:", options=regionales_disp, key="reg_superadmin")
        if not data_total.empty and regional_filtro != "Todas las Regionales" and COL_REGIONAL in data_total.columns:
            data = data_total[data_total[COL_REGIONAL].astype(str).str.strip() == regional_filtro].copy()
        else:
            data = data_total.copy()
    else:
        regional_filtro = regional_admin
        str_lit.info(f"📍 Ámbito operativo: **{regional_admin}**")
        if not data_total.empty and COL_REGIONAL in data_total.columns:
            data = data_total[data_total[COL_REGIONAL].astype(str).str.strip() == regional_admin].copy()
        else:
            data = pd.DataFrame()

    total_servicios = len(data) if not data.empty else 0
    total_monto = 0.0
    pendientes_asist = 0
    
    if not data.empty:
        for _, r in data.iterrows():
            total_monto += _obtener_desglose_economico(r)["total"]
        if not df_asist.empty and COL_ID_SERV in df_asist.columns:
            ids_asist_cargados = set(df_asist[COL_ID_SERV].astype(str).unique())
            ids_serv_vista = set(data[COL_ID_SERV].astype(str).unique())
            pendientes_asist = len(ids_serv_vista - ids_asist_cargados)
        else:
            pendientes_asist = len(data)

    cols_kpi = str_lit.columns(4 if super_admin else 3)
    with cols_kpi[0]:
        str_lit.markdown(f'<div class="kpi-card"><div class="kpi-title">Total Servicios</div><div class="kpi-value">{total_servicios}</div></div>', unsafe_allow_html=True)
    with cols_kpi[1]:
        str_lit.markdown(f'<div class="kpi-card"><div class="kpi-title">Monto Facturado</div><div class="kpi-value">${total_monto:,.0f}</div></div>', unsafe_allow_html=True)
    with cols_kpi[2]:
        str_lit.markdown(f'<div class="kpi-card kpi-alert"><div class="kpi-title">Pendientes Asist.</div><div class="kpi-value">{pendientes_asist}</div></div>', unsafe_allow_html=True)
    if super_admin:
        with cols_kpi[3]:
            estado_str = "ACTIVO" if modo_mant_actual else "OPERATIVO"
            color_str = "#d9534f" if modo_mant_actual else "#28a745"
            str_lit.markdown(f'<div class="kpi-card"><div class="kpi-title">Estado Sistema</div><div class="kpi-value" style="color:{color_str};">{estado_str}</div></div>', unsafe_allow_html=True)
    
    str_lit.markdown("<br>", unsafe_allow_html=True)

    opciones_nav = ["📄 Expedientes", "📲 Enlaces", "📊 Asistencias"]
    if super_admin:
        opciones_nav.extend(["💲 Tarifas", "📋 Auditoría", "🧹 Mantenimiento"])

    seccion_adm = str_lit.radio(
        "Sección Administrador",
        opciones_nav,
        horizontal=True,
        label_visibility="collapsed",
        key="nav_adm",
    )

    if seccion_adm == "📄 Expedientes":
        str_lit.subheader("Gestión de Expedientes")
        if not data.empty:
            c_f1, c_f2 = str_lit.columns(2)
            with c_f1:
                busqueda = str_lit.text_input("🔍 Buscar por ID, Evento, Organizador o Dependencia:", key="busq_exp")
            with c_f2:
                rango_fecha_exp = str_lit.date_input("📅 Filtrar por fecha (o rango):", value=[], key="rango_exp")
            
            filtro_estado = str_lit.radio("Filtrar expedientes:", ["Todas", "🟡 Pendientes", "🟢 Enviadas"], horizontal=True, key="filtro_exp")
            df_filtrado = data.copy()
            
            col_estado_real = next((c for c in df_filtrado.columns if "Estado Central" in str(c)), "Estado Central")
            
            if filtro_estado == "🟡 Pendientes" and col_estado_real in df_filtrado.columns:
                df_filtrado = df_filtrado[~df_filtrado[col_estado_real].astype(str).str.contains("Enviado", na=False)]
            elif filtro_estado == "🟢 Enviadas" and col_estado_real in df_filtrado.columns:
                df_filtrado = df_filtrado[df_filtrado[col_estado_real].astype(str).str.contains("Enviado", na=False)]

            df_filtrado = filtrar_por_rango_fecha(df_filtrado, COL_FECHA, rango_fecha_exp)

            if busqueda:
                mask = (
                    df_filtrado[COL_ID_SERV].astype(str).str.contains(busqueda, case=False, na=False) |
                    df_filtrado[COL_REGIONAL].astype(str).str.contains(busqueda, case=False, na=False) |
                    df_filtrado[COL_DEP].astype(str).str.contains(busqueda, case=False, na=False) |
                    df_filtrado[COL_TIPO_EV].astype(str).str.contains(busqueda, case=False, na=False) |
                    df_filtrado[COL_ORGANIZADOR].astype(str).str.contains(busqueda, case=False, na=False)
                )
                df_filtrado = df_filtrado[mask]

            df_filtrado_agrup = _agrupar_eventos_multidia_df(df_filtrado)
            str_lit.dataframe(df_filtrado_agrup, use_container_width=True)

            rango_exp_txt = f"{regional_filtro} | {rango_fecha_exp}" if rango_fecha_exp else regional_filtro
            _bloque_consolidado_ui(df_filtrado, df_asist, rango_exp_txt, "adm", df_total=data)
            
            opciones = [f"{r.get(COL_ID_SERV, '')} - {r.get(COL_REGIONAL, '')} / {r.get(COL_DEP, '')} ({r.get(COL_FECHA, '')})" for _, r in df_filtrado_agrup.iterrows()]
            if opciones:
                elegido = str_lit.selectbox("Seleccionar servicio para despachar", options=opciones, key="sel_exp")
                if elegido:
                    id_sel = elegido.split(" - ")[0]
                    row_data = _buscar_fila_por_id_o_base(data_total, id_sel)
                    ids_objetivo_lote = [
                        str(x).strip()
                        for x in data_total[data_total[COL_ID_SERV].astype(str).str.strip().str.startswith(id_sel + "_D")][COL_ID_SERV].tolist()
                    ] or [str(row_data.get(COL_ID_SERV, id_sel)).strip()]
                    reg_servicio = str(row_data.get(COL_REGIONAL, "")).strip()
                    puede_modificar = (reg_servicio == regional_admin)

                    str_lit.markdown("---")
                    if not puede_modificar:
                        str_lit.info(f"👁️ Este expediente pertenece a **{reg_servicio}**. Podés descargar su PDF, pero solo el administrador de esa Regional puede modificar su estado o suspenderlo.")

                    if puede_modificar:
                        with str_lit.expander("🛑 Opciones de Suspensión"):
                            motivo_susp = str_lit.radio("Motivo:", ["Cancelación Definitiva", "Reprogramación"], key=f"susp_mot_{id_sel}")
                            nueva_fecha = None
                            if motivo_susp == "Reprogramación":
                                nueva_fecha = str_lit.date_input("Nueva Fecha", key=f"susp_fec_{id_sel}")
                            
                            confirmar = str_lit.checkbox("Confirmo que deseo suspender este evento", key=f"conf_susp_{id_sel}")
                            
                            if str_lit.button("Confirmar Suspensión", type="primary", disabled=not confirmar):
                                motivo_final = "Cancelado" if motivo_susp == "Cancelación Definitiva" else f"Reprogramado al {nueva_fecha.strftime('%d/%m/%Y')}"
                                with str_lit.spinner("Suspendiendo..."):
                                    ok_todos = True
                                    msg_err = ""
                                    for id_obj in ids_objetivo_lote:
                                        res = _post_apps_script({"action": "suspender_servicio", "id_servicio": id_obj, "motivo": motivo_final})
                                        if res.get("status") != "success":
                                            ok_todos = False
                                            msg_err = str(res.get("message", ""))
                                    if ok_todos:
                                        str_lit.success("Servicio suspendido.")
                                        registrar_auditoria(nombre_efectivo, "Suspensión", f"ID: {', '.join(ids_objetivo_lote)} - Motivo: {motivo_final}")
                                        str_lit.cache_data.clear(); str_lit.rerun()
                                    else: str_lit.error(f"Error: {msg_err}")
                    
                    if str(row_data.get(COL_ESTADO_CENTRAL, "")).startswith("🔴"):
                        if str_lit.button("📄 Generar Reporte de Suspensión"):
                            with str_lit.spinner("Generando PDF..."):
                                pdf_path = generar_pdf_suspension(row_data, str(row_data.get(COL_ESTADO_CENTRAL, "")))
                                with open(pdf_path, "rb") as f: pdf_bytes = f.read()
                                os.unlink(pdf_path)
                                str_lit.download_button("⬇️ Descargar Reporte de Suspensión", data=pdf_bytes, file_name=f"Suspension_{id_sel}.pdf", mime="application/pdf")

                    c_pdf, c_estado = str_lit.columns(2)
                    with c_pdf:
                        if str_lit.button("🖨️ Generar PDF con Constancias"):
                            with str_lit.spinner("Generando PDF..."):
                                pdf_path = generar_pdf_servicio(row_data, df_todos=data_total)
                                with open(pdf_path, "rb") as f: pdf_bytes = f.read()
                                os.unlink(pdf_path)
                                
                                nombre_ev = limpiar_texto_archivo(row_data.get(COL_TIPO_EV, ""))
                                fec_sel = str(row_data.get(COL_FECHA, ""))
                                try:
                                    partes_fecha = fec_sel.split("/")
                                    fecha_formateada = f"{partes_fecha[0].zfill(2)}{partes_fecha[1].zfill(2)}{partes_fecha[2][-2:]}" if len(partes_fecha) == 3 else fec_sel.replace("/", "")
                                except: fecha_formateada = fec_sel.replace("/", "")
                                
                                nombre_archivo = f"Contratacion_Servicio_Adicional_{nombre_ev}_{fecha_formateada}.pdf".replace(" ", "_")
                                str_lit.download_button(label=f"⬇️ Descargar {nombre_archivo}", data=pdf_bytes, file_name=nombre_archivo, mime="application/pdf")

                    if puede_modificar:
                        with c_estado:
                            if str_lit.button("✅ Marcar como Enviado a Observador"):
                                try:
                                    hoja_serv = abrir_hoja(HOJA_SERVICIOS)
                                    cabecera = hoja_serv.row_values(1)
                                    col_index = next((idx + 1 for idx, val in enumerate(cabecera) if "Estado Central" in str(val)), -1)
                                    if col_index != -1:
                                        for id_obj in ids_objetivo_lote:
                                            cell = hoja_serv.find(str(id_obj))
                                            if cell:
                                                hoja_serv.update_cell(cell.row, col_index, "🟢 Enviado a Central")
                                        str_lit.success("¡Marcado como enviado!")
                                        registrar_auditoria(nombre_efectivo, "Envío a Observador", f"ID: {', '.join(ids_objetivo_lote)}")
                                        str_lit.cache_data.clear(); str_lit.rerun()
                                    else: str_lit.error("No se encontró la columna 'Estado Central'.")
                                except Exception as e: str_lit.error(f"Error: {e}")
        else:
            str_lit.info("No hay expedientes para mostrar.")

    elif seccion_adm == "📲 Enlaces":
        str_lit.subheader("Enviar Enlace de Asistencia al Encargado")
        if not data.empty:
            c_e1, c_e2 = str_lit.columns(2)
            with c_e1:
                filtro_estado_env = str_lit.radio("Filtrar eventos:", ["Todas", "🟡 Pendientes", "🟢 Enviadas"], horizontal=True, key="filtro_env")
            with c_e2:
                rango_fecha_env = str_lit.date_input("📅 Filtrar por fecha (o rango):", value=[], key="rango_env")

            df_filtrado_env = data.copy()
            col_enlace_real = next((c for c in df_filtrado_env.columns if "Enlace Asistencia" in str(c)), "Enlace Asistencia")
            
            if filtro_estado_env == "🟡 Pendientes" and col_enlace_real in df_filtrado_env.columns:
                df_filtrado_env = df_filtrado_env[df_filtrado_env[col_enlace_real].astype(str).str.strip() == ""]
            elif filtro_estado_env == "🟢 Enviadas" and col_enlace_real in df_filtrado_env.columns:
                df_filtrado_env = df_filtrado_env[df_filtrado_env[col_enlace_real].astype(str).str.strip() != ""]

            df_filtrado_env = filtrar_por_rango_fecha(df_filtrado_env, COL_FECHA, rango_fecha_env)

            str_lit.dataframe(df_filtrado_env[[COL_ID_SERV, COL_REGIONAL, COL_DEP, COL_TIPO_EV, COL_FECHA, col_enlace_real]], use_container_width=True)
            opciones_env = [f"{r.get(COL_ID_SERV, '')} | {r.get(COL_TIPO_EV, 'Evento')} - {r.get(COL_DEP, '')} ({r.get(COL_FECHA, '')})" for _, r in df_filtrado_env.iterrows()]
            
            if opciones_env:
                elegido_env = str_lit.selectbox("Seleccionar servicio para enviar enlace", options=opciones_env, key="sel_env")
                if elegido_env:
                    id_sel_env = elegido_env.split(" | ")[0]
                    row_data_env = data_total[data_total[COL_ID_SERV].astype(str) == id_sel_env].iloc[0]
                    puede_mod_env = (str(row_data_env.get(COL_REGIONAL, "")).strip() == regional_admin)
                    link_formulario_limpio = f"{URL_APPS_SCRIPT}?id_servicio={id_sel_env}"
                    str_lit.markdown("---")
                    str_lit.markdown("##### 📱 Enviar Planilla al Encargado del Evento")
                    mensaje_wa = f"Hola, te envío el enlace para cargar la planilla de asistencia del servicio *{id_sel_env}* ({row_data_env.get(COL_TIPO_EV, '')}):\n\n{link_formulario_limpio}"
                    url_wa_directo = f"https://api.whatsapp.com/send?text={requests.utils.quote(mensaje_wa)}"
                    str_lit.markdown(f'<a href="{url_wa_directo}" target="_blank" style="text-decoration:none;"><button style="background-color: #25D366; color: white; border: none; padding: 12px 20px; font-size: 0.95rem; font-weight: bold; border-radius: 8px; cursor: pointer; width: 100%; margin-bottom: 10px;">📲 Enviar Formulario por WhatsApp</button></a>', unsafe_allow_html=True)
                    with str_lit.expander("Ver enlace en texto"): str_lit.code(link_formulario_limpio, language="text")
                    if puede_mod_env and str_lit.button("✅ Marcar Enlace como Enviado"):
                        try:
                            hoja_serv = abrir_hoja(HOJA_SERVICIOS)
                            cell = hoja_serv.find(str(id_sel_env))
                            if cell:
                                cabecera = hoja_serv.row_values(1)
                                col_index = next((idx + 1 for idx, val in enumerate(cabecera) if "Enlace Asistencia" in str(val)), -1)
                                if col_index != -1:
                                    hoja_serv.update_cell(cell.row, col_index, "🟢 Enviado")
                                    str_lit.success("¡Enlace marcado como enviado!")
                                    registrar_auditoria(nombre_efectivo, "Envío de Enlace", f"ID: {id_sel_env}")
                                    str_lit.cache_data.clear(); str_lit.rerun()
                                else: str_lit.error("No se encontró la columna 'Enlace Asistencia'.")
                        except Exception as e: str_lit.error(f"Error: {e}")

    elif seccion_adm == "📊 Asistencias":
        str_lit.subheader("Listado y Descarga de Asistencias")
        if not df_asist.empty and COL_ID_SERV in df_asist.columns and not data.empty:
            df_agrupado = df_asist.groupby(COL_ID_SERV).agg(Efectivos_Cargados=("DNI", "count")).reset_index()
            df_resumen = pd.merge(df_agrupado, data, on=COL_ID_SERV, how="inner")

            if not df_resumen.empty:
                if COL_ESTADO_ASIST not in df_resumen.columns: df_resumen[COL_ESTADO_ASIST] = ""
                    
                filtro_asist = str_lit.radio("Filtrar por estado:", ["Todas", "🟡 Pendientes", "🟢 Enviadas"], horizontal=True, key="filtro_asist")
                if filtro_asist == "🟡 Pendientes":
                    df_mostrar = df_resumen[~df_resumen[COL_ESTADO_ASIST].astype(str).str.contains("🟢", na=False)]
                elif filtro_asist == "🟢 Enviadas":
                    df_mostrar = df_resumen[df_resumen[COL_ESTADO_ASIST].astype(str).str.contains("🟢", na=False)]
                else:
                    df_mostrar = df_resumen

                c_as1, c_as2 = str_lit.columns(2)
                with c_as1:
                    busqueda_asist = str_lit.text_input("🔍 Buscar evento por nombre:", key="busq_asist")
                with c_as2:
                    rango_fecha_asist = str_lit.date_input("📅 Filtrar por fecha (o rango):", value=[], key="rango_asist")

                df_mostrar = filtrar_por_rango_fecha(df_mostrar, COL_FECHA, rango_fecha_asist)
                if busqueda_asist:
                    df_mostrar = df_mostrar[df_mostrar[COL_TIPO_EV].astype(str).str.contains(busqueda_asist, case=False, na=False)]

                cols_a_mostrar = [COL_ID_SERV, COL_REGIONAL, COL_DEP, COL_TIPO_EV, COL_FECHA, "Efectivos_Cargados"]
                if COL_ESTADO_ASIST in df_mostrar.columns: cols_a_mostrar.append(COL_ESTADO_ASIST)
                str_lit.dataframe(df_mostrar[cols_a_mostrar], use_container_width=True)
                str_lit.markdown("---")
                
                opciones_eventos = [f"{r.get(COL_ID_SERV, '')} | {r.get(COL_TIPO_EV, 'Evento')} - {r.get(COL_FECHA, '')} ({r.get(COL_UBI, '')})" for _, r in df_mostrar.iterrows()]
                evento_elegido = str_lit.selectbox("Seleccioná el evento:", options=opciones_eventos, key="sel_asist")
                
                if evento_elegido:
                    id_sel_asist = evento_elegido.split(" | ")[0]
                    df_filtrado_evento = df_asist[df_asist[COL_ID_SERV].astype(str) == id_sel_asist]
                    row_serv_asist = df_resumen[df_resumen[COL_ID_SERV].astype(str) == id_sel_asist].iloc[0]
                    puede_mod_asist = (str(row_serv_asist.get(COL_REGIONAL, "")).strip() == regional_admin)
                    
                    c_btn_pdf, c_btn_marcar = str_lit.columns(2)
                    
                    with c_btn_pdf:
                        if str_lit.button("🖨️ Generar Reporte Web (HTML)"):
                            with str_lit.spinner("Generando reporte..."):
                                html_content = generar_reporte_html(
                                    df_filtrado_evento, id_sel_asist, str(row_serv_asist.get(COL_TIPO_EV, "")), 
                                    str(row_serv_asist.get(COL_FECHA, "")), str(row_serv_asist.get(COL_HORARIO, "")),
                                    str(row_serv_asist.get(COL_UBI, "")), str(row_serv_asist.get(COL_REGIONAL, ""))
                                )
                                
                                nombre_ev = limpiar_texto_archivo(row_serv_asist.get(COL_TIPO_EV, ""))
                                fec_sel = str(row_serv_asist.get(COL_FECHA, ""))
                                nombre_archivo = f"Asistencia_{nombre_ev}_{fec_sel.replace('/','-')}.html"
                                
                                str_lit.download_button(
                                    label=f"⬇️ Descargar {nombre_archivo}", data=html_content, file_name=nombre_archivo,
                                    mime="text/html", help="Descargá este archivo para enviarlo o imprimirlo."
                                )

                    if puede_mod_asist:
                        with c_btn_marcar:
                            if not str(row_serv_asist.get(COL_ESTADO_ASIST, "")).startswith("🟢"):
                                if str_lit.button("✅ Marcar Asistencia como Enviada"):
                                    with str_lit.spinner("Actualizando..."):
                                        res = _post_apps_script({"action": "marcar_asistencia_enviada", "id_servicio": id_sel_asist})
                                        if res.get("status") == "success":
                                            str_lit.success("Planilla marcada como enviada.")
                                            registrar_auditoria(nombre_efectivo, "Envío de Asistencia", f"ID: {id_sel_asist}")
                                            str_lit.cache_data.clear(); str_lit.rerun()
                                        else: str_lit.error(f"Error: {res.get('message')}")
                            else:
                                str_lit.success("Esta planilla ya fue marcada como enviada.")
            else:
                str_lit.info("No hay registros de asistencia para esta Regional.")
        else:
            str_lit.info("Aún no hay registros de asistencia.")

    elif super_admin and seccion_adm == "💲 Tarifas":
        str_lit.subheader("Configuración Centralizada de Tarifas y Combustible")
        str_lit.caption("Los valores se almacenan en la hoja 'Config' y aplican de inmediato a las nuevas cargas.")
        tarifas_act = cargar_parametros_tarifas()
        with str_lit.form("form_tarifas_config"):
            c_t1, c_t2, c_t3 = str_lit.columns(3)
            with c_t1:
                nuevo_jefe = str_lit.number_input("Valor Módulo Jefe ($ / 4h)", min_value=0.0, step=500.0, value=float(tarifas_act["precio_jefe"]), format="%.2f")
            with c_t2:
                nuevo_sub = str_lit.number_input("Valor Módulo Subalterno ($ / 4h)", min_value=0.0, step=500.0, value=float(tarifas_act["precio_sub"]), format="%.2f")
            with c_t3:
                nuevo_comb = str_lit.number_input("Valor Sugerido Infinia Diesel ($ / L)", min_value=0.0, step=10.0, value=float(tarifas_act["precio_combustible"]), format="%.2f")
            guardar_t = str_lit.form_submit_button("💾 Guardar Tarifas")
        if guardar_t:
            if guardar_parametros_tarifas(nuevo_jefe, nuevo_sub, nuevo_comb):
                registrar_auditoria(nombre_efectivo, "Actualización de Tarifas", f"Jefe: ${nuevo_jefe:,.2f} | Sub: ${nuevo_sub:,.2f} | Comb: ${nuevo_comb:,.2f}")
                str_lit.success("✅ Tarifas actualizadas correctamente.")
                str_lit.rerun()
            else:
                str_lit.error("No se pudieron guardar las tarifas en la hoja Config.")

    elif super_admin and seccion_adm == "📋 Auditoría":
        str_lit.subheader("Registro de Auditoría del Sistema")
        df_aud = cargar_auditoria_df()
        if df_aud.empty:
            str_lit.info("No hay registros en la hoja Auditoría todavía.")
        else:
            c_au1, c_au2 = str_lit.columns(2)
            with c_au1:
                filtro_usr = str_lit.text_input("🔍 Filtrar por Usuario:", key="aud_usr")
            with c_au2:
                filtro_acc = str_lit.text_input("🔍 Filtrar por Acción o Detalle:", key="aud_acc")
            df_aud_v = df_aud.iloc[::-1].copy()
            if filtro_usr and "Usuario" in df_aud_v.columns:
                df_aud_v = df_aud_v[df_aud_v["Usuario"].astype(str).str.contains(filtro_usr, case=False, na=False)]
            if filtro_acc:
                mask_a = pd.Series(False, index=df_aud_v.index)
                for col_a in ["Accion", "Detalle"]:
                    if col_a in df_aud_v.columns:
                        mask_a = mask_a | df_aud_v[col_a].astype(str).str.contains(filtro_acc, case=False, na=False)
                df_aud_v = df_aud_v[mask_a]
            str_lit.dataframe(df_aud_v, use_container_width=True)

    elif super_admin and seccion_adm == "🧹 Mantenimiento":
        str_lit.subheader("Depuración y Archivado Mensual")
        str_lit.warning("⚠️ Esta acción moverá los registros actuales a una solapa histórica.")
        periodo_inp = str_lit.text_input("Periodo del Histórico", value=datetime.date.today().strftime("%Y_%m"))
        if str_lit.button("Ejecutar Limpieza Mensual"):
            with str_lit.spinner("Depurando..."):
                res = _post_apps_script({"action": "depurar_mes", "periodo": periodo_inp})
                if res.get("status") == "success":
                    str_lit.success(f"Migrado a Historico_Asistencia_{periodo_inp}.")
                    registrar_auditoria(nombre_efectivo, "Depuración", f"Periodo: {periodo_inp}")
                    str_lit.cache_data.clear()
                else: str_lit.error(f"Error: {res.get('message')}")

# --- ENRUTADOR PRINCIPAL ---
modo_mantenimiento_activo = verificar_modo_mantenimiento()

if str_lit.session_state.get("cambio_clave_requerido", False):
    pantalla_cambio_clave()
elif not str_lit.session_state.autenticado:
    login()
elif modo_mantenimiento_activo and not es_super_admin():
    str_lit.markdown("""<div style="text-align: center; padding: 4rem 2rem;"><h1>🛠️ Sitio en Mantenimiento</h1><p style="font-size: 1.2rem; color: #555;">Estamos mejorando el sistema. Por favor intente nuevamente en unos momentos.</p></div>""", unsafe_allow_html=True)
    if str_lit.button("🚪 Cerrar Sesión"): cerrar_sesion_completa()
elif str_lit.session_state.rol == "Administrador":
    vista_admin()
elif str_lit.session_state.rol in ("Observador", "Central"):
    vista_observador()
else:
    vista_colaborador()
