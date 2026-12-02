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
                mapa_filas_por_id[id_val] = num_fila

    for sol_id, nuevo_status in cambios_dict.items():
        fila_sheet = mapa_filas_por_id.get(str(sol_id).strip())
        if fila_sheet:
            sheet.update_cell(fila_sheet, col_status_sheet, nuevo_status)

def es_correo_valido(correo):
    patron = r"^[\w\.-]+@[\w\.-]+\.\w+$"
    return bool(re.match(patron, correo.strip()))

# --- CONFIGURACIÓN DE USUARIOS Y ROLES ---
USUARIOS = {
    "utl_user": {
        "password": "123",
        "nombre": "Usuario UTL",
        "cedula_precargada": 0,
        "responsabilidad_precargada": "Coordinador utl",
        "comuna_precargada": "N/A",
        "situr_precargado": "N/A",
        "rol": "solicitante",
        "subtipo": "UTL"
    },
    "pnf_user": {
        "password": "123",
        "nombre": "Usuario PNF",
        "cedula_precargada": 0,
        "responsabilidad_precargada": "Coordinador (a) UTL",
        "comuna_precargada": "N/A",
        "situr_precargado": "N/A",
        "rol": "solicitante",
        "subtipo": "PNF"
    },
    "formador_user": {
        "password": "123",
        "nombre": "Usuario Formador Comunal",
        "cedula_precargada": 0,
        "responsabilidad_precargada": "Coordinador (a) UTL",
        "comuna_precargada": "",
        "situr_precargado": "",
        "rol": "solicitante",
        "subtipo": "Formador"
    },
    "admin_utl": {
        "password": "admin",
        "nombre": "Administrador UTL",
        "rol": "responsable",
        "area_asignada": "UTL"
    },
    "admin_formador": {
        "password": "admin",
        "nombre": "Administrador Formador",
        "rol": "responsable",
        "area_asignada": "Formador"
    },
    "admin_pnf": {
        "password": "admin",
        "nombre": "Administrador PNF",
        "rol": "responsable",
        "area_asignada": "PNF"
    },
    "admin_general": {
        "password": "admin",
        "nombre": "Coordinación General (Consolidado)",
        "rol": "consolidado",
        "area_asignada": "Todas las Áreas"
    }
}

if "usuario_actual" not in st.session_state:
    st.session_state.usuario_actual = None

# --- RECORDATORIOS EN ALERTA ROJA SEGÚN PERFIL Y TIPO ---
def mostrar_recordatorio_alerta(subtipo, tipo_solicitud):
    if subtipo == "Formador":
        if tipo_solicitud == "Sustitución":
            st.error(
                "🚨 **RECORDATORIO OBLIGATORIO:** Enviar comunicación de solicitud de sustitución de "
                "Formador (a) Comunal, indicando los datos del Formador (a) Comunal: **Nombre, apellido, "
                "cédula, comuna, código SITUR y motivo de sustitución**, dirigida a la Vicerrectora de "
                "Formación e Investigación Comunal, **Eulalia Tabares**, con los anexos correspondientes:\n"
                "1. Acta de postulación\n"
                "2. Currículo\n"
                "3. Cédula\n"
                "4. Referencia bancaria\n"
                "5. Ref.\n\n"
                "📧 **Enviar solicitud al correo:** `bandradegancia2013@gmail.com`"
            )
        elif tipo_solicitud == "Desincorporación":
            st.error(
                "🚨 **RECORDATORIO OBLIGATORIO:** Enviar comunicación de solicitud de desincorporación de "
                "Formador (a) Comunal, indicando **Nombre, apellido, cédula, Comuna, Código SITUR y motivo**, "
                "dirigida a la Vicerrectora de Formación e Investigación Comunal, **Eulalia Tabares**.\n\n"
                "📧 **Enviar solicitud al correo:** `bandradegancia2013@gmail.com`"
            )
        elif tipo_solicitud == "Cambio de rol":
            st.error(
                "🚨 **RECORDATORIO OBLIGATORIO:** Enviar comunicación de solicitud de cambio de rol, indicando "
                "**nombre, apellido, cédula, rol anterior** (si el rol anterior era Formador (a) Comunal "
                "indicar **nombre de Comuna y código SITUR**) y **motivo**, dirigida a la Vicerrectora de "
                "Formación e Investigación Comunal, **Eulalia Tabares**.\n\n"
                "📧 **Enviar solicitud al correo:** `bandradegancia2013@gmail.com`"
            )
    else:
        documentos_base = (
            "1. Currículo\n"
            "2. Copia de cédula de identidad\n"
            "3. Copia de RIF\n"
            "4. Certificación bancaria\n"
            "5. Título de último grado aprobado\n"
            "6. Planilla de oferta de servicio\n"
        )
        if tipo_solicitud == "Sustitución":
            st.error(
                "🚨 **RECORDATORIO OBLIGATORIO:** Indicar documentación a enviar y enviar la comunicación de "
                "solicitud de sustitución, indicando el motivo: **cese, renuncia u otro (especificar)**, "
                "dirigida al Director del Despacho Rectoral, **Carlos José Guzmán**:\n"
                f"{documentos_base}"
                "7. Comunicación de solicitud de sustitución, indicando el motivo: cese, renuncia u otro "
                "(especificar), dirigida al Director del Despacho Rectoral, Carlos José Guzmán.\n\n"
                "📧 **Enviar documentación y anexos al correo:** `raquel.diaz.unacom@gmail.com`"
            )
        elif tipo_solicitud == "Incorporación":
            st.error(
                "🚨 **RECORDATORIO OBLIGATORIO:** Enviar la comunicación de solicitud de incorporación con los "
                "documentos correspondientes, dirigida al Director del Despacho Rectoral, **Carlos José Guzmán**:\n"
                f"{documentos_base}\n"
                "📧 **Enviar comunicación y anexos al correo:** `raquel.diaz.unacom@gmail.com`"
            )
        elif tipo_solicitud == "Desincorporación":
            st.error(
                "🚨 **RECORDATORIO OBLIGATORIO:** Enviar comunicación de solicitud de desincorporación, indicando "
                "los datos de la persona a desincorporar y el motivo, dirigida al Director del Despacho "
                "Rectoral, **Carlos José Guzmán**.\n\n"
                "📧 **Enviar comunicación y anexos al correo:** `raquel.diaz.unacom@gmail.com`"
            )
        elif tipo_solicitud == "Cambio de rol":
            st.error(
                "🚨 **RECORDATORIO OBLIGATORIO:** Enviar comunicación solicitando el cambio de rol, **destacando "
                "rol anterior y nuevo rol**, dirigida al Director del Despacho Rectoral, **Carlos José Guzmán**.\n\n"
                "📧 **Enviar comunicación y anexos al correo:** `raquel.diaz.unacom@gmail.com`"
            )

