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
from urllib.parse import urlencode
from fpdf import FPDF
from io import BytesIO
from PIL import Image

try:
    import fitz  # PyMuPDF para convertir PDFs adjuntos a imágenes en los reportes
except ImportError:
    fitz = None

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
    
    .turno-banner {
        padding: 7px 12px;
        border-radius: 6px;
        color: #ffffff;
        font-weight: 700;
        font-size: 0.85rem;
        letter-spacing: 0.4px;
        margin-bottom: 4px;
        display: flex;
        justify-content: space-between;
        align-items: center;
    }
    .turno-triple { background: #8B0000; }
    .turno-doble  { background: #003366; }
    .turno-simple { background: #1e7e34; }
    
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
PRECIO_NAFTA_DEFAULT = 2250.0
PRECIO_CANON_RECURSO_DEFAULT = 17000.0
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
        "precio_nafta": PRECIO_NAFTA_DEFAULT,
        "precio_canon_recurso": PRECIO_CANON_RECURSO_DEFAULT,
    }
    try:
        hoja = abrir_hoja(HOJA_CONFIG, ["clave", "valor"])
        for row in hoja.get_all_records():
            k = str(row.get("clave", "")).strip().lower()
            v = row.get("valor", "")
            if k in params and str(v).strip() != "":
                val_num = _parsear_monto(v, params[k])
                if val_num >= 0:
                    params[k] = val_num
    except Exception as e:
        logger.error(f"Error leyendo tarifas de Config: {e}")
    return params

def guardar_parametros_tarifas(
    precio_jefe: float,
    precio_sub: float,
    precio_combustible: float,
    precio_nafta: float = PRECIO_NAFTA_DEFAULT,
    precio_canon_recurso: float = PRECIO_CANON_RECURSO_DEFAULT,
) -> bool:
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
            "precio_nafta": float(precio_nafta),
            "precio_canon_recurso": float(precio_canon_recurso),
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
        if not datos:
            return pd.DataFrame()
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
        logger.error(f"Error servicios: {e}")
        return pd.DataFrame()

@str_lit.cache_data(ttl=60, show_spinner=False)
def cargar_usuarios_df() -> pd.DataFrame:
    try:
        return pd.DataFrame(abrir_hoja(HOJA_USUARIOS).get_all_records())
    except Exception as e:
        logger.error(f"Error usuarios: {e}")
        return pd.DataFrame()

@str_lit.cache_data(ttl=5, show_spinner=False)
def cargar_asistencia_digital_df() -> pd.DataFrame:
    try:
        hoja = abrir_hoja(HOJA_ASISTENCIA)
        datos = hoja.get_all_values()
        if not datos:
            return pd.DataFrame()
        cabecera = [str(c).strip() for c in datos[0]]
        return pd.DataFrame(datos[1:], columns=cabecera)
    except Exception as e:
        logger.error(f"Error asistencia: {e}")
        return pd.DataFrame()

@str_lit.cache_data(ttl=5, show_spinner=False)
def verificar_modo_mantenimiento() -> bool:
    try:
        hoja = abrir_hoja(HOJA_CONFIG)
        for row in hoja.get_all_records():
            if str(row.get("clave", "")).strip() == "modo_mantenimiento":
                return str(row.get("valor", "")).strip().upper() == "ACTIVO"
        return False
    except Exception:
        return False

# --- MEMORIA DE ORGANIZADORES, PAGADORES Y PREDIOS ---
@str_lit.cache_data(ttl=10, show_spinner=False)
def cargar_organizadores_df() -> pd.DataFrame:
    try:
        df = pd.DataFrame(abrir_hoja("Organizadores", ["dni", "nombre", "cuil"]).get_all_records())
        if not df.empty:
            df.columns = [str(c).strip().lower() for c in df.columns]
        return df
    except Exception as e:
        logger.error(f"Error organizadores: {e}")
        return pd.DataFrame()

@str_lit.cache_data(ttl=10, show_spinner=False)
def cargar_pagadores_df() -> pd.DataFrame:
    try:
        df = pd.DataFrame(abrir_hoja("Pagadores", ["dni", "nombre", "cuil"]).get_all_records())
        if not df.empty:
            df.columns = [str(c).strip().lower() for c in df.columns]
        return df
    except Exception as e:
        logger.error(f"Error pagadores: {e}")
        return pd.DataFrame()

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
        str_lit.cache_data.clear()
        str_lit.rerun()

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
for k, v in _defaults.items():
    str_lit.session_state.setdefault(k, v)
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

def validar_cuil(valor: str) -> bool:
    return bool(re.fullmatch(r"\d{11}", str(valor).strip()))

def calcular_monto_y_modulos(hora_inicio: datetime.time, hora_fin: datetime.time):
    dt_ini = datetime.datetime.combine(datetime.date.today(), hora_inicio)
    dt_fin = datetime.datetime.combine(datetime.date.today(), hora_fin)
    if dt_fin <= dt_ini:
        dt_fin += datetime.timedelta(days=1)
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

def _nombre_tipo_servicio_max(modulos: int) -> str:
    if modulos >= 3:
        return "Servicio Triple (12h)"
    if modulos == 2:
        return "Servicio Doble (8h)"
    return "Servicio Simple (4h)"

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

def calcular_recursos_logisticos(
    cant_moviles: int,
    km_moviles: float,
    precio_diesel: float,
    cant_motos: int = 0,
    km_motos: float = 0.0,
    precio_nafta: float = 0.0,
    modulos: int = 1,
    precio_canon_modulo: float = PRECIO_CANON_RECURSO_DEFAULT,
) -> dict:
    moviles = max(0, int(cant_moviles or 0))
    km_mov = max(0.0, float(km_moviles or 0.0))
    p_diesel = max(0.0, float(precio_diesel or 0.0))

    motos = max(0, int(cant_motos or 0))
    km_mot = max(0.0, float(km_motos or 0.0))
    p_nafta = max(0.0, float(precio_nafta or 0.0))

    mods = max(1, int(modulos or 1))
    p_canon = max(0.0, float(precio_canon_modulo or 0.0))

    litros_diesel = moviles * (km_mov / 5.0)
    monto_diesel = litros_diesel * p_diesel

    litros_nafta = motos * (km_mot / 10.0)
    monto_nafta = litros_nafta * p_nafta

    total_unidades = moviles + motos
    monto_canon = total_unidades * mods * p_canon
    monto_combustible_solo = monto_diesel + monto_nafta
    monto_recursos_total = monto_combustible_solo + monto_canon

    return {
        "cant_moviles": moviles,
        "km_moviles": km_mov,
        "precio_diesel": p_diesel,
        "litros_diesel": litros_diesel,
        "monto_diesel": monto_diesel,
        "cant_motos": motos,
        "km_motos": km_mot,
        "precio_nafta": p_nafta,
        "litros_nafta": litros_nafta,
        "monto_nafta": monto_nafta,
        "total_unidades": total_unidades,
        "modulos": mods,
        "precio_canon_modulo": p_canon,
        "monto_canon": monto_canon,
        "monto_combustible_solo": monto_combustible_solo,
        "monto_recursos_total": monto_recursos_total,
    }

def _obtener_desglose_economico(fila: pd.Series) -> dict:
    monto_total_hoja = _parsear_monto(fila.get("Monto Total", 0), 0.0)
    monto_comb = _parsear_monto(fila.get("Monto Combustible", 0), 0.0)
    monto_canon = _parsear_monto(fila.get("Monto Canon Recursos", 0), 0.0)
    if "Monto Adicionales" in fila and str(fila.get("Monto Adicionales", "")).strip() != "":
        monto_adic = _parsear_monto(fila.get("Monto Adicionales"), 0.0)
    else:
        monto_adic = max(0.0, monto_total_hoja - monto_comb - monto_canon)
    total_recursos = monto_comb + monto_canon
    total_unificado = monto_adic + total_recursos
    return {
        "adicionales": monto_adic,
        "combustible_solo": monto_comb,
        "canon": monto_canon,
        "combustible": total_recursos,
        "total": total_unificado,
    }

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
    if 6 <= hora_actual < 13:
        return f"🌅 Buen día, {nombre_str}"
    elif 13 <= hora_actual < 20:
        return f"☀️ Buenas tardes, {nombre_str}"
    else:
        return f"🌙 Buenas noches, {nombre_str}"

def _post_apps_script(payload: dict) -> dict:
    try:
        r = requests.post(URL_APPS_SCRIPT, json=payload, timeout=TIMEOUT_HTTP)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        return {"status": "error", "message": str(e)}

def limpiar_texto_archivo(texto):
    texto = unicodedata.normalize('NFKD', str(texto)).encode('ASCII', 'ignore').decode('utf-8')
    texto = re.sub(r'[^a-zA-Z0-9\s]', '', texto)
    return " ".join(texto.split()).strip()

def nombre_archivo_contratacion_pdf(row: pd.Series) -> str:
    ev_limpio = limpiar_texto_archivo(row.get(COL_TIPO_EV, "Servicio")).replace(" ", "_")
    fec_raw = str(row.get(COL_FECHA, "")).strip()
    try:
        p = fec_raw.split("/")
        fec_corta = f"{p[0]}{p[1]}{p[2][-2:]}"
    except Exception:
        fec_corta = datetime.date.today().strftime("%d%m%y")
    return f"Contratacion_Servicio_Adicional_{ev_limpio}_{fec_corta}.pdf"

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
                try:
                    numeros.append(int(c.split("-")[-1].split("_")[0]))
                except:
                    pass
            if numeros:
                correlativo = max(numeros) + 1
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
            for col_sum in [
                "Cant Jefes", "Cant Subalternos",
                "Jefes Simples", "Subalternos Simples",
                "Jefes Dobles", "Subalternos Dobles",
                "Jefes Triples", "Subalternos Triples",
                "Cant Moviles", "Km Movil", "Litros Combustible",
                "Cant Motos", "Km Motos", "Litros Nafta", "Monto Canon Recursos",
                "Monto Adicionales", "Monto Combustible", "Monto Total"
            ]:
                if col_sum in grupo.columns:
                    total_col = sum(_parsear_monto(v, 0.0) for v in grupo[col_sum])
                    cols_enteras = (
                        "Cant Jefes", "Cant Subalternos",
                        "Jefes Simples", "Subalternos Simples",
                        "Jefes Dobles", "Subalternos Dobles",
                        "Jefes Triples", "Subalternos Triples",
                        "Cant Moviles", "Cant Motos"
                    )
                    val_num = int(total_col) if col_sum in cols_enteras else round(total_col, 2)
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

def _ordenar_df_por_fecha_asc(df: pd.DataFrame, col_fecha: str = COL_FECHA) -> pd.DataFrame:
    if df is None or df.empty or col_fecha not in df.columns:
        return df
    df_c = df.copy()
    fechas_lista = _parsear_fechas_columna(df_c[col_fecha])
    df_c["_fecha_sort"] = fechas_lista.apply(lambda l: min(l) if l else datetime.date.max)
    if COL_ID_SERV in df_c.columns:
        df_c = df_c.sort_values(by=["_fecha_sort", COL_ID_SERV], ascending=[True, True])
    else:
        df_c = df_c.sort_values(by=["_fecha_sort"], ascending=[True])
    return df_c.drop(columns=["_fecha_sort"]).reset_index(drop=True)

def _formatear_hora_rango(h_ini: datetime.time, h_fin: datetime.time) -> str:
    return f"{h_ini.strftime('%H:%M')} a {h_fin.strftime('%H:%M')}"

def _render_dias_y_recursos_evento(
    counter,
    cant_dias: int,
    km_sugerido: float = 0.0,
    tarifas: dict = None,
    key_prefix: str = "ev",
    puede_ver_tarifas: bool = False,
) -> dict:
    if tarifas is None:
        tarifas = cargar_parametros_tarifas()
    p_jefe = float(tarifas["precio_jefe"])
    p_sub = float(tarifas["precio_sub"])
    p_diesel_def = float(tarifas["precio_combustible"])
    p_nafta_def = float(tarifas.get("precio_nafta", PRECIO_NAFTA_DEFAULT))
    p_canon_def = float(tarifas.get("precio_canon_recurso", PRECIO_CANON_RECURSO_DEFAULT))

    if puede_ver_tarifas:
        str_lit.markdown("---")
        with str_lit.expander("⛽ Tarifas de Recursos y Combustible (Valores de Referencia)", expanded=False):
            ct_r1, ct_r2, ct_r3 = str_lit.columns(3)
            with ct_r1:
                precio_diesel = str_lit.number_input(
                    "Infinia Diesel ($/L - Móviles)",
                    min_value=0.0,
                    step=10.0,
                    value=p_diesel_def,
                    format="%.2f",
                    key=f"{key_prefix}_precio_diesel_{counter}",
                )
            with ct_r2:
                precio_nafta = str_lit.number_input(
                    "Nafta Infinia ($/L - Motos)",
                    min_value=0.0,
                    step=10.0,
                    value=p_nafta_def,
                    format="%.2f",
                    key=f"{key_prefix}_precio_nafta_{counter}",
                )
            with ct_r3:
                precio_canon = str_lit.number_input(
                    "Canon por Unidad ($ / mód. 4h)",
                    min_value=0.0,
                    step=500.0,
                    value=p_canon_def,
                    format="%.2f",
                    key=f"{key_prefix}_precio_canon_{counter}",
                )
    else:
        precio_diesel = p_diesel_def
        precio_nafta = p_nafta_def
        precio_canon = p_canon_def

    dias_config = []
    for idx_dia in range(1, cant_dias + 1):
        es_multidia = cant_dias > 1
        etiqueta_dia = f"Día {idx_dia}" if es_multidia else "Datos del Servicio"
        sufijo_campo = f" (Día {idx_dia})" if es_multidia else ""
        str_lit.markdown("---")
        str_lit.markdown(f"### 📅 {etiqueta_dia}")

        c_f1, c_f2, c_f3 = str_lit.columns(3)
        with c_f1:
            f_dia = str_lit.date_input(
                f"Fecha{sufijo_campo}",
                value=datetime.date.today() + datetime.timedelta(days=idx_dia - 1),
                format="DD/MM/YYYY",
                key=f"{key_prefix}_fecha_{idx_dia}_{counter}",
            )
        with c_f2:
            h_ini_dia = str_lit.time_input(
                f"Hora Inicio{sufijo_campo}",
                value=datetime.time(8, 0),
                key=f"{key_prefix}_hini_{idx_dia}_{counter}",
            )
        with c_f3:
            h_fin_dia = str_lit.time_input(
                f"Hora Fin{sufijo_campo}",
                value=datetime.time(12, 0),
                key=f"{key_prefix}_hfin_{idx_dia}_{counter}",
            )

        subtipo_dia = ""
        if es_multidia:
            subtipo_dia = str_lit.text_input(
                f"Detalle / Etapa (Día {idx_dia})",
                placeholder="Ej. Prime Diurno, Tramo Nocturno, Jornada 1...",
                key=f"{key_prefix}_subtipo_{idx_dia}_{counter}",
            )

        horas_d, modulos_d = calcular_monto_y_modulos(h_ini_dia, h_fin_dia)
        nombre_srv_max = _nombre_tipo_servicio_max(modulos_d)
        str_lit.info(f"⏱️ **{etiqueta_dia}:** {horas_d:.1f} hs — Hasta **{nombre_srv_max}**")

        # Selección de efectivos diferenciada en tarjetas visuales por turno (Triple -> Doble -> Simple)
        str_lit.markdown(f"**👮‍♂️ Asignación de Efectivos por Modalidad{sufijo_campo}**")
        jefes_triple = subs_triple = 0
        jefes_doble = subs_doble = 0
        jefes_simple = subs_simple = 0

        if modulos_d >= 3:
            with str_lit.container(border=True):
                str_lit.markdown(
                    "<div class='turno-banner turno-triple'><span>🔴 SERVICIO TRIPLE (12 HORAS)</span><span>3 Módulos</span></div>",
                    unsafe_allow_html=True,
                )
                str_lit.caption("Efectivos que cubren las 12 horas completas.")
                c_t1, c_t2 = str_lit.columns(2)
                with c_t1:
                    jefes_triple = int(str_lit.number_input(
                        f"Oficial Jefe — Triple (12h){sufijo_campo}",
                        min_value=0,
                        step=1,
                        value=0,
                        key=f"{key_prefix}_j_triple_{idx_dia}_{counter}",
                    ))
                with c_t2:
                    subs_triple = int(str_lit.number_input(
                        f"Convencional — Triple (12h){sufijo_campo}",
                        min_value=0,
                        step=1,
                        value=0,
                        key=f"{key_prefix}_s_triple_{idx_dia}_{counter}",
                    ))

        if modulos_d >= 2:
            with str_lit.container(border=True):
                str_lit.markdown(
                    "<div class='turno-banner turno-doble'><span>🔵 SERVICIO DOBLE (8 HORAS)</span><span>2 Módulos</span></div>",
                    unsafe_allow_html=True,
                )
                str_lit.caption("Efectivos que cubren turno doble de 8 horas.")
                c_d1, c_d2 = str_lit.columns(2)
                with c_d1:
                    jefes_doble = int(str_lit.number_input(
                        f"Oficial Jefe — Doble (8h){sufijo_campo}",
                        min_value=0,
                        step=1,
                        value=0,
                        key=f"{key_prefix}_j_doble_{idx_dia}_{counter}",
                    ))
                with c_d2:
                    subs_doble = int(str_lit.number_input(
                        f"Convencional — Doble (8h){sufijo_campo}",
                        min_value=0,
                        step=1,
                        value=0,
                        key=f"{key_prefix}_s_doble_{idx_dia}_{counter}",
                    ))

        with str_lit.container(border=True):
            str_lit.markdown(
                "<div class='turno-banner turno-simple'><span>🟢 SERVICIO SIMPLE (4 HORAS)</span><span>1 Módulo</span></div>",
                unsafe_allow_html=True,
            )
            str_lit.caption("Efectivos que cubren un solo módulo de 4 horas.")
            c_s1, c_s2 = str_lit.columns(2)
            with c_s1:
                jefes_simple = int(str_lit.number_input(
                    f"Oficial Jefe — Simple (4h){sufijo_campo}",
                    min_value=0,
                    step=1,
                    value=0,
                    key=f"{key_prefix}_j_simple_{idx_dia}_{counter}",
                ))
            with c_s2:
                subs_simple = int(str_lit.number_input(
                    f"Convencional — Simple (4h){sufijo_campo}",
                    min_value=0,
                    step=1,
                    value=0,
                    key=f"{key_prefix}_s_simple_{idx_dia}_{counter}",
                ))

        # Índice 0 = Simple (x1), Índice 1 = Doble (x2), Índice 2 = Triple (x3)
        jefes_d = [jefes_simple, jefes_doble, jefes_triple]
        subs_d = [subs_simple, subs_doble, subs_triple]
        monto_adic_d = calcular_monto_total(jefes_d, subs_d, p_jefe, p_sub)

        str_lit.markdown(f"**🚓 Asignación de Recursos Logísticos{sufijo_campo}**")
        key_km_mov = f"{key_prefix}_km_mov_{idx_dia}_{counter}"
        key_km_mot = f"{key_prefix}_km_mot_{idx_dia}_{counter}"
        key_km_sync = f"{key_prefix}_km_sync_{idx_dia}_{counter}"
        if km_sugerido > 0 and str_lit.session_state.get(key_km_sync) != km_sugerido:
            str_lit.session_state[key_km_mov] = float(km_sugerido)
            str_lit.session_state[key_km_mot] = float(km_sugerido)
            str_lit.session_state[key_km_sync] = float(km_sugerido)

        col_mov, col_mot = str_lit.columns(2)
        with col_mov:
            with str_lit.container(border=True):
                str_lit.markdown("**🚙 Móviles (Camioneta / Auto)**")
                str_lit.caption("Consumo: 1 L Infinia Diesel c/ 5 km")
                mov_d = str_lit.number_input(
                    f"Cant. Móviles{sufijo_campo}",
                    min_value=0,
                    step=1,
                    value=0,
                    key=f"{key_prefix}_mov_{idx_dia}_{counter}",
                )
                km_mov_d = str_lit.number_input(
                    f"Km ida y vuelta Móvil{sufijo_campo}",
                    min_value=0.0,
                    step=1.0,
                    value=float(km_sugerido) if km_sugerido > 0 else 0.0,
                    format="%.1f",
                    key=key_km_mov,
                )

        with col_mot:
            with str_lit.container(border=True):
                str_lit.markdown("**🏍️ Motocicletas**")
                str_lit.caption("Consumo: 1 L Nafta Infinia c/ 10 km")
                mot_d = str_lit.number_input(
                    f"Cant. Motos{sufijo_campo}",
                    min_value=0,
                    step=1,
                    value=0,
                    key=f"{key_prefix}_mot_{idx_dia}_{counter}",
                )
                km_mot_d = str_lit.number_input(
                    f"Km ida y vuelta Moto{sufijo_campo}",
                    min_value=0.0,
                    step=1.0,
                    value=float(km_sugerido) if km_sugerido > 0 else 0.0,
                    format="%.1f",
                    key=key_km_mot,
                )

        calc_rec_d = calcular_recursos_logisticos(
            cant_moviles=mov_d,
            km_moviles=km_mov_d,
            precio_diesel=precio_diesel,
            cant_motos=mot_d,
            km_motos=km_mot_d,
            precio_nafta=precio_nafta,
            modulos=modulos_d,
            precio_canon_modulo=precio_canon,
        )
        subtotal_d = monto_adic_d + calc_rec_d["monto_recursos_total"]

        detalle_rec_txt = "Sin recursos logísticos"
        if calc_rec_d["total_unidades"] > 0:
            partes_u = []
            if mov_d > 0:
                partes_u.append(f"{mov_d} mov. ({calc_rec_d['litros_diesel']:.2f} L Diesel)")
            if mot_d > 0:
                partes_u.append(f"{mot_d} moto(s) ({calc_rec_d['litros_nafta']:.2f} L Nafta)")
            detalle_rec_txt = (
                f"Recursos: ${calc_rec_d['monto_recursos_total']:,.2f} "
                f"[Comb: ${calc_rec_d['monto_combustible_solo']:,.2f} + Canon ({calc_rec_d['total_unidades']} u. × {modulos_d} mód.): ${calc_rec_d['monto_canon']:,.2f} | {' + '.join(partes_u)}]"
            )

        partes_ef_txt = []
        if (jefes_triple + subs_triple) > 0:
            partes_ef_txt.append(f"Triple: {jefes_triple} J / {subs_triple} Conv.")
        if (jefes_doble + subs_doble) > 0:
            partes_ef_txt.append(f"Doble: {jefes_doble} J / {subs_doble} Conv.")
        if (jefes_simple + subs_simple) > 0:
            partes_ef_txt.append(f"Simple: {jefes_simple} J / {subs_simple} Conv.")
        detalle_ef_str = " | ".join(partes_ef_txt) if partes_ef_txt else "0 efectivos"

        titulo_sub_box = f"SUBTOTAL DÍA {idx_dia}" if es_multidia else "SUBTOTAL DEL SERVICIO"
        str_lit.markdown(
            f"""
            <div class="monto-box" style="margin-top: 6px; margin-bottom: 8px; border-left-color: #003366;">
                <div style="font-size: 0.72rem; color: #64748b; font-weight: 600;">{titulo_sub_box} ({f_dia.strftime('%d/%m/%Y')})</div>
                <div style="font-size: 1.1rem; font-weight: 700; color: #002060;">${subtotal_d:,.2f}</div>
                <div style="font-size: 0.72rem; color: #475569; margin-top: 2px;">
                    Adicionales: ${monto_adic_d:,.2f} ({detalle_ef_str}) | {detalle_rec_txt}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        dias_config.append(
            {
                "num_dia": idx_dia,
                "fecha": f_dia,
                "fecha_str": f_dia.strftime("%d/%m/%Y"),
                "horario_str": _formatear_hora_rango(h_ini_dia, h_fin_dia),
                "subtipo": subtipo_dia.strip(),
                "horas": horas_d,
                "modulos": modulos_d,
                "jefes_por_mod": jefes_d,
                "subs_por_mod": subs_d,
                "jefes_simples": jefes_simple,
                "subs_simples": subs_simple,
                "jefes_dobles": jefes_doble,
                "subs_dobles": subs_doble,
                "jefes_triples": jefes_triple,
                "subs_triples": subs_triple,
                "total_jefes": sum(jefes_d),
                "total_subs": sum(subs_d),
                "monto_adicionales": monto_adic_d,
                "cant_moviles": calc_rec_d["cant_moviles"],
                "km_moviles": calc_rec_d["km_moviles"],
                "precio_diesel": calc_rec_d["precio_diesel"],
                "litros_diesel": calc_rec_d["litros_diesel"],
                "monto_diesel": calc_rec_d["monto_diesel"],
                "cant_motos": calc_rec_d["cant_motos"],
                "km_motos": calc_rec_d["km_motos"],
                "precio_nafta": calc_rec_d["precio_nafta"],
                "litros_nafta": calc_rec_d["litros_nafta"],
                "monto_nafta": calc_rec_d["monto_nafta"],
                "total_unidades": calc_rec_d["total_unidades"],
                "precio_canon_modulo": calc_rec_d["precio_canon_modulo"],
                "monto_canon": calc_rec_d["monto_canon"],
                "monto_combustible_solo": calc_rec_d["monto_combustible_solo"],
                "monto_combustible": calc_rec_d["monto_recursos_total"],
                "subtotal_dia": subtotal_d,
            }
        )

    total_adic = sum(d["monto_adicionales"] for d in dias_config)
    total_comb_solo = sum(d["monto_combustible_solo"] for d in dias_config)
    total_canon = sum(d["monto_canon"] for d in dias_config)
    total_recursos = sum(d["monto_combustible"] for d in dias_config)
    total_unificado = total_adic + total_recursos
    total_jefes = sum(d["total_jefes"] for d in dias_config)
    total_subs = sum(d["total_subs"] for d in dias_config)
    total_moviles = sum(d["cant_moviles"] for d in dias_config)
    total_motos = sum(d["cant_motos"] for d in dias_config)
    total_litros_diesel = sum(d["litros_diesel"] for d in dias_config)
    total_litros_nafta = sum(d["litros_nafta"] for d in dias_config)

    str_lit.markdown(
        f"""
        <div class="monto-box" style="margin-bottom: 12px;">
            <div style="font-size: 0.72rem; color: #64748b; font-weight: 600;">💰 MONTO TOTAL UNIFICADO ({cant_dias} {'DÍAS' if cant_dias > 1 else 'DÍA'})</div>
            <div class="monto-total">${total_unificado:,.2f}</div>
            <div style="font-size: 0.72rem; color: #475569; margin-top: 2px;">
                Adicionales: ${total_adic:,.2f} | Combustible: ${total_comb_solo:,.2f} | Canon Recursos: ${total_canon:,.2f} | Efectivos: {total_jefes + total_subs} ({total_jefes} J / {total_subs} Conv.) | Móviles: {total_moviles} | Motos: {total_motos}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    return {
        "dias": dias_config,
        "precio_diesel": precio_diesel,
        "precio_nafta": precio_nafta,
        "precio_canon": precio_canon,
        "total_adicionales": total_adic,
        "total_combustible_solo": total_comb_solo,
        "total_canon": total_canon,
        "total_combustible": total_recursos,
        "total_unificado": total_unificado,
        "total_jefes": total_jefes,
        "total_subs": total_subs,
        "total_moviles": total_moviles,
        "total_motos": total_motos,
        "total_litros_diesel": total_litros_diesel,
        "total_litros_nafta": total_litros_nafta,
    }

def _construir_resumen_preview_evento(
    regional: str,
    dependencia: str,
    tipo_evento: str,
    predio: str,
    organizador: str,
    cuil_org: str,
    pagador: str,
    cuil_pag: str,
    observaciones: str,
    resumen_calc: dict,
) -> str:
    dias = resumen_calc["dias"]
    cant_dias = len(dias)
    lineas_dias = []
    for d in dias:
        etq_sub = f" ({d['subtipo']})" if d["subtipo"] else ""
        rec_items = []
        if d["cant_moviles"] > 0:
            rec_items.append(f"{d['cant_moviles']} móvil(es) / {d['km_moviles']:.1f} km / {d['litros_diesel']:.2f} L Diesel")
        if d["cant_motos"] > 0:
            rec_items.append(f"{d['cant_motos']} moto(s) / {d['km_motos']:.1f} km / {d['litros_nafta']:.2f} L Nafta")
        if d["total_unidades"] > 0:
            rec_items.append(f"Canon {d['total_unidades']} u. × {d['modulos']} mód.: ${d['monto_canon']:,.2f}")
        rec_str = (" | " + " + ".join(rec_items) + f" (Total Rec.: ${d['monto_combustible']:,.2f})") if rec_items else ""

        turnos_ef = []
        if (d.get("jefes_triples", 0) + d.get("subs_triples", 0)) > 0:
            turnos_ef.append(f"Triple: {d['jefes_triples']} Jefe + {d['subs_triples']} Conv.")
        if (d.get("jefes_dobles", 0) + d.get("subs_dobles", 0)) > 0:
            turnos_ef.append(f"Doble: {d['jefes_dobles']} Jefe + {d['subs_dobles']} Conv.")
        if (d.get("jefes_simples", 0) + d.get("subs_simples", 0)) > 0:
            turnos_ef.append(f"Simple: {d['jefes_simples']} Jefe + {d['subs_simples']} Conv.")
        ef_str = " | ".join(turnos_ef) if turnos_ef else f"{d['total_jefes']} Jefes + {d['total_subs']} Conv."

        prefijo_dia = f"Día {d['num_dia']} ({d['fecha_str']}){etq_sub}" if cant_dias > 1 else f"Fecha ({d['fecha_str']})"
        lineas_dias.append(
            f"• <b>{prefijo_dia}:</b> {d['horario_str']} | "
            f"{ef_str} (${d['monto_adicionales']:,.2f}){rec_str}"
        )
    bloque_dias_html = "<br>".join(lineas_dias)
    obs_txt = observaciones.strip() if observaciones and observaciones.strip() else "Sin observaciones"

    return (
        f"<b>Regional / Dependencia:</b> {regional} - {dependencia}<br>"
        f"<b>Evento:</b> {tipo_evento} ({cant_dias} {'días' if cant_dias > 1 else 'día'})<br>"
        f"<b>Predio / Lugar:</b> {predio}<br>"
        f"<b>Organizador:</b> {organizador} (CUIL/CUIT: {cuil_org})<br>"
        f"<b>Pagador:</b> {pagador} (CUIL/CUIT: {cuil_pag})<br>"
        f"<hr style='margin:6px 0; border:none; border-top:1px solid #fde68a;'>"
        f"{bloque_dias_html}<br>"
        f"<hr style='margin:6px 0; border:none; border-top:1px solid #fde68a;'>"
        f"<b>Subtotal Adicionales:</b> ${resumen_calc['total_adicionales']:,.2f} | "
        f"<b>Combustible:</b> ${resumen_calc['total_combustible_solo']:,.2f} | "
        f"<b>Canon Recursos:</b> ${resumen_calc['total_canon']:,.2f}<br>"
        f"<b>💰 MONTO TOTAL UNIFICADO:</b> <span style='color:#1e7e34; font-weight:700;'>${resumen_calc['total_unificado']:,.2f}</span><br>"
        f"<b>Observaciones:</b> {obs_txt}"
    )

def descargar_imagen_drive(url: str):
    if not url or not str(url).startswith("http"):
        return None
    match = re.search(r'(?:/d/|id=)([a-zA-Z0-9_-]+)', str(url))
    if not match:
        return None
    file_id = match.group(1)
    try:
        _, drive_service = conectar_google()
        request = drive_service.files().get_media(fileId=file_id)
        file_bytes = BytesIO(request.execute())
        return file_bytes
    except Exception as e:
        logger.error(f"Error descargando archivo de Drive ({file_id}): {e}")
        return None

def extraer_imagenes_adjunto_drive(url: str, max_paginas_pdf: int = 3) -> list[Image.Image]:
    """Devuelve lista de imágenes PIL desde Drive, ya sea archivo imagen (JPG/PNG) o PDF renderizado."""
    raw_io = descargar_imagen_drive(url)
    if not raw_io:
        return []
    raw_bytes = raw_io.getvalue()
    if not raw_bytes:
        return []

    if raw_bytes[:5] == b"%PDF-" and fitz is not None:
        imagenes_pdf = []
        try:
            doc = fitz.open(stream=raw_bytes, filetype="pdf")
            for idx_p in range(min(len(doc), max_paginas_pdf)):
                page = doc[idx_p]
                pix = page.get_pixmap(dpi=180, alpha=False)
                img_p = Image.open(BytesIO(pix.tobytes("png"))).convert("RGB")
                imagenes_pdf.append(img_p)
            doc.close()
        except Exception as e:
            logger.error(f"Error renderizando PDF adjunto a imagen: {e}")
        return imagenes_pdf

    try:
        img = Image.open(BytesIO(raw_bytes))
        if img.mode in ("RGBA", "P", "LA"):
            img = img.convert("RGB")
        return [img]
    except Exception as e:
        logger.error(f"Error abriendo imagen adjunta: {e}")
        return []

def generar_url_asistencia_servicio(id_servicio: str) -> str:
    base = str(URL_APPS_SCRIPT or "").strip()
    id_limpio = str(id_servicio or "").strip()
    if not base or not id_limpio:
        return ""
    sep = "&" if "?" in base else "?"
    return f"{base}{sep}{urlencode({'id_servicio': id_limpio})}"

def generar_url_liquidacion_qr(id_servicio: str) -> str:
    base = str(URL_APPS_SCRIPT or "").strip()
    id_limpio = str(id_servicio or "").strip()
    if not base or not id_limpio:
        return base
    sep = "&" if "?" in base else "?"
    return f"{base}{sep}{urlencode({'action': 'liquidar_qr', 'id_servicio': id_limpio})}"

def generar_qr_bytes(url: str) -> BytesIO:
    qr = qrcode.QRCode(version=1, box_size=10, border=1)
    qr.add_data(url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#002060", back_color="white")
    buf = BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf

# --- GENERADOR DE PDF INDIVIDUAL ---
def _montos_reales_fila(fila_s: pd.Series) -> tuple[float, float, float]:
    desg = _obtener_desglose_economico(fila_s)
    return desg["adicionales"], desg["combustible"], desg["total"]

def generar_pdf_servicio(row: pd.Series, df_todos: pd.DataFrame = None) -> str:
    id_actual = str(row.get(COL_ID_SERV, '')).strip()
    id_base = re.sub(r'_D\d+$', '', id_actual)

    filas_evento = []
    if df_todos is not None and not df_todos.empty and COL_ID_SERV in df_todos.columns:
        df_hermanas = df_todos[
            df_todos[COL_ID_SERV].astype(str).str.strip().apply(lambda x: re.sub(r'_D\d+$', '', x)) == id_base
        ].copy()
        if len(df_hermanas) > 1:
            df_hermanas = df_hermanas.sort_values(by=COL_ID_SERV)
            filas_evento = [r for _, r in df_hermanas.iterrows()]

    if not filas_evento:
        filas_evento = [row]

    es_multidia = len(filas_evento) > 1
    row_base = filas_evento[0]

    def _limpiar_pdf_indiv(t):
        if t is None:
            return ""
        s = unicodedata.normalize("NFKD", str(t)).encode("latin-1", "ignore").decode("latin-1")
        return " ".join(s.split()).strip()

    def _etiqueta_modulo_pdf(mod_val):
        m = int(_parsear_monto(mod_val, 1))
        if m >= 3:
            return "Triple (12h)"
        elif m == 2:
            return "Doble (8h)"
        return "Simple (4h)"

    pdf = FPDF()
    pdf.add_page()

    pdf.set_fill_color(0, 32, 96)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("helvetica", "B", 11)
    reg_titulo = _limpiar_pdf_indiv(row_base.get(COL_REGIONAL, "REGIONAL QUINTA")).upper()
    pdf.cell(0, 14, f"POLICIA DE LA PROVINCIA DE LA RIOJA - {reg_titulo}", ln=True, align="C", fill=True)

    pdf.ln(4)
    pdf.set_text_color(0, 0, 0)
    pdf.set_font("helvetica", "B", 14)
    pdf.cell(0, 7, "INFORME DE SERVICIO ADICIONAL", ln=True, align="C")

    pdf.set_font("helvetica", "I", 9.5)
    pdf.set_text_color(80, 80, 80)
    sub_id = f"ID de Solicitud: {_limpiar_pdf_indiv(id_base)}"
    if es_multidia:
        sub_id += f" ({len(filas_evento)} Jornadas)"
    pdf.cell(0, 5, sub_id, ln=True, align="C")
    pdf.set_text_color(0, 0, 0)
    pdf.ln(3)

    def seccion_titulo(t):
        pdf.ln(3)
        pdf.set_fill_color(0, 32, 96)
        pdf.set_text_color(255, 255, 255)
        pdf.set_font("helvetica", "B", 9.5)
        pdf.cell(0, 6.5, f"  {_limpiar_pdf_indiv(t)}", ln=True, fill=True)
        pdf.set_text_color(0, 0, 0)

    def fila_tabla(k1, v1, k2="", v2=""):
        pdf.set_fill_color(240, 244, 248)
        pdf.set_font("helvetica", "B", 8.5)
        if k2:
            pdf.cell(45, 6, f" {_limpiar_pdf_indiv(k1)}", 1, 0, "L", True)
            pdf.set_font("helvetica", "", 8.5)
            pdf.cell(50, 6, f" {_limpiar_pdf_indiv(v1)[:30]}", 1, 0, "L")
            pdf.set_font("helvetica", "B", 8.5)
            pdf.cell(45, 6, f" {_limpiar_pdf_indiv(k2)}", 1, 0, "L", True)
            pdf.set_font("helvetica", "", 8.5)
            pdf.cell(50, 6, f" {_limpiar_pdf_indiv(v2)[:30]}", 1, 1, "L")
        else:
            pdf.cell(45, 6, f" {_limpiar_pdf_indiv(k1)}", 1, 0, "L", True)
            pdf.set_font("helvetica", "", 8.5)
            pdf.cell(145, 6, f" {_limpiar_pdf_indiv(v1)}", 1, 1, "L")

    def fila_completa(k, v):
        pdf.set_fill_color(240, 244, 248)
        pdf.set_font("helvetica", "B", 8.5)
        pdf.cell(45, 6, f" {_limpiar_pdf_indiv(k)}", 1, 0, "L", True)
        pdf.set_font("helvetica", "", 8.5)
        pdf.cell(145, 6, f" {_limpiar_pdf_indiv(v)[:92]}", 1, 1, "L")

    seccion_titulo("1. DATOS GENERALES DEL EVENTO")
    fechas_unidas = " y ".join(dict.fromkeys([str(r.get(COL_FECHA, "")).strip() for r in filas_evento if str(r.get(COL_FECHA, "")).strip()]))
    horarios_unidos = " / ".join(dict.fromkeys([str(r.get(COL_HORARIO, "")).replace(" hs", "").strip() for r in filas_evento if str(r.get(COL_HORARIO, "")).strip()]))
    tipos_unidos = " / ".join(dict.fromkeys([str(r.get(COL_TIPO_EV, "")).strip() for r in filas_evento if str(r.get(COL_TIPO_EV, "")).strip()]))

    fila_tabla("Regional", row_base.get(COL_REGIONAL, ""), "Dependencia", row_base.get(COL_DEP, ""))
    fila_tabla("Fecha(s)", fechas_unidas, "Horario(s)", horarios_unidos)
    fila_completa("Tipo de Evento", tipos_unidos)
    fila_completa("Ubicacion / Predio", str(row_base.get(COL_UBI, "")))
    fila_completa("Organizador", str(row_base.get(COL_ORGANIZADOR, "")))

    obs_texto = str(row_base.get(COL_OBS, "")).strip()
    if obs_texto:
        fila_completa("Observaciones", obs_texto)

    seccion_titulo("2. RECURSOS HUMANOS (SERVICIOS ASIGNADOS)")

    total_adic_evento = 0.0
    total_rec_evento = 0.0
    total_canon_evento = 0.0
    total_jefes_ev = 0
    total_subs_ev = 0
    total_moviles_ev = 0
    total_km_mov_ev = 0.0
    total_litros_diesel_ev = 0.0
    total_motos_ev = 0
    total_km_mot_ev = 0.0
    total_litros_nafta_ev = 0.0

    for idx_dia, r_dia in enumerate(filas_evento, start=1):
        desg_d = _obtener_desglose_economico(r_dia)
        adic_d = desg_d["adicionales"]
        rec_d = desg_d["combustible"]
        total_adic_evento += adic_d
        total_rec_evento += rec_d
        total_canon_evento += desg_d["canon"]

        j_d = int(_parsear_monto(r_dia.get("Cant Jefes", 0), 0))
        s_d = int(_parsear_monto(r_dia.get("Cant Subalternos", 0), 0))
        j_tri = int(_parsear_monto(r_dia.get("Jefes Triples", 0), 0))
        s_tri = int(_parsear_monto(r_dia.get("Subalternos Triples", 0), 0))
        j_dob = int(_parsear_monto(r_dia.get("Jefes Dobles", 0), 0))
        s_dob = int(_parsear_monto(r_dia.get("Subalternos Dobles", 0), 0))
        j_sim = int(_parsear_monto(r_dia.get("Jefes Simples", 0), 0))
        s_sim = int(_parsear_monto(r_dia.get("Subalternos Simples", 0), 0))

        mov_d = int(_parsear_monto(r_dia.get("Cant Moviles", 0), 0))
        km_mov_d = _parsear_monto(r_dia.get("Km Movil", 0), 0.0)
        lit_d = _parsear_monto(r_dia.get("Litros Combustible", 0), 0.0)
        mot_d = int(_parsear_monto(r_dia.get("Cant Motos", 0), 0))
        km_mot_d = _parsear_monto(r_dia.get("Km Motos", 0), 0.0)
        lit_nafta_d = _parsear_monto(r_dia.get("Litros Nafta", 0), 0.0)
        mod_d = int(_parsear_monto(r_dia.get("Modulos", r_dia.get("Módulos", 1)), 1))

        total_jefes_ev += j_d
        total_subs_ev += s_d
        total_moviles_ev += mov_d
        total_km_mov_ev += km_mov_d
        total_litros_diesel_ev += lit_d
        total_motos_ev += mot_d
        total_km_mot_ev += km_mot_d
        total_litros_nafta_ev += lit_nafta_d

        id_dia_str = str(r_dia.get(COL_ID_SERV, id_base)).strip()
        fec_d = str(r_dia.get(COL_FECHA, "")).strip()
        hor_d = str(r_dia.get(COL_HORARIO, "")).replace(" hs", "").strip()

        pdf.set_fill_color(230, 236, 245)
        pdf.set_font("helvetica", "B", 8.5)
        encabezado_dia = f" DIA {idx_dia}: {_limpiar_pdf_indiv(fec_d)} ({_limpiar_pdf_indiv(hor_d)}) - {_limpiar_pdf_indiv(id_dia_str)} | Adicionales: ${adic_d:,.2f}"
        pdf.cell(190, 6, encabezado_dia, 1, 1, "L", True)

        pdf.set_fill_color(240, 244, 248)
        pdf.cell(95, 6, " Tipo de Servicio (Orden Mayor a Menor)", 1, 0, "L", True)
        pdf.cell(47.5, 6, " Jefes", 1, 0, "L", True)
        pdf.cell(47.5, 6, " Convencionales", 1, 1, "L", True)

        pdf.set_font("helvetica", "", 8.5)
        filas_turnos = []
        if (j_tri + s_tri) > 0:
            filas_turnos.append(("Servicio Triple (12h)", j_tri, s_tri))
        if (j_dob + s_dob) > 0:
            filas_turnos.append(("Servicio Doble (8h)", j_dob, s_dob))
        if (j_sim + s_sim) > 0:
            filas_turnos.append(("Servicio Simple (4h)", j_sim, s_sim))
        if not filas_turnos:
            filas_turnos.append((f"Servicio {_etiqueta_modulo_pdf(mod_d)}", j_d, s_d))

        for etq_t, jt_v, st_v in filas_turnos:
            pdf.cell(95, 6, f" {etq_t}", 1, 0, "L")
            pdf.cell(47.5, 6, f" {jt_v}", 1, 0, "L")
            pdf.cell(47.5, 6, f" {st_v}", 1, 1, "L")

    fila_tabla(
        "Total Efectivos",
        f"{total_jefes_ev + total_subs_ev} ({total_jefes_ev} J / {total_subs_ev} Conv.)",
        "Subtotal Adicionales",
        f"${total_adic_evento:,.2f}",
    )

    tiene_logistica = (total_moviles_ev > 0 or total_motos_ev > 0 or total_rec_evento > 0)
    num_sec = 3

    if tiene_logistica:
        seccion_titulo(f"{num_sec}. RECURSOS LOGISTICOS (MOVILES, MOTOS Y COMBUSTIBLE)")
        num_sec += 1
        if total_moviles_ev > 0:
            fila_tabla(
                "Moviles Asignados",
                f"{total_moviles_ev} ({total_km_mov_ev:.1f} km)",
                "Diesel (1L / 5km)",
                f"{total_litros_diesel_ev:.2f} L Infinia Diesel",
            )
        if total_motos_ev > 0:
            fila_tabla(
                "Motos Asignadas",
                f"{total_motos_ev} ({total_km_mot_ev:.1f} km)",
                "Nafta (1L / 10km)",
                f"{total_litros_nafta_ev:.2f} L Nafta Infinia",
            )
        if total_canon_evento > 0:
            fila_tabla(
                "Canon por Recursos",
                f"{total_moviles_ev + total_motos_ev} unidad(es)",
                "Subtotal Canon",
                f"${total_canon_evento:,.2f}",
            )
        fila_completa("Subtotal Recursos y Combustible", f"${total_rec_evento:,.2f}")

    pdf.ln(2)
    pdf.set_font("helvetica", "B", 9.5)
    pdf.set_fill_color(232, 245, 233)
    lbl_total_pdf = " MONTO TOTAL UNIFICADO" if tiene_logistica else " MONTO TOTAL DEL SERVICIO"
    pdf.cell(65, 7, lbl_total_pdf, 1, 0, "L", True)
    pdf.cell(125, 7, f" ${(total_adic_evento + total_rec_evento):,.2f}", 1, 1, "L", True)

    seccion_titulo(f"{num_sec}. DATOS DE FACTURACION Y PAGO")
    num_sec += 1
    fila_completa("Pagado por", str(row_base.get("Pagador", "")))
    fila_completa("CUIL / CUIT Facturacion", str(row_base.get("CUIL Pagador", "")))

    seccion_titulo(f"{num_sec}. DOCUMENTACION ADJUNTA (GOOGLE DRIVE)")
    col_hab = next((c for c in row_base.index if "Enlace Habilitación" in str(c)), "Enlace Habilitación")
    col_comp = next((c for c in row_base.index if "Enlace Comprobante" in str(c)), "Enlace Comprobante")
    col_cont = next((c for c in row_base.index if "Enlace Contrato" in str(c)), "Enlace Contrato")

    url_hab = str(row_base.get(col_hab, "")).strip()
    url_comp = str(row_base.get(col_comp, "")).strip()
    url_cont = str(row_base.get(col_cont, "")).strip()

    def link_pdf(etiqueta, url):
        pdf.set_fill_color(240, 244, 248)
        pdf.set_font("helvetica", "B", 8.5)
        pdf.cell(45, 6, f" {_limpiar_pdf_indiv(etiqueta)}", 1, 0, "L", True)
        pdf.set_font("helvetica", "", 8.5)
        if url.startswith("http"):
            pdf.set_text_color(0, 102, 204)
            pdf.cell(145, 6, " [ Ver Documento ]", 1, 1, "L", link=url)
            pdf.set_text_color(0, 0, 0)
        else:
            pdf.set_text_color(120, 120, 120)
            pdf.cell(145, 6, " No adjuntado", 1, 1, "L")
            pdf.set_text_color(0, 0, 0)

    link_pdf("Habilitacion Municipal", url_hab)
    link_pdf("Comprobante de Pago", url_comp)
    link_pdf("Contrato", url_cont)

    def incrustar_imagen(titulo, url):
        if not url or not str(url).startswith("http"):
            return
        imagenes = extraer_imagenes_adjunto_drive(url)
        if not imagenes:
            return
        for num_pag, img in enumerate(imagenes, start=1):
            try:
                pdf.add_page()
                pdf.set_font("helvetica", "B", 12)
                pdf.set_text_color(0, 32, 96)
                suf_pag = f" (PAG. {num_pag}/{len(imagenes)})" if len(imagenes) > 1 else ""
                pdf.cell(0, 10, f"ANEXO: {_limpiar_pdf_indiv(titulo).upper()}{suf_pag}", ln=True, align="center")
                pdf.ln(5)
                ancho_max = 190
                ancho_img, alto_img = img.size
                proporcion = alto_img / ancho_img
                alto_render = ancho_max * proporcion
                if alto_render > 250:
                    alto_render = 250
                    ancho_max = alto_render / proporcion
                x = (210 - ancho_max) / 2
                tmp_img = tempfile.NamedTemporaryFile(delete=False, suffix=".jpg")
                img.save(tmp_img.name, format="JPEG", quality=88)
                pdf.image(tmp_img.name, x=x, y=pdf.get_y(), w=ancho_max, h=alto_render)
                os.unlink(tmp_img.name)
            except Exception as e:
                logger.error(f"Error incrustando imagen/PDF en reporte: {e}")
                pdf.set_font("helvetica", "I", 10)
                pdf.cell(0, 10, " [ No se pudo incrustar el documento ] ", ln=True, align="center")

    if url_comp.startswith("http"):
        incrustar_imagen("Comprobante de Pago", url_comp)
    if url_hab.startswith("http"):
        incrustar_imagen("Habilitacion Municipal", url_hab)
    if url_cont.startswith("http"):
        incrustar_imagen("Contrato", url_cont)

    tmp_pdf = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
    pdf.output(tmp_pdf.name)
    return tmp_pdf.name

# --- GENERADOR DE PDF CONSOLIDADO DE SERVICIOS (APROBADO Y FORMAL) ---
def _texto_pdf_seguro(texto) -> str:
    if texto is None:
        return ""
    s = unicodedata.normalize("NFKD", str(texto)).encode("latin-1", "ignore").decode("latin-1")
    return " ".join(s.split()).strip()


def _ajustar_texto_celda(pdf: FPDF, texto: str, ancho_celda: float) -> str:
    txt = _texto_pdf_seguro(texto)
    ancho_util = max(8.0, ancho_celda - 3.0)
    if pdf.get_string_width(txt) <= ancho_util:
        return txt
    while len(txt) > 1 and pdf.get_string_width(txt + "..") > ancho_util:
        txt = txt[:-1]
    return (txt + "..") if txt else ""


def _obtener_valor_asist(fila_ef: pd.Series, candidatos: list) -> str:
    for col in candidatos:
        if col in fila_ef.index:
            val = fila_ef.get(col)
            if val is not None and str(val).strip() != "" and str(val).strip().lower() != "nan":
                return str(val).strip()
    mapa_norm = {
        unicodedata.normalize("NFKD", str(c).strip().lower())
        .encode("latin-1", "ignore")
        .decode("latin-1"): c
        for c in fila_ef.index
    }
    for cand in candidatos:
        k = (
            unicodedata.normalize("NFKD", str(cand).strip().lower())
            .encode("latin-1", "ignore")
            .decode("latin-1")
        )
        if k in mapa_norm:
            val = fila_ef.get(mapa_norm[k])
            if val is not None and str(val).strip() != "" and str(val).strip().lower() != "nan":
                return str(val).strip()
    return ""


def generar_pdf_consolidado(
    df_servicios: pd.DataFrame,
    df_asist: pd.DataFrame = None,
    titulo_rango: str = "TODOS LOS PERÍODOS",
    df_total: pd.DataFrame = None,
) -> str:
    df_orden = _ordenar_df_por_fecha_asc(df_servicios, COL_FECHA)

    pdf = FPDF(orientation="L", unit="mm", format="A4")
    pdf.set_margins(left=10, top=10, right=10)
    pdf.set_auto_page_break(auto=True, margin=14)
    pdf.add_page()

    ancho_util_pagina = pdf.w - pdf.l_margin - pdf.r_margin

    pdf.set_fill_color(0, 32, 96)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("helvetica", "B", 13)
    pdf.cell(
        ancho_util_pagina,
        9,
        _texto_pdf_seguro("POLICÍA DE LA PROVINCIA DE LA RIOJA - PLANILLA CONSOLIDADA DE SERVICIOS ADICIONALES"),
        ln=True,
        align="C",
        fill=True,
    )

    pdf.set_fill_color(0, 51, 102)
    pdf.set_font("helvetica", "B", 9)
    fecha_emision = datetime.datetime.now().strftime("%d/%m/%Y %H:%M hs")
    pdf.cell(
        ancho_util_pagina,
        6.5,
        _texto_pdf_seguro(f"FILTRO / PERÍODO: {titulo_rango.upper()}   |   EMISIÓN: {fecha_emision}"),
        ln=True,
        align="C",
        fill=True,
    )
    pdf.ln(3)

    total_servicios = len(df_orden)
    total_jefes = 0
    total_subs = 0
    total_moviles = 0
    total_motos = 0
    total_litros_diesel = 0.0
    total_litros_nafta = 0.0
    total_adicionales = 0.0
    total_combustible = 0.0
    total_monto = 0.0
    for _, r in df_orden.iterrows():
        total_jefes += int(_parsear_monto(r.get("Cant Jefes", 0), 0))
        total_subs += int(_parsear_monto(r.get("Cant Subalternos", 0), 0))
        total_moviles += int(_parsear_monto(r.get("Cant Moviles", 0), 0))
        total_motos += int(_parsear_monto(r.get("Cant Motos", 0), 0))
        total_litros_diesel += _parsear_monto(r.get("Litros Combustible", 0), 0.0)
        total_litros_nafta += _parsear_monto(r.get("Litros Nafta", 0), 0.0)
        desglose = _obtener_desglose_economico(r)
        total_adicionales += desglose["adicionales"]
        total_combustible += desglose["combustible"]
        total_monto += desglose["total"]

    pdf.set_fill_color(240, 244, 248)
    pdf.set_text_color(0, 32, 96)
    pdf.set_font("helvetica", "B", 8.5)
    resumen_txt = (
        f"   Servicios: {total_servicios}   |   "
        f"Efectivos: {total_jefes + total_subs} ({total_jefes} J / {total_subs} C)   |   "
        f"Unidades: {total_moviles} mov / {total_motos} mot   |   "
        f"Adicionales: ${total_adicionales:,.2f}   |   "
        f"Recursos/Comb: ${total_combustible:,.2f}   |   "
        f"TOTAL GENERAL: ${total_monto:,.2f}"
    )
    pdf.cell(ancho_util_pagina, 7, _texto_pdf_seguro(resumen_txt), border=1, ln=True, align="C", fill=True)
    pdf.ln(3)

    columnas_cfg = [
        ("ID Servicio", 25, "L"),
        ("Fecha", 19, "C"),
        ("Dependencia", 29, "L"),
        ("Evento", 35, "L"),
        ("Predio / Lugar", 31, "L"),
        ("Horario", 25, "C"),
        ("Efect.", 17, "C"),
        ("Unid/Comb", 20, "C"),
        ("Subt. Adic.", 23, "R"),
        ("Subt. Rec.", 22, "R"),
        ("Total Unif.", 31, "R"),
    ]

    def dibujar_cabecera_tabla():
        pdf.set_x(pdf.l_margin)
        pdf.set_fill_color(0, 32, 96)
        pdf.set_text_color(255, 255, 255)
        pdf.set_font("helvetica", "B", 7.5)
        for tit, ancho, align in columnas_cfg:
            pdf.cell(ancho, 6.5, _texto_pdf_seguro(tit), border=1, align=align, fill=True)
        pdf.ln()
        pdf.set_text_color(0, 0, 0)

    dibujar_cabecera_tabla()

    pdf.set_font("helvetica", "", 7.2)
    for idx, (_, row) in enumerate(df_orden.iterrows()):
        if pdf.get_y() > 184:
            pdf.add_page()
            dibujar_cabecera_tabla()
            pdf.set_font("helvetica", "", 7.2)

        pdf.set_x(pdf.l_margin)
        if idx % 2 == 1:
            pdf.set_fill_color(248, 250, 252)
            fill = True
        else:
            pdf.set_fill_color(255, 255, 255)
            fill = False

        j_num = int(_parsear_monto(row.get("Cant Jefes", 0), 0))
        s_num = int(_parsear_monto(row.get("Cant Subalternos", 0), 0))
        mov_num = int(_parsear_monto(row.get("Cant Moviles", 0), 0))
        mot_num = int(_parsear_monto(row.get("Cant Motos", 0), 0))
        lit_d_num = _parsear_monto(row.get("Litros Combustible", 0), 0.0)
        lit_n_num = _parsear_monto(row.get("Litros Nafta", 0), 0.0)
        desglose = _obtener_desglose_economico(row)

        if mov_num > 0 and mot_num > 0:
            mov_txt = f"{mov_num}v/{mot_num}m"
        elif mov_num > 0:
            mov_txt = f"{mov_num}v/{lit_d_num:.0f}L"
        elif mot_num > 0:
            mov_txt = f"{mot_num}m/{lit_n_num:.0f}L"
        else:
            mov_txt = "-"

        valores = [
            str(row.get(COL_ID_SERV, "")),
            str(row.get(COL_FECHA, "")),
            str(row.get(COL_DEP, "")),
            str(row.get(COL_TIPO_EV, "")),
            str(row.get(COL_UBI, "")),
            str(row.get(COL_HORARIO, "")),
            f"{j_num}J/{s_num}C",
            mov_txt,
            f"${desglose['adicionales']:,.2f}",
            f"${desglose['combustible']:,.2f}",
            f"${desglose['total']:,.2f}",
        ]

        for (_, ancho, align), val in zip(columnas_cfg, valores):
            txt_celda = _ajustar_texto_celda(pdf, val, ancho)
            pdf.cell(ancho, 5.8, txt_celda, border=1, align=align, fill=fill)
        pdf.ln()

    if pdf.get_y() > 184:
        pdf.add_page()
    pdf.set_x(pdf.l_margin)
    pdf.set_fill_color(232, 245, 233)
    pdf.set_text_color(0, 32, 96)
    pdf.set_font("helvetica", "B", 7.5)
    ancho_etiqueta = sum(w for _, w, _ in columnas_cfg[:6])
    pdf.cell(ancho_etiqueta, 6.5, _texto_pdf_seguro(f"TOTALES ({total_servicios} SERVICIOS)"), border=1, align="R", fill=True)
    pdf.cell(columnas_cfg[6][1], 6.5, f"{total_jefes}J/{total_subs}C", border=1, align="C", fill=True)
    pdf.cell(columnas_cfg[7][1], 6.5, f"{total_moviles}v/{total_motos}m", border=1, align="C", fill=True)
    pdf.cell(columnas_cfg[8][1], 6.5, f"${total_adicionales:,.2f}", border=1, align="R", fill=True)
    pdf.cell(columnas_cfg[9][1], 6.5, f"${total_combustible:,.2f}", border=1, align="R", fill=True)
    pdf.cell(columnas_cfg[10][1], 6.5, f"${total_monto:,.2f}", border=1, align="R", fill=True)
    pdf.ln()

    df_asist_norm = pd.DataFrame()
    if df_asist is not None and not df_asist.empty and COL_ID_SERV in df_asist.columns:
        df_asist_norm = df_asist.copy()
        df_asist_norm[COL_ID_SERV] = df_asist_norm[COL_ID_SERV].astype(str).str.strip()

    for idx_srv, (_, row) in enumerate(df_orden.iterrows(), start=1):
        pdf.add_page()
        id_srv = str(row.get(COL_ID_SERV, "")).strip()
        desglose_row = _obtener_desglose_economico(row)

        pdf.set_x(pdf.l_margin)
        pdf.set_fill_color(0, 32, 96)
        pdf.set_text_color(255, 255, 255)
        pdf.set_font("helvetica", "B", 11)
        pdf.cell(
            ancho_util_pagina,
            8,
            _texto_pdf_seguro(f"EXPEDIENTE {idx_srv}/{total_servicios}: {id_srv}  -  {row.get(COL_TIPO_EV, '')}"),
            ln=True,
            align="L",
            fill=True,
        )
        pdf.set_text_color(0, 0, 0)
        pdf.ln(2)

        def fila_d(etq, val):
            ancho_etq = 48.0
            ancho_val = ancho_util_pagina - ancho_etq
            txt_val = _texto_pdf_seguro(f" {val}")
            pdf.set_font("helvetica", "", 8.5)
            lineas = pdf.multi_cell(ancho_val, 5.5, txt_val, split_only=True)
            num_lineas = max(1, len(lineas))
            alto_fila = num_lineas * 5.5

            if pdf.get_y() + alto_fila > (pdf.h - pdf.b_margin):
                pdf.add_page()

            x_ini = pdf.l_margin
            y_ini = pdf.get_y()

            pdf.set_xy(x_ini, y_ini)
            pdf.set_fill_color(240, 244, 248)
            pdf.set_font("helvetica", "B", 8.5)
            pdf.cell(ancho_etq, alto_fila, _texto_pdf_seguro(f" {etq}"), border=1, align="L", fill=True)

            pdf.set_xy(x_ini + ancho_etq, y_ini)
            pdf.set_font("helvetica", "", 8.5)
            pdf.multi_cell(ancho_val, 5.5, txt_val, border=1, align="L")

            pdf.set_xy(x_ini, y_ini + alto_fila)

        fila_d("Regional / Dependencia", f"{row.get(COL_REGIONAL, '')} - {row.get(COL_DEP, '')}")
        fila_d("Fecha y Horario", f"{row.get(COL_FECHA, '')}  |  {row.get(COL_HORARIO, '')} ({row.get('Horas', '')} hs)")
        fila_d("Predio / Ubicacion", f"{row.get(COL_UBI, '')}")
        fila_d("Organizador", f"{row.get(COL_ORGANIZADOR, '')} (CUIL/CUIT: {row.get('CUIL Organizador', '')})")
        fila_d("Pagador / Facturacion", f"{row.get('Pagador', '')} (CUIL/CUIT: {row.get('CUIL Pagador', '')})")
        fila_d(
            "Personal y Adicionales",
            f"Jefes: {row.get('Cant Jefes', 0)}  |  Convencionales: {row.get('Cant Subalternos', 0)}  |  Subtotal Adic.: ${desglose_row['adicionales']:,.2f}",
        )
        cant_mov_row = int(_parsear_monto(row.get("Cant Moviles", 0), 0))
        km_mov_row = _parsear_monto(row.get("Km Movil", 0), 0.0)
        litros_row = _parsear_monto(row.get("Litros Combustible", 0), 0.0)
        cant_mot_row = int(_parsear_monto(row.get("Cant Motos", 0), 0))
        km_mot_row = _parsear_monto(row.get("Km Motos", 0), 0.0)
        litros_nafta_row = _parsear_monto(row.get("Litros Nafta", 0), 0.0)
        if cant_mov_row > 0 or cant_mot_row > 0 or desglose_row["combustible"] > 0:
            partes_log = []
            if cant_mov_row > 0:
                partes_log.append(f"Moviles: {cant_mov_row} ({km_mov_row:.1f} km / {litros_row:.2f} L Diesel)")
            if cant_mot_row > 0:
                partes_log.append(f"Motos: {cant_mot_row} ({km_mot_row:.1f} km / {litros_nafta_row:.2f} L Nafta)")
            if desglose_row["canon"] > 0:
                partes_log.append(f"Canon: ${desglose_row['canon']:,.2f}")
            partes_log.append(f"Subtotal Rec.: ${desglose_row['combustible']:,.2f}")
            fila_d("Recursos Logisticos", "  |  ".join(partes_log))
        fila_d("MONTO TOTAL UNIFICADO", f"${desglose_row['total']:,.2f}   |   Estado: {row.get(COL_ESTADO_CENTRAL, '')}")

        obs_srv = str(row.get(COL_OBS, "")).strip()
        if obs_srv:
            fila_d("Observaciones", obs_srv)

        if not df_asist_norm.empty and id_srv:
            df_ef = df_asist_norm[df_asist_norm[COL_ID_SERV] == id_srv]
            if not df_ef.empty:
                pdf.ln(3)
                pdf.set_x(pdf.l_margin)
                pdf.set_fill_color(0, 51, 102)
                pdf.set_text_color(255, 255, 255)
                pdf.set_font("helvetica", "B", 9)
                pdf.cell(ancho_util_pagina, 6.5, _texto_pdf_seguro(f"  NÓMINA DE EFECTIVOS EN ASISTENCIA ({len(df_ef)})"), ln=True, fill=True)
                pdf.set_text_color(0, 0, 0)

                cols_ef = [("Jerarquía", 42), ("Apellido y Nombre", 95), ("DNI", 32), ("Servicio / Turno", 48), ("Hora Firma", 60)]
                pdf.set_x(pdf.l_margin)
                pdf.set_fill_color(230, 236, 245)
                pdf.set_font("helvetica", "B", 8)
                for tit_e, w_e in cols_ef:
                    pdf.cell(w_e, 6, _texto_pdf_seguro(tit_e), border=1, align="C", fill=True)
                pdf.ln()

                pdf.set_font("helvetica", "", 7.8)
                for _, r_ef in df_ef.iterrows():
                    if pdf.get_y() > 186:
                        pdf.add_page()
                        pdf.set_x(pdf.l_margin)
                        pdf.set_fill_color(230, 236, 245)
                        pdf.set_font("helvetica", "B", 8)
                        for tit_e, w_e in cols_ef:
                            pdf.cell(w_e, 6, _texto_pdf_seguro(tit_e), border=1, align="C", fill=True)
                        pdf.ln()
                        pdf.set_font("helvetica", "", 7.8)

                    pdf.set_x(pdf.l_margin)
                    vals_ef = [
                        _obtener_valor_asist(r_ef, ["Jerarquía", "Jerarquia"]),
                        _obtener_valor_asist(r_ef, ["Nombre y Apellido", "Apellido y Nombre", "Apellido_Nombre"]),
                        _obtener_valor_asist(r_ef, ["DNI", "D.N.I."]),
                        _obtener_valor_asist(r_ef, ["Puesto Asignado", "Turno_Modulo", "Turno / Módulo"]),
                        _obtener_valor_asist(r_ef, ["Fecha Hora Fichaje", "Marca_Temporal", "Hora Firma"]),
                    ]
                    for (_, w_e), v_e in zip(cols_ef, vals_ef):
                        pdf.cell(w_e, 5.5, _ajustar_texto_celda(pdf, v_e, w_e), border=1, align="L")
                    pdf.ln()

        col_hab = next((c for c in row.index if "Enlace Habilitación" in str(c)), "Enlace Habilitación")
        col_comp = next((c for c in row.index if "Enlace Comprobante" in str(c)), "Enlace Comprobante")
        col_cont = next((c for c in row.index if "Enlace Contrato" in str(c)), "Enlace Contrato")

        docs_srv = [
            ("Comprobante de Pago", str(row.get(col_comp, "")).strip()),
            ("Habilitación Municipal", str(row.get(col_hab, "")).strip()),
            ("Contrato", str(row.get(col_cont, "")).strip()),
        ]

        pdf.ln(3)
        pdf.set_x(pdf.l_margin)
        pdf.set_fill_color(0, 51, 102)
        pdf.set_text_color(255, 255, 255)
        pdf.set_font("helvetica", "B", 9)
        pdf.cell(ancho_util_pagina, 6.5, _texto_pdf_seguro("  DOCUMENTACIÓN RESPALDATORIA ADJUNTA"), ln=True, fill=True)
        pdf.set_text_color(0, 0, 0)

        for tit_doc, url_doc in docs_srv:
            pdf.set_x(pdf.l_margin)
            pdf.set_fill_color(240, 244, 248)
            pdf.set_font("helvetica", "B", 8.5)
            pdf.cell(55, 6, _texto_pdf_seguro(f" {tit_doc}"), border=1, align="L", fill=True)
            pdf.set_font("helvetica", "", 8.5)
            if url_doc.startswith("http"):
                pdf.set_text_color(0, 102, 204)
                pdf.cell(ancho_util_pagina - 55, 6, " [ Abrir documento en Google Drive ]", border=1, align="L", link=url_doc)
                pdf.set_text_color(0, 0, 0)
            else:
                pdf.set_text_color(120, 120, 120)
                pdf.cell(ancho_util_pagina - 55, 6, " No adjuntado", border=1, align="L")
                pdf.set_text_color(0, 0, 0)
            pdf.ln()

        for tit_doc, url_doc in docs_srv:
            if not url_doc.startswith("http"):
                continue
            imagenes_doc = extraer_imagenes_adjunto_drive(url_doc)
            if not imagenes_doc:
                continue
            for num_pag, img in enumerate(imagenes_doc, start=1):
                try:
                    pdf.add_page()
                    pdf.set_font("helvetica", "B", 11)
                    pdf.set_text_color(0, 32, 96)
                    suf_pag = f" (PÁG. {num_pag}/{len(imagenes_doc)})" if len(imagenes_doc) > 1 else ""
                    pdf.cell(ancho_util_pagina, 8, _texto_pdf_seguro(f"ANEXO {id_srv}: {tit_doc.upper()}{suf_pag}"), ln=True, align="C")
                    pdf.ln(3)
                    ancho_max = 265.0
                    alto_max = 175.0
                    ancho_img, alto_img = img.size
                    proporcion = alto_img / ancho_img
                    alto_render = ancho_max * proporcion
                    if alto_render > alto_max:
                        alto_render = alto_max
                        ancho_max = alto_render / proporcion
                    x = (297.0 - ancho_max) / 2.0
                    tmp_img = tempfile.NamedTemporaryFile(delete=False, suffix=".jpg")
                    img.save(tmp_img.name, format="JPEG", quality=88)
                    pdf.image(tmp_img.name, x=x, y=pdf.get_y(), w=ancho_max, h=alto_render)
                    os.unlink(tmp_img.name)
                except Exception as e:
                    logger.error(f"Error incrustando anexo en consolidado ({id_srv} - {tit_doc}): {e}")

    tmp_pdf = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
    pdf.output(tmp_pdf.name)
    return tmp_pdf.name

def _bloque_consolidado_ui(
    df_filtrado: pd.DataFrame,
    df_asist: pd.DataFrame,
    titulo_rango: str,
    key_prefix: str,
    df_total: pd.DataFrame = None,
):
    str_lit.markdown("#### 📑 Reporte Consolidado (PDF Formal)")
    if df_filtrado.empty:
        str_lit.info("No hay servicios en el filtro actual para consolidar.")
        return

    df_universo = df_total if (df_total is not None and not df_total.empty) else df_filtrado
    df_ids_unicos = _ordenar_df_por_fecha_asc(df_universo, COL_FECHA)

    opciones_ids = []
    mapa_opcion_id = {}
    for _, r in df_ids_unicos.iterrows():
        id_val = str(r.get(COL_ID_SERV, "")).strip()
        if not id_val or id_val in mapa_opcion_id.values():
            continue
        etq = f"{id_val} | {r.get(COL_FECHA, '')} - {r.get(COL_DEP, '')} ({r.get(COL_TIPO_EV, '')})"
        opciones_ids.append(etq)
        mapa_opcion_id[etq] = id_val

    modo_cons = str_lit.selectbox(
        "Alcance del consolidado:",
        options=[
            f"📋 Todos los servicios filtrados ({len(df_filtrado)})",
            "🎯 Seleccionar servicios específicos",
        ],
        key=f"modo_cons_{key_prefix}",
    )

    if modo_cons.startswith("📋"):
        df_a_consolidar = df_filtrado.copy()
    else:
        seleccion_etqs = str_lit.multiselect(
            "Elegí uno o varios servicios:",
            options=opciones_ids,
            default=[],
            placeholder="Seleccioná servicios de la lista...",
            key=f"ms_cons_{key_prefix}",
        )
        if not seleccion_etqs:
            str_lit.info("Seleccioná al menos un servicio de la lista para generar el PDF.")
            return
        ids_elegidos = [mapa_opcion_id[e] for e in seleccion_etqs]
        df_a_consolidar = df_universo[df_universo[COL_ID_SERV].astype(str).str.strip().isin(ids_elegidos)].copy()

    total_sel = sum(_obtener_desglose_economico(r)["total"] for _, r in df_a_consolidar.iterrows())
    total_ef_sel = sum(
        int(_parsear_monto(r.get("Cant Jefes", 0), 0)) + int(_parsear_monto(r.get("Cant Subalternos", 0), 0))
        for _, r in df_a_consolidar.iterrows()
    )
    str_lit.caption(
        f"Servicios incluidos: **{len(df_a_consolidar)}** | Efectivos totales: **{total_ef_sel}** | Monto acumulado: **${total_sel:,.2f}**"
    )

    if str_lit.button("📊 Generar PDF Consolidado", key=f"btn_cons_{key_prefix}"):
        with str_lit.spinner("Armando planilla consolidada con detalles y adjuntos..."):
            ruta_cons = generar_pdf_consolidado(
                df_a_consolidar,
                df_asist=df_asist,
                titulo_rango=titulo_rango,
                df_total=df_universo,
            )
            with open(ruta_cons, "rb") as f:
                pdf_bytes = f.read()
            os.unlink(ruta_cons)
            fecha_hoy = datetime.date.today().strftime("%Y%m%d")
            str_lit.download_button(
                label="⬇️ Descargar Planilla Consolidada (PDF)",
                data=pdf_bytes,
                file_name=f"Consolidado_Servicios_{fecha_hoy}.pdf",
                mime="application/pdf",
                key=f"dl_cons_{key_prefix}",
            )

# --- GENERADOR DE REPORTE DE ASISTENCIA WEB (HTML) ---
def _qr_base64_html(texto_qr: str) -> str:
    if not texto_qr:
        return ""
    try:
        buf = generar_qr_bytes(texto_qr)
        return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("utf-8")
    except Exception as e:
        logger.error(f"Error generando QR HTML: {e}")
        return ""

def _resolver_src_firma(valor_firma) -> str:
    val = str(valor_firma or "").strip()
    if not val:
        return ""
    if val.startswith("data:image"):
        return val
    if val.startswith("http"):
        match = re.search(r'(?:/d/|id=)([a-zA-Z0-9_-]+)', val)
        if match:
            file_id = match.group(1)
            img_bytes = descargar_imagen_drive(val)
            if img_bytes:
                return "data:image/png;base64," + base64.b64encode(img_bytes.getvalue()).decode("utf-8")
            return f"https://drive.google.com/thumbnail?id={file_id}&sz=w300"
        return val
    if len(val) > 80 and re.fullmatch(r'[A-Za-z0-9+/=\s]+', val):
        limpio = "".join(val.split())
        return f"data:image/png;base64,{limpio}"
    return ""

def _clasificar_modulo_asistencia(valor_turno: str) -> str:
    s = unicodedata.normalize("NFKD", str(valor_turno or "")).encode("ASCII", "ignore").decode("utf-8").upper().strip()
    if not s:
        return "SIMPLE"
    if re.search(r"\b(TRIPLE|12\s*H|12\s*HS|3\s*MOD|3\s*MODULOS|MODULO\s*3|MOD\s*3|3°|3RO|TERCER)\b", s):
        return "TRIPLE"
    if re.search(r"\b(DOBLE|8\s*H|8\s*HS|2\s*MOD|2\s*MODULOS|MODULO\s*2|MOD\s*2|2°|2DO|SEGUNDO)\b", s):
        return "DOBLE"
    if re.search(r"\b(SIMPLE|4\s*H|4\s*HS|1\s*MOD|1\s*MODULO|MODULO\s*1|MOD\s*1|1°|1RO|PRIMER)\b", s):
        return "SIMPLE"
    return "SIMPLE"

def _etiqueta_modulo_legible(valor_turno: str, cat: str) -> str:
    raw = str(valor_turno or "").strip()
    if raw:
        return raw
    if cat == "TRIPLE":
        return "Servicio Triple (12h)"
    if cat == "DOBLE":
        return "Servicio Doble (8h)"
    return "Servicio Simple (4h)"

def generar_reporte_html(
    df_asist_ev,
    id_servicio,
    tipo_evento,
    fecha_ev,
    horario_ev,
    predio_ev,
    regional_ev,
    enlace_asistencia: str = "",
) -> str:
    df = df_asist_ev.copy()

    def _buscar_col(df_target, candidatos):
        mapa = {re.sub(r"\s+", " ", str(c).strip().lower().replace("_", " ")): c for c in df_target.columns}
        for cand in candidatos:
            clave = re.sub(r"\s+", " ", cand.strip().lower().replace("_", " "))
            if clave in mapa:
                return mapa[clave]
        for cand in candidatos:
            clave = re.sub(r"\s+", " ", cand.strip().lower().replace("_", " "))
            for k_norm, col_real in mapa.items():
                if clave in k_norm:
                    return col_real
        return None

    col_turno = _buscar_col(
        df,
        [
            "Puesto Asignado", "Puesto_Asignado", "Puesto",
            "Turno_Modulo", "Turno Modulo", "Turno / Módulo", "Turno / Modulo",
            "Modulo", "Módulo", "Modulos", "Módulos", "Turno", "Tipo_Modulo", "Tipo Modulo", "Duracion", "Duración"
        ],
    )
    col_jer = _buscar_col(df, ["Jerarquia", "Jerarquía", "Grado"])
    col_nom = _buscar_col(df, ["Apellido_Nombre", "Apellido y Nombre", "Nombre", "Efectivo"])
    col_dni = _buscar_col(df, ["DNI", "Documento"])
    col_firma = _buscar_col(df, ["Firma_Base64", "Firma", "Firma_Digital", "Firma Digital", "Imagen_Firma", "Signature"])
    col_resp_nom = _buscar_col(df, ["Responsable Evento", "Responsable_Evento", "Encargado Evento", "Responsable"])
    col_resp_dni = _buscar_col(df, ["DNI Responsable", "DNI_Responsable", "Dni Encargado"])
    col_resp_firma = _buscar_col(df, ["Firma Responsable", "Firma_Responsable", "Firma Encargado"])

    resp_nombre_val = ""
    resp_dni_val = ""
    resp_firma_src = ""
    for _, r_chk in df.iterrows():
        if not resp_nombre_val and col_resp_nom:
            v = str(r_chk.get(col_resp_nom, "")).strip()
            if v and v.lower() not in ("nan", "none"):
                resp_nombre_val = v
        if not resp_dni_val and col_resp_dni:
            v = str(r_chk.get(col_resp_dni, "")).strip()
            if v and v.lower() not in ("nan", "none"):
                resp_dni_val = v
        if not resp_firma_src and col_resp_firma:
            v = str(r_chk.get(col_resp_firma, "")).strip()
            if v and v.lower() not in ("nan", "none"):
                resp_firma_src = _resolver_src_firma(v)
        if resp_nombre_val and resp_dni_val and resp_firma_src:
            break

    if col_turno:
        df["_cat_mod"] = df[col_turno].apply(_clasificar_modulo_asistencia)
    else:
        df["_cat_mod"] = "SIMPLE"

    df_triples = df[df["_cat_mod"] == "TRIPLE"]
    df_dobles = df[df["_cat_mod"] == "DOBLE"]
    df_simples = df[df["_cat_mod"] == "SIMPLE"]
    df_otros = df[df["_cat_mod"] == "OTRO"]

    qr_target = generar_url_liquidacion_qr(id_servicio) or str(enlace_asistencia or "").strip()
    qr_src = _qr_base64_html(qr_target)

    def armar_tabla(sub_df, cat_seccion):
        filas = ""
        for idx, (_, r) in enumerate(sub_df.iterrows(), 1):
            jer_v = r.get(col_jer, "") if col_jer else ""
            nom_v = r.get(col_nom, "") if col_nom else ""
            dni_v = r.get(col_dni, "") if col_dni else ""
            raw_turno = r.get(col_turno, "") if col_turno else ""
            mod_txt = _etiqueta_modulo_legible(raw_turno, cat_seccion)
            firma_src = _resolver_src_firma(r.get(col_firma, "")) if col_firma else ""
            if firma_src:
                celda_firma = f"<img src='{firma_src}' alt='Firma' style='max-height: 44px; max-width: 150px; object-fit: contain; display: block; margin: 0 auto;' />"
            else:
                celda_firma = "<span style='color: #94a3b8; font-size: 11px;'>Sin firma digital</span>"

            filas += f"""
            <tr>
                <td style="text-align: center; font-weight: bold;">{idx}</td>
                <td>{jer_v}</td>
                <td><b>{nom_v}</b></td>
                <td style="text-align: center;">{dni_v}</td>
                <td style="text-align: center; font-weight: 600; color: #002060;">{mod_txt}</td>
                <td style="text-align: center; padding: 4px 6px; background: #ffffff;">{celda_firma}</td>
            </tr>
            """
        return f"""
        <table>
            <thead>
                <tr>
                    <th style="width: 36px; text-align: center;">N°</th>
                    <th style="width: 135px;">Jerarquía</th>
                    <th>Apellido y Nombre</th>
                    <th style="width: 90px; text-align: center;">DNI</th>
                    <th style="width: 120px; text-align: center;">Servicio</th>
                    <th style="width: 160px; text-align: center;">Firma Digital</th>
                </tr>
            </thead>
            <tbody>{filas}</tbody>
        </table>
        """

    qr_bloque_html = ""
    if qr_src:
        qr_bloque_html = f"""
        <div style="text-align: center; min-width: 125px; background: #ffffff; border: 1px solid #cbd5e1; border-radius: 8px; padding: 6px;">
            <a href="{qr_target}" target="_blank" style="text-decoration: none;">
                <img src="{qr_src}" alt="QR Liquidación" style="width: 96px; height: 96px; display: block; margin: 0 auto;" />
                <div style="font-size: 10px; font-weight: bold; color: #002060; margin-top: 3px;">LIQUIDACIÓN QR</div>
            </a>
        </div>
        """

    html = f"""
    <!DOCTYPE html>
    <html lang="es">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Planilla de Asistencia - {tipo_evento}</title>
        <style>
            body {{ font-family: Arial, sans-serif; color: #1e293b; background: #f8fafc; margin: 0; padding: 20px; }}
            .container {{ max-width: 920px; margin: 0 auto; background: white; padding: 28px; border-radius: 12px; box-shadow: 0 4px 15px rgba(0,0,0,0.08); }}
            .header {{ background: #002060; color: white; padding: 18px 20px; text-align: center; border-radius: 8px; border-bottom: 4px solid #D4AF37; }}
            .header h1 {{ margin: 0; font-size: 20px; text-transform: uppercase; letter-spacing: 1px; }}
            .header p {{ margin: 5px 0 0; font-size: 14px; color: #e2e8f0; }}
            .info-wrap {{ display: flex; justify-content: space-between; align-items: center; gap: 14px; background: #f1f5f9; padding: 14px; border-radius: 8px; margin: 18px 0; border-left: 4px solid #002060; }}
            .info-grid {{ flex: 1; display: grid; grid-template-columns: 1fr 1fr; gap: 8px 14px; font-size: 13px; }}
            .info-grid div b {{ color: #002060; }}
            .seccion-box {{ margin-top: 22px; }}
            .seccion-titulo {{ padding: 8px 15px; color: white; font-weight: bold; font-size: 13.5px; border-radius: 6px 6px 0 0; }}
            .bg-triple {{ background: #8B0000; }}
            .bg-doble {{ background: #003366; }}
            .bg-simple {{ background: #1e7e34; }}
            table {{ width: 100%; border-collapse: collapse; margin-bottom: 14px; font-size: 12.5px; }}
            th, td {{ border: 1px solid #cbd5e1; padding: 7px 9px; text-align: left; vertical-align: middle; }}
            th {{ background: #f8fafc; color: #002060; font-weight: bold; }}
            tr:nth-child(even) {{ background: #f8fafc; }}
            .btn-print {{ background: #002060; color: white; border: none; padding: 12px 24px; font-size: 15px; font-weight: bold; border-radius: 8px; cursor: pointer; display: block; width: 100%; margin-bottom: 18px; }}
            .btn-print:hover {{ background: #003366; }}
            @media print {{
                body {{ background: white; padding: 0; }}
                .container {{ box-shadow: none; padding: 0; max-width: 100%; }}
                .btn-print {{ display: none; }}
            }}
        </style>
    </head>
    <body>
        <div class="container">
            <button class="btn-print" onclick="window.print()">🖨️ IMPRIMIR O GUARDAR COMO PDF</button>
            <div class="header">
                <h1>POLICÍA DE LA PROVINCIA DE LA RIOJA</h1>
                <p>{str(regional_ev).upper()} - PLANILLA OFICIAL DE ASISTENCIA DIGITAL</p>
            </div>
            <div class="info-wrap">
                <div class="info-grid">
                    <div><b>ID Servicio:</b> {id_servicio}</div>
                    <div><b>Fecha:</b> {fecha_ev}</div>
                    <div><b>Evento:</b> {tipo_evento}</div>
                    <div><b>Horario:</b> {horario_ev}</div>
                    <div style="grid-column: span 2;"><b>Predio / Lugar:</b> {predio_ev}</div>
                    <div style="grid-column: span 2;"><b>Total Efectivos Presentes:</b> {len(df)} efectivos</div>
                </div>
                {qr_bloque_html}
            </div>
    """

    if not df_triples.empty:
        html += f"<div class='seccion-box'><div class='seccion-titulo bg-triple'>SERVICIO TRIPLE (12h) - {len(df_triples)} efectivo(s)</div>{armar_tabla(df_triples, 'TRIPLE')}</div>"
    if not df_dobles.empty:
        html += f"<div class='seccion-box'><div class='seccion-titulo bg-doble'>SERVICIO DOBLE (8h) - {len(df_dobles)} efectivo(s)</div>{armar_tabla(df_dobles, 'DOBLE')}</div>"
    if not df_simples.empty:
        html += f"<div class='seccion-box'><div class='seccion-titulo bg-simple'>SERVICIO SIMPLE (4h) - {len(df_simples)} efectivo(s)</div>{armar_tabla(df_simples, 'SIMPLE')}</div>"
    if not df_otros.empty:
        html += f"<div class='seccion-box'><div class='seccion-titulo' style='background: #555;'>ASISTENCIA REGISTRADA - {len(df_otros)} efectivo(s)</div>{armar_tabla(df_otros, 'OTRO')}</div>"

    resp_nom_html = resp_nombre_val if resp_nombre_val else "________________________________________"
    resp_dni_html = resp_dni_val if resp_dni_val else "____________________________"
    if resp_firma_src:
        resp_caja_firma = f"<img src='{resp_firma_src}' alt='Firma Encargado' style='max-height: 62px; max-width: 240px; object-fit: contain; display: block; margin: 0 auto;' />"
    else:
        resp_caja_firma = ""

    html += f"""
    <div style='margin-top: 26px; border: 1.5px solid #002060; border-radius: 8px; padding: 16px 20px; background: #f8fafc; page-break-inside: avoid;'>
        <div style='font-weight: bold; color: #002060; font-size: 13px; text-transform: uppercase; border-bottom: 1px solid #cbd5e1; padding-bottom: 6px; margin-bottom: 16px;'>
            Conformidad del Encargado del Evento / Servicio
        </div>
        <div style='display: flex; justify-content: space-between; align-items: flex-end; gap: 20px; flex-wrap: wrap;'>
            <div style='flex: 1.4; min-width: 220px; font-size: 13px; line-height: 2.2;'>
                <div><b>Apellido y Nombre Completo:</b> {resp_nom_html}</div>
                <div><b>D.N.I. N°:</b> {resp_dni_html}</div>
            </div>
            <div style='flex: 1; min-width: 200px; text-align: center;'>
                <div style='height: 68px; border: 1px dashed #64748b; border-radius: 6px; background: #ffffff; margin-bottom: 6px; display: flex; align-items: center; justify-content: center;'>{resp_caja_firma}</div>
                <div style='font-size: 12px; font-weight: bold; color: #334155;'>Firma y Aclaración del Encargado del Evento</div>
            </div>
        </div>
    </div>
    """

    html += "</div></body></html>"
    return html

# --- COMPONENTE DE AUTOCOMPLETADO DIRECTO POR DNI ---
def render_autocompletado_persona(prefijo, titulo, df_memoria, counter):
    str_lit.markdown(f"**{titulo}**")

    mapa_por_dni = {}
    if not df_memoria.empty:
        for _, r in df_memoria.iterrows():
            dni_val = re.sub(r"\D", "", str(r.get("dni", ""))).strip()
            nom_val = str(r.get("nombre", "")).strip()
            cuil_val = re.sub(r"\D", "", str(r.get("cuil", ""))).strip()
            if dni_val and (nom_val or cuil_val):
                mapa_por_dni[dni_val] = {"nombre": nom_val, "cuil": cuil_val}

    k_dni = f"in_dni_{prefijo}_{counter}"
    k_nom = f"in_nom_{prefijo}_{counter}"
    k_cuil = f"in_cuil_{prefijo}_{counter}"
    k_last_dni = f"last_dni_auto_{prefijo}_{counter}"

    def _autocompletar_desde_dni():
        dni_ing = re.sub(r"\D", "", str(str_lit.session_state.get(k_dni, ""))).strip()
        if dni_ing and dni_ing != str_lit.session_state.get(k_last_dni, ""):
            str_lit.session_state[k_last_dni] = dni_ing
            if dni_ing in mapa_por_dni:
                datos_enc = mapa_por_dni[dni_ing]
                if datos_enc["nombre"]:
                    str_lit.session_state[k_nom] = datos_enc["nombre"]
                if datos_enc["cuil"]:
                    str_lit.session_state[k_cuil] = datos_enc["cuil"]

    c1, c2, c3 = str_lit.columns([1, 1.5, 1.2])
    with c1:
        dni_final = str_lit.text_input(
            "DNI",
            placeholder="Escribí el DNI...",
            max_chars=11,
            key=k_dni,
            on_change=_autocompletar_desde_dni,
        )
    with c2:
        nombre_final = str_lit.text_input("Nombre y Apellido *", key=k_nom)
    with c3:
        cuil_final = str_lit.text_input("CUIL / CUIT (11 dígitos) *", max_chars=11, key=k_cuil)

    return nombre_final, cuil_final, dni_final

# --- GESTIÓN DE ACCESO ---
def _obtener_claves_usuario(fila_usuario: pd.Series) -> tuple[str, str]:
    clave_personal = ""
    for col in ["clave personal", "clave_personal", "clavepersonal"]:
        if col in fila_usuario.index:
            val = str(fila_usuario.get(col, "")).strip()
            if val and val.lower() not in ("nan", "none"):
                clave_personal = val
                break

    clave_provisoria = ""
    for col in ["clave", "password", "contraseña", "contrasena"]:
        if col in fila_usuario.index:
            val = str(fila_usuario.get(col, "")).strip()
            if val and val.lower() not in ("nan", "none"):
                clave_provisoria = val
                break

    return clave_personal, clave_provisoria

def vista_login():
    c1, c2, c3 = str_lit.columns([1, 1.4, 1])
    with c2:
        str_lit.markdown("### 🔐 Acceso Institucional")
        if str_lit.session_state.cambio_clave_requerido:
            str_lit.warning("⚠️ Primer ingreso detectado. Debe establecer su contraseña personal.")
            with str_lit.form("form_clave"):
                n1 = str_lit.text_input("Nueva Contraseña (mín. 4 caracteres)", type="password")
                n2 = str_lit.text_input("Confirmar Contraseña", type="password")
                if str_lit.form_submit_button("💾 Guardar Contraseña e Ingresar", use_container_width=True):
                    if len(n1) < 4 or n1 != n2:
                        str_lit.error("Las contraseñas no coinciden o son muy cortas.")
                    else:
                        with str_lit.spinner("Actualizando..."):
                            res = _post_apps_script({"action": "cambiar_password", "dni": str_lit.session_state.usuario_dni, "nueva_password": n1})
                            if res.get("status") == "success":
                                str_lit.session_state.cambio_clave_requerido = False
                                str_lit.session_state.autenticado = True
                                str_lit.query_params["sid"] = f"{str_lit.session_state.usuario_dni}:{_generar_token_sesion(str_lit.session_state.usuario_dni)}"
                                registrar_auditoria(str_lit.session_state.nombre_apellido, "Cambio de Clave", "Primer ingreso exitoso")
                                str_lit.cache_data.clear()
                                str_lit.rerun()
                            else:
                                str_lit.error(f"Error: {res.get('message')}")
            return

        with str_lit.form("form_login"):
            dni = str_lit.text_input("N° de DNI (sin puntos)")
            pwd = str_lit.text_input("Contraseña", type="password")
            if str_lit.form_submit_button("Ingresar al Sistema", use_container_width=True):
                if not dni.strip():
                    str_lit.warning("Ingrese su DNI.")
                    return
                with str_lit.spinner("Verificando credenciales..."):
                    data = cargar_usuarios_df()
                    if data.empty:
                        str_lit.error("No se pudo conectar con la base de datos.")
                        return
                    data.columns = [str(c).strip().lower() for c in data.columns]
                    user = data[data["dni"].astype(str).str.strip() == dni.strip()]
                    if user.empty:
                        str_lit.error("DNI no registrado.")
                    else:
                        u = user.iloc[0]
                        rol_raw = str(u.get("rol", "")).strip()
                        rol_norm = "Colaborador" if rol_raw.lower() in ("colabrador", "colaborador") else rol_raw
                        col_nombre = next((c for c in u.index if "nombre" in str(c).lower()), data.columns[1])
                        nombre_real = str(u.get(col_nombre, f"DNI: {dni}")).strip()

                        str_lit.session_state.usuario_dni = dni.strip()
                        str_lit.session_state.regional = str(u.get("regional", "")).strip()
                        str_lit.session_state.dependencia = str(u.get("dependencia", "")).strip()
                        str_lit.session_state.rol = rol_norm
                        str_lit.session_state.nombre_apellido = nombre_real

                        clave_personal, clave_provisoria = _obtener_claves_usuario(u)
                        pwd_ingresada = pwd.strip()

                        if clave_personal:
                            if pwd_ingresada == clave_personal:
                                str_lit.session_state.autenticado = True
                                str_lit.query_params["sid"] = f"{dni.strip()}:{_generar_token_sesion(dni.strip())}"
                                registrar_auditoria(nombre_real, "Inicio de Sesión", f"Rol: {rol_norm} | {str_lit.session_state.dependencia}")
                                str_lit.rerun()
                            else:
                                str_lit.error("Contraseña incorrecta.")
                        else:
                            if not clave_provisoria or pwd_ingresada == clave_provisoria:
                                str_lit.session_state.cambio_clave_requerido = True
                                str_lit.rerun()
                            else:
                                str_lit.error("Contraseña provisoria incorrecta.")

# --- FORMULARIO REUTILIZABLE DE CARGA ---
def render_formulario_carga(regional_fija, dependencia_fija, rol_usuario, nombre_efectivo):
    str_lit.subheader(f"📝 Solicitud de Servicio - {dependencia_fija}")
    
    df_org = cargar_organizadores_df()
    df_pag = cargar_pagadores_df()
    tarifas_act = cargar_parametros_tarifas()
    counter = str_lit.session_state.form_counter
    puede_ver_tarifas = (rol_usuario == "Administrador" or es_super_admin())

    c_dur, c_fec_ini = str_lit.columns([1.4, 1])
    with c_dur:
        cant_dias = int(
            str_lit.radio(
                "Duración del evento (cantidad de días):",
                options=[1, 2],
                format_func=lambda d: "1 día" if d == 1 else "2 días (ej. Sábado y Domingo)",
                horizontal=True,
                key=f"cant_dias_{counter}",
            )
        )
    with c_fec_ini:
        fecha_base_cal = str_lit.date_input(
            "📅 Fecha del Evento (Calendario)",
            value=datetime.date.today(),
            format="DD/MM/YYYY",
            key=f"fecha_base_cal_{counter}",
        )

    key_fec_sync_1 = f"carga_fecha_sync_1_{counter}"
    if str_lit.session_state.get(key_fec_sync_1) != fecha_base_cal:
        str_lit.session_state[f"carga_fecha_1_{counter}"] = fecha_base_cal
        str_lit.session_state[key_fec_sync_1] = fecha_base_cal
        if cant_dias > 1:
            str_lit.session_state[f"carga_fecha_2_{counter}"] = fecha_base_cal + datetime.timedelta(days=1)

    if cant_dias > 1:
        str_lit.info("📅 Evento de 2 días: cada jornada tendrá su propio horario, efectivos y asignación de móviles/motos, consolidándose en un único comprobante.")

    c1, c2 = str_lit.columns(2)
    with c1:
        tipo_ev = str_lit.text_input("Tipo de Evento *", placeholder="Ej. Rally, Baile, Fútbol", key=f"tipo_{counter}")
    with c2:
        predio = str_lit.text_input("Nombre del Predio / Lugar *", placeholder="Ej. Club Atlético, Anfiteatro...", key=f"pred_{counter}")

    str_lit.markdown("---")
    org, cuil_org, _ = render_autocompletado_persona("org", "👤 Datos del Organizador del Evento", df_org, counter)
    mismo_pagador = str_lit.checkbox(
        "¿El organizador es el mismo que efectúa el pago?",
        value=True,
        key=f"mismo_pag_{counter}",
    )
    if mismo_pagador:
        pag, cuil_pag = org, cuil_org
    else:
        str_lit.markdown("---")
        pag, cuil_pag, _ = render_autocompletado_persona("pag", "💳 Datos de quien efectúa el Pago", df_pag, counter)
    str_lit.markdown("---")

    resumen_dias_calc = _render_dias_y_recursos_evento(
        counter=counter,
        cant_dias=cant_dias,
        km_sugerido=0.0,
        tarifas=tarifas_act,
        key_prefix="carga",
        puede_ver_tarifas=puede_ver_tarifas,
    )

    str_lit.markdown("### 📎 Documentación")
    f_comp = str_lit.file_uploader("Comprobante de Pago (PDF/JPG/PNG) *", type=["pdf", "jpg", "jpeg", "png"], key=f"comp_{counter}")
    f_hab = str_lit.file_uploader("Habilitación Municipal (Opcional)", type=["pdf", "jpg", "jpeg", "png"], key=f"hab_{counter}")
    f_cont = str_lit.file_uploader("Contrato (Opcional)", type=["pdf", "jpg", "jpeg", "png"], key=f"cont_{counter}")
    obs = str_lit.text_area("Observaciones (Opcional)", key=f"obs_{counter}")

    if tipo_ev or predio or org:
        str_lit.markdown("#### 🔍 Vista Previa de Carga")
        resumen_html = _construir_resumen_preview_evento(
            regional=regional_fija,
            dependencia=dependencia_fija,
            tipo_evento=tipo_ev or "Pendiente",
            predio=predio or "Pendiente",
            organizador=org or "Pendiente",
            cuil_org=cuil_org or "Pendiente",
            pagador=pag or "Pendiente",
            cuil_pag=cuil_pag or "Pendiente",
            observaciones=obs,
            resumen_calc=resumen_dias_calc,
        )
        str_lit.markdown(f"<div class='preview-box'>{resumen_html}</div>", unsafe_allow_html=True)

    confirmar_carga = str_lit.checkbox("✅ Verifiqué todos los datos y montos en la vista previa", key=f"conf_{counter}")

    if str_lit.button("📤 Enviar Solicitud a Central", use_container_width=True, key=f"btn_enviar_{counter}"):
        if not confirmar_carga:
            str_lit.warning("⚠️ Marcá la casilla de verificación antes de enviar.")
            return
        if not all([tipo_ev.strip(), predio.strip(), org.strip(), pag.strip()]) or not f_comp:
            str_lit.error("Completá todos los campos obligatorios (*) y adjuntá el Comprobante de Pago.")
            return
        if not (validar_cuil(cuil_org) and validar_cuil(cuil_pag)):
            str_lit.error("Los CUIL deben tener exactamente 11 números sin guiones.")
            return

        dias_lista = resumen_dias_calc["dias"]
        if any((d["total_jefes"] + d["total_subs"]) <= 0 for d in dias_lista):
            str_lit.error("Cada día del evento debe tener al menos 1 efectivo asignado (Jefe o Convencional).")
            return

        for d in dias_lista:
            if d["cant_moviles"] > 0 and d["km_moviles"] <= 0:
                str_lit.error(f"Indicá los kilómetros (ida y vuelta) para los móviles del Día {d['num_dia']}.")
                return
            if d["cant_motos"] > 0 and d["km_motos"] <= 0:
                str_lit.error(f"Indicá los kilómetros (ida y vuelta) para las motocicletas del Día {d['num_dia']}.")
                return

        with str_lit.spinner("Verificando duplicados y subiendo expediente a Google Drive..."):
            df_exist = cargar_servicios_df()
            for d in dias_lista:
                id_dup = existe_servicio_duplicado(df_exist, dependencia_fija, d["fecha_str"], d["horario_str"], predio.strip())
                if id_dup:
                    str_lit.error(
                        f"⚠️ Posible carga duplicada para el {d['fecha_str']}: ya existe el servicio activo **{id_dup}** "
                        f"para {dependencia_fija} en '{predio.strip()}' ({d['horario_str']})."
                    )
                    return

            id_base = generar_id_corto(regional_fija, dependencia_fija, dias_lista[0]["fecha_str"], df_exist)
            nombre_limpio_ev = limpiar_texto_archivo(tipo_ev.strip())

            ext_comp, tipo_comp_env = _extension_y_tipo_envio(f_comp)
            b64_comp = preparar_archivo_base64(f_comp)

            b64_hab = preparar_archivo_base64(f_hab) if f_hab else ""
            ext_hab, tipo_hab_env = _extension_y_tipo_envio(f_hab) if f_hab else ("", "")

            b64_cont = preparar_archivo_base64(f_cont) if f_cont else ""
            ext_cont, tipo_cont_env = _extension_y_tipo_envio(f_cont) if f_cont else ("", "")

            errores_envio = []
            ids_creados = []
            for d in dias_lista:
                id_dia = id_base if len(dias_lista) == 1 else f"{id_base}_D{d['num_dia']}"
                tipo_ev_dia = tipo_ev.strip()
                if len(dias_lista) > 1:
                    etq_etapa = f" - {d['subtipo']}" if d["subtipo"] else f" (Día {d['num_dia']})"
                    tipo_ev_dia = f"{tipo_ev.strip()}{etq_etapa}"

                fecha_archivo = d["fecha_str"].replace("/", "-")
                payload = {
                    "action": "crear_servicio",
                    "id_servicio": id_dia,
                    "id_grupo_evento": id_base,
                    "dia_numero": d["num_dia"],
                    "total_dias": len(dias_lista),
                    "regional": regional_fija,
                    "dependencia": dependencia_fija,
                    "fecha_evento": d["fecha_str"],
                    "tipo_evento": tipo_ev_dia,
                    "organizador": org.strip(),
                    "cuil_organizador": cuil_org.strip(),
                    "predio": predio.strip(),
                    "ubicacion_predio": predio.strip(),
                    "horario": d["horario_str"],
                    "horas": d["horas"],
                    "modulos": d["modulos"],
                    "cant_jefes": d["total_jefes"],
                    "cant_subalternos": d["total_subs"],
                    "jefes_simples": d["jefes_simples"],
                    "subalternos_simples": d["subs_simples"],
                    "jefes_dobles": d["jefes_dobles"],
                    "subalternos_dobles": d["subs_dobles"],
                    "jefes_triples": d["jefes_triples"],
                    "subalternos_triples": d["subs_triples"],
                    "cant_moviles": d["cant_moviles"],
                    "km_movil": d["km_moviles"],
                    "precio_litro_combustible": d["precio_diesel"],
                    "litros_combustible": round(d["litros_diesel"], 2),
                    "cant_motos": d["cant_motos"],
                    "km_motos": d["km_motos"],
                    "precio_litro_nafta": d["precio_nafta"],
                    "litros_nafta": round(d["litros_nafta"], 2),
                    "precio_canon_recurso": d["precio_canon_modulo"],
                    "monto_canon_recursos": round(d["monto_canon"], 2),
                    "monto_adicionales": d["monto_adicionales"],
                    "monto_combustible": round(d["monto_combustible_solo"], 2),
                    "monto_total": round(d["subtotal_dia"], 2),
                    "pagador": pag.strip(),
                    "cuil_pagador": cuil_pag.strip(),
                    "observaciones": obs.strip(),
                    "estado_central": "🟡 Pendiente",
                    "estado_asistencia": "",
                    "archivo_hab_b64": b64_hab,
                    "archivo_hab_nombre": f"{fecha_archivo} - Habilitacion - {nombre_limpio_ev}.{ext_hab}" if f_hab else "",
                    "archivo_hab_tipo": tipo_hab_env,
                    "archivo_comp_b64": b64_comp,
                    "archivo_comp_nombre": f"{fecha_archivo} - Comprobante - {nombre_limpio_ev}.{ext_comp}",
                    "archivo_comp_tipo": tipo_comp_env,
                    "archivo_cont_b64": b64_cont,
                    "archivo_cont_nombre": f"{fecha_archivo} - Contrato - {nombre_limpio_ev}.{ext_cont}" if f_cont else "",
                    "archivo_cont_tipo": tipo_cont_env,
                }
                res = _post_apps_script(payload)
                if res.get("status") == "success":
                    ids_creados.append(id_dia)
                else:
                    errores_envio.append(f"{id_dia}: {res.get('message')}")

            if not errores_envio:
                km_max_predio = max((max(d["km_moviles"], d["km_motos"]) for d in dias_lista if (d["cant_moviles"] > 0 or d["cant_motos"] > 0)), default=0.0)
                if km_max_predio > 0:
                    guardar_predio_frecuente(regional_fija, dependencia_fija, predio.strip(), km_max_predio)

                str_lit.success(
                    f"✅ Solicitud registrada con éxito (ID: **{id_base}** | {len(dias_lista)} {'días' if len(dias_lista) > 1 else 'día'} | "
                    f"Total: **${resumen_dias_calc['total_unificado']:,.2f}**)."
                )
                registrar_auditoria(
                    nombre_efectivo,
                    "Creación de Servicio",
                    f"ID: {id_base} | Días: {len(dias_lista)} | Evento: {tipo_ev.strip()} | Adic: ${resumen_dias_calc['total_adicionales']:,.2f} | Rec: ${resumen_dias_calc['total_combustible']:,.2f}",
                )
                str_lit.session_state.form_counter += 1
                str_lit.cache_data.clear()
            else:
                str_lit.error(f"Error al guardar: {' | '.join(errores_envio)}")

# --- 1. VISTA COLABORADOR ---
def vista_colaborador():
    dep = str_lit.session_state.dependencia
    reg = str_lit.session_state.regional
    nombre_efectivo = str_lit.session_state.nombre_apellido
    
    str_lit.sidebar.markdown(f"**{obtener_saludo(nombre_efectivo)}**")
    str_lit.sidebar.info(f"📍 **Dependencia:** {dep}\n\n🏢 **Regional:** {reg}\n\n👤 **Rol:** Colaborador")
    boton_refrescar()
    if str_lit.sidebar.button("🚪 Cerrar Sesión"):
        cerrar_sesion_completa()

    seccion_col = str_lit.radio(
        "Módulo Colaborador:",
        ["➕ Cargar Servicio", "📋 Mis Servicios", "📲 Enlaces"],
        horizontal=True,
        label_visibility="collapsed"
    )
    
    if seccion_col == "➕ Cargar Servicio":
        render_formulario_carga(reg, dep, "Colaborador", nombre_efectivo)

    elif seccion_col == "📋 Mis Servicios":
        str_lit.subheader(f"Historial de {dep}")
        data = cargar_servicios_df()
        if not data.empty and COL_DEP in data.columns:
            mis = data[data[COL_DEP].astype(str).str.strip() == str(dep).strip()]
            mis_agrup = _ordenar_df_por_fecha_asc(_agrupar_eventos_multidia_df(mis), COL_FECHA)
            str_lit.dataframe(mis_agrup, use_container_width=True)
            if not mis_agrup.empty:
                opciones_mis = [f"{r.get(COL_ID_SERV, '')} | {r.get(COL_TIPO_EV, '')} ({r.get(COL_FECHA, '')})" for _, r in mis_agrup.iterrows()]
                id_sel_col = str_lit.selectbox("Seleccionar expediente para descargar PDF:", options=opciones_mis)
                if str_lit.button("📥 Descargar PDF del Expediente"):
                    id_solo = id_sel_col.split(" | ")[0].strip()
                    row = _buscar_fila_por_id_o_base(mis, id_solo)
                    ruta_pdf = generar_pdf_servicio(row, df_todos=mis)
                    with open(ruta_pdf, "rb") as f:
                        str_lit.download_button("⬇️ Guardar PDF", data=f.read(), file_name=nombre_archivo_contratacion_pdf(row), mime="application/pdf")
                    os.unlink(ruta_pdf)
        else:
            str_lit.info("No hay servicios cargados para esta dependencia.")

    elif seccion_col == "📲 Enlaces":
        str_lit.subheader(f"Enlaces de Asistencia - {dep}")
        data = cargar_servicios_df()

        if not data.empty and COL_DEP in data.columns:
            df_env_col = data[data[COL_DEP].astype(str).str.strip() == str(dep).strip()].copy()

            if not df_env_col.empty:
                rango_env_col = str_lit.date_input("📅 Filtrar servicios por fecha (o rango):", value=[], key="rango_env_col")
                df_env_col = filtrar_por_rango_fecha(df_env_col, COL_FECHA, rango_env_col)
                df_env_col = _ordenar_df_por_fecha_asc(df_env_col, COL_FECHA)

                if df_env_col.empty:
                    str_lit.info("No hay servicios para el filtro de fecha seleccionado.")
                else:
                    cols_mostrar = [c for c in [COL_ID_SERV, COL_DEP, COL_TIPO_EV, COL_FECHA, COL_HORARIO] if c in df_env_col.columns]
                    str_lit.dataframe(df_env_col[cols_mostrar], use_container_width=True)

                    opciones_env = []
                    mapa_env = {}
                    for idx_r, (_, r) in enumerate(df_env_col.iterrows()):
                        id_val = str(r.get(COL_ID_SERV, "")).strip()
                        etq = f"{id_val} | {str(r.get(COL_TIPO_EV, 'Evento')).strip()} ({str(r.get(COL_FECHA, '')).strip()}) #{idx_r + 1}"
                        opciones_env.append(etq)
                        mapa_env[etq] = r

                    sel_env = str_lit.selectbox(
                        "Seleccioná 1 servicio para generar el enlace:",
                        options=opciones_env,
                        key="sel_env_col",
                    )

                    if sel_env and sel_env in mapa_env:
                        row_env = mapa_env[sel_env]
                        id_sel_env = str(row_env.get(COL_ID_SERV, "")).strip()
                        link_asist = generar_url_asistencia_servicio(id_sel_env)
                        link_liq_qr = generar_url_liquidacion_qr(id_sel_env)
                        evento_nom = str(row_env.get(COL_TIPO_EV, "")).strip()
                        fecha_ev = str(row_env.get(COL_FECHA, "")).strip()

                        str_lit.markdown("**🔗 Enlace de Asistencia (DNI y firma en planilla):**")
                        str_lit.code(link_asist, language="text")

                        c_qr, c_wa = str_lit.columns([1, 2])
                        with c_qr:
                            qr_buf = generar_qr_bytes(link_liq_qr or link_asist)
                            str_lit.image(qr_buf, caption="QR Liquidación (Escaneá con la cámara)", width=160)
                        with c_wa:
                            mensaje_wa = (
                                f"👮‍♂️ *POLICÍA DE LA RIOJA - ASISTENCIA DIGITAL*\n\n"
                                f"📌 *Evento:* {evento_nom}\n"
                                f"📅 *Fecha:* {fecha_ev}\n"
                                f"🆔 *ID:* {id_sel_env}\n\n"
                                f"Ingresá al siguiente enlace con tu DNI para registrar asistencia y firmar la planilla:\n"
                                f"👉 {link_asist}"
                            )
                            url_wa = f"https://api.whatsapp.com/send?text={requests.utils.quote(mensaje_wa)}"
                            str_lit.markdown(
                                f"<br><a href='{url_wa}' target='_blank' style='display:inline-block; background-color:#25D366; color:white; padding:12px 20px; border-radius:8px; text-decoration:none; font-weight:bold; font-size:15px;'>📲 Compartir Enlace por WhatsApp</a>",
                                unsafe_allow_html=True,
                            )
            else:
                str_lit.info("No hay servicios cargados para tu dependencia.")
        else:
            str_lit.info("No hay servicios disponibles.")

# --- 2. VISTA OBSERVADOR (CENTRAL D-3 / REGIONAL) ---
def vista_observador():
    nombre_efectivo = str_lit.session_state.nombre_apellido
    reg_usuario = str_lit.session_state.regional
    ve_todas = es_super_admin() or reg_usuario in ("", "Todas", "Central", "D-3")

    str_lit.sidebar.markdown(f"**{obtener_saludo(nombre_efectivo)}**")
    str_lit.sidebar.info(f"👁️ **Rol:** Observador\n\n🏢 **Ámbito:** {'Todas las Regionales' if ve_todas else reg_usuario}")
    boton_refrescar()
    if str_lit.sidebar.button("🚪 Cerrar Sesión"):
        cerrar_sesion_completa()

    seccion_obs = str_lit.radio(
        "Módulo Observador:",
        ["📄 Expedientes", "📊 Planillas de Asistencia"],
        horizontal=True,
        label_visibility="collapsed"
    )
    
    data = cargar_servicios_df()
    df_asist = cargar_asistencia_digital_df()

    if not data.empty and not ve_todas and COL_REGIONAL in data.columns:
        data_vista = data[data[COL_REGIONAL].astype(str).str.strip() == reg_usuario].copy()
    else:
        data_vista = data.copy()

    if seccion_obs == "📄 Expedientes":
        str_lit.subheader("Expedientes Operativos")
        if not data_vista.empty:
            c1, c2 = str_lit.columns(2)
            with c1:
                if ve_todas:
                    regs_disp = ["Todas"] + sorted([r for r in data_vista[COL_REGIONAL].astype(str).unique() if r.strip()])
                    regional_sel = str_lit.selectbox("Filtrar por Regional:", regs_disp)
                else:
                    regional_sel = reg_usuario
                    str_lit.text_input("Regional asignada:", value=reg_usuario, disabled=True)
            with c2:
                estado_sel = str_lit.selectbox("Filtrar por Estado:", ["Todos", "🟡 Pendiente", "🟢 Aprobado", "🔴 Rechazado"])
            
            df_filtrado = data_vista.copy()
            if ve_todas and regional_sel != "Todas":
                df_filtrado = df_filtrado[df_filtrado[COL_REGIONAL] == regional_sel]
            if estado_sel != "Todos":
                df_filtrado = df_filtrado[df_filtrado[COL_ESTADO_CENTRAL].astype(str).str.contains(estado_sel.split()[1], na=False)]

            rango_fecha_obs = str_lit.date_input("📅 Filtrar por fecha (o rango):", value=[], key="rango_obs_exp")
            df_filtrado = filtrar_por_rango_fecha(df_filtrado, COL_FECHA, rango_fecha_obs)

            df_filtrado_agrup = _ordenar_df_por_fecha_asc(_agrupar_eventos_multidia_df(df_filtrado), COL_FECHA)
            str_lit.dataframe(df_filtrado_agrup, use_container_width=True)

            rango_obs_txt = f"{regional_sel} | {rango_fecha_obs}" if rango_fecha_obs else regional_sel
            _bloque_consolidado_ui(df_filtrado, df_asist, rango_obs_txt, "obs", df_total=data_vista)
            
            opciones = [f"{r.get(COL_ID_SERV, '')} - {r.get(COL_REGIONAL, '')} / {r.get(COL_DEP, '')} ({r.get(COL_FECHA, '')})" for _, r in df_filtrado_agrup.iterrows()]
            if opciones:
                sel = str_lit.selectbox("Seleccionar expediente para descargar PDF:", options=opciones)
                if str_lit.button("📥 Generar y Descargar PDF"):
                    id_solo = sel.split(" - ")[0].strip()
                    row = _buscar_fila_por_id_o_base(df_filtrado, id_solo)
                    ruta_pdf = generar_pdf_servicio(row, df_todos=df_filtrado)
                    with open(ruta_pdf, "rb") as f:
                        str_lit.download_button("⬇️ Descargar PDF", data=f.read(), file_name=nombre_archivo_contratacion_pdf(row), mime="application/pdf")
                    os.unlink(ruta_pdf)
        else:
            str_lit.info("No hay registros disponibles.")

    elif seccion_obs == "📊 Planillas de Asistencia":
        str_lit.subheader("Planillas de Asistencia Digital")
        if not df_asist.empty and COL_ID_SERV in df_asist.columns and not data_vista.empty:
            df_asist_norm = df_asist.copy()
            df_asist_norm[COL_ID_SERV] = df_asist_norm[COL_ID_SERV].astype(str).str.strip()
            df_agrupado = df_asist_norm.groupby(COL_ID_SERV).agg(Efectivos_Cargados=("DNI", "count")).reset_index()

            data_norm = data_vista.copy()
            data_norm[COL_ID_SERV] = data_norm[COL_ID_SERV].astype(str).str.strip()
            df_resumen = pd.merge(df_agrupado, data_norm, on=COL_ID_SERV, how="inner")

            if not df_resumen.empty:
                c_ob1, c_ob2 = str_lit.columns(2)
                with c_ob1:
                    busqueda_asist = str_lit.text_input("🔍 Buscar evento por nombre:", key="busq_asist_obs")
                with c_ob2:
                    rango_asist_obs = str_lit.date_input("📅 Filtrar por fecha (o rango):", value=[], key="rango_asist_obs")

                df_resumen = filtrar_por_rango_fecha(df_resumen, COL_FECHA, rango_asist_obs)
                if busqueda_asist:
                    df_resumen = df_resumen[df_resumen[COL_TIPO_EV].astype(str).str.contains(busqueda_asist, case=False, na=False)]
                df_resumen = _ordenar_df_por_fecha_asc(df_resumen, COL_FECHA)

                cols_a_mostrar = [COL_ID_SERV, COL_REGIONAL, COL_DEP, COL_TIPO_EV, COL_FECHA, "Efectivos_Cargados"]
                str_lit.dataframe(df_resumen[cols_a_mostrar], use_container_width=True)
                str_lit.markdown("---")
                
                opciones_eventos = [f"{r.get(COL_ID_SERV, '')} | {r.get(COL_TIPO_EV, 'Evento')} - {r.get(COL_FECHA, '')} ({r.get(COL_UBI, '')})" for _, r in df_resumen.iterrows()]
                evento_elegido = str_lit.selectbox("Seleccioná el evento:", options=opciones_eventos, key="sel_asist_obs")
                
                if evento_elegido:
                    id_sel_asist = evento_elegido.split(" | ")[0].strip()
                    df_filtrado_evento = df_asist_norm[df_asist_norm[COL_ID_SERV] == id_sel_asist]
                    row_serv_asist = df_resumen[df_resumen[COL_ID_SERV] == id_sel_asist].iloc[0]
                    
                    if str_lit.button("🖨️ Generar Reporte Web (HTML)", key="btn_html_obs"):
                        with str_lit.spinner("Generando reporte..."):
                            col_enlace_ev = next((c for c in row_serv_asist.index if "Enlace Asistencia" in str(c)), COL_ENLACE_ASIST)
                            html_content = generar_reporte_html(
                                df_filtrado_evento, id_sel_asist, str(row_serv_asist.get(COL_TIPO_EV, "")), 
                                str(row_serv_asist.get(COL_FECHA, "")), str(row_serv_asist.get(COL_HORARIO, "")),
                                str(row_serv_asist.get(COL_UBI, "")), str(row_serv_asist.get(COL_REGIONAL, "")),
                                enlace_asistencia=str(row_serv_asist.get(col_enlace_ev, "")).strip(),
                            )
                            
                            nombre_ev = limpiar_texto_archivo(row_serv_asist.get(COL_TIPO_EV, ""))
                            fec_sel = str(row_serv_asist.get(COL_FECHA, ""))
                            nombre_archivo = f"Asistencia_{nombre_ev}_{fec_sel.replace('/','-')}.html"
                            
                            str_lit.download_button(
                                label=f"⬇️ Descargar {nombre_archivo}", data=html_content, file_name=nombre_archivo,
                                mime="text/html", help="Descargá este archivo para enviarlo o imprimirlo."
                            )
            else:
                str_lit.info("No hay planillas de asistencia cargadas.")
        else:
            str_lit.info("Aún no hay registros de asistencia.")

# --- 3. VISTA ADMINISTRADOR (REGIONAL) ---
def vista_admin():
    nombre_efectivo = str_lit.session_state.nombre_apellido
    regional_admin = str_lit.session_state.regional
    super_admin = es_super_admin()

    str_lit.sidebar.markdown(f"**{obtener_saludo(nombre_efectivo)}**")
    str_lit.sidebar.info(
        f"⚙️ **Panel Regional**\n\n🏢 **Regional:** {regional_admin}\n\n"
        f"{'👑 **Super Administrador (Global)**' if super_admin else '🔒 **Administrador Regional**'}"
    )
    boton_refrescar()
    if str_lit.sidebar.button("🚪 Cerrar Sesión"):
        cerrar_sesion_completa()
    
    data_raw = cargar_servicios_df()
    df_asist = cargar_asistencia_digital_df()

    if not data_raw.empty and COL_REGIONAL in data_raw.columns:
        if super_admin:
            regs_disponibles = ["Todas las Regionales"] + sorted(
                list(set(REGIONALES_VALIDAS + [r for r in data_raw[COL_REGIONAL].astype(str).unique() if r.strip()]))
            )
            idx_def = regs_disponibles.index(regional_admin) if regional_admin in regs_disponibles else 0
            regional_filtro = str_lit.sidebar.selectbox("🌐 Ver Regional:", regs_disponibles, index=idx_def)
            if regional_filtro == "Todas las Regionales":
                data = data_raw.copy()
            else:
                data = data_raw[data_raw[COL_REGIONAL].astype(str).str.strip() == regional_filtro].copy()
        else:
            regional_filtro = regional_admin
            data = data_raw[data_raw[COL_REGIONAL].astype(str).str.strip() == regional_admin].copy()
    else:
        regional_filtro = regional_admin
        data = data_raw.copy()

    if not data.empty:
        k1, k2, k3, k4 = str_lit.columns(4)
        total_serv = len(data)
        pendientes = len(data[data[COL_ESTADO_CENTRAL].astype(str).str.contains("Pendiente", na=False)])
        aprobados = len(data[data[COL_ESTADO_CENTRAL].astype(str).str.contains("Aprobado", na=False)])
        total_recaudado = sum(_obtener_desglose_economico(r)["total"] for _, r in data.iterrows())
        
        k1.markdown(f"<div class='kpi-card'><div class='kpi-title'>Servicios ({regional_filtro})</div><div class='kpi-value'>{total_serv}</div></div>", unsafe_allow_html=True)
        k2.markdown(f"<div class='kpi-card kpi-alert'><div class='kpi-title'>Pendientes</div><div class='kpi-value'>{pendientes}</div></div>", unsafe_allow_html=True)
        k3.markdown(f"<div class='kpi-card'><div class='kpi-title'>Aprobados</div><div class='kpi-value'>{aprobados}</div></div>", unsafe_allow_html=True)
        k4.markdown(f"<div class='kpi-card'><div class='kpi-title'>Recaudado</div><div class='kpi-value'>${total_recaudado:,.0f}</div></div>", unsafe_allow_html=True)
        str_lit.markdown("<br>", unsafe_allow_html=True)

    opciones_admin = ["📄 Expedientes", "➕ Cargar", "📲 Enlaces", "📊 Asistencias", "⚙️ Config."]
    if super_admin:
        opciones_admin.append("🕵️ Auditoría")

    seccion_adm = str_lit.radio(
        "Módulo Administrador:",
        opciones_admin,
        horizontal=True,
        label_visibility="collapsed"
    )
    
    if seccion_adm == "📄 Expedientes":
        str_lit.subheader(f"Auditoría y Aprobación - {regional_filtro}")
        if not data.empty:
            c1, c2 = str_lit.columns(2)
            with c1:
                deps_disp = ["Todas"] + sorted([d for d in data[COL_DEP].astype(str).unique() if d.strip()])
                dep_sel = str_lit.selectbox("Filtrar por Dependencia:", deps_disp)
            with c2:
                estado_sel = str_lit.selectbox("Filtrar por Estado:", ["Todos", "🟡 Pendiente", "🟢 Aprobado", "🔴 Rechazado"])
            
            df_filtrado = data.copy()
            if dep_sel != "Todas":
                df_filtrado = df_filtrado[df_filtrado[COL_DEP] == dep_sel]
            if estado_sel != "Todos":
                df_filtrado = df_filtrado[df_filtrado[COL_ESTADO_CENTRAL].astype(str).str.contains(estado_sel.split()[1], na=False)]

            rango_fecha_exp = str_lit.date_input("📅 Filtrar por fecha (o rango):", value=[], key="rango_adm_exp")
            df_filtrado = filtrar_por_rango_fecha(df_filtrado, COL_FECHA, rango_fecha_exp)

            df_filtrado_agrup = _ordenar_df_por_fecha_asc(_agrupar_eventos_multidia_df(df_filtrado), COL_FECHA)
            str_lit.dataframe(df_filtrado_agrup, use_container_width=True)

            rango_exp_txt = f"{regional_filtro} | {rango_fecha_exp}" if rango_fecha_exp else regional_filtro
            _bloque_consolidado_ui(df_filtrado, df_asist, rango_exp_txt, "adm", df_total=data)
            
            opciones = [f"{r.get(COL_ID_SERV, '')} - {r.get(COL_REGIONAL, '')} / {r.get(COL_DEP, '')} ({r.get(COL_FECHA, '')})" for _, r in df_filtrado_agrup.iterrows()]
            if opciones:
                sel = str_lit.selectbox("Seleccionar expediente para auditar:", options=opciones)
                id_solo = sel.split(" - ")[0].strip()
                row_sel = _buscar_fila_por_id_o_base(df_filtrado, id_solo)
                reg_del_expediente = str(row_sel.get(COL_REGIONAL, "")).strip()
                puede_gestionar = (reg_del_expediente == regional_admin)

                if not puede_gestionar:
                    str_lit.info(f"👁️ Modo solo lectura: este expediente pertenece a **{reg_del_expediente}**. Solo su Administrador Regional puede aprobarlo, editarlo o rechazarlo.")

                col_hab = next((c for c in row_sel.index if "Enlace Habilitación" in str(c)), "Enlace Habilitación")
                col_comp = next((c for c in row_sel.index if "Enlace Comprobante" in str(c)), "Enlace Comprobante")
                col_cont = next((c for c in row_sel.index if "Enlace Contrato" in str(c)), "Enlace Contrato")
                
                url_h = str(row_sel.get(col_hab, "")).strip()
                url_c = str(row_sel.get(col_comp, "")).strip()
                url_t = str(row_sel.get(col_cont, "")).strip()
                
                c_doc1, c_doc2, c_doc3 = str_lit.columns(3)
                with c_doc1:
                    if url_h.startswith("http"):
                        str_lit.markdown(f"[📄 Ver Habilitación]({url_h})")
                    else:
                        str_lit.caption("Sin Habilitación")
                with c_doc2:
                    if url_c.startswith("http"):
                        str_lit.markdown(f"[💳 Ver Comprobante]({url_c})")
                    else:
                        str_lit.caption("Sin Comprobante")
                with c_doc3:
                    if url_t.startswith("http"):
                        str_lit.markdown(f"[📝 Ver Contrato]({url_t})")
                    else:
                        str_lit.caption("Sin Contrato")

                c_b1, c_b2, c_b3 = str_lit.columns(3)
                with c_b1:
                    if str_lit.button("📥 PDF"):
                        ruta_pdf = generar_pdf_servicio(row_sel, df_todos=df_filtrado)
                        with open(ruta_pdf, "rb") as f:
                            str_lit.download_button("⬇️ Bajar PDF", data=f.read(), file_name=nombre_archivo_contratacion_pdf(row_sel), mime="application/pdf")
                        os.unlink(ruta_pdf)
                if puede_gestionar:
                    with c_b2:
                        if str_lit.button("✅ Aprobar"):
                            with str_lit.spinner("Aprobando..."):
                                res = _post_apps_script({"action": "aprobar_servicio", "id_servicio": id_solo})
                                if res.get("status") == "success":
                                    str_lit.success("¡Aprobado!")
                                    registrar_auditoria(nombre_efectivo, "Aprobación de Servicio", f"ID: {id_solo} ({reg_del_expediente})")
                                    str_lit.cache_data.clear()
                                    str_lit.rerun()
                                else:
                                    str_lit.error(f"Error: {res.get('message')}")
                    with c_b3:
                        if str_lit.button("🔴 Rechazar"):
                            with str_lit.spinner("Rechazando..."):
                                res = _post_apps_script({"action": "rechazar_servicio", "id_servicio": id_solo})
                                if res.get("status") == "success":
                                    str_lit.warning("Rechazado.")
                                    registrar_auditoria(nombre_efectivo, "Rechazo de Servicio", f"ID: {id_solo} ({reg_del_expediente})")
                                    str_lit.cache_data.clear()
                                    str_lit.rerun()
                                else:
                                    str_lit.error(f"Error: {res.get('message')}")

                if puede_gestionar:
                    with str_lit.expander("✏️ Modificar Datos / Montos / Archivos", expanded=False):
                        with str_lit.form(f"form_edit_{id_solo}"):
                            e_tipo = str_lit.text_input("Tipo de Evento", value=str(row_sel.get(COL_TIPO_EV, "")))
                            e_pred = str_lit.text_input("Predio / Lugar", value=str(row_sel.get(COL_UBI, "")))
                            c_ef1, c_ef2 = str_lit.columns(2)
                            with c_ef1:
                                e_fec = str_lit.text_input("Fecha (DD/MM/AAAA)", value=str(row_sel.get(COL_FECHA, "")))
                                e_org = str_lit.text_input("Organizador", value=str(row_sel.get(COL_ORGANIZADOR, "")))
                                e_pag = str_lit.text_input("Pagador", value=str(row_sel.get("Pagador", "")))
                            with c_ef2:
                                e_hor = str_lit.text_input("Horario", value=str(row_sel.get(COL_HORARIO, "")))
                                e_corg = str_lit.text_input("CUIL Organizador", value=str(row_sel.get("CUIL Organizador", "")), max_chars=11)
                                e_cpag = str_lit.text_input("CUIL Pagador", value=str(row_sel.get("CUIL Pagador", "")), max_chars=11)
                            
                            str_lit.markdown("**💰 Edición de Efectivos, Móviles, Motos y Montos**")
                            c_em1, c_em2, c_em3, c_em4 = str_lit.columns(4)
                            with c_em1:
                                e_jefes = str_lit.number_input("Cant. Jefes", min_value=0, value=int(_parsear_monto(row_sel.get("Cant Jefes", 0), 0)))
                            with c_em2:
                                e_subs = str_lit.number_input("Cant. Convencionales", min_value=0, value=int(_parsear_monto(row_sel.get("Cant Subalternos", 0), 0)))
                            with c_em3:
                                e_moviles = str_lit.number_input("Cant. Móviles", min_value=0, value=int(_parsear_monto(row_sel.get("Cant Moviles", 0), 0)))
                            with c_em4:
                                e_motos = str_lit.number_input("Cant. Motos", min_value=0, value=int(_parsear_monto(row_sel.get("Cant Motos", 0), 0)))

                            desg_actual = _obtener_desglose_economico(row_sel)
                            c_em5, c_em6, c_em7, c_em8 = str_lit.columns(4)
                            with c_em5:
                                e_km = str_lit.number_input("Km Móviles", min_value=0.0, value=_parsear_monto(row_sel.get("Km Movil", 0), 0.0), format="%.1f")
                            with c_em6:
                                e_km_motos = str_lit.number_input("Km Motos", min_value=0.0, value=_parsear_monto(row_sel.get("Km Motos", 0), 0.0), format="%.1f")
                            with c_em7:
                                e_monto_adic = str_lit.number_input("Monto Adicionales ($)", min_value=0.0, value=desg_actual["adicionales"], format="%.2f")
                            with c_em8:
                                e_monto_comb = str_lit.number_input("Monto Recursos/Comb ($)", min_value=0.0, value=desg_actual["combustible"], format="%.2f")

                            e_monto_total_calc = e_monto_adic + e_monto_comb
                            e_litros_calc = round(e_moviles * (e_km / 5.0), 2)
                            e_litros_nafta_calc = round(e_motos * (e_km_motos / 10.0), 2)
                            str_lit.caption(
                                f"Diesel est.: **{e_litros_calc:.2f} L** | Nafta est.: **{e_litros_nafta_calc:.2f} L** | "
                                f"Monto Total Unificado: **${e_monto_total_calc:,.2f}**"
                            )
                            e_obs = str_lit.text_area("Observaciones", value=str(row_sel.get(COL_OBS, "")))
                            
                            str_lit.markdown("**📎 Reemplazar Documentación (Opcional)**")
                            ef_hab = str_lit.file_uploader("Nueva Habilitación", type=["pdf", "jpg", "jpeg", "png"])
                            ef_comp = str_lit.file_uploader("Nuevo Comprobante", type=["pdf", "jpg", "jpeg", "png"])
                            ef_cont = str_lit.file_uploader("Nuevo Contrato", type=["pdf", "jpg", "jpeg", "png"])
                            
                            if str_lit.form_submit_button("💾 Guardar Cambios"):
                                with str_lit.spinner("Actualizando..."):
                                    nom_limpio = limpiar_texto_archivo(e_tipo)
                                    fec_arch = e_fec.replace("/", "-")
                                    eh_ext, eh_tipo = _extension_y_tipo_envio(ef_hab) if ef_hab else ("", "")
                                    ec_ext, ec_tipo = _extension_y_tipo_envio(ef_comp) if ef_comp else ("", "")
                                    et_ext, et_tipo = _extension_y_tipo_envio(ef_cont) if ef_cont else ("", "")
                                    payload_edit = {
                                        "action": "editar_servicio",
                                        "id_servicio": id_solo,
                                        "tipo_evento": e_tipo,
                                        "predio": e_pred,
                                        "ubicacion_predio": e_pred,
                                        "fecha_evento": e_fec,
                                        "horario": e_hor,
                                        "organizador": e_org,
                                        "cuil_organizador": e_corg,
                                        "pagador": e_pag,
                                        "cuil_pagador": e_cpag,
                                        "cant_jefes": e_jefes,
                                        "cant_subalternos": e_subs,
                                        "cant_moviles": e_moviles,
                                        "km_movil": e_km,
                                        "litros_combustible": e_litros_calc,
                                        "cant_motos": e_motos,
                                        "km_motos": e_km_motos,
                                        "litros_nafta": e_litros_nafta_calc,
                                        "monto_adicionales": e_monto_adic,
                                        "monto_combustible": e_monto_comb,
                                        "monto_total": e_monto_total_calc,
                                        "observaciones": e_obs,
                                        "archivo_hab_b64": preparar_archivo_base64(ef_hab) if ef_hab else "",
                                        "archivo_hab_nombre": f"{fec_arch} - Habilitacion - {nom_limpio}.{eh_ext}" if ef_hab else "",
                                        "archivo_hab_tipo": eh_tipo,
                                        "archivo_comp_b64": preparar_archivo_base64(ef_comp) if ef_comp else "",
                                        "archivo_comp_nombre": f"{fec_arch} - Comprobante - {nom_limpio}.{ec_ext}" if ef_comp else "",
                                        "archivo_comp_tipo": ec_tipo,
                                        "archivo_cont_b64": preparar_archivo_base64(ef_cont) if ef_cont else "",
                                        "archivo_cont_nombre": f"{fec_arch} - Contrato - {nom_limpio}.{et_ext}" if ef_cont else "",
                                        "archivo_cont_tipo": et_tipo,
                                    }
                                    res_ed = _post_apps_script(payload_edit)
                                    if res_ed.get("status") == "success":
                                        str_lit.success("Actualizado.")
                                        registrar_auditoria(nombre_efectivo, "Edición de Servicio", f"ID: {id_solo} | Nuevo Total: ${e_monto_total_calc:,.2f}")
                                        str_lit.cache_data.clear()
                                        str_lit.rerun()
                                    else:
                                        str_lit.error(f"Error: {res_ed.get('message')}")
        else:
            str_lit.info("No hay expedientes para esta Regional.")

    elif seccion_adm == "➕ Cargar":
        render_formulario_carga(regional_admin, f"Central {regional_admin}", "Administrador", nombre_efectivo)

    elif seccion_adm == "📲 Enlaces":
        str_lit.subheader(f"Enlaces de Asistencia - {regional_filtro}")

        if not data.empty:
            c_e1, c_e2 = str_lit.columns(2)
            with c_e1:
                deps_env = ["Todas"] + sorted([d for d in data[COL_DEP].astype(str).unique() if str(d).strip()])
                dep_env_sel = str_lit.selectbox("Filtrar por Dependencia:", deps_env, key="dep_env")
            with c_e2:
                rango_fecha_env = str_lit.date_input("📅 Filtrar por fecha (o rango):", value=[], key="rango_env")

            df_filtrado_env = data.copy() if dep_env_sel == "Todas" else data[data[COL_DEP].astype(str).str.strip() == str(dep_env_sel).strip()].copy()
            df_filtrado_env = filtrar_por_rango_fecha(df_filtrado_env, COL_FECHA, rango_fecha_env)
            df_filtrado_env = _ordenar_df_por_fecha_asc(df_filtrado_env, COL_FECHA)

            if df_filtrado_env.empty:
                str_lit.info("No hay servicios que coincidan con el filtro seleccionado.")
            else:
                cols_mostrar = [c for c in [COL_ID_SERV, COL_REGIONAL, COL_DEP, COL_TIPO_EV, COL_FECHA, COL_HORARIO] if c in df_filtrado_env.columns]
                str_lit.dataframe(df_filtrado_env[cols_mostrar], use_container_width=True)

                opciones_env = []
                mapa_env = {}
                for idx_r, (_, r) in enumerate(df_filtrado_env.iterrows()):
                    id_val = str(r.get(COL_ID_SERV, "")).strip()
                    etq = f"{id_val} | {str(r.get(COL_TIPO_EV, 'Evento')).strip()} - {str(r.get(COL_DEP, '')).strip()} ({str(r.get(COL_FECHA, '')).strip()}) #{idx_r + 1}"
                    opciones_env.append(etq)
                    mapa_env[etq] = r

                sel_env = str_lit.selectbox(
                    "Seleccioná 1 servicio para generar el enlace:",
                    options=opciones_env,
                    key="sel_env",
                )

                if sel_env and sel_env in mapa_env:
                    row_env = mapa_env[sel_env]
                    id_sel_env = str(row_env.get(COL_ID_SERV, "")).strip()
                    link_asist = generar_url_asistencia_servicio(id_sel_env)
                    link_liq_qr = generar_url_liquidacion_qr(id_sel_env)
                    evento_nom = str(row_env.get(COL_TIPO_EV, "")).strip()
                    fecha_ev = str(row_env.get(COL_FECHA, "")).strip()

                    str_lit.markdown("**🔗 Enlace de Asistencia (DNI y firma en planilla):**")
                    str_lit.code(link_asist, language="text")

                    c_qr, c_wa = str_lit.columns([1, 2])
                    with c_qr:
                        qr_buf = generar_qr_bytes(link_liq_qr or link_asist)
                        str_lit.image(qr_buf, caption="QR Liquidación (Escaneá con la cámara)", width=160)
                    with c_wa:
                        mensaje_wa = (
                            f"👮‍♂️ *POLICÍA DE LA RIOJA - ASISTENCIA DIGITAL*\n\n"
                            f"📌 *Evento:* {evento_nom}\n"
                            f"📅 *Fecha:* {fecha_ev}\n"
                            f"🆔 *ID:* {id_sel_env}\n\n"
                            f"Ingresá al siguiente enlace con tu DNI para registrar asistencia y firmar la planilla:\n"
                            f"👉 {link_asist}"
                        )
                        url_wa = f"https://api.whatsapp.com/send?text={requests.utils.quote(mensaje_wa)}"
                        str_lit.markdown(
                            f"<br><a href='{url_wa}' target='_blank' style='display:inline-block; background-color:#25D366; color:white; padding:12px 20px; border-radius:8px; text-decoration:none; font-weight:bold; font-size:15px;'>📲 Compartir Enlace por WhatsApp</a>",
                            unsafe_allow_html=True,
                        )
        else:
            str_lit.info("No hay servicios cargados.")

    elif seccion_adm == "📊 Asistencias":
        str_lit.subheader("Listado y Descarga de Asistencias")
        if not df_asist.empty and COL_ID_SERV in df_asist.columns and not data.empty:
            df_asist_norm = df_asist.copy()
            df_asist_norm[COL_ID_SERV] = df_asist_norm[COL_ID_SERV].astype(str).str.strip()
            df_agrupado = df_asist_norm.groupby(COL_ID_SERV).agg(Efectivos_Cargados=("DNI", "count")).reset_index()

            data_norm = data.copy()
            data_norm[COL_ID_SERV] = data_norm[COL_ID_SERV].astype(str).str.strip()
            candidatas_est_base = [c for c in data_norm.columns if "estado asistencia" in str(c).strip().lower()]
            col_est_base = candidatas_est_base[-1] if candidatas_est_base else COL_ESTADO_ASIST
            if col_est_base not in data_norm.columns:
                data_norm[col_est_base] = ""
            data_norm["_estado_asist_real"] = data_norm[col_est_base].fillna("").astype(str).str.strip()

            df_resumen = pd.merge(df_agrupado, data_norm, on=COL_ID_SERV, how="inner")

            if not df_resumen.empty:
                filtro_asist = str_lit.radio("Filtrar por estado:", ["Todas", "🟡 Pendientes", "🟢 Enviadas"], horizontal=True, key="filtro_asist")
                est_series = df_resumen["_estado_asist_real"].fillna("").astype(str).str.strip()
                es_enviada = est_series.str.startswith("🟢") | est_series.str.lower().str.contains("enviad", na=False)

                if filtro_asist == "🟡 Pendientes":
                    df_mostrar = df_resumen[~es_enviada]
                elif filtro_asist == "🟢 Enviadas":
                    df_mostrar = df_resumen[es_enviada]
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

                df_mostrar = _ordenar_df_por_fecha_asc(df_mostrar, COL_FECHA)

                cols_a_mostrar = [COL_ID_SERV, COL_REGIONAL, COL_DEP, COL_TIPO_EV, COL_FECHA, "Efectivos_Cargados"]
                str_lit.dataframe(df_mostrar[cols_a_mostrar], use_container_width=True)
                str_lit.markdown("---")
                
                opciones_eventos = [f"{r.get(COL_ID_SERV, '')} | {r.get(COL_TIPO_EV, 'Evento')} - {r.get(COL_FECHA, '')} ({r.get(COL_UBI, '')})" for _, r in df_mostrar.iterrows()]
                evento_elegido = str_lit.selectbox("Seleccioná el evento:", options=opciones_eventos, key="sel_asist")
                
                if evento_elegido:
                    id_sel_asist = evento_elegido.split(" | ")[0].strip()
                    df_filtrado_evento = df_asist_norm[df_asist_norm[COL_ID_SERV] == id_sel_asist]
                    row_serv_asist = df_resumen[df_resumen[COL_ID_SERV] == id_sel_asist].iloc[0]
                    puede_mod_asist = (str(row_serv_asist.get(COL_REGIONAL, "")).strip() == regional_admin)
                    ya_enviada = bool(
                        str(row_serv_asist.get("_estado_asist_real", "")).strip().startswith("🟢")
                        or "enviad" in str(row_serv_asist.get("_estado_asist_real", "")).strip().lower()
                    )
                    
                    c_btn_pdf, c_btn_marcar = str_lit.columns(2)
                    
                    with c_btn_pdf:
                        if str_lit.button("🖨️ Generar Reporte Web (HTML)"):
                            with str_lit.spinner("Generando reporte..."):
                                col_enlace_ev = next((c for c in row_serv_asist.index if "Enlace Asistencia" in str(c)), COL_ENLACE_ASIST)
                                html_content = generar_reporte_html(
                                    df_filtrado_evento, id_sel_asist, str(row_serv_asist.get(COL_TIPO_EV, "")), 
                                    str(row_serv_asist.get(COL_FECHA, "")), str(row_serv_asist.get(COL_HORARIO, "")),
                                    str(row_serv_asist.get(COL_UBI, "")), str(row_serv_asist.get(COL_REGIONAL, "")),
                                    enlace_asistencia=str(row_serv_asist.get(col_enlace_ev, "")).strip(),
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
                            if not ya_enviada:
                                if str_lit.button("✅ Marcar Asistencia como Enviada"):
                                    with str_lit.spinner("Actualizando..."):
                                        res = _post_apps_script({"action": "marcar_asistencia_enviada", "id_servicio": id_sel_asist})
                                        if res.get("status") == "success":
                                            str_lit.success("Planilla marcada como enviada.")
                                            registrar_auditoria(nombre_efectivo, "Envío de Asistencia", f"ID: {id_sel_asist}")
                                            str_lit.cache_data.clear()
                                            str_lit.rerun()
                                        else:
                                            str_lit.error(f"Error: {res.get('message')}")
                            else:
                                str_lit.success("Esta planilla ya fue marcada como enviada.")
            else:
                str_lit.info("No hay registros de asistencia para esta Regional.")
        else:
            str_lit.info("Aún no hay registros de asistencia.")

    elif seccion_adm == "⚙️ Config.":
        str_lit.subheader("Configuración Operativa y Usuarios")

        str_lit.markdown("### 💰 Tarifas Vigentes de Servicios, Combustible y Recursos")
        if super_admin:
            tarifas_curr = cargar_parametros_tarifas()
            with str_lit.form("form_tarifas_config"):
                ct1, ct2 = str_lit.columns(2)
                with ct1:
                    val_jefe = str_lit.number_input("Servicio Simple Oficial Jefe ($)", min_value=0.0, step=500.0, value=float(tarifas_curr["precio_jefe"]), format="%.2f")
                with ct2:
                    val_sub = str_lit.number_input("Servicio Simple Convencional ($)", min_value=0.0, step=500.0, value=float(tarifas_curr["precio_sub"]), format="%.2f")

                ct3, ct4, ct5 = str_lit.columns(3)
                with ct3:
                    val_comb = str_lit.number_input("Infinia Diesel ($/L - Móviles)", min_value=0.0, step=10.0, value=float(tarifas_curr["precio_combustible"]), format="%.2f")
                with ct4:
                    val_nafta = str_lit.number_input("Nafta Infinia ($/L - Motos)", min_value=0.0, step=10.0, value=float(tarifas_curr["precio_nafta"]), format="%.2f")
                with ct5:
                    val_canon = str_lit.number_input("Canon Recurso / Módulo 4h ($)", min_value=0.0, step=500.0, value=float(tarifas_curr["precio_canon_recurso"]), format="%.2f")

                if str_lit.form_submit_button("💾 Guardar Tarifas Actualizadas", use_container_width=True):
                    if guardar_parametros_tarifas(val_jefe, val_sub, val_comb, val_nafta, val_canon):
                        str_lit.success("✅ Tarifas actualizadas y aplicadas en todo el sistema.")
                        registrar_auditoria(
                            nombre_efectivo,
                            "Actualización de Tarifas",
                            f"Jefe: ${val_jefe:,.2f} | Conv: ${val_sub:,.2f} | Diesel: ${val_comb:,.2f} | Nafta: ${val_nafta:,.2f} | Canon: ${val_canon:,.2f}",
                        )
                        str_lit.rerun()
                    else:
                        str_lit.error("No se pudieron guardar las tarifas en la pestaña Config.")
        else:
            tarifas_curr = cargar_parametros_tarifas()
            str_lit.info(
                f"Tarifas globales vigentes: **Jefe:** ${tarifas_curr['precio_jefe']:,.2f} | "
                f"**Convencional:** ${tarifas_curr['precio_sub']:,.2f} | "
                f"**Infinia Diesel:** ${tarifas_curr['precio_combustible']:,.2f}/L | "
                f"**Nafta Infinia:** ${tarifas_curr['precio_nafta']:,.2f}/L | "
                f"**Canon Recurso:** ${tarifas_curr['precio_canon_recurso']:,.2f}/mód."
            )

        str_lit.markdown("---")
        str_lit.markdown("### 👤 Alta de Usuarios y Reseteo de Claves")
        with str_lit.form("form_usuario"):
            c_u1, c_u2 = str_lit.columns(2)
            with c_u1:
                u_dni = str_lit.text_input("DNI (sin puntos)")
                u_nom = str_lit.text_input("Jerarquía, Apellido y Nombre")
            with c_u2:
                if super_admin:
                    u_reg = str_lit.selectbox("Regional", REGIONALES_VALIDAS, index=REGIONALES_VALIDAS.index("Regional Quinta"))
                else:
                    u_reg = regional_admin
                    str_lit.text_input("Regional", value=regional_admin, disabled=True)
                u_dep = str_lit.text_input("Dependencia")
            u_rol = str_lit.selectbox("Rol", ["Colaborador", "Administrador", "Observador"])
            if str_lit.form_submit_button("💾 Registrar / Actualizar"):
                if u_dni and u_nom and u_dep:
                    res = _post_apps_script({
                        "action": "crear_usuario",
                        "dni": u_dni.strip(),
                        "nombre": u_nom.strip(),
                        "regional": u_reg,
                        "dependencia": u_dep.strip(),
                        "rol": u_rol,
                    })
                    if res.get("status") == "success":
                        str_lit.success("Usuario guardado.")
                        registrar_auditoria(nombre_efectivo, "Alta/Edición Usuario", f"DNI: {u_dni} | {u_nom} | {u_reg} ({u_rol})")
                        str_lit.cache_data.clear()
                    else:
                        str_lit.error(f"Error: {res.get('message')}")
                else:
                    str_lit.warning("Completá todos los campos.")
                
        with str_lit.form("form_reset"):
            dni_reset = str_lit.text_input("DNI para blanquear contraseña")
            if str_lit.form_submit_button("🔄 Blanquear"):
                if dni_reset:
                    res = _post_apps_script({"action": "resetear_password", "dni": dni_reset.strip()})
                    if res.get("status") == "success":
                        str_lit.success("Contraseña blanqueada.")
                        registrar_auditoria(nombre_efectivo, "Blanqueo de Clave", f"DNI: {dni_reset}")
                        str_lit.cache_data.clear()
                    else:
                        str_lit.error(f"Error: {res.get('message')}")
                    
        if super_admin:
            str_lit.markdown("---")
            str_lit.markdown("### 🛠️ Control Global de Mantenimiento")
            mant = verificar_modo_mantenimiento()
            if str_lit.button(f"{'🟢 DESACTIVAR' if mant else '🔴 ACTIVAR'} Mantenimiento"):
                res = _post_apps_script({"action": "toggle_mantenimiento", "estado": "INACTIVO" if mant else "ACTIVO"})
                if res.get("status") == "success":
                    registrar_auditoria(nombre_efectivo, "Modo Mantenimiento", f"Estado cambiado a {'INACTIVO' if mant else 'ACTIVO'}")
                    str_lit.cache_data.clear()
                    str_lit.rerun()

    elif seccion_adm == "🕵️ Auditoría" and super_admin:
        str_lit.subheader("Registro de Auditoría del Sistema (Global)")
        str_lit.caption("Historial de movimientos, aprobaciones y accesos en todas las Regionales.")
        df_aud = cargar_auditoria_df()
        if not df_aud.empty:
            str_lit.dataframe(df_aud.iloc[::-1], use_container_width=True)
        else:
            str_lit.info("Aún no hay movimientos registrados en la auditoría.")

# --- ENRUTADOR PRINCIPAL ---
def main():
    mant = verificar_modo_mantenimiento()
    if mant and not es_super_admin():
        str_lit.warning("🛠️ **SISTEMA EN MANTENIMIENTO** - Vuelva a intentar en unos minutos.")
        if str_lit.session_state.autenticado:
            if str_lit.button("🚪 Salir"):
                cerrar_sesion_completa()
        else:
            with str_lit.expander("Acceso Técnico"):
                vista_login()
        return

    if not str_lit.session_state.autenticado:
        vista_login()
    else:
        if mant and es_super_admin():
            str_lit.error("⚠️ MODO MANTENIMIENTO ACTIVO (Solo visible para Super Administrador)")
        rol = str_lit.session_state.rol
        if rol == "Colaborador":
            vista_colaborador()
        elif rol == "Observador":
            vista_observador()
        elif rol == "Administrador":
            vista_admin()
        else:
            str_lit.error("Rol no reconocido.")

if __name__ == "__main__":
    main()
