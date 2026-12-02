import streamlit as st
import pandas as pd
import plotly.express as px
import gspread
import re
import base64
import os
from google.oauth2.service_account import Credentials
from datetime import datetime

# Configuración de página (usa favicon.svg ubicado en la raíz del proyecto)
st.set_page_config(
    page_title="Gestión de Movimientos de Personal - UNACom",
    page_icon="favicon.svg" if os.path.exists("favicon.svg") else "📋",
    layout="wide"
)

# --- ESTILO CSS PERSONALIZADO ---
st.markdown("""
<style>
    /* Forzar fondo azul claro y letras en negrita en los encabezados de las tablas */
    [data-testid="stDataEditor"] th,
    [data-testid="stDataFrame"] th,
    div[data-testid="stDataEditor"] div[role="columnheader"],
    div[data-testid="stDataFrame"] div[role="columnheader"] {
        background-color: #D6EAF8 !important;
        color: #154360 !important;
        font-weight: 800 !important;
    }

    /* Contenedor elegante para el logo institucional (legible en Dark Mode y Light Mode) */
    .logo-header-box {
        background-color: #FFFFFF;
        padding: 10px 18px;
        border-radius: 12px;
        display: inline-block;
        box-shadow: 0 2px 8px rgba(0, 0, 0, 0.15);
        margin-bottom: 14px;
        border: 1px solid #E5E8E8;
    }
    .logo-header-box img {
        height: 62px;
        width: auto;
        display: block;
    }

    /* Opciones del radio de Tipo de Solicitud más grandes y en negrita */
    div[data-testid="stRadio"] > div[role="radiogroup"] label p {
        font-size: 18px !important;
        font-weight: 800 !important;
    }

    /* ESTILO GENERAL PARA TODOS LOS BOTONES (Formularios, Principales y Barra Lateral / Cerrar Sesión) */
    .stButton button,
    .stFormSubmitButton button,
    div[data-testid="stSidebar"] button {
        background-color: #FFC53D !important;
        color: #1C2833 !important;
        border: 1.5px solid #D4A017 !important;
        box-shadow: 0 4px 10px rgba(0, 0, 0, 0.25) !important;
        border-radius: 8px !important;
        transition: all 0.2s ease-in-out !important;
    }

    .stButton button p,
    .stFormSubmitButton button p,
    div[data-testid="stSidebar"] button p {
        font-weight: 800 !important;
        font-size: 15.5px !important;
        color: #1C2833 !important;
    }

    .stButton button:hover,
    .stFormSubmitButton button:hover,
    div[data-testid="stSidebar"] button:hover {
        background-color: #FFB703 !important;
        border-color: #B7950B !important;
        box-shadow: 0 6px 14px rgba(255, 197, 61, 0.45) !important;
        transform: translateY(-1px);
    }
</style>
""", unsafe_allow_html=True)

def mostrar_logo_institucional():
    """Renderiza el logo favicon.svg en la parte superior izquierda de cada vista."""
    if os.path.exists("favicon.svg"):
        with open("favicon.svg", "rb") as f:
            svg_b64 = base64.b64encode(f.read()).decode("utf-8")
        st.markdown(
            f'<div class="logo-header-box"><img src="data:image/svg+xml;base64,{svg_b64}" alt="Logo UNACom"></div>',
            unsafe_allow_html=True
        )

def obtener_etiqueta_perfil(datos_usuario):
    subtipo = datos_usuario.get("subtipo", "UTL")
    if subtipo == "Formador":
        return "Formadores (as) Comunales"
    if subtipo == "UTL":
        return "Coordinador utl"
    return subtipo

# --- LISTAS MAESTRAS ---
ESTADOS_VENEZUELA = [
    "Amazonas", "Anzoátegui", "Apure", "Aragua", "Barinas", "Bolívar",
    "Carabobo", "Cojedes", "Delta Amacuro", "Distrito Capital", "Falcón",
    "Guárico", "La Guaira", "Lara", "Mérida", "Miranda", "Monagas",
    "Nueva Esparta", "Portuguesa", "Sucre", "Táchira", "Trujillo",
    "Yaracuy", "Zulia"
]