# --- FUNCIÓN AUXILIAR PARA CAMPOS DE SOLICITANTE (SIN CAMPO DE RESPONSABILIDAD) ---
def renderizar_datos_solicitante(datos_usuario, incluir_comuna_situr=False):
    st.markdown("#### Datos del Solicitante y Ubicación")
    responsabilidad_def = datos_usuario.get("responsabilidad_precargada", "Coordinador (a) UTL")
    cedula_def = int(datos_usuario.get("cedula_precargada", 0) or 0)

    c_g1, c_g2 = st.columns(2)
    with c_g1:
        estado_vzla = st.selectbox("Estado *", ESTADOS_VENEZUELA)
        nombre_solicitante = st.text_input("Nombre y Apellido del Solicitante *", value=datos_usuario["nombre"])
    with c_g2:
        cedula_solicitante = st.number_input(
            "Cédula del Solicitante (Solo números) *",
            min_value=0,
            value=cedula_def,
            step=1,
            format="%d"
        )
        if incluir_comuna_situr:
            nombre_comuna = st.text_input(
                "Nombre de Comuna *",
                value=datos_usuario.get("comuna_precargada", ""),
                placeholder="Indique el nombre de la comuna"
            )
            codigo_situr = st.text_input(
                "Código SITUR *",
                value=datos_usuario.get("situr_precargado", ""),
                placeholder="Ingrese el código SITUR"
            )
        else:
            nombre_comuna = "N/A"
            codigo_situr = "N/A"

    return estado_vzla, nombre_solicitante, cedula_solicitante, responsabilidad_def, nombre_comuna, codigo_situr

def validar_datos_solicitante(nombre_solicitante, cedula_solicitante, responsabilidad_sol, nombre_comuna, codigo_situr, incluir_comuna_situr=False):
    base_ok = bool(
        nombre_solicitante and nombre_solicitante.strip() and
        responsabilidad_sol and responsabilidad_sol.strip() and
        cedula_solicitante > 0
    )
    if not incluir_comuna_situr:
        return base_ok
    return base_ok and bool(
        nombre_comuna and nombre_comuna.strip() and nombre_comuna != "N/A" and
        codigo_situr and codigo_situr.strip() and codigo_situr != "N/A"
    )

# --- FUNCIÓN DE LOGIN ---
def pantalla_login():
    mostrar_logo_institucional()
    st.title("🔐 Control de Movimientos de Plantilla")
    st.markdown("Ingrese sus credenciales para acceder al módulo correspondiente a su perfil.")

    col1, col2, col3 = st.columns([1, 1.5, 1])
    with col2:
        with st.form("login_form"):
            usuario = st.text_input("Usuario").strip()
            clave = st.text_input("Contraseña", type="password").strip()
            btn_login = st.form_submit_button("Iniciar Sesión", use_container_width=True)

            if btn_login:
                if usuario in USUARIOS and USUARIOS[usuario]["password"] == clave:
                    st.session_state.usuario_actual = USUARIOS[usuario]
                    st.session_state.usuario_actual["username"] = usuario
                    st.rerun()
                else:
                    st.error("Usuario o contraseña incorrectos.")

# --- BANDEJA DE REPORTE PARA SOLICITANTES (SEGUIMIENTO DE ESTATUS) ---
def renderizar_bandeja_solicitante(datos_usuario):
    st.subheader("📌 Seguimiento de Mis Solicitudes y Estatus")
    st.caption("Consulte el estatus actual de las solicitudes enviadas desde su perfil.")

    col_b1, col_b2 = st.columns([4, 1])
    with col_b2:
        if st.button("🔄 Actualizar Estatus", key="btn_refresh_solicitante", use_container_width=True):
            st.rerun()

    registros = cargar_datos()
    if not registros:
        st.info("Aún no existen solicitudes registradas.")
        return

    df = pd.DataFrame(registros)
    subtipo = datos_usuario.get("subtipo", "UTL")
    nombre_user = datos_usuario.get("nombre", "")

    df_mis = df[
        (df["Tipo Solicitante"].astype(str).str.strip() == subtipo) |
        (df["Solicitante"].astype(str).str.strip() == nombre_user)
    ].copy()

    if df_mis.empty:
        st.info("No se encontraron solicitudes asociadas a su usuario todavía.")
        return

    col_f1, col_f2 = st.columns(2)
    with col_f1:
        filtro_st = st.selectbox("Filtrar por Estatus", ["Todos"] + STATUS_SOLICITUD, key="filtro_st_sol")
    with col_f2:
        filtro_tp = st.selectbox("Filtrar por Tipo de Solicitud", ["Todos"] + TIPOS_SOLICITUD, key="filtro_tp_sol")

    if filtro_st != "Todos":
        df_mis = df_mis[df_mis["Status"] == filtro_st]
    if filtro_tp != "Todos":
        df_mis = df_mis[df_mis["Tipo de Solicitud"] == filtro_tp]

    cols_reporte = [
        "ID", "Fecha", "Status", "Tipo de Solicitud", "Estado Geográfico",
        "Solicitante", "Responsabilidad Solicitante", "Motivo",
        "Saliente Nombre", "Saliente Apellido", "Saliente Cédula", "Saliente Responsabilidad",
        "Entrante Nombre", "Entrante Apellido", "Entrante Cédula", "Entrante Responsabilidad",
        "Rol Anterior", "Nuevo Rol"
    ]
    cols_disponibles = [c for c in cols_reporte if c in df_mis.columns]
    st.dataframe(df_mis[cols_disponibles], use_container_width=True, hide_index=True)

