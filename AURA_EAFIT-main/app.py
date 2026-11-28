"""AURA. Mesa de despacho y simulación de los casos ficticios de EstudIA."""

import base64
import inspect
import math
from pathlib import Path
import re
import unicodedata
from uuid import uuid4
import pandas as pd
import streamlit as st
from streamlit.components.v1 import declare_component

from aura import motor
from aura.config import MANCHESTER, MODELOS, NOMBRE_CLASE, OBJETIVO_MIN, POLITICA_CRITERIOS, RAIZ, ROL_TEXTO
from aura.datos import Mundo, historial_asignaciones, cargar_servicios
from aura.direcciones import UbicadorDirecciones, nomenclatura
from aura.mapa_openfreemap import ESTADOS, MAPA_WEB, instantanea
from aura.indicadores import indicadores
from aura.modelo import PredictorETA
from aura.simulador import cargar_escenarios, evaluar_escenarios, iniciar_escenario, resumen
from aura.turno import Turno

APP_DIR = Path(__file__).resolve().parent
LOGO_PATH = next(
    (
        carpeta / nombre
        for carpeta in (APP_DIR, RAIZ, RAIZ.parent)
        for nombre in ("AURA.jpeg", "AURA.jpg", "AURA.png", "aura.jpeg", "aura.jpg", "aura.png")
        if (carpeta / nombre).is_file()
    ),
    None,
)

st.set_page_config(
    page_title="AURA | Asignación Urgente y Regulación Asistida",
    page_icon=str(LOGO_PATH) if LOGO_PATH else "🔴",
    layout="wide",
)
componente_mapa = declare_component("aura_openfreemap", path=str(MAPA_WEB))


def _logo_data_uri(path):
    if not path or not path.is_file():
        return None
    ext = path.suffix.lower().lstrip(".")
    mime = "image/jpeg" if ext in ("jpg", "jpeg") else f"image/{ext or 'png'}"
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{encoded}"


LOGO_URI = _logo_data_uri(LOGO_PATH)