TIPOS_SOLICITUD = [
    "Sustitución",
    "Incorporación",
    "Desincorporación",
    "Cambio de rol"
]

MOTIVOS_SUSTITUCION = ["Renuncia", "Cambio de rol", "Cese", "Otro"]
MOTIVOS_DESINCORPORACION = ["Renuncia", "Cese", "Otro"]
ROLES_CAMBIO = ["Formador", "PNF", "UTL", "Formador (a) Comunal", "Especialista"]
ROLES_ANTERIORES_COMUNAL = ["Formador (a) Comunal", "Enlace UTL", "Profesor (a) PNF", "Especialista"]

RESPONSABILIDADES_UTL = [
    "SECRETARÍA",
    "VICERRECTORADO DE FORMACION E INVESTIGACIÓN COMUNAL",
    "VICERRECTORADO DE DEMOCRACIA Y PARTICIPACIÓN",
    "VICERRECTORADO DE ECONOMÍA COMUNAL",
    "ADMINISTRATIVO"
]

RESPONSABILIDADES_LISTA = [
    "Coordinador (a) UTL",
    "Enlace UTL",
    "Profesor (a) PNF",
    "Formador (a) Comunal",
    "Especialista",
    "Apoyo Administrativo"
]

GRADOS_INSTRUCCION = [
    "Bachiller",
    "Técnico Medio",
    "Técnico Superior Universitario (TSU)",
    "Licenciado / Ingeniero / Profesional Universitario",
    "Especialización",
    "Maestría",
    "Doctorado"
]

STATUS_SOLICITUD = ["Pendiente", "En Revisión", "Aprobado", "Rechazado"]

# Columnas unificadas en Google Sheets
COLUMNAS_ESPERADAS = [
    "ID", "Fecha", "Solicitante", "Cédula Solicitante",
    "Tipo Solicitante", "Responsabilidad Solicitante", "Área de Trabajo",
    "Nombre de Comuna", "Código SITUR",
    "Tipo de Solicitud", "Estado Geográfico",
    "Saliente Nombre", "Saliente Apellido", "Saliente Cédula",
    "Saliente Responsabilidad", "Saliente Comuna", "Saliente SITUR",
    "Motivo", "Detalle Motivo",
    "Entrante Nombre", "Entrante Apellido", "Entrante Cédula",
    "Entrante Responsabilidad", "Entrante Comuna", "Entrante SITUR",
    "Profesión", "Grado Instrucción", "Entrante Correo",
    "Rol Anterior", "Nuevo Rol", "Status"
]

# Tablas administrativas alineadas exactamente con los campos registrados
COLUMNAS_UTL_PNF = [
    "ID", "Fecha", "Status", "Tipo de Solicitud", "Estado Geográfico",
    "Solicitante", "Cédula Solicitante", "Responsabilidad Solicitante",
    "Motivo", "Detalle Motivo",
    "Saliente Nombre", "Saliente Apellido", "Saliente Cédula", "Saliente Responsabilidad",
    "Entrante Nombre", "Entrante Apellido", "Entrante Cédula", "Entrante Responsabilidad",
    "Profesión", "Grado Instrucción", "Entrante Correo",
    "Rol Anterior", "Nuevo Rol"
]

COLUMNAS_FORMADOR = [
    "ID", "Fecha", "Status", "Tipo de Solicitud", "Estado Geográfico",
    "Solicitante", "Cédula Solicitante", "Responsabilidad Solicitante",
    "Motivo", "Detalle Motivo",
    "Saliente Nombre", "Saliente Apellido", "Saliente Cédula", "Saliente Comuna", "Saliente SITUR",
    "Entrante Nombre", "Entrante Apellido", "Entrante Cédula", "Entrante Comuna", "Entrante SITUR",
    "Profesión", "Grado Instrucción", "Entrante Correo",
    "Rol Anterior", "Nuevo Rol"
]