# --- VISTA 1: SOLICITANTE (FORMULARIO DINÁMICO + BANDEJA DE REPORTE) ---
def vista_solicitante(datos_usuario):
    mostrar_logo_institucional()
    subtipo = datos_usuario.get("subtipo", "UTL")
    etiqueta_perfil = obtener_etiqueta_perfil(datos_usuario)

    st.header("📝 Solicitud de Movimiento de Personal")
    st.info(f"Conectado como: **{datos_usuario['nombre']}** | Perfil: **{etiqueta_perfil}**")

    tab_form, tab_estatus = st.tabs(["📝 Registrar Solicitud", "📌 Mis Solicitudes y Estatus"])

    with tab_estatus:
        renderizar_bandeja_solicitante(datos_usuario)

    with tab_form:
        st.subheader("1. Seleccione el Tipo de Solicitud")
        tipo_solicitud = st.radio(
            "¿Qué movimiento de plantilla desea tramitar?",
            TIPOS_SOLICITUD,
            horizontal=True
        )

        st.markdown("---")

        # ==========================================
        # FORMULARIO 1: SUSTITUCIÓN
        # ==========================================
        if tipo_solicitud == "Sustitución":
            st.subheader("📋 Formulario de Sustitución")

            col_m1, col_m2 = st.columns([1, 2])
            with col_m1:
                motivo_sust = st.selectbox("Motivo de la sustitución *", MOTIVOS_SUSTITUCION)
            with col_m2:
                if motivo_sust in ["Cese", "Otro"]:
                    detalle_sust = st.text_input(
                        f"Especifique el detalle ({motivo_sust}) *",
                        placeholder="Indique el motivo detallado..."
                    )
                else:
                    detalle_sust = "N/A"
                    st.write("")
                    st.caption("Si selecciona 'Cese' u 'Otro', se habilitará un campo para detallar.")

            with st.form("form_sustitucion", clear_on_submit=True):
                estado_vzla, nombre_sol, cedula_sol, resp_sol, comuna_sol, situr_sol = renderizar_datos_solicitante(
                    datos_usuario, incluir_comuna_situr=False
                )

                st.markdown("---")
                st.markdown("#### 👤 Datos del Personal Saliente")
                c_sal1, c_sal2, c_sal3 = st.columns(3)
                with c_sal1:
                    sal_nombre = st.text_input("Nombre (Saliente) *")
                with c_sal2:
                    sal_apellido = st.text_input("Apellido (Saliente) *")
                with c_sal3:
                    sal_cedula = st.number_input("Cédula (Saliente) *", min_value=0, step=1, format="%d")

                if subtipo == "Formador":
                    c_sal_f1, c_sal_f2 = st.columns(2)
                    with c_sal_f1:
                        sal_comuna = st.text_input("Nombre de Comuna (Saliente) *")
                    with c_sal_f2:
                        sal_situr = st.text_input("Código SITUR (Saliente) *")
                    sal_resp = "Formador (a) Comunal"
                elif subtipo == "UTL":
                    sal_resp = st.selectbox("Responsabilidad (Saliente) *", RESPONSABILIDADES_UTL)
                    sal_comuna = "N/A"
                    sal_situr = "N/A"
                else:
                    sal_resp = st.selectbox("Responsabilidad (Saliente) *", RESPONSABILIDADES_LISTA)
                    sal_comuna = "N/A"
                    sal_situr = "N/A"

                st.markdown("---")
                st.markdown("#### 🆕 Datos del Personal Entrante")
                c_ent1, c_ent2, c_ent3 = st.columns(3)
                with c_ent1:
                    ent_nombre = st.text_input("Nombre (Entrante) *")
                    ent_profesion = st.text_input("Profesión *")
                with c_ent2:
                    ent_apellido = st.text_input("Apellido (Entrante) *")
                    ent_grado = st.selectbox("Grado de Instrucción *", GRADOS_INSTRUCCION)
                with c_ent3:
                    ent_cedula = st.number_input("Cédula (Entrante) *", min_value=0, step=1, format="%d")
                    ent_correo = st.text_input("Correo Electrónico *", placeholder="ejemplo@correo.com")

                if subtipo == "Formador":
                    c_ent_f1, c_ent_f2 = st.columns(2)
                    with c_ent_f1:
                        ent_comuna = st.text_input("Nombre de Comuna (Entrante) *")
                    with c_ent_f2:
                        ent_situr = st.text_input("Código SITUR (Entrante) *")
                    ent_resp = "Formador (a) Comunal"
                elif subtipo == "UTL":
                    ent_resp = st.selectbox("Responsabilidad (Entrante) *", RESPONSABILIDADES_UTL)
                    ent_comuna = "N/A"
                    ent_situr = "N/A"
                else:
                    ent_resp = st.selectbox("Responsabilidad (Entrante) *", RESPONSABILIDADES_LISTA)
                    ent_comuna = "N/A"
                    ent_situr = "N/A"

                mostrar_recordatorio_alerta(subtipo, "Sustitución")

                submitted = st.form_submit_button("Enviar Solicitud de Sustitución", use_container_width=True)

                if submitted:
                    sol_ok = validar_datos_solicitante(nombre_sol, cedula_sol, resp_sol, comuna_sol, situr_sol, incluir_comuna_situr=False)
                    comunal_ok = True
                    if subtipo == "Formador":
                        comunal_ok = all([
                            sal_comuna.strip(), sal_situr.strip(),
                            ent_comuna.strip(), ent_situr.strip()
                        ])

                    cedulas_validas = (cedula_sol > 0) and (sal_cedula > 0) and (ent_cedula > 0)
                    faltan_datos = not all([
                        sol_ok, comunal_ok,
                        sal_nombre.strip(), sal_apellido.strip(),
                        ent_nombre.strip(), ent_apellido.strip(), ent_profesion.strip(), ent_correo.strip()
                    ])

                    if motivo_sust in ["Cese", "Otro"] and not detalle_sust.strip():
                        st.error(f"⚠️ Debe especificar el detalle para '{motivo_sust}' antes de enviar la solicitud.")
                    elif faltan_datos:
                        st.error("⚠️ Por favor complete todos los campos obligatorios marcados con (*).")
                    elif not cedulas_validas:
                        st.error("⚠️ Todas las cédulas deben ser mayores a 0.")
                    elif not es_correo_valido(ent_correo):
                        st.error("⚠️ Ingrese un correo electrónico válido (ejemplo@dominio.com).")
                    else:
                        with st.spinner("Registrando sustitución en Google Sheets..."):
                            registros_actuales = cargar_datos()
                            nuevo_id = max([int(r["ID"]) for r in registros_actuales if str(r.get("ID", "")).isdigit()], default=0) + 1

                            nueva_solicitud = {
                                "ID": nuevo_id,
                                "Fecha": datetime.now().strftime("%Y-%m-%d %H:%M"),
                                "Solicitante": nombre_sol.strip(),
                                "Cédula Solicitante": int(cedula_sol),
                                "Tipo Solicitante": subtipo,
                                "Responsabilidad Solicitante": resp_sol.strip(),
                                "Área de Trabajo": resp_sol.strip(),
                                "Nombre de Comuna": sal_comuna.strip() if subtipo == "Formador" else "N/A",
                                "Código SITUR": sal_situr.strip() if subtipo == "Formador" else "N/A",
                                "Tipo de Solicitud": "Sustitución",
                                "Estado Geográfico": estado_vzla,
                                "Saliente Nombre": sal_nombre.strip(),
                                "Saliente Apellido": sal_apellido.strip(),
                                "Saliente Cédula": int(sal_cedula),
                                "Saliente Responsabilidad": sal_resp,
                                "Saliente Comuna": sal_comuna.strip() if subtipo == "Formador" else "N/A",
                                "Saliente SITUR": sal_situr.strip() if subtipo == "Formador" else "N/A",
                                "Motivo": motivo_sust,
                                "Detalle Motivo": detalle_sust.strip() if motivo_sust in ["Cese", "Otro"] else "N/A",
                                "Entrante Nombre": ent_nombre.strip(),
                                "Entrante Apellido": ent_apellido.strip(),
                                "Entrante Cédula": int(ent_cedula),
                                "Entrante Responsabilidad": ent_resp,
                                "Entrante Comuna": ent_comuna.strip() if subtipo == "Formador" else "N/A",
                                "Entrante SITUR": ent_situr.strip() if subtipo == "Formador" else "N/A",
                                "Profesión": ent_profesion.strip(),
                                "Grado Instrucción": ent_grado,
                                "Entrante Correo": ent_correo.strip(),
                                "Rol Anterior": "N/A",
                                "Nuevo Rol": "N/A",
                                "Status": "Pendiente"
                            }
                            guardar_nueva_solicitud(nueva_solicitud)
                        st.success(f"✅ ¡Solicitud de Sustitución #{nuevo_id} registrada exitosamente!")

        # ==========================================
        # FORMULARIO 2: INCORPORACIÓN
        # ==========================================
        elif tipo_solicitud == "Incorporación":
            st.subheader("📋 Formulario de Incorporación")

            if subtipo == "Formador":
                st.warning("ℹ️ Para **Formadores (as) Comunales**, el formulario de Incorporación **no aplica**.")
                mostrar_recordatorio_alerta(subtipo, "Incorporación")
            else:
                with st.form("form_incorporacion", clear_on_submit=True):
                    estado_vzla, nombre_sol, cedula_sol, resp_sol, comuna_sol, situr_sol = renderizar_datos_solicitante(
                        datos_usuario, incluir_comuna_situr=False
                    )

                    st.markdown("---")
                    st.markdown("#### 👤 Datos del Personal")
                    cp1, cp2 = st.columns(2)
                    with cp1:
                        p_nombre = st.text_input("Nombre *")
                        p_cedula = st.number_input("Cédula (Solo números) *", min_value=0, step=1, format="%d")
                        p_grado = st.selectbox("Grado de Instrucción *", GRADOS_INSTRUCCION)
                    with cp2:
                        p_apellido = st.text_input("Apellido *")
                        p_profesion = st.text_input("Profesión *")
                        p_resp = st.selectbox("Responsabilidad *", RESPONSABILIDADES_LISTA)

                    mostrar_recordatorio_alerta(subtipo, "Incorporación")

                    submitted_inc = st.form_submit_button("Enviar Solicitud de Incorporación", use_container_width=True)
                    if submitted_inc:
                        sol_ok = validar_datos_solicitante(nombre_sol, cedula_sol, resp_sol, comuna_sol, situr_sol, incluir_comuna_situr=False)
                        if not all([sol_ok, p_nombre.strip(), p_apellido.strip(), p_profesion.strip()]):
                            st.error("⚠️ Complete todos los campos obligatorios marcados con (*).")
                        elif cedula_sol <= 0 or p_cedula <= 0:
                            st.error("⚠️ Las cédulas deben ser mayores a 0.")
                        else:
                            with st.spinner("Registrando incorporación en Google Sheets..."):
                                registros_actuales = cargar_datos()
                                nuevo_id = max([int(r["ID"]) for r in registros_actuales if str(r.get("ID", "")).isdigit()], default=0) + 1

                                nueva_solicitud = {
                                    "ID": nuevo_id,
                                    "Fecha": datetime.now().strftime("%Y-%m-%d %H:%M"),
                                    "Solicitante": nombre_sol.strip(),
                                    "Cédula Solicitante": int(cedula_sol),
                                    "Tipo Solicitante": subtipo,
                                    "Responsabilidad Solicitante": resp_sol.strip(),
                                    "Área de Trabajo": resp_sol.strip(),
                                    "Nombre de Comuna": "N/A",
                                    "Código SITUR": "N/A",
                                    "Tipo de Solicitud": "Incorporación",
                                    "Estado Geográfico": estado_vzla,
                                    "Saliente Nombre": "N/A",
                                    "Saliente Apellido": "N/A",
                                    "Saliente Cédula": "N/A",
                                    "Saliente Responsabilidad": "N/A",
                                    "Saliente Comuna": "N/A",
                                    "Saliente SITUR": "N/A",
                                    "Motivo": "Incorporación",
                                    "Detalle Motivo": "N/A",
                                    "Entrante Nombre": p_nombre.strip(),
                                    "Entrante Apellido": p_apellido.strip(),
                                    "Entrante Cédula": int(p_cedula),
                                    "Entrante Responsabilidad": p_resp,
                                    "Entrante Comuna": "N/A",
                                    "Entrante SITUR": "N/A",
                                    "Profesión": p_profesion.strip(),
                                    "Grado Instrucción": p_grado,
                                    "Entrante Correo": "N/A",
                                    "Rol Anterior": "N/A",
                                    "Nuevo Rol": "N/A",
                                    "Status": "Pendiente"
                                }
                                guardar_nueva_solicitud(nueva_solicitud)
                            st.success(f"✅ ¡Solicitud de Incorporación #{nuevo_id} enviada exitosamente!")

        # ==========================================
        # FORMULARIO 3: DESINCORPORACIÓN
        # ==========================================
        elif tipo_solicitud == "Desincorporación":
            st.subheader("📋 Formulario de Desincorporación")

            col_d1, col_d2 = st.columns([1, 2])
            with col_d1:
                motivo_desinc = st.selectbox("Motivo de desincorporación *", MOTIVOS_DESINCORPORACION)
            with col_d2:
                if motivo_desinc in ["Cese", "Otro"]:
                    detalle_desinc = st.text_input(f"Especifique el motivo ({motivo_desinc}) *", placeholder="Escriba el detalle aquí...")
                else:
                    detalle_desinc = "N/A"
                    st.write("")
                    st.caption("Si selecciona 'Cese' u 'Otro', se habilitará un campo para detallar.")

            with st.form("form_desincorporacion", clear_on_submit=True):
                estado_vzla, nombre_sol, cedula_sol, resp_sol, comuna_sol, situr_sol = renderizar_datos_solicitante(
                    datos_usuario, incluir_comuna_situr=False
                )

                st.markdown("---")
                st.markdown("#### 👤 Datos del Personal")
                cp1, cp2 = st.columns(2)
                with cp1:
                    p_nombre = st.text_input("Nombre *")
                    p_cedula = st.number_input("Cédula (Solo números) *", min_value=0, step=1, format="%d")
                    p_grado = st.selectbox("Grado de Instrucción *", GRADOS_INSTRUCCION)
                with cp2:
                    p_apellido = st.text_input("Apellido *")
                    p_profesion = st.text_input("Profesión *")
                    if subtipo == "Formador":
                        p_resp = "Formador (a) Comunal"
                    else:
                        p_resp = st.selectbox("Responsabilidad *", RESPONSABILIDADES_LISTA)

                if subtipo == "Formador":
                    cf1, cf2 = st.columns(2)
                    with cf1:
                        p_comuna = st.text_input("Comuna *")
                    with cf2:
                        p_situr = st.text_input("Código SITUR *")
                else:
                    p_comuna = "N/A"
                    p_situr = "N/A"

                mostrar_recordatorio_alerta(subtipo, "Desincorporación")

                submitted_des = st.form_submit_button("Enviar Solicitud de Desincorporación", use_container_width=True)
                if submitted_des:
                    sol_ok = validar_datos_solicitante(nombre_sol, cedula_sol, resp_sol, comuna_sol, situr_sol, incluir_comuna_situr=False)
                    comunal_ok = True if subtipo != "Formador" else bool(p_comuna.strip() and p_situr.strip())

                    if motivo_desinc in ["Cese", "Otro"] and not detalle_desinc.strip():
                        st.error(f"⚠️ Debe especificar el detalle para el motivo '{motivo_desinc}'.")
                    elif not all([sol_ok, comunal_ok, p_nombre.strip(), p_apellido.strip(), p_profesion.strip()]):
                        st.error("⚠️ Complete todos los campos obligatorios marcados con (*).")
                    elif cedula_sol <= 0 or p_cedula <= 0:
                        st.error("⚠️ Las cédulas deben ser mayores a 0.")
                    else:
                        with st.spinner("Registrando desincorporación en Google Sheets..."):
                            registros_actuales = cargar_datos()
                            nuevo_id = max([int(r["ID"]) for r in registros_actuales if str(r.get("ID", "")).isdigit()], default=0) + 1

                            nueva_solicitud = {
                                "ID": nuevo_id,
                                "Fecha": datetime.now().strftime("%Y-%m-%d %H:%M"),
                                "Solicitante": nombre_sol.strip(),
                                "Cédula Solicitante": int(cedula_sol),
                                "Tipo Solicitante": subtipo,
                                "Responsabilidad Solicitante": resp_sol.strip(),
                                "Área de Trabajo": resp_sol.strip(),
                                "Nombre de Comuna": p_comuna.strip() if subtipo == "Formador" else "N/A",
                                "Código SITUR": p_situr.strip() if subtipo == "Formador" else "N/A",
                                "Tipo de Solicitud": "Desincorporación",
                                "Estado Geográfico": estado_vzla,
                                "Saliente Nombre": p_nombre.strip(),
                                "Saliente Apellido": p_apellido.strip(),
                                "Saliente Cédula": int(p_cedula),
                                "Saliente Responsabilidad": p_resp,
                                "Saliente Comuna": p_comuna.strip() if subtipo == "Formador" else "N/A",
                                "Saliente SITUR": p_situr.strip() if subtipo == "Formador" else "N/A",
                                "Motivo": motivo_desinc,
                                "Detalle Motivo": detalle_desinc.strip() if motivo_desinc in ["Cese", "Otro"] else "N/A",
                                "Entrante Nombre": "N/A",
                                "Entrante Apellido": "N/A",
                                "Entrante Cédula": "N/A",
                                "Entrante Responsabilidad": "N/A",
                                "Entrante Comuna": "N/A",
                                "Entrante SITUR": "N/A",
                                "Profesión": p_profesion.strip(),
                                "Grado Instrucción": p_grado,
                                "Entrante Correo": "N/A",
                                "Rol Anterior": "N/A",
                                "Nuevo Rol": "N/A",
                                "Status": "Pendiente"
                            }
                            guardar_nueva_solicitud(nueva_solicitud)
                        st.success(f"✅ ¡Solicitud de Desincorporación #{nuevo_id} enviada exitosamente!")

        # ==========================================
        # FORMULARIO 4: CAMBIO DE ROL
        # ==========================================
        elif tipo_solicitud == "Cambio de rol":
            st.subheader("📋 Formulario de Cambio de Rol")
            with st.form("form_cambio_rol", clear_on_submit=True):
                estado_vzla, nombre_sol, cedula_sol, resp_sol, comuna_sol, situr_sol = renderizar_datos_solicitante(
                    datos_usuario, incluir_comuna_situr=False
                )

                st.markdown("---")
                st.markdown("#### 👤 Datos del Personal")
                cp1, cp2 = st.columns(2)
                with cp1:
                    p_nombre = st.text_input("Nombre *")
                    p_cedula = st.number_input("Cédula (Solo números) *", min_value=0, step=1, format="%d")
                    if subtipo == "Formador":
                        rol_anterior = st.selectbox("Rol anterior *", ROLES_ANTERIOR_COMUNAL)
                    else:
                        rol_anterior = st.selectbox("Rol anterior *", ROLES_CAMBIO)
                with cp2:
                    p_apellido = st.text_input("Apellido *")
                    p_profesion = st.text_input("Profesión *")
                    if subtipo == "Formador":
                        p_resp = "Formador (a) Comunal"
                    else:
                        p_resp = st.selectbox("Responsabilidad *", RESPONSABILIDADES_LISTA)

                if subtipo == "Formador":
                    cf1, cf2 = st.columns(2)
                    with cf1:
                        p_comuna = st.text_input("Comuna *", placeholder="Indique si el rol anterior era Formador (a) Comunal")
                    with cf2:
                        p_situr = st.text_input("Código SITUR *", placeholder="Indique si el rol anterior era Formador (a) Comunal")
                else:
                    p_comuna = "N/A"
                    p_situr = "N/A"

                nuevo_rol = st.selectbox("Nuevo Rol Asignado *", ROLES_CAMBIO)

                mostrar_recordatorio_alerta(subtipo, "Cambio de rol")

                submitted_rol = st.form_submit_button("Enviar Solicitud de Cambio de Rol", use_container_width=True)
                if submitted_rol:
                    sol_ok = validar_datos_solicitante(nombre_sol, cedula_sol, resp_sol, comuna_sol, situr_sol, incluir_comuna_situr=False)
                    comunal_ok = True if subtipo != "Formador" else bool(p_comuna.strip() and p_situr.strip())

                    if not all([sol_ok, comunal_ok, p_nombre.strip(), p_apellido.strip(), p_profesion.strip()]):
                        st.error("⚠️ Complete todos los campos obligatorios marcados con (*).")
                    elif cedula_sol <= 0 or p_cedula <= 0:
                        st.error("⚠️ Las cédulas deben ser mayores a 0.")
                    else:
                        with st.spinner("Registrando cambio de rol en Google Sheets..."):
                            registros_actuales = cargar_datos()
                            nuevo_id = max([int(r["ID"]) for r in registros_actuales if str(r.get("ID", "")).isdigit()], default=0) + 1

                            nueva_solicitud = {
                                "ID": nuevo_id,
                                "Fecha": datetime.now().strftime("%Y-%m-%d %H:%M"),
                                "Solicitante": nombre_sol.strip(),
                                "Cédula Solicitante": int(cedula_sol),
                                "Tipo Solicitante": subtipo,
                                "Responsabilidad Solicitante": resp_sol.strip(),
                                "Área de Trabajo": resp_sol.strip(),
                                "Nombre de Comuna": p_comuna.strip() if subtipo == "Formador" else "N/A",
                                "Código SITUR": p_situr.strip() if subtipo == "Formador" else "N/A",
                                "Tipo de Solicitud": "Cambio de rol",
                                "Estado Geográfico": estado_vzla,
                                "Saliente Nombre": p_nombre.strip(),
                                "Saliente Apellido": p_apellido.strip(),
                                "Saliente Cédula": int(p_cedula),
                                "Saliente Responsabilidad": p_resp,
                                "Saliente Comuna": p_comuna.strip() if subtipo == "Formador" else "N/A",
                                "Saliente SITUR": p_situr.strip() if subtipo == "Formador" else "N/A",
                                "Motivo": "Cambio de rol",
                                "Detalle Motivo": "N/A",
                                "Entrante Nombre": "N/A",
                                "Entrante Apellido": "N/A",
                                "Entrante Cédula": "N/A",
                                "Entrante Responsabilidad": "N/A",
                                "Entrante Comuna": "N/A",
                                "Entrante SITUR": "N/A",
                                "Profesión": p_profesion.strip(),
                                "Grado Instrucción": "N/A",
                                "Entrante Correo": "N/A",
                                "Rol Anterior": rol_anterior,
                                "Nuevo Rol": nuevo_rol,
                                "Status": "Pendiente"
                            }
                            guardar_nueva_solicitud(nueva_solicitud)
                        st.success(f"✅ ¡Solicitud de Cambio de Rol #{nuevo_id} enviada exitosamente!")

