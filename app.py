import streamlit as str_lit
import pandas as pd
import requests
import datetime
import tempfile
import os
import io
import json
import base64
import unicodedata
import logging
import re
import hashlib
import hmac
import qrcode
from urllib.parse import quote
from fpdf import FPDF
from PIL import Image

# --- LOGGING Y CONFIGURACIÓN ---
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

str_lit.set_page_config(
    page_title="Gestión de Servicios Adicionales",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# --- ESTILOS VISUALES ---
str_lit.markdown("""
    <style>
        .main-header { background: linear-gradient(90deg, #002060 0%, #003366 100%); padding: 14px 20px; border-radius: 10px; color: white; text-align: center; margin-bottom: 16px; border-bottom: 4px solid #D4AF37; }
        .main-header h2 { margin: 0; font-size: 1.4rem; }
        .main-header p { margin: 3px 0 0; font-size: 0.85rem; opacity: 0.9; }
        .stButton>button { background-color: #002060; color: white; font-weight: 600; border-radius: 8px; border: none; padding: 0.55rem 1rem; width: 100%; }
        .stButton>button:hover { background-color: #003366; color: #D4AF37; }
        .kpi-card { background-color: #f8fafc; border-left: 5px solid #002060; padding: 14px; border-radius: 8px; box-shadow: 0 2px 6px rgba(0,0,0,0.05); text-align: center; }
        .kpi-title { font-size: 0.78rem; color: #64748b; font-weight: 700; text-transform: uppercase; }
        .kpi-value { font-size: 1.55rem; color: #002060; font-weight: 800; margin-top: 4px; }
        .kpi-alert { border-left-color: #d97706; }
        .preview-box { background-color: #f1f5f9; border: 1px solid #cbd5e1; border-radius: 8px; padding: 14px; margin-bottom: 14px; font-size: 0.9rem; }
        div[data-testid="stRadio"] > div { flex-direction: row; flex-wrap: wrap; gap: 6px; background-color: #f1f5f9; padding: 6px; border-radius: 10px; }
    </style>
""", unsafe_allow_html=True)

str_lit.markdown("""
    <div class="main-header">
        <h2>🛡️ POLICÍA DE LA PROVINCIA DE LA RIOJA</h2>
        <p>Sistema Integral de Gestión de Servicios Adicionales</p>
    </div>
""", unsafe_allow_html=True)

# --- CREDENCIALES Y CONSTANTES ---
SHEET_ID = str_lit.secrets.get("SHEET_ID", "1k_v1_iE4q8_eR24-0u0B9yV9Q0rY4_E9H0_F2I8S7oY")
URL_APPS_SCRIPT = str_lit.secrets.get("URL_APPS_SCRIPT", "")
SESSION_SECRET = str_lit.secrets.get("SESSION_SECRET", f"{SHEET_ID}_UR5_LR_2026")
ADMIN_GLOBAL_DNI = "29940254"

REGIONALES_VALIDAS = [
    "Regional Primera", "Regional Segunda", "Regional Tercera",
    "Regional Cuarta", "Regional Quinta", "Regional Sexta"
]

COL_ID_SERV = "ID Servicio"
COL_REGIONAL = "Regional"
COL_DEP = "Dependencia"
COL_FECHA = "Fecha Evento"
COL_TIPO_EV = "Tipo de Evento"
COL_ORGANIZADOR = "Organizador"
COL_UBI = "Ubicación Predio"
COL_HORARIO = "Horario"
COL_OBS = "Observaciones"
COL_ESTADO_CENTRAL = "Estado Central"
COL_ESTADO_ASIST = "Estado Asistencia"
COL_ENLACE_ASIST = "Enlace Asistencia"

# --- VALORES ECONÓMICOS POR DEFECTO ---
PRECIO_JEFE_DEFAULT = 33000.0
PRECIO_SUB_DEFAULT = 28000.0
PRECIO_COMBUSTIBLE_DEFAULT = 2000.0
KM_POR_LITRO_MOVIL = 5.0  # 1 litro cada 5 km recorridos

# --- FUNCIONES DE SESIÓN PERSISTENTE (ANTI-RECARGA F5) ---
def _generar_token_sesion(dni: str) -> str:
    return hmac.new(SESSION_SECRET.encode("utf-8"), str(dni).strip().encode("utf-8"), hashlib.sha256).hexdigest()[:24]

def _validar_token_sesion(dni: str, token: str) -> bool:
    if not dni or not token:
        return False
    return hmac.compare_digest(_generar_token_sesion(dni), str(token).strip())

# --- ESTADO DE SESIÓN ---
for key, val in {
    "autenticado": False, "usuario_dni": "", "regional": "",
    "dependencia": "", "rol": "", "nombre_apellido": "",
    "cambio_clave_requerido": False, "form_counter": 0
}.items():
    if key not in str_lit.session_state:
        str_lit.session_state[key] = val

def cerrar_sesion_completa():
    if "sid" in str_lit.query_params:
        del str_lit.query_params["sid"]
    for key in ["autenticado", "usuario_dni", "regional", "dependencia", "rol", "nombre_apellido", "cambio_clave_requerido"]:
        str_lit.session_state[key] = False if key in ["autenticado", "cambio_clave_requerido"] else ""
    str_lit.rerun()

def es_super_admin() -> bool:
    return str(str_lit.session_state.usuario_dni).strip() == ADMIN_GLOBAL_DNI

# --- FUNCIONES AUXILIARES ---
def generar_qr_bytes(url: str) -> io.BytesIO:
    qr = qrcode.QRCode(version=1, box_size=8, border=2)
    qr.add_data(url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#002060", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf

def generar_url_liquidacion_qr(id_servicio: str) -> str:
    base_url = str(URL_APPS_SCRIPT or "").strip()
    id_limpio = str(id_servicio or "").strip()
    if base_url and id_limpio:
        sep = "&" if "?" in base_url else "?"
        return f"{base_url}{sep}action=liquidar_qr&id_servicio={quote(id_limpio)}"
    return ""

def _parsear_fecha_segura(valor):
    if pd.isna(valor) or valor is None:
        return pd.NaT
    if isinstance(valor, datetime.datetime):
        return pd.Timestamp(valor.date())
    if isinstance(valor, datetime.date):
        return pd.Timestamp(valor)
    s = str(valor).strip()
    if not s or s.lower() in ("nan", "none", "nat"):
        return pd.NaT
    if " " in s:
        s = s.split(" ")[0].strip()
    if "/" in s:
        partes = s.split("/")
        if len(partes) == 3:
            if len(partes[0]) == 4:
                return pd.to_datetime(s, format="%Y/%m/%d", errors="coerce")
            return pd.to_datetime(s, format="%d/%m/%Y", errors="coerce")
    if "-" in s:
        partes = s.split("-")
        if len(partes) == 3:
            if len(partes[0]) == 4:
                return pd.to_datetime(s, format="%Y-%m-%d", errors="coerce")
            return pd.to_datetime(s, format="%d-%m-%Y", errors="coerce")
    return pd.to_datetime(s, dayfirst=True, errors="coerce")

def _ordenar_df_por_fecha_asc(df: pd.DataFrame, col_fecha: str = COL_FECHA) -> pd.DataFrame:
    if df is None or df.empty or col_fecha not in df.columns:
        return df
    df_ord = df.copy()
    df_ord["_fecha_sort"] = df_ord[col_fecha].apply(_parsear_fecha_segura)
    df_ord = df_ord.sort_values(by="_fecha_sort", ascending=True, na_position="last").drop(columns=["_fecha_sort"])
    return df_ord.reset_index(drop=True)

def filtrar_por_rango_fecha(df: pd.DataFrame, col_fecha: str, rango_fechas) -> pd.DataFrame:
    if df.empty or col_fecha not in df.columns or not rango_fechas:
        return df
    if isinstance(rango_fechas, (tuple, list)):
        if len(rango_fechas) == 0:
            return df
        f_inicio = pd.Timestamp(rango_fechas[0])
        f_fin = pd.Timestamp(rango_fechas[1]) if len(rango_fechas) > 1 and rango_fechas[1] is not None else f_inicio
    else:
        f_inicio = f_fin = pd.Timestamp(rango_fechas)
    
    fechas_dt = df[col_fecha].apply(_parsear_fecha_segura)
    mask = (fechas_dt >= f_inicio) & (fechas_dt <= f_fin)
    return df[mask]

def obtener_saludo(nombre_completo: str) -> str:
    hora = datetime.datetime.now().hour
    saludo = "Buenos días" if 6 <= hora < 13 else ("Buenas tardes" if 13 <= hora < 20 else "Buenas noches")
    return f"👋 ¡{saludo}, {nombre_completo}!"

def limpiar_texto_archivo(texto: str) -> str:
    s = unicodedata.normalize("NFKD", str(texto)).encode("ASCII", "ignore").decode("utf-8")
    return re.sub(r'[\\/*?:"<>|]', "", s).strip()

def validar_cuil(cuil: str) -> bool:
    limpio = str(cuil).strip()
    return len(limpio) == 11 and limpio.isdigit()

def _parsear_monto(valor, default: float = 0.0) -> float:
    if pd.isna(valor) or valor is None:
        return default
    if isinstance(valor, (int, float)):
        return float(valor)
    s = str(valor).replace("$", "").strip()
    if not s:
        return default
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        s = s.replace(",", ".")
    try:
        return float(s)
    except Exception:
        return default

def _obtener_desglose_economico(row: pd.Series) -> dict:
    total = _parsear_monto(row.get("Monto Total", 0), 0.0)
    adic_col = _parsear_monto(row.get("Monto Adicionales", None), -1.0)
    comb_col = _parsear_monto(row.get("Monto Combustible", None), -1.0)

    if adic_col >= 0 and comb_col >= 0:
        adic = adic_col
        comb = comb_col
        if total <= 0:
            total = adic + comb
    elif comb_col >= 0:
        comb = comb_col
        adic = max(0.0, total - comb) if total > 0 else 0.0
    elif adic_col >= 0:
        adic = adic_col
        comb = max(0.0, total - adic) if total > 0 else 0.0
    else:
        litros = _parsear_monto(row.get("Litros Combustible", 0), 0.0)
        precio_l = _parsear_monto(row.get("Precio Litro Combustible", PRECIO_COMBUSTIBLE_DEFAULT), PRECIO_COMBUSTIBLE_DEFAULT)
        comb = round(litros * precio_l, 2) if litros > 0 else 0.0
        adic = max(0.0, total - comb)

    return {"adicionales": adic, "combustible": comb, "total": total}

def _extraer_id_base_multidia(id_servicio: str) -> str:
    s = str(id_servicio or "").strip()
    return re.sub(r"_D\d+$", "", s)

def _agrupar_eventos_multidia_df(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or df.empty or COL_ID_SERV not in df.columns:
        return df

    df_work = df.copy()
    df_work["_id_base"] = df_work[COL_ID_SERV].apply(_extraer_id_base_multidia)

    filas_agrupadas = []
    for id_base, grupo in df_work.groupby("_id_base", sort=False):
        if len(grupo) == 1:
            fila_unica = grupo.iloc[0].drop(labels=["_id_base"]).copy()
            filas_agrupadas.append(fila_unica)
            continue

        grupo_ord = _ordenar_df_por_fecha_asc(grupo, COL_FECHA)
        base_row = grupo_ord.iloc[0].drop(labels=["_id_base"]).copy()
        base_row[COL_ID_SERV] = id_base

        fechas_unicas = []
        for f in grupo_ord[COL_FECHA].astype(str):
            f_str = f.strip()
            if f_str and f_str not in fechas_unicas:
                fechas_unicas.append(f_str)
        base_row[COL_FECHA] = " y ".join(fechas_unicas)

        if COL_TIPO_EV in base_row.index:
            ev_limpio = re.sub(r"\s*\(Día\s*\d+\)\s*$", "", str(base_row[COL_TIPO_EV])).strip()
            ev_limpio = re.sub(r"\s*-\s*Día\s*\d+.*$", "", ev_limpio).strip()
            base_row[COL_TIPO_EV] = f"{ev_limpio} ({len(grupo_ord)} días)"

        if COL_HORARIO in base_row.index:
            horarios_dias = []
            for idx_d, (_, r_d) in enumerate(grupo_ord.iterrows(), start=1):
                horarios_dias.append(f"D{idx_d}: {str(r_d.get(COL_HORARIO, '')).strip()}")
            base_row[COL_HORARIO] = " | ".join(horarios_dias)

        for col_sum in [
            "Horas", "Modulos", "Cant Jefes", "Cant Subalternos",
            "Cant Moviles", "Km Movil", "Litros Combustible",
            "Monto Adicionales", "Monto Combustible", "Monto Total",
            "Jefes Simples", "Subalternos Simples",
            "Jefes Dobles", "Subalternos Dobles",
            "Jefes Triples", "Subalternos Triples",
        ]:
            if col_sum in base_row.index:
                total_col = sum(_parsear_monto(r_d.get(col_sum, 0), 0.0) for _, r_d in grupo_ord.iterrows())
                if col_sum in ("Cant Jefes", "Cant Subalternos", "Cant Moviles", "Horas", "Modulos"):
                    base_row[col_sum] = int(round(total_col))
                else:
                    base_row[col_sum] = round(total_col, 2)

        if COL_ESTADO_CENTRAL in base_row.index:
            estados = [str(r_d.get(COL_ESTADO_CENTRAL, "")).strip() for _, r_d in grupo_ord.iterrows()]
            if any("Rechazado" in e for e in estados):
                base_row[COL_ESTADO_CENTRAL] = "🔴 Rechazado"
            elif any("Pendiente" in e for e in estados):
                base_row[COL_ESTADO_CENTRAL] = "🟡 Pendiente"
            elif all("Aprobado" in e for e in estados):
                base_row[COL_ESTADO_CENTRAL] = "🟢 Aprobado"

        filas_agrupadas.append(base_row)

    return pd.DataFrame(filas_agrupadas).reset_index(drop=True)

def _buscar_fila_por_id_o_base(df: pd.DataFrame, id_buscado: str) -> pd.Series:
    id_clean = str(id_buscado).strip()
    exactos = df[df[COL_ID_SERV].astype(str).str.strip() == id_clean]
    if not exactos.empty:
        return exactos.iloc[0]
    por_base = df[df[COL_ID_SERV].apply(_extraer_id_base_multidia) == id_clean]
    if not por_base.empty:
        return _ordenar_df_por_fecha_asc(por_base, COL_FECHA).iloc[0]
    return df.iloc[0]

def existe_servicio_duplicado(df_servicios: pd.DataFrame, dependencia: str, fecha_str: str, horario: str, predio: str) -> str:
    if df_servicios is None or df_servicios.empty:
        return ""
    dep_n = str(dependencia).strip().lower()
    fec_n = str(fecha_str).strip()
    hor_n = " ".join(str(horario).strip().lower().split())
    pred_n = " ".join(str(predio).strip().lower().split())

    for _, r in df_servicios.iterrows():
        estado = str(r.get(COL_ESTADO_CENTRAL, "")).lower()
        if "rechazado" in estado or "suspendido" in estado:
            continue
        r_dep = str(r.get(COL_DEP, "")).strip().lower()
        r_fec = str(r.get(COL_FECHA, "")).strip()
        r_hor = " ".join(str(r.get(COL_HORARIO, "")).strip().lower().split())
        r_pred = " ".join(str(r.get(COL_UBI, "")).strip().lower().split())
        if r_dep == dep_n and r_fec == fec_n and r_hor == hor_n and r_pred == pred_n:
            return str(r.get(COL_ID_SERV, "EXISTENTE")).strip()
    return ""

def generar_id_corto(regional: str, dependencia: str, fecha_str: str, df_existente: pd.DataFrame = None) -> str:
    mapa_reg = {
        "Regional Primera": "R1", "Regional Segunda": "R2", "Regional Tercera": "R3",
        "Regional Cuarta": "R4", "Regional Quinta": "R5", "Regional Sexta": "R6"
    }
    cod_reg = mapa_reg.get(regional.strip(), "RX")
    
    dep_limpia = limpiar_texto_archivo(dependencia).upper()
    palabras_ignorar = {"COMISARIA", "CRIA", "SUB", "SUBCOMISARIA", "DE", "LA", "EL", "LOS", "LAS", "DEL", "CENTRAL", "REGIONAL"}
    palabras = [p for p in dep_limpia.split() if p not in palabras_ignorar]
    
    if not palabras:
        cod_dep = dep_limpia[:4].ljust(4, "X")
    elif len(palabras) == 1:
        cod_dep = palabras[0][:4].ljust(4, "X")
    else:
        cod_dep = (palabras[0][:2] + palabras[1][:2]).ljust(4, "X")
        
    partes_f = fecha_str.split("/")
    cod_fecha = f"{partes_f[0].zfill(2)}{partes_f[1].zfill(2)}" if len(partes_f) >= 2 else datetime.date.today().strftime("%d%m")
    
    prefijo = f"{cod_reg}_{cod_dep}_{cod_fecha}_"
    
    max_num = 0
    if df_existente is not None and not df_existente.empty and COL_ID_SERV in df_existente.columns:
        ids = df_existente[COL_ID_SERV].astype(str).tolist()
        for id_val in ids:
            id_base_item = _extraer_id_base_multidia(id_val)
            if id_base_item.startswith(prefijo):
                try:
                    num = int(id_base_item.replace(prefijo, ""))
                    if num > max_num: max_num = num
                except ValueError:
                    pass
                    
    return f"{prefijo}{str(max_num + 1).zfill(2)}"

def _post_apps_script(payload: dict) -> dict:
    if not URL_APPS_SCRIPT:
        return {"status": "error", "message": "URL_APPS_SCRIPT no configurada en Secrets."}
    try:
        res = requests.post(URL_APPS_SCRIPT, json=payload, timeout=90)
        return res.json()
    except Exception as e:
        logger.error(f"Error POST Apps Script: {e}")
        return {"status": "error", "message": str(e)}

# --- LECTURA DE DATOS (CACHÉ DE 60 SEGUNDOS) ---
@str_lit.cache_data(ttl=60, show_spinner=False)
def _leer_pestana_google(nombre_pestana: str) -> pd.DataFrame:
    url = f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/gviz/tq?tqx=out:csv&sheet={quote(nombre_pestana)}"
    try:
        df = pd.read_csv(url, dtype=str).fillna("")
        df.columns = [str(c).strip() for c in df.columns]
        return df
    except Exception as e:
        logger.warning(f"No se pudo leer pestaña '{nombre_pestana}': {e}")
        return pd.DataFrame()

def cargar_servicios_df() -> pd.DataFrame: return _leer_pestana_google("Servicios")
def cargar_usuarios_df() -> pd.DataFrame: return _leer_pestana_google("Usuarios")
def cargar_asistencia_digital_df() -> pd.DataFrame: return _leer_pestana_google("Asistencia_Digital_Global")
def cargar_organizadores_df() -> pd.DataFrame: return _leer_pestana_google("Organizadores")
def cargar_pagadores_df() -> pd.DataFrame: return _leer_pestana_google("Pagadores")
def cargar_auditoria_df() -> pd.DataFrame: return _leer_pestana_google("Auditoria")
def cargar_predios_df() -> pd.DataFrame: return _leer_pestana_google("Predios_Frecuentes")

def cargar_parametros_tarifas() -> dict:
    tarifas = {
        "precio_jefe": PRECIO_JEFE_DEFAULT,
        "precio_sub": PRECIO_SUB_DEFAULT,
        "precio_combustible": PRECIO_COMBUSTIBLE_DEFAULT,
    }
    df_cfg = _leer_pestana_google("Config")
    if df_cfg.empty or df_cfg.shape[1] < 2:
        return tarifas
    for _, row in df_cfg.iterrows():
        clave = str(row.iloc[0]).strip().lower()
        val = _parsear_monto(row.iloc[1], 0.0)
        if val > 0:
            if clave == "precio_jefe":
                tarifas["precio_jefe"] = val
            elif clave == "precio_sub":
                tarifas["precio_sub"] = val
            elif clave == "precio_combustible":
                tarifas["precio_combustible"] = val
    return tarifas

def guardar_parametros_tarifas(precio_jefe: float, precio_sub: float, precio_combustible: float) -> bool:
    res = _post_apps_script({
        "action": "guardar_tarifas",
        "precio_jefe": float(precio_jefe),
        "precio_sub": float(precio_sub),
        "precio_combustible": float(precio_combustible),
    })
    if res.get("status") == "success":
        str_lit.cache_data.clear()
        return True
    return False

def guardar_predio_frecuente(regional: str, dependencia: str, predio: str, km_ida_vuelta: float):
    if not predio or not str(predio).strip():
        return
    _post_apps_script({
        "action": "guardar_predio_frecuente",
        "regional": str(regional).strip(),
        "dependencia": str(dependencia).strip(),
        "predio": str(predio).strip(),
        "km_ida_vuelta": float(km_ida_vuelta),
    })

def verificar_modo_mantenimiento() -> bool:
    df = _leer_pestana_google("Config")
    if not df.empty and df.shape[1] >= 2:
        for _, row in df.iterrows():
            if str(row.iloc[0]).strip() == "modo_mantenimiento" and str(row.iloc[1]).strip().upper() == "ACTIVO":
                return True
    return False

# --- AUTO-RESTAURACIÓN DE SESIÓN SI RECARGA LA PÁGINA ---
if not str_lit.session_state.autenticado and "sid" in str_lit.query_params:
    sid_val = str(str_lit.query_params["sid"])
    if ":" in sid_val:
        dni_url, token_url = sid_val.split(":", 1)
        if _validar_token_sesion(dni_url, token_url):
            df_u = cargar_usuarios_df()
            if not df_u.empty:
                df_u.columns = [str(c).strip().lower() for c in df_u.columns]
                u_match = df_u[df_u["dni"].astype(str).str.strip() == dni_url.strip()]
                if not u_match.empty:
                    u = u_match.iloc[0]
                    rol_raw = str(u.get("rol", "")).strip()
                    rol_norm = "Colaborador" if rol_raw.lower() in ("colabrador", "colaborador") else rol_raw
                    col_nom = next((c for c in u.index if "nombre" in str(c).lower()), df_u.columns[1])
                    str_lit.session_state.autenticado = True
                    str_lit.session_state.usuario_dni = dni_url.strip()
                    str_lit.session_state.regional = str(u.get("regional", "")).strip()
                    str_lit.session_state.dependencia = str(u.get("dependencia", "")).strip()
                    str_lit.session_state.rol = rol_norm
                    str_lit.session_state.nombre_apellido = str(u.get(col_nom, f"DNI: {dni_url}")).strip()

def registrar_auditoria(usuario: str, accion: str, detalle: str):
    try:
        _post_apps_script({
            "action": "registrar_auditoria",
            "fecha": datetime.datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
            "usuario": usuario,
            "accion": accion,
            "detalle": detalle
        })
    except Exception:
        pass

def boton_refrescar():
    if str_lit.sidebar.button("🔄 Actualizar Datos", use_container_width=True):
        str_lit.cache_data.clear()
        str_lit.rerun()

# --- COMPRESIÓN DE IMÁGENES / PDF A BASE64 ---
def preparar_archivo_base64(uploaded_file) -> str:
    if not uploaded_file:
        return ""
    raw_bytes = uploaded_file.getvalue()
    nombre_lower = uploaded_file.name.lower()
    if nombre_lower.endswith((".jpg", ".jpeg", ".png")):
        try:
            img = Image.open(io.BytesIO(raw_bytes))
            if img.mode in ("RGBA", "P"):
                img = img.convert("RGB")
            max_dim = 1600
            if max(img.size) > max_dim:
                img.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=80, optimize=True)
            return base64.b64encode(buf.getvalue()).decode("utf-8")
        except Exception as e:
            logger.warning(f"No se pudo optimizar imagen {uploaded_file.name}, enviando original: {e}")
    return base64.b64encode(raw_bytes).decode("utf-8")

def _extension_y_tipo_envio(uploaded_file) -> tuple:
    if not uploaded_file:
        return "", ""
    nombre_lower = uploaded_file.name.lower()
    if nombre_lower.endswith((".jpg", ".jpeg", ".png")):
        return "jpg", "image/jpeg"
    ext = uploaded_file.name.split(".")[-1].lower()
    return ext, uploaded_file.type

def descargar_imagen_drive(url: str):
    if not url or "http" not in url: return None
    match = re.search(r'(?:/d/|id=)([a-zA-Z0-9_-]+)', url)
    if not match: return None
    file_id = match.group(1)
    download_url = f"https://drive.google.com/uc?export=download&id={file_id}"
    try:
        res = requests.get(download_url, timeout=15)
        if res.status_code == 200 and res.headers.get("Content-Type", "").startswith("image/"):
            return io.BytesIO(res.content)
    except Exception as e:
        logger.error(f"Error descargando imagen de Drive: {e}")
    return None

# --- COMPONENTE REUTILIZABLE: DÍAS, HORARIOS, EFECTIVOS POR MÓDULO Y MÓVILES ---
def _render_dias_y_recursos_evento(
    counter: int,
    cant_dias: int,
    km_sugerido: float = 0.0,
    tarifas: dict = None,
    key_prefix: str = "carga",
) -> dict:
    if tarifas is None:
        tarifas = cargar_parametros_tarifas()
    precio_jefe_vig = float(tarifas.get("precio_jefe", PRECIO_JEFE_DEFAULT))
    precio_sub_vig = float(tarifas.get("precio_sub", PRECIO_SUB_DEFAULT))
    precio_comb_vig = float(tarifas.get("precio_combustible", PRECIO_COMBUSTIBLE_DEFAULT))

    dias_resultado = []

    for dia_idx in range(1, cant_dias + 1):
        if cant_dias > 1:
            str_lit.markdown(f"### 📅 Día {dia_idx} de {cant_dias}")
        else:
            str_lit.markdown("### 📅 Fecha, Horario y Personal Asignado")

        subtipo_dia = ""
        if cant_dias > 1:
            subtipo_dia = str_lit.text_input(
                f"Etapa / Jornada Día {dia_idx} (Opcional)",
                placeholder="Ej. Etapa 1 / Sábado / Clasificación",
                key=f"{key_prefix}_subtipo_d{dia_idx}_{counter}",
            ).strip()

        c_f1, c_f2, c_f3 = str_lit.columns(3)
        with c_f1:
            fecha_default = datetime.date.today() + datetime.timedelta(days=dia_idx - 1)
            fecha_ev = str_lit.date_input(
                f"Fecha Día {dia_idx} *" if cant_dias > 1 else "Fecha del Evento *",
                value=fecha_default,
                format="DD/MM/YYYY",
                key=f"{key_prefix}_fec_d{dia_idx}_{counter}",
            )
        with c_f2:
            hora_inicio = str_lit.time_input(
                f"Hora Inicio (Día {dia_idx}) *" if cant_dias > 1 else "Hora de Inicio *",
                value=datetime.time(8, 0),
                key=f"{key_prefix}_hi_d{dia_idx}_{counter}",
            )
        with c_f3:
            hora_fin = str_lit.time_input(
                f"Hora Finalización (Día {dia_idx}) *" if cant_dias > 1 else "Hora de Finalización *",
                value=datetime.time(12, 0),
                key=f"{key_prefix}_hf_d{dia_idx}_{counter}",
            )

        dt_ini = datetime.datetime.combine(datetime.date.today(), hora_inicio)
        dt_fin = datetime.datetime.combine(datetime.date.today(), hora_fin)
        if dt_fin <= dt_ini:
            dt_fin += datetime.timedelta(days=1)
        horas_calc = round((dt_fin - dt_ini).total_seconds() / 3600.0, 2)
        modulos_base = 1 if horas_calc <= 4 else (2 if horas_calc <= 8 else (3 if horas_calc <= 12 else 4))
        horario_str = f"{hora_inicio.strftime('%H:%M')} a {hora_fin.strftime('%H:%M')} hs"
        str_lit.caption(f"⏱️ Duración Día {dia_idx}: **{horas_calc} hs** ({modulos_base} módulo/s de referencia)")

        str_lit.markdown(f"**👮 Efectivos por Tipo de Módulo — Día {dia_idx}**")
        c_m1, c_m2, c_m3 = str_lit.columns(3)
        with c_m1:
            str_lit.markdown("🟢 **Módulo Simple (4 hs)**")
            j_simple = int(str_lit.number_input("Jefes (Simple)", min_value=0, step=1, key=f"{key_prefix}_js_d{dia_idx}_{counter}"))
            s_simple = int(str_lit.number_input("Subalternos (Simple)", min_value=0, step=1, key=f"{key_prefix}_ss_d{dia_idx}_{counter}"))
        with c_m2:
            str_lit.markdown("🔵 **Módulo Doble (8 hs)**")
            j_doble = int(str_lit.number_input("Jefes (Doble)", min_value=0, step=1, key=f"{key_prefix}_jd_d{dia_idx}_{counter}"))
            s_doble = int(str_lit.number_input("Subalternos (Doble)", min_value=0, step=1, key=f"{key_prefix}_sd_d{dia_idx}_{counter}"))
        with c_m3:
            str_lit.markdown("🔴 **Módulo Triple (12 hs)**")
            j_triple = int(str_lit.number_input("Jefes (Triple)", min_value=0, step=1, key=f"{key_prefix}_jt_d{dia_idx}_{counter}"))
            s_triple = int(str_lit.number_input("Subalternos (Triple)", min_value=0, step=1, key=f"{key_prefix}_st_d{dia_idx}_{counter}"))

        total_jefes_dia = j_simple + j_doble + j_triple
        total_subs_dia = s_simple + s_doble + s_triple
        mod_equiv_jefe = (j_simple * 1) + (j_doble * 2) + (j_triple * 3)
        mod_equiv_sub = (s_simple * 1) + (s_doble * 2) + (s_triple * 3)
        monto_adic_dia = (mod_equiv_jefe * precio_jefe_vig) + (mod_equiv_sub * precio_sub_vig)

        str_lit.markdown(f"**🚓 Móviles y Combustible — Día {dia_idx} (Opcional)**")
        c_v1, c_v2, c_v3 = str_lit.columns(3)
        with c_v1:
            cant_moviles = int(
                str_lit.number_input(
                    "Cantidad de Móviles",
                    min_value=0,
                    step=1,
                    value=0,
                    key=f"{key_prefix}_mov_d{dia_idx}_{counter}",
                )
            )
        with c_v2:
            km_recorridos = float(
                str_lit.number_input(
                    "Distancia total ida y vuelta (km)",
                    min_value=0.0,
                    step=1.0,
                    value=float(km_sugerido) if (cant_moviles > 0 and km_sugerido > 0) else 0.0,
                    format="%.1f",
                    key=f"{key_prefix}_km_d{dia_idx}_{counter}",
                    disabled=(cant_moviles == 0),
                )
            )
        with c_v3:
            precio_litro = float(
                str_lit.number_input(
                    "Precio Infinia Diesel ($ / litro)",
                    min_value=0.0,
                    step=10.0,
                    value=precio_comb_vig,
                    format="%.2f",
                    key=f"{key_prefix}_pl_d{dia_idx}_{counter}",
                    disabled=(cant_moviles == 0),
                )
            )

        if cant_moviles == 0:
            km_recorridos = 0.0
            litros_totales = 0.0
            monto_comb_dia = 0.0
        else:
            litros_por_movil = km_recorridos / KM_POR_LITRO_MOVIL
            litros_totales = round(cant_moviles * litros_por_movil, 2)
            monto_comb_dia = round(litros_totales * precio_litro, 2)
            str_lit.caption(
                f"⛽ Cálculo Día {dia_idx}: {cant_moviles} móvil/es × ({km_recorridos:.1f} km ÷ 5 km/L) = "
                f"**{litros_totales:.2f} litros** × ${precio_litro:,.2f} = **${monto_comb_dia:,.2f}**"
            )

        subtotal_dia = monto_adic_dia + monto_comb_dia
        str_lit.success(
            f"💰 **Subtotal Día {dia_idx}:** Adicionales **${monto_adic_dia:,.2f}** + Combustible **${monto_comb_dia:,.2f}** = **${subtotal_dia:,.2f}**"
        )
        str_lit.markdown("---")

        dias_resultado.append({
            "num_dia": dia_idx,
            "subtipo": subtipo_dia,
            "fecha_obj": fecha_ev,
            "fecha_str": fecha_ev.strftime("%d/%m/%Y"),
            "horario_str": horario_str,
            "horas": horas_calc,
            "modulos": modulos_base,
            "j_simple": j_simple,
            "s_simple": s_simple,
            "j_doble": j_doble,
            "s_doble": s_doble,
            "j_triple": j_triple,
            "s_triple": s_triple,
            "total_jefes": total_jefes_dia,
            "total_subs": total_subs_dia,
            "cant_moviles": cant_moviles,
            "km_recorridos": km_recorridos,
            "precio_litro": precio_litro if cant_moviles > 0 else 0.0,
            "litros_totales": litros_totales,
            "monto_adicionales": monto_adic_dia,
            "monto_combustible": monto_comb_dia,
            "subtotal_dia": subtotal_dia,
        })

    return {
        "dias": dias_resultado,
        "total_adicionales": sum(d["monto_adicionales"] for d in dias_resultado),
        "total_combustible": sum(d["monto_combustible"] for d in dias_resultado),
        "total_unificado": sum(d["subtotal_dia"] for d in dias_resultado),
        "total_litros": sum(d["litros_totales"] for d in dias_resultado),
        "total_moviles": sum(d["cant_moviles"] for d in dias_resultado),
        "total_jefes": sum(d["total_jefes"] for d in dias_resultado),
        "total_subs": sum(d["total_subs"] for d in dias_resultado),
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
    bloques_dias = ""
    for d in dias:
        etq_dia = f"Día {d['num_dia']} ({d['fecha_str']})" + (f" - {d['subtipo']}" if d["subtipo"] else "")
        detalle_mod = []
        if d["j_simple"] or d["s_simple"]:
            detalle_mod.append(f"Simple: {d['j_simple']}J/{d['s_simple']}S")
        if d["j_doble"] or d["s_doble"]:
            detalle_mod.append(f"Doble: {d['j_doble']}J/{d['s_doble']}S")
        if d["j_triple"] or d["s_triple"]:
            detalle_mod.append(f"Triple: {d['j_triple']}J/{d['s_triple']}S")
        mod_txt = " | ".join(detalle_mod) if detalle_mod else "Sin efectivos cargados"

        mov_txt = (
            f"{d['cant_moviles']} móvil/es ({d['km_recorridos']:.1f} km ida/vuelta → {d['litros_totales']:.2f} L = ${d['monto_combustible']:,.2f})"
            if d["cant_moviles"] > 0
            else "Sin móviles asignados"
        )
        bloques_dias += (
            f"<div style='margin-top:6px; padding:8px; background:#ffffff; border-left:3px solid #002060; border-radius:4px;'>"
            f"<b>📅 {etq_dia}:</b> {d['horario_str']} ({d['horas']} hs)<br>"
            f"<b>👮 Efectivos:</b> {mod_txt} → Adic.: <b>${d['monto_adicionales']:,.2f}</b><br>"
            f"<b>🚓 Logística:</b> {mov_txt}<br>"
            f"<b>Subtotal Jornada:</b> <b>${d['subtotal_dia']:,.2f}</b>"
            f"</div>"
        )

    return (
        f"<b>Regional / Dependencia:</b> {regional} - {dependencia}<br>"
        f"<b>Evento:</b> {tipo_evento} | <b>Predio:</b> {predio}<br>"
        f"<b>Organizador:</b> {organizador} (CUIL: {cuil_org})<br>"
        f"<b>Pagador:</b> {pagador} (CUIL: {cuil_pag})<br>"
        f"{bloques_dias}"
        f"<div style='margin-top:10px; padding:8px; background:#e2e8f0; border-radius:6px; font-size:0.95rem;'>"
        f"<b>Resumen Total ({len(dias)} {'días' if len(dias) > 1 else 'día'}):</b> "
        f"Adicionales <b>${resumen_calc['total_adicionales']:,.2f}</b> + "
        f"Combustible <b>${resumen_calc['total_combustible']:,.2f}</b> = "
        f"<span style='color:#002060; font-size:1.05rem;'><b>${resumen_calc['total_unificado']:,.2f}</b></span>"
        f"</div>"
        f"<b>Observaciones:</b> {observaciones or 'Ninguna'}"
    )

# --- GENERADOR DE PDF INDIVIDUAL (POR SERVICIO / EVENTO COMPLETO) ---
def nombre_archivo_contratacion_pdf(row: pd.Series) -> str:
    id_base = _extraer_id_base_multidia(str(row.get(COL_ID_SERV, "SERVICIO")).strip())
    evento_limpio = limpiar_texto_archivo(str(row.get(COL_TIPO_EV, "Evento"))).replace(" ", "_")
    evento_limpio = re.sub(r"_+", "_", evento_limpio).strip("_") or "Evento"
    return f"Contratacion_{id_base}_{evento_limpio}.pdf"

def generar_pdf_servicio(row: pd.Series, df_todos: pd.DataFrame = None) -> str:
    id_actual = str(row.get(COL_ID_SERV, "")).strip()
    id_base = _extraer_id_base_multidia(id_actual)

    filas_evento = pd.DataFrame([row])
    if df_todos is not None and not df_todos.empty and COL_ID_SERV in df_todos.columns:
        coincidencias = df_todos[df_todos[COL_ID_SERV].apply(_extraer_id_base_multidia) == id_base]
        if not coincidencias.empty:
            filas_evento = _ordenar_df_por_fecha_asc(coincidencias, COL_FECHA)

    es_multidia = len(filas_evento) > 1
    primera = filas_evento.iloc[0]

    pdf = FPDF(orientation="P", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    pdf.set_fill_color(0, 32, 96)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("helvetica", "B", 14)
    pdf.cell(0, 11, "POLICIA DE LA PROVINCIA DE LA RIOJA", ln=True, align="C", fill=True)
    pdf.set_font("helvetica", "B", 10)
    subt_pdf = (
        f"COMPROBANTE UNIFICADO DE CONTRATACION DE SERVICIO ({len(filas_evento)} DIAS)"
        if es_multidia
        else "COMPROBANTE OFICIAL DE CONTRATACION DE SERVICIO"
    )
    pdf.cell(0, 7, subt_pdf, ln=True, align="C", fill=True)
    pdf.ln(5)

    def limpiar_pdf(txt):
        return unicodedata.normalize("NFKD", str(txt)).encode("latin-1", "ignore").decode("latin-1")

    pdf.set_text_color(0, 0, 0)
    def fila_dato(etiqueta, valor, negrita_val=False):
        pdf.set_fill_color(240, 244, 248)
        pdf.set_font("helvetica", "B", 9.5)
        pdf.cell(62, 7.5, f" {limpiar_pdf(etiqueta)}", border=1, align="L", fill=True)
        pdf.set_font("helvetica", "B" if negrita_val else "", 9.5)
        pdf.multi_cell(128, 7.5, f" {limpiar_pdf(valor)}", border=1, align="L")

    ev_titulo = str(primera.get(COL_TIPO_EV, ""))
    if es_multidia:
        ev_titulo = re.sub(r"\s*\(Día\s*\d+\)\s*$", "", ev_titulo).strip()
        ev_titulo = re.sub(r"\s*-\s*Día\s*\d+.*$", "", ev_titulo).strip()

    fila_dato("ID Expediente", id_base if es_multidia else id_actual, True)
    fila_dato("Regional / Dependencia", f"{primera.get(COL_REGIONAL, '')} - {primera.get(COL_DEP, '')}")
    fila_dato("Tipo de Evento", ev_titulo)
    fila_dato("Predio / Ubicacion", f"{primera.get(COL_UBI, '')}")
    fila_dato("Organizador", f"{primera.get(COL_ORGANIZADOR, '')} (CUIL: {primera.get('CUIL Organizador', '')})")
    fila_dato("Pagador / Facturacion", f"{primera.get('Pagador', '')} (CUIL: {primera.get('CUIL Pagador', '')})")

    total_global_adic = 0.0
    total_global_comb = 0.0
    total_global_gral = 0.0

    for idx_j, (_, r_dia) in enumerate(filas_evento.iterrows(), start=1):
        desg = _obtener_desglose_economico(r_dia)
        total_global_adic += desg["adicionales"]
        total_global_comb += desg["combustible"]
        total_global_gral += desg["total"]

        pdf.ln(3)
        pdf.set_fill_color(0, 51, 102)
        pdf.set_text_color(255, 255, 255)
        pdf.set_font("helvetica", "B", 9.5)
        encabezado_dia = (
            f" JORNADA {idx_j} DE {len(filas_evento)}  -  FECHA: {r_dia.get(COL_FECHA, '')} ({r_dia.get(COL_ID_SERV, '')})"
            if es_multidia
            else f" DETALLE OPERATIVO Y ECONOMICO  -  FECHA: {r_dia.get(COL_FECHA, '')}"
        )
        pdf.cell(0, 7, limpiar_pdf(encabezado_dia), ln=True, fill=True)
        pdf.set_text_color(0, 0, 0)

        fila_dato("Horario y Duracion", f"{r_dia.get(COL_HORARIO, '')} ({r_dia.get('Horas', '')} hs / {r_dia.get('Modulos', '')} mod.)")
        fila_dato(
            "Personal Asignado",
            f"Jefes: {r_dia.get('Cant Jefes', 0)}  |  Subalternos: {r_dia.get('Cant Subalternos', 0)}",
        )
        fila_dato("Subtotal Adicionales", f"${desg['adicionales']:,.2f}", True)

        cant_mov = int(_parsear_monto(r_dia.get("Cant Moviles", 0), 0))
        km_mov = _parsear_monto(r_dia.get("Km Movil", 0), 0.0)
        litros_mov = _parsear_monto(r_dia.get("Litros Combustible", 0), 0.0)
        precio_l = _parsear_monto(r_dia.get("Precio Litro Combustible", 0), 0.0)
        if cant_mov > 0 or desg["combustible"] > 0:
            fila_dato(
                "Moviles y Combustible",
                f"{cant_mov} movil/es | {km_mov:.1f} km (ida/vuelta) | {litros_mov:.2f} L x ${precio_l:,.2f}",
            )
            fila_dato("Subtotal Combustible", f"${desg['combustible']:,.2f}", True)

        if es_multidia:
            fila_dato(f"Subtotal Jornada {idx_j}", f"${desg['total']:,.2f}", True)

    pdf.ln(3)
    pdf.set_fill_color(232, 245, 233)
    pdf.set_text_color(0, 32, 96)
    pdf.set_font("helvetica", "B", 10.5)
    pdf.cell(62, 8.5, " TOTAL ADICIONALES", border=1, align="L", fill=True)
    pdf.cell(128, 8.5, f" ${total_global_adic:,.2f}", border=1, align="L", fill=True)
    pdf.ln()
    if total_global_comb > 0:
        pdf.cell(62, 8.5, " TOTAL COMBUSTIBLE", border=1, align="L", fill=True)
        pdf.cell(128, 8.5, f" ${total_global_comb:,.2f}", border=1, align="L", fill=True)
        pdf.ln()
    pdf.set_fill_color(0, 32, 96)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(62, 9.5, " MONTO TOTAL UNIFICADO", border=1, align="L", fill=True)
    pdf.cell(128, 9.5, f" ${total_global_gral:,.2f}", border=1, align="L", fill=True)
    pdf.ln()
    pdf.set_text_color(0, 0, 0)

    fila_dato("Estado en Central", f"{primera.get(COL_ESTADO_CENTRAL, '')}")
    obs_val = str(primera.get(COL_OBS, "")).strip()
    if obs_val:
        fila_dato("Observaciones", obs_val)

    col_hab = next((c for c in primera.index if "Enlace Habilitación" in str(c)), "Enlace Habilitación")
    col_comp = next((c for c in primera.index if "Enlace Comprobante" in str(c)), "Enlace Comprobante")
    col_cont = next((c for c in primera.index if "Enlace Contrato" in str(c)), "Enlace Contrato")

    adjuntos = [
        ("Comprobante de Pago", str(primera.get(col_comp, "")).strip()),
        ("Habilitacion Municipal", str(primera.get(col_hab, "")).strip()),
        ("Contrato", str(primera.get(col_cont, "")).strip())
    ]

    pdf.ln(5)
    pdf.set_font("helvetica", "B", 10)
    pdf.set_fill_color(0, 32, 96)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(0, 8, " DOCUMENTACION RESPALDATORIA ADJUNTA", ln=True, fill=True)
    pdf.set_text_color(0, 0, 0)

    for titulo, url in adjuntos:
        pdf.set_fill_color(240, 244, 248)
        pdf.set_font("helvetica", "B", 9.5)
        pdf.cell(62, 8, f" {titulo}", border=1, align="L", fill=True)
        pdf.set_font("helvetica", "", 9.5)
        if url.startswith("http"):
            pdf.set_text_color(0, 102, 204)
            pdf.cell(128, 8, " [ Clic aqui para abrir archivo en Google Drive ]", border=1, align="L", link=url)
            pdf.set_text_color(0, 0, 0)
        else:
            pdf.set_text_color(120, 120, 120)
            pdf.cell(128, 8, " No adjuntado", border=1, align="L")
            pdf.set_text_color(0, 0, 0)
        pdf.ln()

    for titulo, url in adjuntos:
        if url.startswith("http"):
            img_data = descargar_imagen_drive(url)
            if img_data:
                try:
                    img = Image.open(img_data)
                    if img.mode in ("RGBA", "P"): img = img.convert("RGB")
                    pdf.add_page()
                    pdf.set_font("helvetica", "B", 11)
                    pdf.set_text_color(0, 32, 96)
                    pdf.cell(0, 8, f"ANEXO DIGITAL: {titulo.upper()}", ln=True, align="C")
                    pdf.ln(4)
                    ancho_max = 175
                    alto_max = 240
                    ancho_img, alto_img = img.size
                    proporcion = alto_img / ancho_img
                    alto_render = ancho_max * proporcion
                    if alto_render > alto_max:
                        alto_render = alto_max
                        ancho_max = alto_render / proporcion
                    x = (210 - ancho_max) / 2
                    tmp_img = tempfile.NamedTemporaryFile(delete=False, suffix=".jpg")
                    img.save(tmp_img.name, format="JPEG")
                    pdf.image(tmp_img.name, x=x, y=pdf.get_y(), w=ancho_max, h=alto_render)
                    os.unlink(tmp_img.name)
                except Exception as e:
                    logger.error(f"Error incrustando imagen {titulo}: {e}")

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

def generar_pdf_consolidado(
    df_servicios: pd.DataFrame,
    df_asist: pd.DataFrame = None,
    titulo_rango: str = "TODOS LOS PERÍODOS",
    df_total: pd.DataFrame = None,
) -> str:
    df_orden = _ordenar_df_por_fecha_asc(df_servicios, COL_FECHA)

    pdf = FPDF(orientation="L", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=14)
    pdf.add_page()

    pdf.set_fill_color(0, 32, 96)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("helvetica", "B", 13)
    pdf.cell(0, 9, _texto_pdf_seguro("POLICÍA DE LA PROVINCIA DE LA RIOJA - PLANILLA CONSOLIDADA DE SERVICIOS ADICIONALES"), ln=True, align="C", fill=True)

    pdf.set_fill_color(0, 51, 102)
    pdf.set_font("helvetica", "B", 9)
    fecha_emision = datetime.datetime.now().strftime("%d/%m/%Y %H:%M hs")
    pdf.cell(0, 6.5, _texto_pdf_seguro(f"FILTRO / PERÍODO: {titulo_rango.upper()}   |   EMISIÓN: {fecha_emision}"), ln=True, align="C", fill=True)
    pdf.ln(3)

    total_servicios = len(df_orden)
    total_jefes = 0
    total_subs = 0
    total_moviles = 0
    total_litros = 0.0
    total_adicionales = 0.0
    total_combustible = 0.0
    total_monto = 0.0
    for _, r in df_orden.iterrows():
        total_jefes += int(_parsear_monto(r.get("Cant Jefes", 0), 0))
        total_subs += int(_parsear_monto(r.get("Cant Subalternos", 0), 0))
        total_moviles += int(_parsear_monto(r.get("Cant Moviles", 0), 0))
        total_litros += _parsear_monto(r.get("Litros Combustible", 0), 0.0)
        desglose = _obtener_desglose_economico(r)
        total_adicionales += desglose["adicionales"]
        total_combustible += desglose["combustible"]
        total_monto += desglose["total"]

    pdf.set_fill_color(240, 244, 248)
    pdf.set_text_color(0, 32, 96)
    pdf.set_font("helvetica", "B", 8.5)
    resumen_txt = (
        f"   Servicios: {total_servicios}   |   "
        f"Efectivos: {total_jefes + total_subs} ({total_jefes} J / {total_subs} S)   |   "
        f"Móviles: {total_moviles} ({total_litros:.1f} L)   |   "
        f"Adicionales: ${total_adicionales:,.2f}   |   "
        f"Combustible: ${total_combustible:,.2f}   |   "
        f"TOTAL GENERAL: ${total_monto:,.2f}"
    )
    pdf.cell(0, 7, _texto_pdf_seguro(resumen_txt), border=1, ln=True, align="C", fill=True)
    pdf.ln(3)

    columnas_cfg = [
        ("ID Servicio", 25, "L"),
        ("Fecha", 19, "C"),
        ("Dependencia", 29, "L"),
        ("Evento", 35, "L"),
        ("Predio / Lugar", 31, "L"),
        ("Horario", 25, "C"),
        ("Efect.", 17, "C"),
        ("Mov/Lts", 20, "C"),
        ("Subt. Adic.", 23, "R"),
        ("Subt. Comb.", 22, "R"),
        ("Total Unif.", 31, "R"),
    ]

    def dibujar_cabecera_tabla():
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

        if idx % 2 == 1:
            pdf.set_fill_color(248, 250, 252)
            fill = True
        else:
            pdf.set_fill_color(255, 255, 255)
            fill = False

        j_num = int(_parsear_monto(row.get("Cant Jefes", 0), 0))
        s_num = int(_parsear_monto(row.get("Cant Subalternos", 0), 0))
        mov_num = int(_parsear_monto(row.get("Cant Moviles", 0), 0))
        lit_num = _parsear_monto(row.get("Litros Combustible", 0), 0.0)
        desglose = _obtener_desglose_economico(row)

        mov_txt = f"{mov_num}m/{lit_num:.1f}L" if (mov_num > 0 or lit_num > 0) else "-"

        valores = [
            str(row.get(COL_ID_SERV, "")),
            str(row.get(COL_FECHA, "")),
            str(row.get(COL_DEP, "")),
            str(row.get(COL_TIPO_EV, "")),
            str(row.get(COL_UBI, "")),
            str(row.get(COL_HORARIO, "")),
            f"{j_num}J/{s_num}S",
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
    pdf.set_fill_color(232, 245, 233)
    pdf.set_text_color(0, 32, 96)
    pdf.set_font("helvetica", "B", 7.5)
    ancho_etiqueta = sum(w for _, w, _ in columnas_cfg[:6])
    pdf.cell(ancho_etiqueta, 6.5, _texto_pdf_seguro(f"TOTALES ({total_servicios} SERVICIOS)"), border=1, align="R", fill=True)
    pdf.cell(columnas_cfg[6][1], 6.5, f"{total_jefes}J/{total_subs}S", border=1, align="C", fill=True)
    pdf.cell(columnas_cfg[7][1], 6.5, f"{total_moviles}m/{total_litros:.1f}L", border=1, align="C", fill=True)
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

        pdf.set_fill_color(0, 32, 96)
        pdf.set_text_color(255, 255, 255)
        pdf.set_font("helvetica", "B", 11)
        pdf.cell(
            0,
            8,
            _texto_pdf_seguro(f"EXPEDIENTE {idx_srv}/{total_servicios}: {id_srv}  -  {row.get(COL_TIPO_EV, '')}"),
            ln=True,
            align="L",
            fill=True,
        )
        pdf.set_text_color(0, 0, 0)
        pdf.ln(2)

        def fila_d(etq, val):
            pdf.set_fill_color(240, 244, 248)
            pdf.set_font("helvetica", "B", 8.5)
            pdf.cell(48, 6, _texto_pdf_seguro(f" {etq}"), border=1, align="L", fill=True)
            pdf.set_font("helvetica", "", 8.5)
            pdf.multi_cell(229, 6, _texto_pdf_seguro(f" {val}"), border=1, align="L")

        fila_d("Regional / Dependencia", f"{row.get(COL_REGIONAL, '')} - {row.get(COL_DEP, '')}")
        fila_d("Fecha y Horario", f"{row.get(COL_FECHA, '')}  |  {row.get(COL_HORARIO, '')} ({row.get('Horas', '')} hs / {row.get('Modulos', '')} mod.)")
        fila_d("Predio / Ubicacion", f"{row.get(COL_UBI, '')}")
        fila_d("Organizador", f"{row.get(COL_ORGANIZADOR, '')} (CUIL/CUIT: {row.get('CUIL Organizador', '')})")
        fila_d("Pagador / Facturacion", f"{row.get('Pagador', '')} (CUIL/CUIT: {row.get('CUIL Pagador', '')})")
        fila_d(
            "Personal y Adicionales",
            f"Jefes: {row.get('Cant Jefes', 0)}  |  Subalternos: {row.get('Cant Subalternos', 0)}  |  Subtotal Adic.: ${desglose_row['adicionales']:,.2f}",
        )
        cant_mov_row = int(_parsear_monto(row.get("Cant Moviles", 0), 0))
        km_mov_row = _parsear_monto(row.get("Km Movil", 0), 0.0)
        litros_row = _parsear_monto(row.get("Litros Combustible", 0), 0.0)
        if cant_mov_row > 0 or desglose_row["combustible"] > 0:
            fila_d(
                "Recursos Logisticos",
                f"Moviles: {cant_mov_row} | Km (ida y vuelta): {km_mov_row:.1f} | Litros: {litros_row:.2f} L  |  Subtotal Comb.: ${desglose_row['combustible']:,.2f}",
            )
        fila_d("MONTO TOTAL UNIFICADO", f"${desglose_row['total']:,.2f}   |   Estado: {row.get(COL_ESTADO_CENTRAL, '')}")

        obs_srv = str(row.get(COL_OBS, "")).strip()
        if obs_srv:
            fila_d("Observaciones", obs_srv)

        if not df_asist_norm.empty and id_srv:
            df_ef = df_asist_norm[df_asist_norm[COL_ID_SERV] == id_srv]
            if not df_ef.empty:
                pdf.ln(3)
                pdf.set_fill_color(0, 51, 102)
                pdf.set_text_color(255, 255, 255)
                pdf.set_font("helvetica", "B", 9)
                pdf.cell(0, 6.5, _texto_pdf_seguro(f"  NÓMINA DE EFECTIVOS EN ASISTENCIA ({len(df_ef)})"), ln=True, fill=True)
                pdf.set_text_color(0, 0, 0)

                cols_ef = [("Jerarquía", 42), ("Apellido y Nombre", 95), ("DNI", 32), ("Turno / Módulo", 48), ("Hora Firma", 60)]
                pdf.set_fill_color(230, 236, 245)
                pdf.set_font("helvetica", "B", 8)
                for tit_e, w_e in cols_ef:
                    pdf.cell(w_e, 6, _texto_pdf_seguro(tit_e), border=1, align="C", fill=True)
                pdf.ln()

                pdf.set_font("helvetica", "", 7.8)
                for _, r_ef in df_ef.iterrows():
                    if pdf.get_y() > 186:
                        pdf.add_page()
                    mod_ef = str(r_ef.get("Turno_Modulo", "") or r_ef.get("Puesto Asignado", "") or r_ef.get("Puesto_Asignado", "")).strip()
                    hora_ef = str(r_ef.get("Marca_Temporal", "") or r_ef.get("Fecha Carga", "")).strip()
                    nom_ef = str(r_ef.get("Apellido_Nombre", "") or r_ef.get("Nombre y Apellido", "")).strip()
                    jer_ef = str(r_ef.get("Jerarquia", "") or r_ef.get("Jerarquía", "")).strip()
                    vals_ef = [
                        jer_ef,
                        nom_ef,
                        str(r_ef.get("DNI", "")),
                        mod_ef,
                        hora_ef,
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
        pdf.set_fill_color(0, 51, 102)
        pdf.set_text_color(255, 255, 255)
        pdf.set_font("helvetica", "B", 9)
        pdf.cell(0, 6.5, _texto_pdf_seguro("  DOCUMENTACIÓN RESPALDATORIA ADJUNTA"), ln=True, fill=True)
        pdf.set_text_color(0, 0, 0)

        for tit_doc, url_doc in docs_srv:
            pdf.set_fill_color(240, 244, 248)
            pdf.set_font("helvetica", "B", 8.5)
            pdf.cell(55, 6, _texto_pdf_seguro(f" {tit_doc}"), border=1, align="L", fill=True)
            pdf.set_font("helvetica", "", 8.5)
            if url_doc.startswith("http"):
                pdf.set_text_color(0, 102, 204)
                pdf.cell(222, 6, " [ Abrir documento en Google Drive ]", border=1, align="L", link=url_doc)
                pdf.set_text_color(0, 0, 0)
            else:
                pdf.set_text_color(120, 120, 120)
                pdf.cell(222, 6, " No adjuntado", border=1, align="L")
                pdf.set_text_color(0, 0, 0)
            pdf.ln()

        for tit_doc, url_doc in docs_srv:
            if not url_doc.startswith("http"):
                continue
            img_data = descargar_imagen_drive(url_doc)
            if not img_data:
                continue
            try:
                img = Image.open(img_data)
                if img.mode in ("RGBA", "P"):
                    img = img.convert("RGB")
                pdf.add_page()
                pdf.set_font("helvetica", "B", 11)
                pdf.set_text_color(0, 32, 96)
                pdf.cell(0, 8, _texto_pdf_seguro(f"ANEXO {id_srv}: {tit_doc.upper()}"), ln=True, align="C")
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
                img.save(tmp_img.name, format="JPEG")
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
        return "OTRO"
    if re.search(r"\b(TRIPLE|12\s*H|12\s*HS|3\s*MOD|3\s*MODULOS|MODULO\s*3|MOD\s*3|3°|3RO|TERCER)\b", s):
        return "TRIPLE"
    if re.search(r"\b(DOBLE|8\s*H|8\s*HS|2\s*MOD|2\s*MODULOS|MODULO\s*2|MOD\s*2|2°|2DO|SEGUNDO)\b", s):
        return "DOBLE"
    if re.search(r"\b(SIMPLE|4\s*H|4\s*HS|1\s*MOD|1\s*MODULO|MODULO\s*1|MOD\s*1|1°|1RO|PRIMER)\b", s):
        return "SIMPLE"
    return "OTRO"

def _etiqueta_modulo_legible(valor_turno: str, cat: str) -> str:
    raw = str(valor_turno or "").strip()
    if raw:
        return raw
    if cat == "TRIPLE":
        return "Módulo Triple (12h)"
    if cat == "DOBLE":
        return "Módulo Doble (8h)"
    if cat == "SIMPLE":
        return "Módulo Simple (4h)"
    return "Sin especificar"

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
    col_firma = _buscar_col(df, ["Enlace Firma", "Enlace_Firma", "Firma_Base64", "Firma", "Firma_Digital", "Firma Digital", "Imagen_Firma", "Signature"])

    if col_turno:
        df["_cat_mod"] = df[col_turno].apply(_clasificar_modulo_asistencia)
    else:
        df["_cat_mod"] = "OTRO"

    df_triples = df[df["_cat_mod"] == "TRIPLE"]
    df_dobles = df[df["_cat_mod"] == "DOBLE"]
    df_simples = df[df["_cat_mod"] == "SIMPLE"]
    df_otros = df[df["_cat_mod"] == "OTRO"]

    # QR apunta directamente a la liquidación en Apps Script (?action=liquidar_qr&id_servicio=...)
    url_liq_qr = generar_url_liquidacion_qr(id_servicio)
    qr_target = url_liq_qr or str(enlace_asistencia or "").strip() or f"POLICIA_LA_RIOJA|{regional_ev}|{id_servicio}|{fecha_ev}|{tipo_evento}"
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
                    <th style="width: 150px; text-align: center;">Módulo / Puesto</th>
                    <th style="width: 160px; text-align: center;">Firma Digital</th>
                </tr>
            </thead>
            <tbody>{filas}</tbody>
        </table>
        """

    qr_bloque_html = ""
    if qr_src:
        qr_bloque_html = f"""
        <div style="text-align: center; min-width: 120px; background: #ffffff; border: 1px solid #cbd5e1; border-radius: 8px; padding: 6px;">
            <img src="{qr_src}" alt="QR Liquidación" style="width: 96px; height: 96px; display: block; margin: 0 auto;" />
            <div style="font-size: 10px; font-weight: bold; color: #002060; margin-top: 3px;">LIQUIDAR QR</div>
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
        html += f"<div class='seccion-box'><div class='seccion-titulo bg-triple'>MÓDULO TRIPLE (12h) - {len(df_triples)} efectivo(s)</div>{armar_tabla(df_triples, 'TRIPLE')}</div>"
    if not df_dobles.empty:
        html += f"<div class='seccion-box'><div class='seccion-titulo bg-doble'>MÓDULO DOBLE (8h) - {len(df_dobles)} efectivo(s)</div>{armar_tabla(df_dobles, 'DOBLE')}</div>"
    if not df_simples.empty:
        html += f"<div class='seccion-box'><div class='seccion-titulo bg-simple'>MÓDULO SIMPLE (4h) - {len(df_simples)} efectivo(s)</div>{armar_tabla(df_simples, 'SIMPLE')}</div>"
    if not df_otros.empty:
        html += f"<div class='seccion-box'><div class='seccion-titulo' style='background: #555;'>ASISTENCIA REGISTRADA - {len(df_otros)} efectivo(s)</div>{armar_tabla(df_otros, 'OTRO')}</div>"

    html += """
    <div style='margin-top: 26px; border: 1.5px solid #002060; border-radius: 8px; padding: 16px 20px; background: #f8fafc; page-break-inside: avoid;'>
        <div style='font-weight: bold; color: #002060; font-size: 13px; text-transform: uppercase; border-bottom: 1px solid #cbd5e1; padding-bottom: 6px; margin-bottom: 16px;'>
            Conformidad del Encargado del Evento / Servicio
        </div>
        <div style='display: flex; justify-content: space-between; align-items: flex-end; gap: 20px; flex-wrap: wrap;'>
            <div style='flex: 1.4; min-width: 220px; font-size: 13px; line-height: 2.2;'>
                <div><b>Apellido y Nombre Completo:</b> ________________________________________</div>
                <div><b>D.N.I. N°:</b> ____________________________</div>
            </div>
            <div style='flex: 1; min-width: 200px; text-align: center;'>
                <div style='height: 68px; border: 1px dashed #64748b; border-radius: 6px; background: #ffffff; margin-bottom: 6px;'></div>
                <div style='font-size: 12px; font-weight: bold; color: #334155;'>Firma y Aclaración del Encargado del Evento</div>
            </div>
        </div>
    </div>
    """

    html += "</div></body></html>"
    return html

# --- COMPONENTE DE AUTOCOMPLETADO INTELIGENTE ---
def render_autocompletado_persona(prefijo, titulo, df_memoria, counter):
    str_lit.markdown(f"**{titulo}**")
    opciones = ["➕ Cargar nuevo / Escribir manual"]
    mapa_datos = {}
    
    if not df_memoria.empty and "nombre" in df_memoria.columns and "cuil" in df_memoria.columns:
        for _, r in df_memoria.iterrows():
            nom = str(r.get("nombre", "")).strip()
            cuil_val = str(r.get("cuil", "")).strip()
            if nom:
                etiqueta = f"{nom} (CUIL: {cuil_val})"
                opciones.append(etiqueta)
                mapa_datos[etiqueta] = (nom, cuil_val)
                
    seleccion = str_lit.selectbox(
        f"Buscar en historial ({titulo})",
        options=opciones,
        key=f"sel_{prefijo}_{counter}",
        label_visibility="collapsed"
    )
    
    nom_default, cuil_default = mapa_datos.get(seleccion, ("", ""))
    
    c1, c2 = str_lit.columns(2)
    with c1:
        nombre_final = str_lit.text_input(
            f"Nombre y Apellido ({prefijo})", 
            value=nom_default, 
            key=f"in_nom_{prefijo}_{seleccion}_{counter}"
        )
    with c2:
        cuil_final = str_lit.text_input(
            f"CUIL / CUIT 11 dígitos ({prefijo})", 
            value=cuil_default, 
            max_chars=11, 
            key=f"in_cuil_{prefijo}_{seleccion}_{counter}"
        )
    return nombre_final, cuil_final

# --- GESTIÓN DE ACCESO ---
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
                    if len(n1) < 4 or n1 != n2: str_lit.error("Las contraseñas no coinciden o son muy cortas.")
                    else:
                        with str_lit.spinner("Actualizando..."):
                            res = _post_apps_script({"action": "cambiar_password", "dni": str_lit.session_state.usuario_dni, "nueva_password": n1})
                            if res.get("status") == "success":
                                str_lit.session_state.cambio_clave_requerido = False
                                str_lit.session_state.autenticado = True
                                str_lit.query_params["sid"] = f"{str_lit.session_state.usuario_dni}:{_generar_token_sesion(str_lit.session_state.usuario_dni)}"
                                registrar_auditoria(str_lit.session_state.nombre_apellido, "Cambio de Clave", "Primer ingreso exitoso")
                                str_lit.cache_data.clear(); str_lit.rerun()
                            else: str_lit.error(f"Error: {res.get('message')}")
            return

        with str_lit.form("form_login"):
            dni = str_lit.text_input("N° de DNI (sin puntos)")
            pwd = str_lit.text_input("Contraseña", type="password")
            if str_lit.form_submit_button("Ingresar al Sistema", use_container_width=True):
                if not dni.strip(): str_lit.warning("Ingrese su DNI."); return
                with str_lit.spinner("Verificando credenciales..."):
                    data = cargar_usuarios_df()
                    if data.empty: str_lit.error("No se pudo conectar con la base de datos."); return
                    data.columns = [str(c).strip().lower() for c in data.columns]
                    user = data[data["dni"].astype(str).str.strip() == dni.strip()]
                    if user.empty: str_lit.error("DNI no registrado.")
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
                        
                        clave_guardada = str(u.get("password", "")).strip()
                        if not clave_guardada:
                            str_lit.session_state.cambio_clave_requerido = True; str_lit.rerun()
                        elif pwd.strip() == clave_guardada:
                            str_lit.session_state.autenticado = True
                            str_lit.query_params["sid"] = f"{dni.strip()}:{_generar_token_sesion(dni.strip())}"
                            registrar_auditoria(nombre_real, "Inicio de Sesión", f"Rol: {rol_norm} | {str_lit.session_state.dependencia}")
                            str_lit.rerun()
                        else: str_lit.error("Contraseña incorrecta.")
# --- FORMULARIO REUTILIZABLE DE CARGA ---
def render_formulario_carga(regional_fija, dependencia_fija, rol_usuario, nombre_efectivo):
    str_lit.subheader(f"📝 Solicitud de Servicio - {dependencia_fija}")
    
    df_org = cargar_organizadores_df()
    df_pag = cargar_pagadores_df()
    df_predios = cargar_predios_df()
    tarifas_act = cargar_parametros_tarifas()
    counter = str_lit.session_state.form_counter

    cant_dias = int(
        str_lit.radio(
            "Duración del evento (cantidad de días):",
            options=[1, 2],
            format_func=lambda d: "1 día" if d == 1 else "2 días (ej. Sábado y Domingo)",
            horizontal=True,
            key=f"cant_dias_{counter}",
        )
    )
    if cant_dias > 1:
        str_lit.info("📅 Evento de 2 días: cada jornada tendrá su propio horario, efectivos y asignación de móviles, consolidándose en un único comprobante.")

    c1, c2 = str_lit.columns(2)
    with c1:
        tipo_ev = str_lit.text_input("Tipo de Evento *", placeholder="Ej. Rally, Baile, Fútbol", key=f"tipo_{counter}")
    with c2:
        predios_dep = []
        mapa_km_predio = {}
        if not df_predios.empty and "predio" in df_predios.columns:
            sub_p = df_predios
            if "dependencia" in df_predios.columns:
                sub_p_dep = df_predios[df_predios["dependencia"].astype(str).str.strip().str.lower() == str(dependencia_fija).strip().lower()]
                if not sub_p_dep.empty:
                    sub_p = sub_p_dep
            for _, rp in sub_p.iterrows():
                nom_p = str(rp.get("predio", "")).strip()
                if nom_p and nom_p not in mapa_km_predio:
                    predios_dep.append(nom_p)
                    mapa_km_predio[nom_p] = _parsear_monto(rp.get("km_ida_vuelta", 0), 0.0)

        opciones_predio = ["➕ Escribir nuevo predio / lugar"] + predios_dep
        predio_sel = str_lit.selectbox(
            "Predio / Lugar frecuente",
            options=opciones_predio,
            key=f"pred_sel_{counter}",
        )
        if predio_sel == "➕ Escribir nuevo predio / lugar":
            predio = str_lit.text_input("Nombre del Predio / Lugar *", key=f"pred_{counter}")
            km_sugerido_predio = 0.0
        else:
            predio = predio_sel
            km_sugerido_predio = mapa_km_predio.get(predio_sel, 0.0)
            if km_sugerido_predio > 0:
                str_lit.caption(f"📍 Predio frecuente seleccionado (distancia habitual ida y vuelta: **{km_sugerido_predio:.1f} km**)")

    str_lit.markdown("---")
    org, cuil_org = render_autocompletado_persona("org", "👤 Datos del Organizador del Evento *", df_org, counter)
    str_lit.markdown("---")
    pag, cuil_pag = render_autocompletado_persona("pag", "💳 Datos de quien efectúa el Pago *", df_pag, counter)
    str_lit.markdown("---")

    resumen_dias_calc = _render_dias_y_recursos_evento(
        counter=counter,
        cant_dias=cant_dias,
        km_sugerido=km_sugerido_predio,
        tarifas=tarifas_act,
        key_prefix="carga",
    )

    str_lit.markdown("### 📎 Documentación Obligatoria")
    f_hab = str_lit.file_uploader("Habilitación Municipal (PDF/JPG/PNG) *", type=["pdf", "jpg", "jpeg", "png"], key=f"hab_{counter}")
    f_comp = str_lit.file_uploader("Comprobante de Pago (PDF/JPG/PNG) *", type=["pdf", "jpg", "jpeg", "png"], key=f"comp_{counter}")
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
        if not all([tipo_ev.strip(), predio.strip(), org.strip(), pag.strip()]) or not f_hab or not f_comp:
            str_lit.error("Completá todos los campos obligatorios (*) y adjuntá Habilitación y Comprobante.")
            return
        if not (validar_cuil(cuil_org) and validar_cuil(cuil_pag)):
            str_lit.error("Los CUIL deben tener exactamente 11 números sin guiones.")
            return

        dias_lista = resumen_dias_calc["dias"]
        if any((d["total_jefes"] + d["total_subs"]) <= 0 for d in dias_lista):
            str_lit.error("Cada día del evento debe tener al menos 1 efectivo asignado (Jefe o Subalterno).")
            return

        for d in dias_lista:
            if d["cant_moviles"] > 0 and d["km_recorridos"] <= 0:
                str_lit.error(f"Indicá la distancia total en kilómetros (ida y vuelta) para los móviles del Día {d['num_dia']}.")
                return
            if d["km_recorridos"] > 0 and d["cant_moviles"] <= 0:
                str_lit.error(f"Indicá la cantidad de móviles asignados para los kilómetros del Día {d['num_dia']}.")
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

            ext_hab, tipo_hab_env = _extension_y_tipo_envio(f_hab)
            ext_comp, tipo_comp_env = _extension_y_tipo_envio(f_comp)
            b64_hab = preparar_archivo_base64(f_hab)
            b64_comp = preparar_archivo_base64(f_comp)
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
                    "horario": d["horario_str"],
                    "horas": d["horas"],
                    "modulos": d["modulos"],
                    "cant_jefes": d["total_jefes"],
                    "cant_subalternos": d["total_subs"],
                    "cant_moviles": d["cant_moviles"],
                    "km_movil": d["km_recorridos"],
                    "precio_litro_combustible": d["precio_litro"],
                    "litros_combustible": round(d["litros_totales"], 2),
                    "monto_adicionales": d["monto_adicionales"],
                    "monto_combustible": round(d["monto_combustible"], 2),
                    "monto_total": round(d["subtotal_dia"], 2),
                    "pagador": pag.strip(),
                    "cuil_pagador": cuil_pag.strip(),
                    "observaciones": obs.strip(),
                    "estado_central": "🟡 Pendiente",
                    "estado_asistencia": "",
                    "archivo_hab_b64": b64_hab,
                    "archivo_hab_nombre": f"{fecha_archivo} - Habilitacion - {nombre_limpio_ev}.{ext_hab}",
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
                km_max_predio = max((d["km_recorridos"] for d in dias_lista if d["cant_moviles"] > 0), default=0.0)
                if km_max_predio > 0:
                    guardar_predio_frecuente(regional_fija, dependencia_fija, predio.strip(), km_max_predio)

                str_lit.success(
                    f"✅ Solicitud registrada con éxito (ID: **{id_base}** | {len(dias_lista)} {'días' if len(dias_lista) > 1 else 'día'} | "
                    f"Total: **${resumen_dias_calc['total_unificado']:,.2f}**)."
                )
                registrar_auditoria(
                    nombre_efectivo,
                    "Creación de Servicio",
                    f"ID: {id_base} | Días: {len(dias_lista)} | Evento: {tipo_ev.strip()} | Adic: ${resumen_dias_calc['total_adicionales']:,.2f} | Comb: ${resumen_dias_calc['total_combustible']:,.2f}",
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
    if str_lit.sidebar.button("🚪 Cerrar Sesión"): cerrar_sesion_completa()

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
        col_enlace_real = next((c for c in data.columns if "Enlace Asistencia" in str(c)), COL_ENLACE_ASIST) if not data.empty else COL_ENLACE_ASIST
        
        if not data.empty and COL_DEP in data.columns and col_enlace_real in data.columns:
            df_env_col = data[
                (data[COL_DEP].astype(str).str.strip() == str(dep).strip()) & 
                (data[col_enlace_real].astype(str).str.startswith("http"))
            ]
            if not df_env_col.empty:
                rango_env_col = str_lit.date_input("📅 Filtrar enlaces por fecha (o rango):", value=[], key="rango_env_col")
                df_env_col = filtrar_por_rango_fecha(df_env_col, COL_FECHA, rango_env_col)
                df_env_col = _ordenar_df_por_fecha_asc(df_env_col, COL_FECHA)
                str_lit.dataframe(df_env_col[[COL_ID_SERV, COL_DEP, COL_TIPO_EV, COL_FECHA, col_enlace_real]], use_container_width=True)

                opciones_env = [f"{r.get(COL_ID_SERV, '')} | {r.get(COL_TIPO_EV, 'Evento')} ({r.get(COL_FECHA, '')})" for _, r in df_env_col.iterrows()]
                sel_env = str_lit.selectbox("Seleccioná el evento para compartir el link:", options=opciones_env, key="sel_env_col")
                
                if sel_env:
                    id_sel_env = sel_env.split(" | ")[0].strip()
                    row_env = df_env_col[df_env_col[COL_ID_SERV].astype(str).str.strip() == id_sel_env].iloc[0]
                    link_asist = str(row_env.get(col_enlace_real, "")).strip()
                    evento_nom = str(row_env.get(COL_TIPO_EV, "")).strip()
                    fecha_ev = str(row_env.get(COL_FECHA, "")).strip()
                    
                    str_lit.markdown(f"**🔗 Link directo para el Jefe de Servicio:**")
                    str_lit.code(link_asist, language="text")
                    
                    c_qr, c_wa = str_lit.columns([1, 2])
                    with c_qr:
                        qr_buf = generar_qr_bytes(link_asist)
                        str_lit.image(qr_buf, caption="Escaneá con la cámara", width=160)
                    with c_wa:
                        mensaje_wa = f"👮‍♂️ *POLICÍA DE LA RIOJA - ASISTENCIA DIGITAL*\n\n📌 *Evento:* {evento_nom}\n📅 *Fecha:* {fecha_ev}\n🆔 *ID:* {id_sel_env}\n\nPor favor, ingresá al siguiente enlace para registrar el presente de los efectivos asignados:\n👉 {link_asist}"
                        url_wa = f"https://api.whatsapp.com/send?text={requests.utils.quote(mensaje_wa)}"
                        str_lit.markdown(f"<br><a href='{url_wa}' target='_blank' style='display:inline-block; background-color:#25D366; color:white; padding:12px 20px; border-radius:8px; text-decoration:none; font-weight:bold; font-size:15px;'>📲 Enviar Link por WhatsApp</a>", unsafe_allow_html=True)
            else:
                str_lit.info("Aún no hay enlaces generados para tu dependencia. Deben ser aprobados primero por la Regional.")
        else:
            str_lit.info("No hay enlaces disponibles.")

# --- 2. VISTA OBSERVADOR (CENTRAL D-3 / REGIONAL) ---
def vista_observador():
    nombre_efectivo = str_lit.session_state.nombre_apellido
    reg_usuario = str_lit.session_state.regional
    ve_todas = es_super_admin() or reg_usuario in ("", "Todas", "Central", "D-3")

    str_lit.sidebar.markdown(f"**{obtener_saludo(nombre_efectivo)}**")
    str_lit.sidebar.info(f"👁️ **Rol:** Observador\n\n🏢 **Ámbito:** {'Todas las Regionales' if ve_todas else reg_usuario}")
    boton_refrescar()
    if str_lit.sidebar.button("🚪 Cerrar Sesión"): cerrar_sesion_completa()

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
    if str_lit.sidebar.button("🚪 Cerrar Sesión"): cerrar_sesion_completa()
    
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
            if dep_sel != "Todas": df_filtrado = df_filtrado[df_filtrado[COL_DEP] == dep_sel]
            if estado_sel != "Todos": df_filtrado = df_filtrado[df_filtrado[COL_ESTADO_CENTRAL].astype(str).str.contains(estado_sel.split()[1], na=False)]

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
                    if url_h.startswith("http"): str_lit.markdown(f"[📄 Ver Habilitación]({url_h})")
                    else: str_lit.caption("Sin Habilitación")
                with c_doc2:
                    if url_c.startswith("http"): str_lit.markdown(f"[💳 Ver Comprobante]({url_c})")
                    else: str_lit.caption("Sin Comprobante")
                with c_doc3:
                    if url_t.startswith("http"): str_lit.markdown(f"[📝 Ver Contrato]({url_t})")
                    else: str_lit.caption("Sin Contrato")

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
                                    str_lit.cache_data.clear(); str_lit.rerun()
                                else: str_lit.error(f"Error: {res.get('message')}")
                    with c_b3:
                        if str_lit.button("🔴 Rechazar"):
                            with str_lit.spinner("Rechazando..."):
                                res = _post_apps_script({"action": "rechazar_servicio", "id_servicio": id_solo})
                                if res.get("status") == "success":
                                    str_lit.warning("Rechazado.")
                                    registrar_auditoria(nombre_efectivo, "Rechazo de Servicio", f"ID: {id_solo} ({reg_del_expediente})")
                                    str_lit.cache_data.clear(); str_lit.rerun()
                                else: str_lit.error(f"Error: {res.get('message')}")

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
                            
                            str_lit.markdown("**💰 Edición de Efectivos, Móviles y Montos**")
                            c_em1, c_em2, c_em3 = str_lit.columns(3)
                            with c_em1: e_jefes = str_lit.number_input("Cant. Jefes", min_value=0, value=int(_parsear_monto(row_sel.get("Cant Jefes", 0), 0)))
                            with c_em2: e_subs = str_lit.number_input("Cant. Subalternos", min_value=0, value=int(_parsear_monto(row_sel.get("Cant Subalternos", 0), 0)))
                            with c_em3: e_moviles = str_lit.number_input("Cant. Móviles", min_value=0, value=int(_parsear_monto(row_sel.get("Cant Moviles", 0), 0)))

                            desg_actual = _obtener_desglose_economico(row_sel)
                            c_em4, c_em5, c_em6 = str_lit.columns(3)
                            with c_em4: e_km = str_lit.number_input("Km Ida y Vuelta", min_value=0.0, value=_parsear_monto(row_sel.get("Km Movil", 0), 0.0), format="%.1f")
                            with c_em5: e_monto_adic = str_lit.number_input("Monto Adicionales ($)", min_value=0.0, value=desg_actual["adicionales"], format="%.2f")
                            with c_em6: e_monto_comb = str_lit.number_input("Monto Combustible ($)", min_value=0.0, value=desg_actual["combustible"], format="%.2f")

                            e_monto_total_calc = e_monto_adic + e_monto_comb
                            e_litros_calc = round(e_moviles * (e_km / 5.0), 2)
                            str_lit.caption(f"Litros estimados: **{e_litros_calc:.2f} L** | Monto Total Unificado: **${e_monto_total_calc:,.2f}**")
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
                                        str_lit.cache_data.clear(); str_lit.rerun()
                                    else: str_lit.error(f"Error: {res_ed.get('message')}")
        else:
            str_lit.info("No hay expedientes para esta Regional.")

    elif seccion_adm == "➕ Cargar":
        render_formulario_carga(regional_admin, f"Central {regional_admin}", "Administrador", nombre_efectivo)

    elif seccion_adm == "📲 Enlaces":
        str_lit.subheader(f"Enlaces de Asistencia - {regional_filtro}")
        col_enlace_real = next((c for c in data.columns if "Enlace Asistencia" in str(c)), COL_ENLACE_ASIST) if not data.empty else COL_ENLACE_ASIST
        
        if not data.empty and col_enlace_real in data.columns:
            df_enviados = data[data[col_enlace_real].astype(str).str.startswith("http")]
            if not df_enviados.empty:
                c_e1, c_e2 = str_lit.columns(2)
                with c_e1:
                    deps_env = ["Todas"] + sorted([d for d in df_enviados[COL_DEP].astype(str).unique() if d.strip()])
                    dep_env_sel = str_lit.selectbox("Filtrar por Dependencia:", deps_env, key="dep_env")
                with c_e2:
                    rango_fecha_env = str_lit.date_input("📅 Filtrar por fecha (o rango):", value=[], key="rango_env")
                
                df_filtrado_env = df_enviados if dep_env_sel == "Todas" else df_enviados[df_enviados[COL_DEP] == dep_env_sel]
                df_filtrado_env = filtrar_por_rango_fecha(df_filtrado_env, COL_FECHA, rango_fecha_env)
                df_filtrado_env = _ordenar_df_por_fecha_asc(df_filtrado_env, COL_FECHA)

                str_lit.dataframe(df_filtrado_env[[COL_ID_SERV, COL_REGIONAL, COL_DEP, COL_TIPO_EV, COL_FECHA, col_enlace_real]], use_container_width=True)
                opciones_env = [f"{r.get(COL_ID_SERV, '')} | {r.get(COL_TIPO_EV, 'Evento')} - {r.get(COL_DEP, '')} ({r.get(COL_FECHA, '')})" for _, r in df_filtrado_env.iterrows()]
                sel_env = str_lit.selectbox("Seleccioná el evento para compartir:", options=opciones_env, key="sel_env")
                if sel_env:
                    id_sel_env = sel_env.split(" | ")[0].strip()
                    row_env = df_filtrado_env[df_filtrado_env[COL_ID_SERV].astype(str).str.strip() == id_sel_env].iloc[0]
                    link_asist = str(row_env.get(col_enlace_real, "")).strip()
                    evento_nom = str(row_env.get(COL_TIPO_EV, "")).strip()
                    fecha_ev = str(row_env.get(COL_FECHA, "")).strip()
                    
                    str_lit.code(link_asist, language="text")
                    c_qr, c_wa = str_lit.columns([1, 2])
                    with c_qr:
                        qr_buf = generar_qr_bytes(link_asist)
                        str_lit.image(qr_buf, caption="Escaneá con la cámara", width=160)
                    with c_wa:
                        mensaje_wa = f"👮‍♂️ *POLICÍA DE LA RIOJA - ASISTENCIA DIGITAL*\n\n📌 *Evento:* {evento_nom}\n📅 *Fecha:* {fecha_ev}\n🆔 *ID:* {id_sel_env}\n\nPor favor, ingresá al siguiente enlace para registrar el presente de los efectivos asignados:\n👉 {link_asist}"
                        url_wa = f"https://api.whatsapp.com/send?text={requests.utils.quote(mensaje_wa)}"
                        str_lit.markdown(f"<br><a href='{url_wa}' target='_blank' style='display:inline-block; background-color:#25D366; color:white; padding:12px 20px; border-radius:8px; text-decoration:none; font-weight:bold; font-size:15px;'>📲 Enviar Link por WhatsApp</a>", unsafe_allow_html=True)
            else: str_lit.info("Aún no se han generado enlaces de asistencia.")
        else: str_lit.info("Aún no se han generado enlaces de asistencia.")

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
                                            str_lit.cache_data.clear(); str_lit.rerun()
                                        else: str_lit.error(f"Error: {res.get('message')}")
                            else:
                                str_lit.success("Esta planilla ya fue marcada como enviada.")
            else:
                str_lit.info("No hay registros de asistencia para esta Regional.")
        else:
            str_lit.info("Aún no hay registros de asistencia.")

    elif seccion_adm == "⚙️ Config.":
        str_lit.subheader("Configuración Operativa y Usuarios")

        str_lit.markdown("### 💰 Tarifas Vigentes de Servicios y Combustible")
        if super_admin:
            tarifas_curr = cargar_parametros_tarifas()
            with str_lit.form("form_tarifas_config"):
                ct1, ct2, ct3 = str_lit.columns(3)
                with ct1:
                    val_jefe = str_lit.number_input("Módulo Oficial Jefe ($)", min_value=0.0, step=500.0, value=float(tarifas_curr["precio_jefe"]), format="%.2f")
                with ct2:
                    val_sub = str_lit.number_input("Módulo Personal Subalterno ($)", min_value=0.0, step=500.0, value=float(tarifas_curr["precio_sub"]), format="%.2f")
                with ct3:
                    val_comb = str_lit.number_input("Infinia Diesel ($ / litro)", min_value=0.0, step=10.0, value=float(tarifas_curr["precio_combustible"]), format="%.2f")
                if str_lit.form_submit_button("💾 Guardar Tarifas Actualizadas", use_container_width=True):
                    if guardar_parametros_tarifas(val_jefe, val_sub, val_comb):
                        str_lit.success("✅ Tarifas actualizadas y aplicadas en todo el sistema.")
                        registrar_auditoria(nombre_efectivo, "Actualización de Tarifas", f"Jefe: ${val_jefe:,.2f} | Sub: ${val_sub:,.2f} | Comb: ${val_comb:,.2f}")
                        str_lit.rerun()
                    else:
                        str_lit.error("No se pudieron guardar las tarifas en la pestaña Config.")
        else:
            tarifas_curr = cargar_parametros_tarifas()
            str_lit.info(
                f"Tarifas globales vigentes: **Jefe:** ${tarifas_curr['precio_jefe']:,.2f} | "
                f"**Subalterno:** ${tarifas_curr['precio_sub']:,.2f} | **Infinia Diesel:** ${tarifas_curr['precio_combustible']:,.2f}/L"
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
                    else: str_lit.error(f"Error: {res.get('message')}")
                else: str_lit.warning("Completá todos los campos.")
                
        with str_lit.form("form_reset"):
            dni_reset = str_lit.text_input("DNI para blanquear contraseña")
            if str_lit.form_submit_button("🔄 Blanquear"):
                if dni_reset:
                    res = _post_apps_script({"action": "resetear_password", "dni": dni_reset.strip()})
                    if res.get("status") == "success":
                        str_lit.success("Contraseña blanqueada.")
                        registrar_auditoria(nombre_efectivo, "Blanqueo de Clave", f"DNI: {dni_reset}")
                        str_lit.cache_data.clear()
                    else: str_lit.error(f"Error: {res.get('message')}")
                    
        if super_admin:
            str_lit.markdown("---")
            str_lit.markdown("### 🛠️ Control Global de Mantenimiento")
            mant = verificar_modo_mantenimiento()
            if str_lit.button(f"{'🟢 DESACTIVAR' if mant else '🔴 ACTIVAR'} Mantenimiento"):
                res = _post_apps_script({"action": "toggle_mantenimiento", "estado": "INACTIVO" if mant else "ACTIVO"})
                if res.get("status") == "success":
                    registrar_auditoria(nombre_efectivo, "Modo Mantenimiento", f"Estado cambiado a {'INACTIVO' if mant else 'ACTIVO'}")
                    str_lit.cache_data.clear(); str_lit.rerun()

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
            if str_lit.button("🚪 Salir"): cerrar_sesion_completa()
        else:
            with str_lit.expander("Acceso Técnico"): vista_login()
        return

    if not str_lit.session_state.autenticado: vista_login()
    else:
        if mant and es_super_admin(): str_lit.error("⚠️ MODO MANTENIMIENTO ACTIVO (Solo visible para Super Administrador)")
        rol = str_lit.session_state.rol
        if rol == "Colaborador": vista_colaborador()
        elif rol == "Observador": vista_observador()
        elif rol == "Administrador": vista_admin()
        else: str_lit.error("Rol no reconocido.")

if __name__ == "__main__": main()