COLUMNAS_CONSOLIDADO = [
    "ID", "Fecha", "Status", "Tipo Solicitante", "Tipo de Solicitud", "Estado Geográfico",
    "Solicitante", "Cédula Solicitante", "Responsabilidad Solicitante",
    "Motivo", "Detalle Motivo",
    "Saliente Nombre", "Saliente Apellido", "Saliente Cédula", "Saliente Responsabilidad",
    "Saliente Comuna", "Saliente SITUR",
    "Entrante Nombre", "Entrante Apellido", "Entrante Cédula", "Entrante Responsabilidad",
    "Entrante Comuna", "Entrante SITUR",
    "Profesión", "Grado Instrucción", "Entrante Correo",
    "Rol Anterior", "Nuevo Rol"
]

# --- CONEXIÓN A GOOGLE SHEETS ---
@st.cache_resource
def conectar_google_sheets():
    scopes = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive"
    ]
    credentials_dict = dict(st.secrets["gcp_service_account"])
    creds = Credentials.from_service_account_info(credentials_dict, scopes=scopes)
    client = gspread.authorize(creds)
    sheet = client.open("BD_Movimientos_Personal").sheet1
    return sheet

def reparar_o_inicializar_hoja(sheet):
    """Asegura que la fila 1 tenga exactamente los encabezados esperados."""
    fila_1 = sheet.row_values(1)
    if not fila_1 or fila_1 != COLUMNAS_ESPERADAS:
        sheet.update("A1", [COLUMNAS_ESPERADAS])

def cargar_datos():
    """Lee los registros mapeando por nombre de encabezado real para evitar desfasajes."""
    try:
        sheet = conectar_google_sheets()
        valores = sheet.get_all_values()
        if not valores:
            reparar_o_inicializar_hoja(sheet)
            return []

        encabezados_reales = [str(h).strip() for h in valores[0]]
        filas = valores[1:]

        if encabezados_reales != COLUMNAS_ESPERADAS:
            reparar_o_inicializar_hoja(sheet)

        if not filas:
            return []

        registros_normalizados = []
        for fila in filas:
            if not any(str(celda).strip() for celda in fila):
                continue

            fila_map = {}
            for idx, col_real in enumerate(encabezados_reales):
                if col_real:
                    valor = fila[idx] if idx < len(fila) else "N/A"
                    fila_map[col_real] = str(valor).strip() if str(valor).strip() != "" else "N/A"

            # Compatibilidad con esquemas anteriores si existieran columnas previas
            if "Responsabilidad Solicitante" not in fila_map or fila_map["Responsabilidad Solicitante"] == "N/A":
                if "Área de Trabajo" in fila_map and fila_map["Área de Trabajo"] != "N/A":
                    fila_map["Responsabilidad Solicitante"] = fila_map["Área de Trabajo"]

            registro_final = {}
            for col in COLUMNAS_ESPERADAS:
                val = fila_map.get(col, "Pendiente" if col == "Status" else "N/A")
                if col == "Status" and val in ["", "N/A", "None", None]:
                    val = "Pendiente"
                registro_final[col] = val

            registros_normalizados.append(registro_final)

        return registros_normalizados
    except Exception as e:
        st.error(f"Error al conectar con Google Sheets: {e}")
        return []

def guardar_nueva_solicitud(nueva_fila_dict):
    sheet = conectar_google_sheets()
    reparar_o_inicializar_hoja(sheet)
    fila_ordenada = [str(nueva_fila_dict.get(col, "N/A")) for col in COLUMNAS_ESPERADAS]
    sheet.append_row(fila_ordenada)

def actualizar_multiples_status_en_sheets(cambios_dict):
    """Actualiza en bloque todos los Status modificados según la fila real del ID."""
    sheet = conectar_google_sheets()
    valores = sheet.get_all_values()
    if len(valores) < 2:
        return

    encabezados_reales = [str(h).strip() for h in valores[0]]
    col_id_idx = encabezados_reales.index("ID") if "ID" in encabezados_reales else 0

    if "Status" in encabezados_reales:
        col_status_sheet = encabezados_reales.index("Status") + 1
    else:
        reparar_o_inicializar_hoja(sheet)
        col_status_sheet = COLUMNAS_ESPERADAS.index("Status") + 1

    mapa_filas_por_id = {}
    for num_fila, fila in enumerate(valores[1:], start=2):
        if col_id_idx < len(fila):
            id_val = str(fila[col_id_idx]).strip()
            if id_val:
                mapa_