# --- FUNCIÓN COMPARTIDA PARA TABLA INTERACTIVA CON st.data_editor (SOLO STATUS EDITABLE) ---
def renderizar_tabla_gestionable(df_vista, columnas_visibles, key_editor):
    st.caption("💡 **Tip:** Haga clic en la columna **Status** de cualquier fila para cambiar su valor directamente, luego presione **💾 Guardar Cambios de Status**.")

    cols_existentes = [c for c in columnas_visibles if c in df_vista.columns]
    df_mostrar = df_vista[cols_existentes].copy().reset_index(drop=True)

    df_mostrar["Status"] = df_mostrar["Status"].apply(
        lambda x: x if x in STATUS_SOLICITUD else "Pendiente"
    )

    columnas_bloqueadas = [col for col in cols_existentes if col != "Status"]

    df_editado = st.data_editor(
        df_mostrar,
        use_container_width=True,
        hide_index=True,
        disabled=columnas_bloqueadas,
        column_config={
            "Status": st.column_config.SelectboxColumn(
                "Status (Editable)",
                help="Seleccione el nuevo status de la solicitud",
                width="medium",
                options=STATUS_SOLICITUD,
                required=True,
            ),
            "ID": st.column_config.TextColumn("ID", width="small"),
        },
        key=key_editor
    )

    cambios = {}
    for idx in range(len(df_mostrar)):
        status_original = df_mostrar.iloc[idx]["Status"]
        status_nuevo = df_editado.iloc[idx]["Status"]
        sol_id = df_mostrar.iloc[idx]["ID"]
        if status_original != status_nuevo:
            cambios[sol_id] = status_nuevo

    col_btn1, col_btn2 = st.columns([1.2, 3])
    with col_btn1:
        if st.button("💾 Guardar Cambios de Status", key=f"btn_{key_editor}", use_container_width=True, type="primary"):
            if cambios:
                with st.spinner("Guardando cambios en Google Sheets..."):
                    actualizar_multiples_status_en_sheets(cambios)
                st.success(f"✅ Se actualizaron {len(cambios)} solicitud(es) correctamente.")
                st.rerun()
            else:
                st.info("No se detectaron cambios nuevos en la columna Status.")