st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Montserrat:wght@600;700;800&family=Plus+Jakarta+Sans:wght@600;700;800&display=swap');

    :root {
        --red-top: #E11D2A;
        --red-btn: #E62E3D;
        --red-btn-hover: #C41E2C;
        --dark-hero: #171A21;
        --dark-card: #1F242D;
        --page-bg: #F6F7F9;
        --card-bg: #FFFFFF;
        --border-soft: #E5E7EB;
        --ink-main: #181B20;
        --ink-muted: #5B6472;
    }

    html, body, [class*="css"] {
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
        color: var(--ink-main);
    }

    .stApp {
        background-color: var(--page-bg);
    }

    header[data-testid="stHeader"] {
        background-color: var(--red-top) !important;
        height: 2.35rem !important;
        min-height: 2.35rem !important;
    }

    header[data-testid="stHeader"] * {
        color: #FFFFFF !important;
    }

    .block-container {
        max-width: 1320px;
        padding-top: 1.1rem;
        padding-bottom: 3rem;
    }

    /* Barra superior blanca estilo sitio de emergencias */
    .aura-topbar {
        background-color: #FFFFFF;
        border-bottom: 1px solid var(--border-soft);
        border-radius: 10px;
        padding: 0.7rem 1.25rem;
        margin-bottom: 1rem;
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 1rem;
        box-shadow: 0 2px 8px rgba(24, 27, 32, 0.05);
    }

    .aura-topbar-brand {
        display: flex;
        align-items: center;
        gap: 0.85rem;
    }

    .aura-topbar-logo {
        height: 44px;
        width: auto;
        max-width: 140px;
        object-fit: contain;
        border-radius: 6px;
        background: #FFFFFF;
    }

    .aura-topbar-title {
        font-family: 'Montserrat', sans-serif;
        font-weight: 800;
        font-size: 1.05rem;
        color: var(--ink-main);
        line-height: 1.15;
        margin: 0;
    }

    .aura-topbar-sub {
        font-size: 0.75rem;
        font-weight: 600;
        color: var(--ink-muted);
        margin: 0.1rem 0 0 0;
    }

    .aura-topbar-badge {
        background-color: var(--red-btn);
        color: #FFFFFF;
        font-family: 'Montserrat', sans-serif;
        font-weight: 700;
        font-size: 0.78rem;
        padding: 0.45rem 0.95rem;
        border-radius: 999px;
        letter-spacing: 0.02em;
        white-space: nowrap;
    }

    /* Hero oscuro con acento rojo y degradado lateral */
    .aura-hero {
        position: relative;
        background: linear-gradient(95deg, #12151B 0%, #1C2029 52%, rgba(225, 29, 42, 0.24) 100%);
        border-radius: 14px;
        padding: 1.85rem 2.1rem;
        margin-bottom: 1.15rem;
        border: 1px solid #2A2F3A;
        overflow: hidden;
        box-shadow: 0 10px 24px rgba(18, 21, 27, 0.14);
    }

    .aura-hero-kicker {
        display: inline-block;
        font-family: 'Plus Jakarta Sans', sans-serif;
        font-size: 0.78rem;
        font-weight: 700;
        color: #FF6B78;
        letter-spacing: 0.04em;
        margin-bottom: 0.45rem;
    }

    .aura-hero h1, .aura-hero h2 {
        font-family: 'Montserrat', sans-serif !important;
        color: #FFFFFF !important;
        font-weight: 800 !important;
        font-size: 1.85rem !important;
        line-height: 1.18 !important;
        margin: 0 0 0.55rem 0 !important;
    }

    .aura-hero p {
        color: #E5E7EB !important;
        font-size: 0.94rem;
        max-width: 720px;
        margin: 0;
        line-height: 1.5;
    }

    h1 {
        font-family: 'Montserrat', sans-serif !important;
        color: var(--ink-main) !important;
        font-weight: 800 !important;
        font-size: 1.65rem !important;
        letter-spacing: -0.02em;
    }

    h2 {
        font-family: 'Montserrat', sans-serif !important;
        color: var(--ink-main) !important;
        font-weight: 700 !important;
        font-size: 1.2rem !important;
        margin-top: 1rem !important;
    }

    h3, h4 {
        font-family: 'Plus Jakarta Sans', sans-serif !important;
        color: var(--ink-main) !important;
        font-weight: 700 !important;
        font-size: 1rem !important;
    }

    label, [data-testid="stWidgetLabel"] p {
        font-size: 0.84rem !important;
        font-weight: 600 !important;
        color: var(--ink-main) !important;
    }

    [data-testid="stCaptionContainer"] p {
        color: var(--ink-muted) !important;
        font-size: 0.8rem !important;
    }

    /* Sidebar limpio con logo y navegación */
    [data-testid="stSidebar"] {
        background-color: #FFFFFF !important;
        border-right: 1px solid var(--border-soft) !important;
    }

    [data-testid="stSidebar"] img {
        border-radius: 10px;
        border: 1px solid var(--border-soft);
        margin-bottom: 0.65rem;
    }

    /* Botón principal en rojo tipo píldora/redondeado */
    div.stButton > button[kind="primary"],
    div[data-testid="stFormSubmitButton"] > button[kind="primary"] {
        background-color: var(--red-btn) !important;
        color: #FFFFFF !important;
        border: none !important;
        border-radius: 8px !important;
        font-family: 'Montserrat', sans-serif !important;
        font-weight: 700 !important;
        font-size: 0.85rem !important;
        padding: 0.55rem 1.25rem !important;
        box-shadow: 0 4px 12px rgba(230, 46, 61, 0.25) !important;
        transition: background-color 0.15s ease, transform 0.15s ease !important;
    }

    div.stButton > button[kind="primary"] p,
    div.stButton > button[kind="primary"] span,
    div[data-testid="stFormSubmitButton"] > button[kind="primary"] p {
        color: #FFFFFF !important;
    }

    div.stButton > button[kind="primary"]:hover:not(:disabled),
    div[data-testid="stFormSubmitButton"] > button[kind="primary"]:hover:not(:disabled) {
        background-color: var(--red-btn-hover) !important;
        transform: translateY(-1px);
    }

    div.stButton > button[kind="primary"]:disabled {
        opacity: 0.45 !important;
        box-shadow: none !important;
    }

    /* Botones secundarios y descarga */
    div.stButton > button[kind="secondary"],
    div[data-testid="stFormSubmitButton"] > button,
    div[data-testid="stDownloadButton"] > button {
        background-color: #FFFFFF !important;
        color: var(--ink-main) !important;
        border: 1px solid #D1D5DB !important;
        border-radius: 8px !important;
        font-weight: 600 !important;
        font-size: 0.85rem !important;
        transition: border-color 0.15s ease, color 0.15s ease !important;
    }

    div.stButton > button[kind="secondary"] p,
    div[data-testid="stFormSubmitButton"] > button p,
    div[data-testid="stDownloadButton"] > button p {
        color: var(--ink-main) !important;
    }

    div.stButton > button[kind="secondary"]:hover:not(:disabled),
    div[data-testid="stFormSubmitButton"] > button:hover:not(:disabled),
    div[data-testid="stDownloadButton"] > button:hover:not(:disabled) {
        border-color: var(--red-btn) !important;
        color: var(--red-btn) !important;
    }

    /* Tarjetas de métricas blancas con emblema superior rojo */
    [data-testid="stMetric"] {
        background-color: #FFFFFF !important;
        border: 1px solid var(--border-soft) !important;
        border-radius: 12px !important;
        padding: 1.15rem 1.25rem !important;
        box-shadow: 0 6px 18px rgba(24, 27, 32, 0.06) !important;
    }

    [data-testid="stMetricLabel"] p {
        color: var(--ink-muted) !important;
        font-size: 0.76rem !important;
        font-weight: 700 !important;
        text-transform: uppercase;
        letter-spacing: 0.04em;
    }

    [data-testid="stMetricValue"], [data-testid="stMetricValue"] div {
        color: var(--ink-main) !important;
        font-family: 'Montserrat', sans-serif !important;
        font-weight: 800 !important;
        font-size: 1.4rem !important;
    }

    /* Contenedores y formularios limpios */
    [data-testid="stForm"],
    [data-testid="stExpander"] {
        background-color: #FFFFFF !important;
        border: 1px solid var(--border-soft) !important;
        border-radius: 12px !important;
        box-shadow: 0 4px 14px rgba(24, 27, 32, 0.04) !important;
    }

    .st-key-ubicacion, .st-key-atencion {
        background-color: #FFFFFF !important;
        border: 1px solid var(--border-soft) !important;
        border-top: 3px solid var(--red-btn) !important;
        border-radius: 12px !important;
        padding: 0.35rem 0.5rem !important;
        box-shadow: 0 4px 14px rgba(24, 27, 32, 0.04) !important;
    }

    /* Pestañas */
    button[data-baseweb="tab"] {
        font-family: 'Montserrat', sans-serif !important;
        font-weight: 600 !important;
        font-size: 0.88rem !important;
        color: var(--ink-muted) !important;
    }

    button[data-baseweb="tab"][aria-selected="true"] {
        color: var(--red-btn) !important;
        border-bottom-color: var(--red-btn) !important;
    }

    /* Badges semánticos de prioridad */
    .prioridad-emi {
        display: inline-flex;
        align-items: center;
        gap: 0.55rem;
        padding: 0.42rem 0.8rem;
        background-color: var(--bg-card, #FFFFFF);
        border: 1px solid var(--border-soft);
        border-left: 4px solid var(--borde-izq, #E62E3D);
        border-radius: 8px;
        font-size: 0.85rem;
        font-weight: 600;
        color: var(--ink-main) !important;
    }

    .prioridad-emi span {
        color: var(--ink-main) !important;
    }

    .prioridad-emi b {
        border-radius: 999px;
        padding: 0.14rem 0.5rem;
        background-color: var(--emi);
        color: var(--tinta);
        font-family: 'Montserrat', sans-serif;
        font-weight: 700;
        font-size: 0.76rem;
    }

    [data-testid="stDataFrame"] {
        background-color: #FFFFFF !important;
        border: 1px solid var(--border-soft) !important;
        border-radius: 12px !important;
        overflow: hidden;
    }
</style>
""", unsafe_allow_html=True)

ESTILO_SEMAFORO_TRIAJE = {
    "01": ("#FEF2F2", "#C41E2C", "#181B20"),
    "02": ("#FEF2F2", "#E62E3D", "#181B20"),
    "07": ("#FFFBEB", "#D97706", "#181B20"),
    "03": ("#FFF1F2", "#E11D48", "#181B20"),
    "06": ("#F6F7F9", "#5B6472", "#181B20"),
}

TRIAJE_CATALOGO = {
    "Paro / colapso (no responde, sin pulso)": ("Paro / colapso · Sin pulso", "01"),
    "Adulto con alteración de conciencia (desmayado / no despierta)": ("Adulto con alteración de conciencia · Paciente que no responde", "01"),
    "Alergia severa (ahogo / hinchazón de garganta)": ("Alergia · Compromiso de vía aérea", "01"),
    "Déficit neurológico (boca torcida / no mueve un lado / no habla)": ("Déficit neurológico · Déficit neurológico agudo", "01"),
    "Hemorragia abundante / herida penetrante (apuñalado, sangrado severo)": ("Hemorragia · Hemorragia exanguinante / trauma penetrante", "01"),
    "Dolor torácico (dolor fuerte en el pecho)": ("Dolor torácico · Dolor precordial o cardiaco", "02"),
    "Disnea en adulto (dificultad fuerte para respirar)": ("Disnea en adulto · Dificultad respiratoria marcada", "02"),
    "Asma / disnea (crisis asmática / silbido al respirar)": ("Asma / disnea · Saturación baja", "02"),
    "Convulsiones (ataque / convulsionando)": ("Convulsiones · Convulsión activa o reciente", "02"),
    "Desmayo / colapso (pérdida de conocimiento recuperada)": ("Desmayo / colapso · Alteración de conciencia transitoria", "02"),
    "Diabetes (baja o subida severa de azúcar)": ("Diabetes · Hipoglicemia / descompensación", "02"),
    "Intoxicación (envenenamiento / sobredosis)": ("Intoxicación · Ingesta de alto riesgo", "02"),
    "Cefalea intensa (dolor de cabeza súbito y muy fuerte)": ("Cefalea · Inicio súbito y dolor intenso", "02"),
    "Dolor testicular agudo / escrotal intenso": ("Urgencia urológica · Riesgo de torsión testicular", "02"),
    "Caídas (golpe fuerte / posible fractura)": ("Caídas · Deformidad o dolor moderado en extremidad", "07"),
    "Trauma craneal (golpe en la cabeza)": ("Trauma craneal · Pérdida de conciencia breve recuperada", "07"),
    "Heridas (cortada profunda que requiere sutura)": ("Heridas · Sangrado no controlable con presión leve", "07"),
    "Hipertensión (presión arterial muy alta con síntomas)": ("Hipertensión · Cifras elevadas con síntomas leves", "07"),
    "Dolor abdominal en adulto (dolor de estómago moderado)": ("Dolor abdominal en adulto · Dolor moderado", "07"),
    "Diarrea y vómitos (con debilidad o deshidratación)": ("Diarrea y vómitos · Signos de deshidratación", "07"),
    "Problema de salud mental (crisis de ansiedad / angustia)": ("Problema de salud mental · Angustia marcada", "07"),
    "Adulto con mal estado general / fiebre": ("Adulto con mal estado general · Fiebre", "03"),
    "Dolor de espalda / lumbago": ("Dolor de espalda · Dolor leve a moderado reciente", "03"),
    "Problemas en extremidades (torcedura / esguince leve)": ("Problemas en extremidades · Dolor leve tras torcedura", "03"),
    "Problemas urinarios (ardor o dolor al orinar)": ("Problemas urinarios · Disuria", "03"),
    "Síntomas respiratorios (tos / congestión con malestar)": ("Síntomas respiratorios · Tos y congestión sin dificultad respiratoria", "03"),
    "Erupciones cutáneas (brote / picazón en piel)": ("Erupciones cutáneas · Prurito", "03"),
    "Consulta banal / resfriado leve sin fiebre": ("Síntomas respiratorios · Síntomas leves de resfriado", "06"),
    "Gastritis / acidez o malestar digestivo leve": ("Dolor abdominal en adulto · Malestar leve de larga evolución", "06"),
    "Problemas oculares leves (ojo rojo sin dolor ni pérdida visual)": ("Problemas oculares · Ojo rojo sin dolor ni pérdida visual", "06"),
    "Control médico / revisión de exámenes o medicamentos": ("Adulto con mal estado general · Sin discriminadores de mayor nivel", "06"),
    "Solicitud administrativa (fórmula médica / incapacidad / certificado)": ("Solicitud administrativa · Renovación de fórmula", "06"),
    "Otro": ("Pendiente de descripción", "06"),
}

TRIPULACION_MOVIL = {
    "TAM": "Conductor + Médico + Paramédico (Traslado medicalizado)",
    "TAB": "Conductor + Paramédico (Traslado asistencial básico)",
    "VMD": "Conductor + Médico (Atención domiciliaria / Primer respondiente)",
}

SUBIR_NIVEL = {"06": "03", "03": "07", "07": "02", "02": "01", "01": "01"}
MOTIVOS_TRIAJE = sorted([m for m in TRIAJE_CATALOGO if m != "Otro"]) + ["Otro"]


def _normalizar(texto):
    t = unicodedata.normalize("NFD", str(texto).lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def _limpiar_simbolo(simbolo):
    return str(simbolo or "").replace("🚑", "").strip()


def render_cabecera_web(titulo, subtitulo, etiqueta_derecha="Regulación 24/7 · Valle de Aburrá"):
    logo_html = f'<img src="{LOGO_URI}" class="aura-topbar-logo" alt="AURA">' if LOGO_URI else ""
    st.html(
        f"""
        <div class="aura-topbar">
            <div class="aura-topbar-brand">
                {logo_html}
                <div>
                    <p class="aura-topbar-title">AURA · Asignación Urgente y Regulación Asistida</p>
                    <p class="aura-topbar-sub">{subtitulo}</p>
                </div>
            </div>
            <div class="aura-topbar-badge">{etiqueta_derecha}</div>
        </div>
        <div class="aura-hero">
            <span class="aura-hero-kicker">MESA DE REGULACIÓN Y DESPACHO ASISTIDO</span>
            <h2>{titulo}</h2>
            <p>Clasificación automática de prioridad, asignación óptima de flota y seguimiento operativo en tiempo real.</p>
        </div>
        """
    )


def evaluar_triaje_automatico(motivo, texto_libre, edad, embarazada, adulto_mayor=False):
    texto_completo = _normalizar(f"{motivo or ''} {texto_libre or ''}").strip()

    if motivo and motivo != "Otro" and motivo in TRIAJE_CATALOGO:
        discriminador, codigo = TRIAJE_CATALOGO[motivo]
    else:
        relato = _normalizar(texto_libre or "").strip()
        relato_limpio = re.sub(
            r"\b(sin|no tiene|no presenta|no hay|ni)\s+(dolor|fiebre|sangrado|perdida visual|dificultad|ahogo|vomito)\b",
            "",
            relato,
        )

        tiene_levedad = any(w in relato_limpio for w in [
            "leve", "suave", "poquito", "poco", "ligero", "menor", "banal",
            "no urgente", "hace dias", "varios dias", "larga evolucion", "cronico", "sin alarma"
        ])
        tiene_alarma = any(a in relato_limpio for a in [
            "fuerte", "intenso", "severo", "insoportable", "agudo", "subito",
            "fiebre", "sangr", "fractura", "desmayo", "pus", "infectad", "ahogo", "vomito"
        ])

        if not relato:
            discriminador = "Escribe el síntoma y presiona Enter para clasificar"
            codigo = "06"
        elif any(p in relato_limpio for p in [
            "apunal", "punal", "cuchill", "navaj", "machet", "arma blanca", "herida penetrante",
            "dispar", "bala", "tiro", "balead", "hemorrag", "desangr", "sangrado abundante",
            "paro", "no respira", "sin pulso", "inconsciente", "no responde", "no despierta",
            "infarto", "ahogo", "asfix", "convulsion", "electrocut", "amputa"
        ]):
            discriminador = "Hemorragia / Trauma penetrante / Riesgo vital (Homologado EMI 01)"
            codigo = "01"
        elif any(p in relato_limpio for p in [
            "testicul", "escroto", "torsion", "pecho", "precordial", "torac",
            "desmayo", "perdio el conocimiento", "azucar", "hipoglicem", "intoxic",
            "sobredosis", "envenen", "quemadur", "fractura expuesta", "no puede respirar",
            "dificultad severa", "dolor insoportable", "dolor muy fuerte", "dolor intenso"
        ]):
            discriminador = "Urgencia mayor / Dolor agudo de alto riesgo (Homologado EMI 02)"
            codigo = "02"
        elif not tiene_alarma and (
            tiene_levedad
            or any(p in relato_limpio for p in [
                "resfriado", "gripa", "catarro", "moco", "mocos", "congestion", "estornud",
                "carraspera", "irritacion de garganta", "picazon de garganta", "tos seca",
                "acidez", "reflujo", "agrieras", "gastritis", "pesadez", "gases", "flatulenc",
                "estrenimiento", "indigestion", "malestar estomacal",
                "ojo rojo", "lagrimeo", "orzuelo", "picazon", "roncha", "sarpullido",
                "brote", "erupcion", "una", "unero", "callo", "espinilla", "barro",
                "caspa", "ampolla", "picadura", "alergia en piel",
                "resaca", "guayabo", "cansancio", "insomnio", "estres", "dolor en un dedo",
                "dolor en el dedo", "dolor de cuello", "torticolis", "dolor de muela",
                "formula", "receta", "certificado", "incapacidad", "renovacion",
                "tramite", "administrativ", "control", "examen", "laboratorio",
                "medicamento", "orientacion", "chequeo", "valoracion general"
            ])
        ):
            discriminador = "Consulta banal / Sin discriminadores de alarma (Homologado EMI 06)"
            codigo = "06"
        elif any(p in relato_limpio for p in [
            "herida", "cortad", "sutura", "sangr", "caida", "golpe", "fractura",
            "presion", "hipertens", "vomito", "diarrea", "deshidrat", "ansiedad",
            "abdomen", "estomago", "apendic", "colico", "dolor fuerte", "dolor moderado",
            "cabeza fuerte", "migran", "infeccion", "pus"
        ]):
            discriminador = "Heridas / Dolor moderado / Requiere valoración pronta (Homologado EMI 07)"
            codigo = "07"
        else:
            discriminador = "Consulta médica general / Síntoma agudo sin alarma (Homologado EMI 03)"
            codigo = "03"

    modificadores_detectados = []
    if edad is not None and edad >= 0:
        if edad < 1:
            modificadores_detectados.append("Paciente < 1 año")
        elif edad >= 75:
            modificadores_detectados.append("Adulto mayor >= 75 años")

    if adulto_mayor and not any("75" in m for m in modificadores_detectados):
        modificadores_detectados.append("Adulto mayor (>= 75 años)")
    elif any(p in texto_completo for p in ["bebe", "recien nacido", "abuelo", "abuela", "anciano", "tercera edad"]):
        if not any("año" in m for m in modificadores_detectados):
            modificadores_detectados.append("Edad extrema detectada en relato")

    if embarazada or any(p in texto_completo for p in ["embaraz", "gestant", "parto"]):
        modificadores_detectados.append("Embarazo con síntomas")

    if any(p in texto_completo for p in [
        "cardiopat", "epoc", "inmunosup", "corazon", "oxigeno",
        "via publica", "accidente transito", "choque", "atropell", "no se comunica", "no habla"
    ]):
        modificadores_detectados.append("Comorbilidad / trauma alta energía (Doc. 03 Sec. 2.3)")

    if modificadores_detectados:
        codigo = SUBIR_NIVEL[codigo]
        mod_texto = " + ".join(modificadores_detectados)
    else:
        mod_texto = "Ninguno"

    return discriminador, mod_texto, codigo


def badge_urgencia(codigo, texto_extra=""):
    prioridad = MANCHESTER[codigo]
    bg_card, borde_izq, texto_card = ESTILO_SEMAFORO_TRIAJE.get(
        codigo, ("#FFFFFF", "#E62E3D", "#181B20")
    )
    simbolo = _limpiar_simbolo(prioridad.get("simbolo", ""))
    prefijo = f"{simbolo} " if simbolo else ""
    etiqueta = f"{prefijo}{NOMBRE_CLASE[codigo]} · {prioridad['nombre']}"
    if texto_extra:
        etiqueta += f" | {texto_extra}"
    st.html(
        f'<div class="prioridad-emi" style="--emi:{prioridad["color"]};--tinta:{prioridad["tinta"]};'
        f'--bg-card:{bg_card};--borde-izq:{borde_izq};--texto-card:{texto_card};'
        f'width:100%;margin:0.2rem 0 0.65rem 0;">'
        f'<b>{codigo}</b> <span>{etiqueta}</span></div>'
    )


@st.cache_resource
def contexto(version):
    mundo = Mundo()
    predictor = PredictorETA(mundo)
    return mundo, predictor, historial_asignaciones(), cargar_escenarios()


@st.cache_resource
def ubicador(_mundo):
    return UbicadorDirecciones(_mundo)


@st.cache_data
def evaluar(version, caso):
    mundo, predictor, hist, _ = contexto(version)
    return evaluar_escenarios(mundo, predictor, hist, [caso] if caso else None, politica=POLITICA_CRITERIOS)


def hora_turno(turno):
    return (turno.inicio + pd.Timedelta(minutes=turno.ahora)).strftime("%d/%m/%Y · %H:%M")


def formato(numero, decimales=1, unidad=""):
    if pd.isna(numero):
        return "—"
    return f"{numero:,.{decimales}f}".translate(str.maketrans(",.", ".,")) + unidad


def tabla(df, **kwargs):
    st.dataframe(df, hide_index=True, width="stretch", **kwargs)


def elegir_pestana_mesa(nombre):
    st.session_state.pestana_mesa = nombre


def rotulo_prioridad(clase):
    prioridad = MANCHESTER[clase]
    simbolo = _limpiar_simbolo(prioridad.get("simbolo", ""))
    prefijo = f"{simbolo} " if simbolo else ""
    return f"{prefijo}{NOMBRE_CLASE[clase]} · {prioridad['nombre']}"


def ficha_solicitud(sol, mundo):
    prioridad = MANCHESTER[sol["clase"]]
    bg_card, borde_izq, texto_card = ESTILO_SEMAFORO_TRIAJE.get(
        sol["clase"], ("#FFFFFF", "#E62E3D", "#181B20")
    )
    st.html(
        f'<span class="prioridad-emi" style="--emi:{prioridad["color"]};--tinta:{prioridad["tinta"]};'
        f'--bg-card:{bg_card};--borde-izq:{borde_izq};--texto-card:{texto_card};">'
        f'<b>{sol["clase"]}</b> <span>{prioridad["nombre"]} · {NOMBRE_CLASE[sol["clase"]].split(" - ", 1)[1]}</span></span>'
    )
    st.caption(f"ID Solicitud: {sol['id']} · Zona operativa: {mundo.nombre_zona[sol['zona']]}")
    if sol.get("direccion"):
        st.text(f"Dirección registrada: {sol['direccion']}")
    if sol.get("referencia"):
        st.text(f"Referencia / Barrio: {sol['referencia']}")
    territorial = sol.get("zona_territorial")
    if territorial and territorial != sol["zona"]:
        st.caption(f"Referencia territorial · {rotulo_territorial(mundo, territorial)}")
    if sol.get("punto_direccion"):
        lat, lon = sol["punto_direccion"]
        distancia = sol.get("distancia_zona_m")
        sufijo = f" · {formato(distancia, 0, ' m')} al centroide" if distancia is not None else ""
        fuente = sol.get("fuente_direccion") or "Coordenadas registradas"
        st.caption(f"{fuente} · {lat:.6f}, {lon:.6f}{sufijo}")
    if sol.get("motivo"):
        st.text(f"Motivo de consulta: {sol['motivo']}")
    if sol.get("discriminador"):
        st.text(f"Criterio / Discriminador: {sol['discriminador']}")
    if sol.get("modificador") and sol["modificador"] != "Ninguno":
        st.text(f"Modificador aplicado: {sol['modificador']}")
    traslado_txt = (
        "Confirmado" if sol.get("posible_traslado") is True
        else ("No se prevé" if sol.get("posible_traslado") is False else "Según motivo clínico")
    )
    campos = [
        ("Paciente", sol.get("nombre") or "No registrado"),
        ("Documento / ID", sol.get("documento") or "No registrado"),
        ("Teléfono", sol.get("telefono") or "No registrado"),
        ("Edad", f"{sol['edad']} años" if sol.get("edad") is not None else "No registrada"),
        ("Traslado", traslado_txt),
    ]
    for columna, (etiqueta, valor) in zip(st.columns(len(campos)), campos, strict=True):
        columna.caption(etiqueta)
        columna.text(str(valor))


def construir_bitacora_seguimiento(turno, mundo):
    """Construye tabla maestra completa de solicitudes, asignaciones y trazabilidad para auditoría."""
    registro_asignaciones = st.session_state.get("historial_asignaciones_turno", {})
    filas = []
    for sid, sol in turno.servicios.items():
        asig = registro_asignaciones.get(sid, {})
        movil_activa = next((m for m in turno.flota if m.get("asignado_a") == sid), None)
        movil_reserva = next((m for m in turno.flota if m.get("reserva") and m["reserva"]["sol"]["id"] == sid), None)

        if sol.get("cancelada_en") is not None:
            estado_op = f"Cancelada (min {round(sol['cancelada_en'], 1)})"
        elif sol.get("estado_especial") == "ORIENTACION_TELEFONICA" or asig.get("tipo_cierre") == "Orientación telefónica":
            estado_op = "Resuelta por orientación telefónica"
        elif sol.get("estado_especial"):
            estado_op = str(sol["estado_especial"])
        elif sid in turno.pendientes:
            estado_op = "En cola pendiente de despacho"
        elif movil_activa:
            estado_op = f"En atención / ruta ({movil_activa['estado']})"
        elif movil_reserva:
            estado_op = f"Con preasignación ({movil_reserva['id']})"
        elif asig:
            estado_op = "Despachada / Finalizada"
        else:
            estado_op = "Registrada"

        hora_llegada = (turno.inicio + pd.Timedelta(minutes=float(sol["llegada"]))).strftime("%d/%m/%Y %H:%M")
        coords = f"{sol['punto_direccion'][0]:.6f}, {sol['punto_direccion'][1]:.6f}" if sol.get("punto_direccion") else "—"
        traslado_txt = (
            "Confirmado" if sol.get("posible_traslado") is True
            else ("No se prevé" if sol.get("posible_traslado") is False else "Según motivo")
        )
        meta_min = OBJETIVO_MIN.get(sol["clase"])
        resp_min = asig.get("respuesta_min")
        cumple_txt = (
            ("Sí" if resp_min <= meta_min else "No")
            if (resp_min is not None and meta_min is not None)
            else ("Sí (Telefónica)" if estado_op == "Resuelta por orientación telefónica" else "—")
        )

        filas.append({
            "ID Solicitud": sid,
            "Estado seguimiento": estado_op,
            "Hora solicitud": hora_llegada,
            "Minuto llegada": round(float(sol["llegada"]), 2),
            "Prioridad EMI": NOMBRE_CLASE[sol["clase"]],
            "Manchester": MANCHESTER[sol["clase"]]["nombre"],
            "Motivo de consulta": sol.get("motivo") or "—",
            "Criterio / Discriminador": sol.get("discriminador") or "—",
            "Modificador riesgo": sol.get("modificador") or "Ninguno",
            "Paciente": sol.get("nombre") or "—",
            "Documento / ID": sol.get("documento") or "—",
            "Teléfono": sol.get("telefono") or "—",
            "Edad (años)": sol["edad"] if sol["edad"] is not None else "—",
            "Zona operativa": mundo.nombre_zona.get(sol["zona"], sol["zona"]),
            "Dirección": sol.get("direccion") or "—",
            "Referencia / Barrio": sol.get("referencia") or "—",
            "Coordenadas": coords,
            "Traslado": traslado_txt,
            "Móvil asignada": asig.get("movil") or (movil_activa["id"] if movil_activa else "—"),
            "Tipo móvil": asig.get("tipo") or (movil_activa["tipo"] if movil_activa else "—"),
            "Rol operativo": asig.get("rol") or "—",
            "Tripulación": asig.get("tripulacion") or "—",
            "Zona salida móvil": asig.get("origen") or "—",
            "Distancia (km)": asig.get("dist_km") if asig.get("dist_km") is not None else "—",
            "ETA llegada (min)": asig.get("eta_total") if asig.get("eta_total") is not None else "—",
            "Respuesta total (min)": resp_min if resp_min is not None else "—",
            "Meta EMI (min)": meta_min,
            "Cumple meta": cumple_txt,
            "Costo estimado (COP)": asig.get("costo") if asig.get("costo") is not None else "—",
            "Observación / Resolución": asig.get("explicacion") or "—",
        })
    return pd.DataFrame(filas)


def rotulo_territorial(mundo, zona):
    return mundo.nombre_zona[zona].rsplit(" (", 1)[0]


def elegir_otra_coincidencia():
    elegir_pestana_mesa("Solicitudes")
    st.session_state.pop("confirmar_punto_solicitud", None)


def limpiar_sugerencia():
    elegir_otra_coincidencia()
    for clave in ("resultado_direccion", "coincidencia_solicitud"):
        st.session_state.pop(clave, None)


def resetear_formulario_completo():
    """Deja todos los campos del formulario de nueva solicitud en blanco."""
    claves_formulario = (
        "direccion_solicitud",
        "referencia_solicitud",
        "municipio_solicitud",
        "nombre_solicitud",
        "documento_solicitud",
        "telefono_solicitud",
        "edad_solicitud",
        "motivo_solicitud",
        "otro_motivo_solicitud",
        "embarazo_solicitud",
        "adulto_mayor_solicitud",
        "prioridad_solicitud",
        "traslado_solicitud",
        "espera_solicitud",
        "resultado_direccion",
        "coincidencia_solicitud",
        "confirmar_punto_solicitud",
    )
    for clave in claves_formulario:
        st.session_state.pop(clave, None)


def limpiar_borrador_solicitud():
    if st.session_state.pop("limpiar_solicitud", False):
        resetear_formulario_completo()


def punto_busqueda(geografia, direccion, municipio):
    numerada = nomenclatura(direccion)
    if not numerada:
        st.caption("Escribe la vía, el cruce y la placa. Ejemplo · Calle 44 # 52-165.")
    elif not municipio:
        st.caption("Selecciona el municipio de la dirección.")
    if st.button("Buscar dirección", disabled=not (numerada and municipio)):
        limpiar_sugerencia()
        try:
            with st.spinner("Buscando dirección"):
                coincidencias = geografia.buscar(direccion, municipio)
        except (OSError, ValueError):
            coincidencias = None
        st.session_state.resultado_direccion = (direccion, municipio, coincidencias)
    resultado = st.session_state.get("resultado_direccion")
    if not resultado or resultado[:2] != (direccion, municipio):
        return None
    coincidencias = resultado[2]
    if coincidencias is None:
        st.warning("El servicio de direcciones no respondió. Vuelve a intentar la búsqueda.")
        return None
    if not coincidencias:
        st.info("No encontramos una coincidencia verificable. Revisa la nomenclatura y el municipio y vuelve a buscar.")
        return None
    if len(coincidencias) > 1:
        def rotulo(i):
            ubicacion = coincidencias[i]
            lat, lon = ubicacion.punto
            tipo = "Punto aproximado en vía" if ubicacion.aproximada else "Punto de dirección"
            return f"{ubicacion.direccion} · {tipo} · {ubicacion.fuente} · {lat:.6f}, {lon:.6f}"

        elegida = st.selectbox(
            "Coincidencia de dirección", range(len(coincidencias)), index=None, key="coincidencia_solicitud",
            placeholder="Selecciona el punto que corresponde", format_func=rotulo, on_change=elegir_otra_coincidencia,
        )
        if elegida is None:
            return None
        punto = coincidencias[elegida]
    else:
        punto = coincidencias[0]
    if punto.aproximada:
        lat, lon = punto.punto
        st.warning(f"El servicio ubicó un punto aproximado en la vía · {lat:.6f}, {lon:.6f}.")
        if not st.checkbox("Confirmo el punto aproximado", key="confirmar_punto_solicitud",
                           on_change=elegir_pestana_mesa, args=("Solicitudes",)):
            return None
    return punto


def localizar_solicitud(mundo):
    geografia = ubicador(mundo)
    a, b = st.columns([2, 1])
    direccion = a.text_input(
        "Dirección", placeholder="Calle 44 # 52-165",
        max_chars=200, key="direccion_solicitud", on_change=limpiar_sugerencia,
    ).strip()
    municipio = b.selectbox(
        "Municipio de la solicitud", sorted(geografia.nombres_municipio.values()), index=None,
        key="municipio_solicitud", placeholder="Selecciona un municipio", on_change=limpiar_sugerencia,
    )
    referencia = st.text_input(
        "Barrio / Urbanización / Punto de referencia", placeholder="El Danubio, portería principal",
        max_chars=200, key="referencia_solicitud", on_change=elegir_pestana_mesa, args=("Solicitudes",),
    ).strip()
    inferidos = geografia.municipios_en(direccion) | geografia.municipios_en(referencia)
    territorio = municipio or next(iter(inferidos), None)
    punto = None
    if len(inferidos) > 1 or (municipio and inferidos and municipio not in inferidos):
        st.warning("La ubicación menciona municipios distintos. Corrige las referencias o el municipio seleccionado.")
    else:
        punto = punto_busqueda(geografia, direccion, territorio)

    if punto is not None:
        st.markdown("#### Datos de ubicación")
    st.selectbox(
        "Zona operativa", [punto.zona] if punto else [], index=0 if punto else None,
        format_func=mundo.nombre_zona.get, disabled=True, placeholder="Se completa al ubicar la dirección",
    )
    if punto is None:
        return None

    zona = punto.zona
    distancia = formato(punto.distancia_m, 0, " m")
    st.success(f"Zona para estimar tiempo y costo · {mundo.nombre_zona[zona]} · {distancia} al centroide más cercano")
    lat, lon = punto.punto
    if punto.direccion:
        st.text(punto.direccion)
    st.caption(f"{punto.fuente} · {lat:.6f}, {lon:.6f}")
    zonas_texto = {z for texto in (referencia, direccion) if texto for z in geografia.por_texto(texto, territorio)}
    if punto.zona_territorial and punto.zona_territorial != zona:
        etiqueta = "Comuna de la dirección" if punto.zona_territorial.startswith("Z-MED-") else "Municipio de la dirección"
        st.warning(f"{etiqueta} · {rotulo_territorial(mundo, punto.zona_territorial)}. "
                   "La ruta en el mapa termina en la ubicación registrada.")
    elif (zonas_texto and zona not in zonas_texto) or (territorio and geografia.municipios[zona] != territorio):
        st.warning("La referencia ingresada apunta a otra zona. La ruta en el mapa usa el punto registrado.")
    return {
        "zona": zona, "direccion": direccion, "referencia": referencia,
        "punto_direccion": punto.punto,
        "fuente_direccion": punto.fuente,
        "zona_territorial": punto.zona_territorial,
        "ubicacion_aproximada": punto.aproximada,
    }


def actualizar_triaje_en_sesion():
    elegir_pestana_mesa("Solicitudes")
    motivo = st.session_state.get("motivo_solicitud")
    otro_texto = st.session_state.get("otro_motivo_solicitud", "")
    edad = st.session_state.get("edad_solicitud")
    if edad is not None and edad >= 75:
        st.session_state["adulto_mayor_solicitud"] = True
    embarazada = st.session_state.get("embarazo_solicitud", False)
    adulto_mayor = st.session_state.get("adulto_mayor_solicitud", False)
    _, _, codigo_sugerido = evaluar_triaje_automatico(motivo, otro_texto, edad, embarazada, adulto_mayor)
    st.session_state["prioridad_solicitud"] = codigo_sugerido


def cambiar_motivo_triaje():
    st.session_state.pop("otro_motivo_solicitud", None)
    actualizar_triaje_en_sesion()


def datos_triaje(bloqueado, edad):
    t1, t2, t3 = st.columns([2.4, 0.85, 0.95], vertical_alignment="bottom")
    elegido = t1.selectbox(
        "Motivo de consulta (seleccione síntoma, consulta banal o 'Otro')",
        MOTIVOS_TRIAJE,
        index=None,
        key="motivo_solicitud",
        placeholder="Seleccione una opción o elija 'Otro'...",
        disabled=bloqueado,
        on_change=cambiar_motivo_triaje,
    )
    embarazada = t2.checkbox(
        "Paciente en embarazo",
        value=False,
        key="embarazo_solicitud",
        disabled=bloqueado,
        on_change=actualizar_triaje_en_sesion,
    )
    adulto_mayor = t3.checkbox(
        "Adulto mayor (≥ 75)",
        value=bool(edad is not None and edad >= 75),
        key="adulto_mayor_solicitud",
        disabled=bloqueado,
        on_change=actualizar_triaje_en_sesion,
    )

    otro_texto = ""
    if elegido == "Otro":
        otro_texto = st.text_input(
            "Describa el síntoma y presione Enter para clasificar automáticamente",
            max_chars=240,
            key="otro_motivo_solicitud",
            placeholder="Describa el motivo de la consulta...",
            disabled=bloqueado,
            on_change=actualizar_triaje_en_sesion,
        ).strip()

    disc_auto, mod_auto, codigo_sugerido = evaluar_triaje_automatico(
        elegido, otro_texto, edad, embarazada, adulto_mayor
    )

    clases = list(NOMBRE_CLASE)
    if st.session_state.get("prioridad_solicitud") not in clases:
        st.session_state["prioridad_solicitud"] = codigo_sugerido

    c_urg1, c_urg2 = st.columns([1.45, 2.55], vertical_alignment="center")
    clase = c_urg1.selectbox(
        "Urgencia EMI asignada automáticamente",
        clases,
        format_func=rotulo_prioridad,
        key="prioridad_solicitud",
        disabled=bloqueado,
        on_change=elegir_pestana_mesa,
        args=("Solicitudes",),
        help="AURA asigna automáticamente la prioridad según síntoma, edad, adulto mayor y embarazo.",
    )
    with c_urg2:
        detalle_auto = f"Criterio: {disc_auto}"
        if mod_auto != "Ninguno":
            detalle_auto += f" | Modificador: {mod_auto}"
        badge_urgencia(clase, texto_extra=detalle_auto)

    if clase == "06" and elegido is not None and not bloqueado:
        st.info(
            "Consulta banal (06 · Protocolo EMI Doc. 03): Caso sin signos de alarma. "
            "Se recomienda resolución por orientación médica telefónica (autocuidado, signos de alarma "
            "para reconsultar y gestión de fórmula/trámite) sin despachar móvil."
        )

    motivo_final = f"Otro: {otro_texto}" if elegido == "Otro" and otro_texto else (elegido or "")
    falta_motivo = (elegido is None) or (elegido == "Otro" and not otro_texto)
    return clase, motivo_final, disc_auto, mod_auto, falta_motivo


def formulario_solicitud(turno, mundo, ubicacion):
    bloqueado = ubicacion is None
    with st.container(border=True, key="atencion"):
        st.markdown("#### Datos de atención")
        if bloqueado:
            st.info("Ubica la solicitud para habilitar los datos de atención.")
        a, b = st.columns([1.45, 1])
        nombre = a.text_input("Nombre", max_chars=150, key="nombre_solicitud", disabled=bloqueado)
        documento = b.text_input("Documento / ID", max_chars=50, key="documento_solicitud", disabled=bloqueado)
        a, b = st.columns([1.45, 1])
        telefono = a.text_input("Teléfono", max_chars=50, key="telefono_solicitud", placeholder="+57", disabled=bloqueado)
        edad = b.number_input(
            "Edad (años)",
            min_value=0,
            max_value=115,
            value=None,
            step=1,
            key="edad_solicitud",
            disabled=bloqueado,
            on_change=actualizar_triaje_en_sesion,
            help="Si es < 1 año o >= 75 años, AURA aplica modificador de riesgo y sube un nivel.",
        )
        st.markdown("#### Prioridad y despacho (Triaje automático)")
        clase, motivo, discriminador, modificador, falta_motivo = datos_triaje(bloqueado, edad)
        a, b = st.columns(2)
        traslados = {"Según motivo": None, "Confirmado": True, "No se prevé": False}
        traslado = a.selectbox("Posible traslado", list(traslados), key="traslado_solicitud", disabled=bloqueado)
        desde = b.number_input("Minutos desde la solicitud", min_value=0, max_value=max(0, int(turno.ahora)),
                               key="espera_solicitud", disabled=bloqueado)
        if falta_motivo and not bloqueado:
            st.caption("Selecciona o describe el motivo de consulta para agregar la solicitud.")
        listo = not bloqueado and clase is not None and not falta_motivo
        agregar = st.button("Agregar a la cola", type="primary", disabled=not listo)
        if not (agregar and listo):
            return

    elegir_pestana_mesa("Solicitudes")
    contador = st.session_state.get("contador", 0) + 1
    sid = f"SIM-{contador:03d}"
    try:
        turno.ingresar({
            "id": sid, "clase": clase, "motivo": motivo, "discriminador": discriminador,
            "modificador": modificador, **ubicacion,
            "nombre": nombre.strip(), "documento": documento.strip(), "telefono": telefono.strip(), "edad": edad,
            "posible_traslado": traslados[traslado], "llegada": turno.ahora - desde,
        })
    except ValueError as error:
        st.error(str(error))
        return
    st.session_state.contador = contador
    st.session_state.foco_mapa_solicitud = sid
    st.session_state.accion = f"{sid} ingresó a la cola con prioridad {clase} en {mundo.nombre_zona[ubicacion['zona']]}."
    st.session_state.limpiar_solicitud = True
    st.rerun()


def ejecutar_despacho_con_seleccion(turno, sid, plan, asigs_elegidas, mundo, manual=False):
    """Registra trazabilidad en bitácora y despacha la solicitud con la móvil recomendada o elegida."""
    registro_turno = st.session_state.setdefault("historial_asignaciones_turno", {})
    explicacion = plan.get("explicacion", "")
    if manual and asigs_elegidas:
        elegido = asigs_elegidas[0]
        explicacion = (
            f"Selección manual del despachador: {elegido['movil']} ({elegido['tipo']}) "
            f"desde {mundo.nombre_zona[elegido['origen']]} · ETA {round(elegido['eta_total'], 1)} min."
        )

    registro_turno[sid] = {
        "tipo_cierre": "Despacho manual (alternativa)" if manual else "Despacho confirmado",
        "movil": ", ".join(a["movil"] for a in asigs_elegidas) if asigs_elegidas else "—",
        "tipo": ", ".join(a["tipo"] for a in asigs_elegidas) if asigs_elegidas else "—",
        "rol": ", ".join(ROL_TEXTO[a["rol"]] for a in asigs_elegidas) if asigs_elegidas else "—",
        "tripulacion": " / ".join(TRIPULACION_MOVIL.get(a["tipo"], a["tipo"]) for a in asigs_elegidas) if asigs_elegidas else "—",
        "origen": ", ".join(mundo.nombre_zona[a["origen"]] for a in asigs_elegidas) if asigs_elegidas else "—",
        "dist_km": round(sum(a["dist_km"] for a in asigs_elegidas), 2) if asigs_elegidas else None,
        "eta_total": round(min(a["eta_total"] for a in asigs_elegidas), 1) if asigs_elegidas else None,
        "respuesta_min": round(min(a["respuesta_min"] for a in asigs_elegidas), 1) if asigs_elegidas else None,
        "costo": round(sum((a["costo"] if a.get("costo") is not None else a["costo_llegada"]) for a in asigs_elegidas)) if asigs_elegidas else None,
        "explicacion": explicacion,
    }

    if manual:
        firma = inspect.signature(turno.despachar).parameters
        if "asignaciones" in firma:
            turno.despachar(sid, asignaciones=asigs_elegidas)
        elif "opcion" in firma:
            turno.despachar(sid, opcion=asigs_elegidas[0])
        elif "movil" in firma:
            turno.despachar(sid, movil=asigs_elegidas[0]["movil"])
        else:
            original_proponer = turno.proponer
            plan_forzado = {
                **plan,
                "estado": "ASIGNAR",
                "asignaciones": asigs_elegidas,
                "explicacion": explicacion,
            }
            turno.proponer = lambda s, _sid=sid, _pf=plan_forzado: _pf if s == _sid else original_proponer(s)
            try:
                turno.despachar(sid)
            finally:
                turno.proponer = original_proponer
    else:
        turno.despachar(sid)

    elegir_pestana_mesa("Solicitudes")
    resetear_formulario_completo()
    st.session_state.foco_mapa_solicitud = sid
    moviles_txt = ", ".join(f"{a['movil']} ({a['tipo']})" for a in asigs_elegidas)
    tipo_msg = "manualmente " if manual else ""
    st.session_state.accion = (
        f"Despacho de {sid} confirmado {tipo_msg}({moviles_txt}). "
        "Formulario listo y trazabilidad guardada en Bitácora."
    )
    st.rerun()


def vista_mesa(mundo, predictor, hist, esc):
    render_cabecera_web(
        titulo="Mesa de despacho y regulación",
        subtitulo="Operación asistida · Triaje automatizado · Control de flota y cobertura",
        etiqueta_derecha=f"Turno · {hora_turno(st.session_state.turno)}" if "turno" in st.session_state else "Regulación 24/7",
    )
    if "turno" not in st.session_state:
        st.session_state.turno = Turno(mundo, predictor, "2026-04-20 08:00", motor.crear_flota_base(mundo),
                                       hist, POLITICA_CRITERIOS)
    turno = st.session_state.turno
    if "mapa_revision" not in st.session_state:
        st.session_state.mapa_revision = uuid4().hex
    escenarios = esc["escenarios"].set_index("id_escenario").nombre.to_dict()
    id_activo = st.session_state.get("escenario_en_mesa")
    if id_activo:
        st.caption(f"{id_activo} · {escenarios[id_activo]} · Confirmación manual")
    with st.expander("Configurar turno y reloj"):
        with st.form("reloj_manual", enter_to_submit=False):
            a, b, c = st.columns(3)
            fecha = a.date_input("Fecha", value=turno.inicio.date())
            hora = b.time_input("Hora inicial", value=turno.inicio.time())
            minutos = c.number_input("Minutos para avanzar", min_value=1, max_value=240, value=5)
            a, b = st.columns(2)
            avanzar_reloj = a.form_submit_button("Avanzar reloj", width="stretch")
            nuevo_turno = b.form_submit_button("Iniciar un turno nuevo", width="stretch")
        if avanzar_reloj:
            turno.avanzar(turno.ahora + float(minutos), automatico=False)
        if nuevo_turno:
            inicio = pd.Timestamp(f"{fecha} {hora}")
            st.session_state.turno = Turno(mundo, predictor, inicio, motor.crear_flota_base(mundo), hist,
                                           POLITICA_CRITERIOS)
            st.session_state.update(contador=0, escenario_en_mesa=None, limpiar_solicitud=True)
            st.session_state.pop("historial_asignaciones_turno", None)
            st.session_state.mapa_revision = uuid4().hex
            st.rerun()

        with st.form("abrir_escenario"):
            a, b = st.columns([2, 1], vertical_alignment="bottom")
            caso = a.selectbox("Escenario para practicar", escenarios, format_func=lambda k: f"{k} · {escenarios[k]}")
            cargar = b.form_submit_button("Cargar escenario", width="stretch")
        if cargar:
            nuevo = iniciar_escenario(mundo, predictor, hist, esc, caso, POLITICA_CRITERIOS)
            nuevo.avanzar(0, automatico=False)
            st.session_state.update(turno=nuevo, contador=0, escenario_en_mesa=caso, limpiar_solicitud=True)
            st.session_state.pop("historial_asignaciones_turno", None)
            st.session_state.mapa_revision = uuid4().hex
            st.rerun()
        if st.button("Siguiente evento", disabled=not turno.agenda, width="stretch"):
            turno.avanzar(turno.agenda[0][0], automatico=False)

    m1, m2, m3 = st.columns(3)
    m1.metric("Reloj simulado", hora_turno(turno))
    m2.metric("Móviles disponibles", sum(m["estado"] in motor.ESTADOS_LIBRES and not m["reserva"] for m in turno.flota))
    m3.metric("Solicitudes en cola", len(turno.pendientes))

    accion = st.session_state.pop("accion", None)
    if accion:
        st.success(accion)
    despacho, flota, historial, mapa = st.tabs(
        ["Solicitudes", "Flota y eventos", "Bitácora", "Mapa operativo"],
        default=st.session_state.get("pestana_mesa", "Solicitudes"),
    )

    cola = turno.cola()
    planes = {sid: turno.proponer(sid) for sid in cola}
    seleccion_despacho = None

    with despacho:
        st.subheader("Nueva solicitud")
        limpiar_borrador_solicitud()
        with st.container(border=True, key="ubicacion"):
            ubicacion = localizar_solicitud(mundo)
        formulario_solicitud(turno, mundo, ubicacion)

        st.subheader("Recomendación")
        if not cola:
            st.caption("La cola está vacía.")
        else:
            primera = next((sid for sid in cola if planes[sid]["estado"] == "ASIGNAR"), None)
            sid = st.selectbox("Solicitud en cola", cola,
                               format_func=lambda k: f"{k} · {rotulo_prioridad(turno.servicios[k]['clase'])}",
                               index=cola.index(primera) if primera else 0,
                               on_change=elegir_pestana_mesa, args=("Solicitudes",))
            seleccion_despacho = sid
            sol = turno.servicios[sid]
            plan = planes[sid]
            with st.container(border=True):
                ficha_solicitud(sol, mundo)
            st.caption(f"Objetivo {OBJETIVO_MIN[sol['clase']]} min desde la solicitud · "
                       f"Espera acumulada {formato(turno.ahora - sol['llegada'], 1, ' min')}")
            st.info(plan["explicacion"])
            for aviso in plan["advertencias"]:
                st.warning(aviso)
            seleccion = plan["asignaciones"]
            if seleccion:
                mostrar_alternativas(seleccion, mundo)
                if sid != primera:
                    st.caption(f"{primera} tiene prioridad para el siguiente despacho.")
                if st.button("Confirmar despacho", type="primary", disabled=sid != primera):
                    ejecutar_despacho_con_seleccion(
                        turno, sid, plan, plan.get("asignaciones", []), mundo, manual=False
                    )
            if sol["clase"] == "06" and st.button("Registrar orientación telefónica"):
                registro_turno = st.session_state.setdefault("historial_asignaciones_turno", {})
                registro_turno[sid] = {
                    "tipo_cierre": "Orientación telefónica",
                    "movil": "No requiere móvil",
                    "tipo": "Orientación telefónica",
                    "rol": "Resolución remota",
                    "tripulacion": "Médico / Paramédico de triaje",
                    "origen": "Centro de experiencia",
                    "dist_km": 0.0,
                    "eta_total": 0.0,
                    "respuesta_min": round(float(turno.ahora - sol["llegada"]), 1),
                    "costo": 0,
                    "explicacion": "Resuelta mediante orientación médica telefónica (Protocolo EMI 06).",
                }
                turno.resolver_telefono(sid)
                elegir_pestana_mesa("Solicitudes")
                resetear_formulario_completo()
                st.session_state.accion = f"Orientación telefónica de {sid} registrada. Formulario listo y trazabilidad guardada en Bitácora."
                st.rerun()
            if plan["ranking"]:
                alternativas = plan["ranking"][:8]
                with st.expander("Alternativas elegibles"):
                    mostrar_alternativas(alternativas, mundo)
                    c_alt1, c_alt2 = st.columns([2.2, 1], vertical_alignment="bottom")
                    idx_alt = c_alt1.selectbox(
                        "Elegir móvil alternativa para despachar",
                        range(len(alternativas)),
                        index=None,
                        key=f"alt_elegible_{sid}",
                        placeholder="Selecciona una alternativa de la lista...",
                        format_func=lambda i: (
                            f"{alternativas[i]['movil']} ({alternativas[i]['tipo']}) · "
                            f"{alternativas[i]['tipo_opcion']} · "
                            f"{mundo.nombre_zona[alternativas[i]['origen']]} · "
                            f"ETA {round(alternativas[i]['eta_total'], 1)} min"
                        ),
                        on_change=elegir_pestana_mesa,
                        args=("Solicitudes",),
                    )
                    puede_despachar_alt = (idx_alt is not None) and (primera is None or sid == primera)
                    if c_alt2.button(
                        "Despachar alternativa seleccionada",
                        key=f"btn_desp_alt_{sid}",
                        disabled=not puede_despachar_alt,
                        width="stretch",
                    ):
                        ejecutar_despacho_con_seleccion(
                            turno, sid, plan, [alternativas[idx_alt]], mundo, manual=True
                        )

    with flota:
        vista_flota(turno, mundo)
    with historial:
        st.subheader("Seguimiento integral de solicitudes y asignaciones")
        if turno.servicios:
            df_seguimiento = construir_bitacora_seguimiento(turno, mundo)
            tabla(df_seguimiento)
            st.download_button(
                "Descargar seguimiento completo (CSV)",
                df_seguimiento.to_csv(index=False).encode("utf-8-sig"),
                "bitacora_seguimiento_completo.csv",
            )
            with st.expander("Inspeccionar ficha individual de una solicitud"):
                sid = st.selectbox("Solicitud registrada", list(turno.servicios), index=None,
                                   on_change=elegir_pestana_mesa, args=("Bitácora",))
                if sid:
                    ficha_solicitud(turno.servicios[sid], mundo)
        else:
            st.caption("Aún no hay solicitudes registradas en el turno.")

        st.divider()
        st.subheader("Cronología detallada de eventos del turno")
        if turno.bitacora:
            registro_turno = st.session_state.get("historial_asignaciones_turno", {})
            eventos_enriquecidos = []
            for ev in turno.bitacora:
                fila_ev = dict(ev)
                sid_ev = fila_ev.get("id") or fila_ev.get("solicitud")
                if sid_ev and sid_ev in turno.servicios:
                    s_ev = turno.servicios[sid_ev]
                    asig_ev = registro_turno.get(sid_ev, {})
                    fila_ev["Hora turno"] = (turno.inicio + pd.Timedelta(minutes=float(fila_ev.get("minuto", 0)))).strftime("%d/%m/%Y %H:%M")
                    fila_ev["Prioridad"] = NOMBRE_CLASE.get(s_ev["clase"], s_ev["clase"])
                    fila_ev["Paciente"] = s_ev.get("nombre") or "—"
                    fila_ev["Documento"] = s_ev.get("documento") or "—"
                    fila_ev["Zona"] = mundo.nombre_zona.get(s_ev["zona"], s_ev["zona"])
                    fila_ev["Dirección"] = s_ev.get("direccion") or "—"
                    fila_ev["Motivo"] = s_ev.get("motivo") or "—"
                    fila_ev["Móvil asignada"] = asig_ev.get("movil", "—")
                    fila_ev["Costo (COP)"] = asig_ev.get("costo", "—")
                eventos_enriquecidos.append(fila_ev)
            d = pd.DataFrame(eventos_enriquecidos)
            if "minuto" in d.columns:
                d["minuto"] = d["minuto"].round(2)
            tabla(d)
            st.download_button("Descargar cronología de eventos (CSV)", d.to_csv(index=False).encode("utf-8-sig"), "bitacora_eventos.csv")
        else:
            st.caption("La bitácora de eventos se actualiza al ingresar solicitudes, despachar o registrar novedades.")

    with mapa:
        vista_mapa(turno, mundo, planes, seleccion_despacho)


@st.cache_data
def indice_historico_mapa():
    campos = ("id_servicio", "id_zona", "lat_aprox", "lon_aprox", "clasificacion_inicial", "municipio", "comuna")
    return {s["id_servicio"]: {k: s[k] for k in campos} for s in cargar_servicios()}


def avanzar_desde_mapa(minutos=None):
    elegir_pestana_mesa("Mapa operativo")
    turno = st.session_state.turno
    hasta = turno._siguiente() if minutos is None else turno.ahora + minutos
    if math.isfinite(hasta):
        turno.avanzar(hasta, automatico=False)


def vista_mapa(turno, mundo, planes, seleccion_despacho):
    st.subheader("Mapa operativo")
    st.caption("OpenFreeMap · Trayectos confirmados por calles · Avance con el reloj simulado")
    a, b, c = st.columns(3)
    a.button("Mapa: +1 minuto", width="stretch", on_click=avanzar_desde_mapa, args=(1,))
    b.button("Mapa: +5 minutos", width="stretch", on_click=avanzar_desde_mapa, args=(5,))
    c.button("Mapa: siguiente hito", disabled=not math.isfinite(turno._siguiente()),
             width="stretch", on_click=avanzar_desde_mapa)

    a, b, c = st.columns(3)
    mantener_mapa = {"on_change": elegir_pestana_mesa, "args": ("Mapa operativo",)}
    municipio = a.selectbox("Municipio del mapa", ["Todos", *sorted(mundo.zonas.municipio.unique())], **mantener_mapa)
    tipos = b.multiselect("Tipos de móvil", ["TAM", "TAB", "VMD"], default=["TAM", "TAB", "VMD"],
                           **mantener_mapa)
    estados = c.multiselect("Estados de móvil y reservas", list(ESTADOS), default=list(ESTADOS),
                           format_func=lambda k: ESTADOS[k][0], **mantener_mapa)
    a, b = st.columns([2, 1])
    clases = a.multiselect("Prioridades del mapa", list(NOMBRE_CLASE), default=list(NOMBRE_CLASE),
                           format_func=rotulo_prioridad, **mantener_mapa)
    cerradas = b.checkbox("Mostrar solicitudes cerradas", **mantener_mapa)
    territorio = None if municipio == "Todos" else municipio

    a, b = st.columns(2)
    opciones = {"actual": "Selección de la mesa", None: "Sin enfoque"}
    activas = {m["asignado_a"] for m in turno.flota if m["asignado_a"]}
    activas.update(m["reserva"]["sol"]["id"] for m in turno.flota if m["reserva"])
    opciones.update({s: f"{s} · {rotulo_prioridad(sol['clase'])}" for s, sol in turno.servicios.items()
                     if s in planes or s in activas or cerradas})
    seleccion = a.selectbox("Solicitud en el mapa", opciones, format_func=opciones.get, **mantener_mapa)
    if seleccion == "actual":
        reciente = st.session_state.get("foco_mapa_solicitud")
        seleccion = seleccion_despacho or (reciente if reciente in opciones else None)
    plan = planes.get(seleccion)
    consulta = b.text_input("Consultar ID histórico", placeholder="SRV-000001", **mantener_mapa).strip().upper()
    referencia = indice_historico_mapa().get(consulta) if consulta else None
    if consulta and referencia is None:
        st.warning("ID no encontrado en el histórico.")
    if referencia:
        st.caption(f"{consulta} · Lat {referencia['lat_aprox']} · Lon {referencia['lon_aprox']} · "
                   f"{referencia['municipio']} · {referencia['id_zona']}")
        if (territorio and referencia["municipio"] != territorio) or referencia["clasificacion_inicial"] not in clases:
            st.info("La referencia histórica está fuera de los filtros activos.")
    if plan:
        st.caption(f"{plan['explicacion']} El despacho se confirma en Solicitudes.")
    try:
        datos = instantanea(
            turno, tipos=tipos, estados=estados, clases=clases, territorio=territorio, seleccion=seleccion,
            mostrar_cerradas=cerradas, historico=referencia, plan=plan,
            revision=st.session_state.mapa_revision,
        )
    except (KeyError, ValueError) as error:
        st.error(f"Hay una referencia geográfica inválida en la vista del mapa. {error}")
        return
    componente_mapa(datos=datos, key="aura_mapa_operativo", default=None)


def mostrar_alternativas(opciones, mundo):
    tabla(pd.DataFrame([{
        "Móvil": a["movil"], "Tipo": a["tipo"], "Acción": a["tipo_opcion"],
        "Rol": ROL_TEXTO[a["rol"]], "Posición de salida": mundo.nombre_zona[a["origen"]],
        "Llegada desde ahora (min)": round(a["eta_total"], 1),
        "Respuesta total (min)": round(a["respuesta_min"], 1), "Km estimados": round(a["dist_km"], 2),
        "Costo hasta llegada (COP)": round(a["costo_llegada"]),
        "Costo total estimado (COP)": round(a["costo"]) if a["costo"] is not None else None,
        "Servicios asignados": a["carga"],
        "Zonas que pierden cobertura": a.get("zonas_descubiertas", 0),
    } for a in opciones]))


def vista_flota(turno, mundo):
    st.subheader("Estado de la flota")
    tabla(pd.DataFrame([{
        "Móvil": m["id"], "Tipo": m["tipo"], "Estado": m["estado"],
        "Posición aproximada": mundo.nombre_zona[motor.posicion_actual(m, turno.ahora, mundo)],
        "Servicio activo": m["asignado_a"], "Reserva": m["reserva"]["sol"]["id"] if m["reserva"] else None,
        "Servicios asignados": m["carga"],
        "Liberación (min)": (formato(m["libre_en"] - turno.ahora, 1) if math.isfinite(m["libre_en"])
                             else "Por confirmar") if m["estado"] in ("EN_ATENCION", "EN_TRASLADO", "EN_RUTA") else "—",
    } for m in turno.flota]), height=335)

    en_servicio = [m["id"] for m in turno.moviles_para_liberar()]
    if en_servicio:
        with st.form("movil_liberada", enter_to_submit=False):
            a, b = st.columns([2, 1], vertical_alignment="bottom")
            mid = a.selectbox("Móvil que reportó disponibilidad", en_servicio, index=None)
            liberar = b.form_submit_button("Registrar liberación")
        if liberar and mid is None:
            st.warning("Selecciona la móvil que reportó disponibilidad.")
        elif liberar:
            turno.registrar_liberacion(mid)
            elegir_pestana_mesa("Flota y eventos")
            st.session_state.accion = f"Liberación de {mid} registrada."
            st.rerun()

    activas = [sid for sid, sol in turno.servicios.items()
               if sol["cancelada_en"] is None and not sol["estado_especial"]
               and (sid in turno.pendientes or any(m["asignado_a"] == sid for m in turno.flota)
                    or any(m["reserva"] and m["reserva"]["sol"]["id"] == sid for m in turno.flota))]
    if not activas:
        return
    st.subheader("Actualizar una solicitud")
    mantener_flota = {"on_change": elegir_pestana_mesa, "args": ("Flota y eventos",)}
    sid = st.selectbox("Solicitud activa", activas, **mantener_flota)
    with st.expander("Datos de la solicitud"):
        ficha_solicitud(turno.servicios[sid], mundo)
    a, b, c = st.columns(3)
    clase = a.selectbox("Nueva prioridad", NOMBRE_CLASE, format_func=rotulo_prioridad, **mantener_flota)
    origen = b.selectbox("Origen del cambio", ["Telefónico", "En sitio"], **mantener_flota)
    traslado = c.checkbox("Traslado indicado en el escenario", value=True, **mantener_flota)
    a, b = st.columns(2)
    if a.button("Registrar reclasificación"):
        elegir_pestana_mesa("Flota y eventos")
        turno.reclasificar(sid, clase, en_sitio=origen == "En sitio", requiere_traslado=traslado)
        turno.avanzar(turno.ahora, automatico=False)
        st.session_state.accion = f"Reclasificación de {sid} registrada."
        st.rerun()
    if b.button("Cancelar solicitud"):
        elegir_pestana_mesa("Flota y eventos")
        turno.cancelar(sid)
        st.session_state.accion = f"Cancelación de {sid} registrada."
        st.rerun()


def vista_escenarios(version, esc):
    render_cabecera_web(
        titulo="Escenarios de referencia",
        subtitulo="Evaluación comparativa de desempeño · Tiempos de respuesta y cumplimiento",
        etiqueta_derecha="Benchmark operativo",
    )
    nombres = esc["escenarios"].set_index("id_escenario").nombre.to_dict()
    a, b = st.columns([1.25, 1])
    caso = a.selectbox("Escenario", ["", *nombres], format_func=lambda k: "Todos los escenarios" if not k else f"{k} · {nombres[k]}")
    base = b.selectbox("Comparar AURA con", ["Despachador del ejercicio", "Política de cercanía"])
    ref = "desp" if base.startswith("Despachador") else "cercania"
    if caso:
        st.write(esc["escenarios"].set_index("id_escenario").loc[caso, "descripcion"])
    d = evaluar(version, caso)
    solicitudes = d["solicitudes"]
    r = resumen(solicitudes, ref)
    total = r.loc["Total"]
    c1, c2, c3 = st.columns(3)
    c1.metric("Solicitudes con llegada en ambos", f"{int(total.pareadas)} / {len(solicitudes)}")
    c2.metric("Respuesta media AURA", formato(total.aura_media, 1, " min"),
              formato(total.aura_media - total[f"{ref}_media"], 1, " min"), delta_color="inverse")
    c3.metric("Cumplimiento AURA", formato(total.aura_cumple_pct, 1, " %"),
              formato(total.aura_cumple_pct - total[f"{ref}_cumple_pct"], 1, " pp"))
    st.caption("Métricas pareadas con el mismo estimador de viaje. La llegada se mide desde la solicitud.")
    comparativo, detalle, eventos, kpis = st.tabs(["Comparativo", "Solicitudes", "Eventos", "Indicadores"])
    with comparativo:
        columnas = {"clase": "Prioridad", "solicitudes": "Solicitudes", "pareadas": "Pareadas",
                    "aura_p90": "P90 AURA (min)", f"{ref}_p90": "P90 referencia (min)",
                    "aura_cumple_pct": "Cumple AURA (%)", f"{ref}_cumple_pct": "Cumple referencia (%)",
                    "aura_km": "Km AURA", f"{ref}_km": "Km referencia",
                    "aura_costo": "COP AURA", f"{ref}_costo": "COP referencia"}
        tabla(r.reset_index()[list(columnas)].rename(columns=columnas).round(2))
    with detalle:
        cols = ["escenario", "solicitud", "clase", "aura_estado", "aura_movil", "aura_tr_min",
                "aura_ambulancia_min", f"{ref}_movil", f"{ref}_tr_min"]
        if ref == "desp":
            cols += ["desp_movil_asignada", "desp_eta_asignada_archivo_min"]
        tabla(solicitudes[cols].round(2))
        st.download_button("Descargar comparación por solicitud",
                           solicitudes.to_csv(index=False).encode("utf-8-sig"), "comparacion_por_solicitud.csv")
    with eventos:
        simulador = st.radio("Bitácora", ["aura", "cercania"], format_func=lambda k: k.capitalize(), horizontal=True)
        tabla(d["eventos"].query("politica == @simulador").round({"minuto": 2}), height=420)
    with kpis:
        k, _ = indicadores(d)
        tabla(k.loc[k.grupo.eq(caso or "Total")].round(2))
        if not d["violaciones"].empty:
            st.caption("Solicitudes fuera de la meta de asignación en dos minutos")
            tabla(d["violaciones"].round(2))


def vista_modelo():
    render_cabecera_web(
        titulo="Validación del ETA",
        subtitulo="Precisión de tiempos estimados · Métricas de validación y curvas de entrenamiento",
        etiqueta_derecha="Modelo predictivo",
    )
    ruta = RAIZ / "salidas" / "entrenamiento"
    if not all((ruta / nombre).is_file() for nombre in ("metricas_eta.csv", "seleccion_por_clase.csv")):
        st.error("Faltan archivos de validación del ETA. Comprueba que salidas/entrenamiento esté en el repositorio.")
        return
    d = pd.read_csv(ruta / "metricas_eta.csv", dtype={"segmento": str})
    muestra = st.radio("Muestra", d.muestra.unique(), horizontal=True)
    g = d.loc[d.muestra.eq(muestra) & d.segmento.eq("Total")].copy()
    g["exactitud_5"] *= 100
    tabla(g[["metodo", "n", "mae_min", "p90_error_min", "exactitud_5"]].rename(columns={
        "metodo": "Estimador", "n": "Viajes", "mae_min": "MAE (min)",
        "p90_error_min": "P90 del error (min)", "exactitud_5": "Exactitud ±5 min (%)",
    }).round(2))
    seleccion = pd.read_csv(ruta / "seleccion_por_clase.csv", dtype={"clase": str})
    tabla(seleccion.loc[seleccion.seleccionado, ["clase", "metodo", "mae_min"]].rename(columns={
        "clase": "Prioridad", "metodo": "Método elegido en validación", "mae_min": "MAE de validación (min)",
    }).round(2))
    png = ruta / "curvas_eta.png"
    if png.is_file():
        st.image(str(png), caption="Curvas de entrenamiento y validación de gradient boosting.", width="stretch")


modelo_path = MODELOS / "eta_modelo.joblib"
version = modelo_path.stat().st_mtime_ns if modelo_path.is_file() else None
mundo, predictor, hist, esc = contexto(version)

if LOGO_PATH:
    st.sidebar.image(str(LOGO_PATH), width="stretch")

seccion = st.sidebar.radio("Navegación", ["Mesa de despacho", "Escenarios", "Validación ETA"], label_visibility="collapsed")
st.sidebar.divider()
st.sidebar.caption(predictor.modo)
st.sidebar.caption("Datos ficticios por zona · Valle de Aburrá")
if seccion == "Mesa de despacho":
    vista_mesa(mundo, predictor, hist, esc)
elif seccion == "Escenarios":
    vista_escenarios(version, esc)
else:
    vista_modelo()