# --- VISTA 2: RESPONSABLE DE ÁREA ---
def vista_responsable(datos_usuario):
    mostrar_logo_institucional()
    area_resp = datos_usuario["area_asignada"]

    col_top1, col_top2 = st.columns([4, 1])
    with col_top1:
        st.header(f"📊 Panel de Control: Área {area_resp}")
        st.caption(f"Mostrando exclusivamente solicitudes emitidas por el perfil **{area_resp}**.")
    with col_top2:
        st.write("")
        if st.button("🔄 Actualizar Datos", use_container_width=True):
            st.rerun()

    registros = cargar_datos()
    if not registros:
        st.info("Aún no existen solicitudes registradas en la hoja de Google Sheets.")
        return

    df_total = pd.DataFrame(registros)
    df_area = df_total[df_total["Tipo Solicitante"].astype(str).str.strip() == area_resp].copy()

    if df_area.empty:
        st.warning(f"No hay solicitudes registradas para el área **{area_resp}** en este momento.")
        return

    columnas_area = COLUMNAS_FORMADOR if area_resp == "Formador" else COLUMNAS_UTL_PNF

    tab_bandeja, tab_graficas = st.tabs(["📥 Bandeja de Solicitudes y Gestión", "📈 Estadísticas y Gráficas"])

    with tab_bandeja:
        st.subheader("Filtros de Búsqueda")
        col_f1, col_f2, col_f3, col_f4 = st.columns(4)

        with col_f1:
            filtro_cedula = st.text_input("Buscar por Cédula", placeholder="Ej. 12345678").strip()
        with col_f2:
            filtro_estado_geo = st.selectbox("Estado Geográfico", ["Todos"] + ESTADOS_VENEZUELA)
        with col_f3:
            filtro_tipo = st.selectbox("Tipo de Solicitud", ["Todos"] + TIPOS_SOLICITUD)
        with col_f4:
            filtro_status = st.selectbox("Status del Trámite", ["Todos"] + STATUS_SOLICITUD)

        df_filtrado = df_area.copy()

        if filtro_cedula:
            cond_sol = df_filtrado["Cédula Solicitante"].astype(str).str.contains(filtro_cedula, case=False, na=False)
            cond_sal = df_filtrado["Saliente Cédula"].astype(str).str.contains(filtro_cedula, case=False, na=False)
            cond_ent = df_filtrado["Entrante Cédula"].astype(str).str.contains(filtro_cedula, case=False, na=False)
            df_filtrado = df_filtrado[cond_sol | cond_sal | cond_ent]

        if filtro_estado_geo != "Todos":
            df_filtrado = df_filtrado[df_filtrado["Estado Geográfico"] == filtro_estado_geo]

        if filtro_tipo != "Todos":
            df_filtrado = df_filtrado[df_filtrado["Tipo de Solicitud"] == filtro_tipo]

        if filtro_status != "Todos":
            df_filtrado = df_filtrado[df_filtrado["Status"] == filtro_status]

        if not df_filtrado.empty:
            renderizar_tabla_gestionable(df_filtrado, columnas_area, key_editor=f"editor_{area_resp}")
        else:
            st.info("No hay registros que coincidan con los filtros aplicados.")

    with tab_graficas:
        st.subheader(f"Indicadores de Gestión — Área {area_resp}")

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Total Solicitudes", len(df_area))
        m2.metric("Pendientes", len(df_area[df_area["Status"] == "Pendiente"]))
        m3.metric("En Revisión", len(df_area[df_area["Status"] == "En Revisión"]))
        m4.metric("Aprobadas", len(df_area[df_area["Status"] == "Aprobado"]))

        st.markdown("---")
        g_col1, g_col2 = st.columns(2)

        with g_col1:
            conteo_tipo = df_area["Tipo de Solicitud"].value_counts().reset_index()
            conteo_tipo.columns = ["Tipo de Solicitud", "Cantidad"]

            fig_tipo = px.bar(
                conteo_tipo,
                x="Tipo de Solicitud",
                y="Cantidad",
                color="Tipo de Solicitud",
                title=f"Tipos de Solicitud ({area_resp})",
                text_auto=True
            )
            fig_tipo.update_layout(showlegend=False)
            st.plotly_chart(fig_tipo, use_container_width=True)

        with g_col2:
            conteo_status = df_area["Status"].value_counts().reset_index()
            conteo_status.columns = ["Status", "Cantidad"]

            fig_status = px.pie(
                conteo_status,
                names="Status",
                values="Cantidad",
                hole=0.4,
                title=f"Distribución por Status ({area_resp})",
                color="Status",
                color_discrete_map={
                    "Pendiente": "#FFA500",
                    "En Revisión": "#3498DB",
                    "Aprobado": "#2ECC71",
                    "Rechazado": "#E74C3C"
                }
            )
            st.plotly_chart(fig_status, use_container_width=True)

# --- VISTA 3: CONSOLIDADO GENERAL ---
def vista_consolidada(datos_usuario):
    mostrar_logo_institucional()
    col_top1, col_top2 = st.columns([4, 1])
    with col_top1:
        st.header("🌐 Tablero Consolidado General de Movimientos")
        st.caption("Vista global de solicitudes emitidas por **UTL**, **Formador** y **PNF**.")
    with col_top2:
        st.write("")
        if st.button("🔄 Actualizar Datos", use_container_width=True):
            st.rerun()

    registros = cargar_datos()
    if not registros:
        st.info("Aún no existen solicitudes registradas en la hoja de Google Sheets.")
        return

    df_total = pd.DataFrame(registros)

    tab_bandeja, tab_graficas = st.tabs(["📥 Bandeja Consolidada", "📈 Gráficas e Indicadores Globales"])

    with tab_bandeja:
        st.subheader("Filtros de Búsqueda")
        col_f1, col_f2, col_f3, col_f4 = st.columns(4)

        with col_f1:
            filtro_ced_solicitante = st.text_input("Buscar por Cédula (Solicitante o Afectado)", placeholder="Ej. 12345678").strip()
        with col_f2:
            filtro_estado_geo = st.selectbox("Estado (Geográfico)", ["Todos"] + ESTADOS_VENEZUELA)
        with col_f3:
            filtro_tipo = st.selectbox("Tipo de Solicitud", ["Todos"] + TIPOS_SOLICITUD)
        with col_f4:
            filtro_status = st.selectbox("Status del Trámite", ["Todos"] + STATUS_SOLICITUD)

        df_filtrado = df_total.copy()

        if filtro_ced_solicitante:
            cond_sol = df_filtrado["Cédula Solicitante"].astype(str).str.contains(filtro_ced_solicitante, case=False, na=False)
            cond_sal = df_filtrado["Saliente Cédula"].astype(str).str.contains(filtro_ced_solicitante, case=False, na=False)
            cond_ent = df_filtrado["Entrante Cédula"].astype(str).str.contains(filtro_ced_solicitante, case=False, na=False)
            df_filtrado = df_filtrado[cond_sol | cond_sal | cond_ent]

        if filtro_estado_geo != "Todos":
            df_filtrado = df_filtrado[df_filtrado["Estado Geográfico"] == filtro_estado_geo]

        if filtro_tipo != "Todos":
            df_filtrado = df_filtrado[df_filtrado["Tipo de Solicitud"] == filtro_tipo]

        if filtro_status != "Todos":
            df_filtrado = df_filtrado[df_filtrado["Status"] == filtro_status]

        if not df_filtrado.empty:
            renderizar_tabla_gestionable(df_filtrado, COLUMNAS_CONSOLIDADO, key_editor="editor_consolidado")
        else:
            st.info("No hay registros que coincidan con los filtros aplicados.")

    with tab_graficas:
        st.subheader("Resumen Ejecutivo Global")

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Total General", len(df_total))
        m2.metric("Solicitudes UTL", len(df_total[df_total["Tipo Solicitante"] == "UTL"]))
        m3.metric("Solicitudes Formador", len(df_total[df_total["Tipo Solicitante"] == "Formador"]))
        m4.metric("Solicitudes PNF", len(df_total[df_total["Tipo Solicitante"] == "PNF"]))

        st.markdown("---")

        g1_col1, g1_col2 = st.columns(2)

        with g1_col1:
            conteo_tipo = df_total["Tipo de Solicitud"].value_counts().reset_index()
            conteo_tipo.columns = ["Tipo de Solicitud", "Cantidad"]

            fig_tipo = px.bar(
                conteo_tipo,
                x="Tipo de Solicitud",
                y="Cantidad",
                color="Tipo de Solicitud",
                title="Cantidad por Tipo de Solicitud",
                text_auto=True
            )
            fig_tipo.update_layout(showlegend=False)
            st.plotly_chart(fig_tipo, use_container_width=True)

        with g1_col2:
            conteo_area_raw = df_total["Tipo Solicitante"].value_counts().to_dict()
            datos_areas = [
                {"Área / Perfil": area, "Cantidad": conteo_area_raw.get(area, 0)}
                for area in ["UTL", "Formador", "PNF"]
            ]
            df_areas_chart = pd.DataFrame(datos_areas)

            fig_areas = px.bar(
                df_areas_chart,
                x="Área / Perfil",
                y="Cantidad",
                color="Área / Perfil",
                title="Solicitudes por Área (UTL, Formador, PNF)",
                text_auto=True,
                color_discrete_map={
                    "UTL": "#2E86C1",
                    "Formador": "#28B463",
                    "PNF": "#D4AC0D"
                }
            )
            fig_areas.update_layout(showlegend=False)
            st.plotly_chart(fig_areas, use_container_width=True)

        st.markdown("---")

        g2_col1, g2_col2 = st.columns(2)

        with g2_col1:
            conteo_geo = df_total["Estado Geográfico"].value_counts().reset_index()
            conteo_geo.columns = ["Estado", "Cantidad"]
            conteo_geo = conteo_geo.sort_values(by="Cantidad", ascending=True)

            fig_geo = px.bar(
                conteo_geo,
                x="Cantidad",
                y="Estado",
                orientation="h",
                title="Solicitudes por Estado (Geográfico)",
                text_auto=True,
                color="Cantidad",
                color_continuous_scale="Blues"
            )
            fig_geo.update_layout(showlegend=False, coloraxis_showscale=False)
            st.plotly_chart(fig_geo, use_container_width=True)

        with g2_col2:
            conteo_status = df_total["Status"].value_counts().reset_index()
            conteo_status.columns = ["Status", "Cantidad"]

            fig_status = px.pie(
                conteo_status,
                names="Status",
                values="Cantidad",
                hole=0.4,
                title="Distribución por Status del Trámite",
                color="Status",
                color_discrete_map={
                    "Pendiente": "#FFA500",
                    "En Revisión": "#3498DB",
                    "Aprobado": "#2ECC71",
                    "Rechazado": "#E74C3C"
                }
            )
            st.plotly_chart(fig_status, use_container_width=True)

# --- CONTROLADOR PRINCIPAL ---
if st.session_state.usuario_actual is None:
    pantalla_login()
else:
    user = st.session_state.usuario_actual

    with st.sidebar:
        st.markdown(f"### 👤 {user['nombre']}")
        st.caption(f"Rol: **{user['rol'].upper()}**")
        if user["rol"] in ["responsable", "consolidado"]:
            st.caption(f"Alcance: **{user['area_asignada']}**")
        else:
            st.caption(f"Perfil: **{obtener_etiqueta_perfil(user)}**")

        st.markdown("---")
        if st.button("🚪 Cerrar Sesión", use_container_width=True):
            st.session_state.usuario_actual = None
            st.rerun()

    if user["rol"] == "solicitante":
        vista_solicitante(user)
    elif user["rol"] == "responsable":
        vista_responsable(user)
    elif user["rol"] == "consolidado":
        vista_consolidada(user)
