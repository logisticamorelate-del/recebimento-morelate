
import streamlit as st
import pandas as pd
import gspread
from datetime import datetime
from zoneinfo import ZoneInfo

# ==============================================================================
# CONFIGURAÇÃO DA PÁGINA (TEMA ESCURO ESTILO GRAFANA)
# ==============================================================================
st.set_page_config(
    page_title="Morelate - Gestão à Vista Recebimento",
    page_icon="📺",
    layout="wide",
    initial_sidebar_state="collapsed"
)

FUSO_SP = ZoneInfo("America/Sao_Paulo")
SHEET_ID = "COLE_O_ID_DA_PLANILHA_RECEBIMENTO_AQUI"
ABA_NOME = "Recebimento"

COLUNAS_PLANILHA = [
    'NF', 'EMISSAO', 'CHECKIN', 'DIAS', 'A', 'B', 'C', 'Z',
    'FORNECEDOR', 'OBS', 'STATUS', 'INICIO_CONF', 'FIM_GUARDANDO',
    'QTD_ITENS', 'DIVERGENCIA_OBS'
]

# CSS Customizado Estilo Grafana (#111217)
st.markdown("""
    <style>
    .stApp {
        background-color: #111217;
        color: #E0E0E0;
    }
    header[data-testid="stHeader"] {
        background-color: #111217;
    }
    .kpi-card {
        border-radius: 8px;
        padding: 16px 12px;
        text-align: center;
        box-shadow: 0 4px 10px rgba(0,0,0,0.4);
        border: 1px solid #2A2E39;
    }
    .kpi-title {
        font-size: 13px;
        font-weight: 700;
        letter-spacing: 0.8px;
        text-transform: uppercase;
        margin-bottom: 6px;
        color: #FFFFFF;
    }
    .kpi-value {
        font-size: 36px;
        font-weight: 900;
        line-height: 1.1;
        color: #FFFFFF;
    }
    .tv-table {
        width: 100%;
        border-collapse: collapse;
        font-family: 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
        font-size: 15px;
        font-weight: 700;
        margin-top: 12px;
    }
    .tv-table th {
        background-color: #1F232E;
        color: #A0AAB5;
        padding: 12px 6px;
        text-align: center;
        border-bottom: 2px solid #343A46;
        font-size: 13px;
        letter-spacing: 0.5px;
    }
    .tv-table td {
        padding: 10px 6px;
        text-align: center;
        border-bottom: 1px solid #222630;
        color: #FFFFFF;
        white-space: nowrap;
    }
    .tv-table tr:nth-child(even) {
        background-color: #161922;
    }
    .tv-table tr:nth-child(odd) {
        background-color: #111217;
    }
    .col-nf {
        background-color: #1A2332 !important;
        color: #38BDF8 !important;
        font-family: Consolas, 'Courier New', monospace !important;
        font-size: 17px !important;
        font-weight: 900 !important;
        letter-spacing: 1px;
        border: 1px solid #1E3A5F !important;
        padding: 8px 14px !important;
    }
    .celula-quadrada {
        width: 42px;
        min-width: 42px;
        max-width: 42px;
        text-align: center !important;
        padding: 10px 4px !important;
    }
    .separador-dias {
        border-left: 14px solid #111217 !important;
        border-right: 14px solid #111217 !important;
    }
    .col-fornecedor {
        text-align: left !important;
        padding-left: 12px !important;
        width: 210px;
    }
    .col-obs {
        text-align: left !important;
        max-width: 190px;
        overflow: hidden;
        text-overflow: ellipsis;
        color: #90CAF9 !important;
    }
    </style>
""", unsafe_allow_html=True)

# ==============================================================================
# CONEXÃO COM GOOGLE SHEETS E CACHE ANTI-429
# ==============================================================================
@st.cache_resource
def conectar_aba():
    credenciais_dict = dict(st.secrets["connections"]["gsheets"])
    cliente = gspread.service_account_from_dict(credenciais_dict)
    planilha = cliente.open_by_key(SHEET_ID)
    return planilha.worksheet(ABA_NOME)

@st.cache_data(ttl=20)
def ler_dados_planilha():
    aba = conectar_aba()
    registros = aba.get_all_records()
    if not registros:
        return pd.DataFrame(columns=COLUNAS_PLANILHA)
    df = pd.DataFrame(registros)
    for col in COLUNAS_PLANILHA:
        if col not in df.columns:
            df[col] = ""
    return df[COLUNAS_PLANILHA]

def limpar_nf_str(valor):
    return str(valor).replace(".0", "").strip().lstrip("0")
def processar_csv_jacsys(arquivo_csv):
    df = pd.read_csv(
        arquivo_csv,
        sep=";",
        encoding="utf-8-sig",
        dtype={"Nº Nota": str, "Nº Pedido": str, "Cód.Prod": str}
    )
    df.columns = df.columns.str.strip()

    conf_limpo = df["Conferido?"].fillna("").astype(str).str.strip().str.upper()
    df = df[conf_limpo.isin(["NAO", "NÃO"])].copy()

    df["NF"] = df["Nº Nota"].apply(limpar_nf_str)
    df = df[df["NF"] != ""].drop_duplicates(subset=["Nº Nota", "Cód.Prod"]).copy()

    df["Dif.Datas"] = pd.to_numeric(df["Dif.Datas"], errors="coerce").fillna(0).astype(int)
    df["Estoque"] = pd.to_numeric(df["Estoque"], errors="coerce").fillna(0)
    df["Nº de Itens XML"] = pd.to_numeric(df["Nº de Itens XML"], errors="coerce").fillna(0).astype(int)

    col_abc = "ABC Vol.1" if "ABC Vol.1" in df.columns else "ABC Vol"
    df["CURVA_PROD"] = df[col_abc].fillna("").astype(str).str.strip().str.upper()
    df["RUPTURA"] = df["Estoque"] <= 0

    df["RUP_A"] = ((df["CURVA_PROD"] == "A") & df["RUPTURA"]).astype(int)
    df["RUP_B"] = ((df["CURVA_PROD"] == "B") & df["RUPTURA"]).astype(int)
    df["RUP_C"] = ((df["CURVA_PROD"] == "C") & df["RUPTURA"]).astype(int)
    df["RUP_Z"] = ((df["CURVA_PROD"] == "Z") & df["RUPTURA"]).astype(int)

    consolidado = df.groupby("NF", as_index=False).agg(
        EMISSAO=("Data Pedido", "first"),
        FORNECEDOR=("Fantasia", "first"),
        DIAS=("Dif.Datas", "max"),
        A=("RUP_A", "sum"),
        B=("RUP_B", "sum"),
        C=("RUP_C", "sum"),
        Z=("RUP_Z", "sum"),
        QTD_ITENS=("Nº de Itens XML", "max")
    )
    return consolidado

# ==============================================================================
# BARRA LATERAL: UPLOAD DO RELATÓRIO JACSYS (PROTEGIDO POR SENHA)
# ==============================================================================
with st.sidebar:
    st.title("⚙️ Gestão Recebimento")
    senha = st.text_input("Senha de Atualização:", type="password")
    arquivo_upload = st.file_uploader("Upload STK_714_06 (.csv)", type=["csv"])

    if st.button("🔄 Atualizar Fila da TV", use_container_width=True):
        senha_correta = st.secrets.get("SENHA_LOGISTICA", "morelate2026")
        if senha != senha_correta:
            st.error("Senha incorreta.")
        elif arquivo_upload is None:
            st.warning("Selecione o CSV do Jacsys primeiro.")
        else:
            try:
                with st.spinner("Cruzando dados com a planilha..."):
                    df_jacsys = processar_csv_jacsys(arquivo_upload)
                    aba = conectar_aba()
                    registros_atuais = aba.get_all_records()
                    df_atual = pd.DataFrame(registros_atuais) if registros_atuais else pd.DataFrame(columns=COLUNAS_PLANILHA)

                    mapa_existente = {}
                    if not df_atual.empty:
                        df_atual["NF"] = df_atual["NF"].apply(limpar_nf_str)
                        for _, r in df_atual.iterrows():
                            mapa_existente[r["NF"]] = r.to_dict()

                    agora_str = datetime.now(FUSO_SP).strftime("%d/%m/%Y %H:%M")
                    novas_linhas = []

                    # Preserva NFs em GUARDANDO ou DIVERGÊNCIA mesmo se já baixadas no ERP
                    nfs_jacsys = set(df_jacsys["NF"])
                    for nf_ant, dados_ant in mapa_existente.items():
                        st_ant = str(dados_ant.get("STATUS", "")).upper()
                        if nf_ant not in nfs_jacsys and ("GUARDANDO" in st_ant or "DIVERGÊNCIA" in st_ant):
                            novas_linhas.append([dados_ant.get(c, "") for c in COLUNAS_PLANILHA])

                    # Atualiza fila mantendo status/bancada/horários das notas já em andamento
                    for _, row in df_jacsys.iterrows():
                        nf = row["NF"]
                        if nf in mapa_existente:
                            ant = mapa_existente[nf]
                            if "FINALIZADO" in str(ant.get("STATUS", "")).upper():
                                continue
                            linha = [
                                nf,
                                str(row["EMISSAO"]).strip(),
                                ant.get("CHECKIN", agora_str),
                                int(row["DIAS"]),
                                int(row["A"]),
                                int(row["B"]),
                                int(row["C"]),
                                int(row["Z"]),
                                str(row["FORNECEDOR"]).strip(),
                                ant.get("OBS", ""),
                                ant.get("STATUS", "AGUARDANDO"),
                                ant.get("INICIO_CONF", ""),
                                ant.get("FIM_GUARDANDO", ""),
                                int(row["QTD_ITENS"]),
                                ant.get("DIVERGENCIA_OBS", "")
                            ]
                        else:
                            linha = [
                                nf,
                                str(row["EMISSAO"]).strip(),
                                agora_str,
                                int(row["DIAS"]),
                                int(row["A"]),
                                int(row["B"]),
                                int(row["C"]),
                                int(row["Z"]),
                                str(row["FORNECEDOR"]).strip(),
                                "",
                                "AGUARDANDO",
                                "",
                                "",
                                int(row["QTD_ITENS"]),
                                ""
                            ]
                        novas_linhas.append(linha)

                    aba.clear()
                    aba.update("A1", [COLUNAS_PLANILHA] + novas_linhas, value_input_option="RAW")
                    ler_dados_planilha.clear()
                    st.success(f"Fila atualizada com sucesso! ({len(novas_linhas)} NFs ativas)")
                    st.rerun()
            except Exception as e:
                st.error(f"Erro ao processar arquivo: {e}")
def estilo_curva(val):
    v = int(val)
    cor_fundo = "#a61c2e" if v > 0 else "#1f6028"
    return f"background-color: {cor_fundo}; color: #FFFFFF;"

def estilo_dias(val):
    d = int(val)
    if d <= 2:
        return "background-color: #1f6028; color: #FFFFFF;"  # Verde (0 a 2 dias)
    elif d <= 5:
        return "background-color: #d4a017; color: #000000;"  # Amarelo (3 a 5 dias)
    else:
        return "background-color: #a61c2e; color: #FFFFFF;"  # Vermelho (>= 6 dias)

def calcular_tempo_decorrido(inicio_str, agora_dt):
    if not inicio_str or str(inicio_str).strip() == "":
        return "-"
    for fmt in ("%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M"):
        try:
            dt_ini = datetime.strptime(str(inicio_str).strip(), fmt).replace(tzinfo=FUSO_SP)
            diff = agora_dt - dt_ini
            mins = max(0, int(diff.total_seconds() // 60))
            horas, m = divmod(mins, 60)
            return f"{horas:02d}h {m:02d}m"
        except ValueError:
            continue
    return "-"

# ==============================================================================
# PAINEL AO VIVO (ATUALIZAÇÃO AUTOMÁTICA A CADA 25 SEGUNDOS)
# ==============================================================================
@st.fragment(run_every=25)
def renderizar_painel_tv():
    agora_dt = datetime.now(FUSO_SP)
    df_raw = ler_dados_planilha()

    if df_raw.empty:
        st.warning("Aguardando carga inicial do relatório STK_714_06 na barra lateral.")
        return

    df = df_raw.copy()
    for col_num in ["DIAS", "A", "B", "C", "Z", "QTD_ITENS"]:
        df[col_num] = pd.to_numeric(df[col_num], errors="coerce").fillna(0).astype(int)

    df["STATUS_NORM"] = df["STATUS"].fillna("AGUARDANDO").astype(str).str.strip().str.upper()

    # 1. Remove FINALIZADO OK
    df = df[~df["STATUS_NORM"].str.contains("FINALIZADO")].copy()

    # 2. Regra dos 60 minutos para GUARDANDO
    def visivel_na_tv(row):
        if "GUARDANDO" in row["STATUS_NORM"]:
            fim_str = str(row.get("FIM_GUARDANDO", "")).strip()
            if not fim_str:
                return True
            for fmt in ("%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M"):
                try:
                    dt_fim = datetime.strptime(fim_str, fmt).replace(tzinfo=FUSO_SP)
                    return agora_dt <= dt_fim
                except ValueError:
                    continue
        return True

    df = df[df.apply(visivel_na_tv, axis=1)].copy()

    # Ordenação Oficial: Curvas A -> B -> C -> Z (decrescente) e desempate por DIAS (decrescente)
    df = df.sort_values(by=["A", "B", "C", "Z", "DIAS"], ascending=[False, False, False, False, False]).reset_index(drop=True)
    df["#"] = df.index + 1

    # Cálculo dos 5 KPIs do Topo
    qtd_total_nf = len(df)
    qtd_total_itens = df["QTD_ITENS"].sum()
    df_conf = df[df["STATUS_NORM"].str.contains("CONFERÊNCIA|CONFERENCIA")]
    qtd_nf_conf = len(df_conf)
    qtd_itens_conf = df_conf["QTD_ITENS"].sum()
    df_guard = df[df["STATUS_NORM"].str.contains("GUARDANDO")]
    qtd_itens_guard = df_guard["QTD_ITENS"].sum()

    # Cabeçalho Discreto
    c_head1, c_head2 = st.columns([3, 1])
    with c_head1:
        st.markdown("<h3 style='margin:0; color:#FFFFFF;'>🚛 MORELATE | GESTÃO À VISTA - RECEBIMENTO</h3>", unsafe_allow_html=True)
    with c_head2:
        st.markdown(f"<p style='text-align:right; margin:4px 0 0 0; color:#A0AAB5;'>🟢 Atualizado: <b>{agora_dt.strftime('%H:%M:%S')}</b></p>", unsafe_allow_html=True)

    # 5 Cards KPI Estilo Grafana
    k1, k2, k3, k4, k5 = st.columns(5)
    with k1:
        st.markdown(f"<div class='kpi-card' style='background:#1F2937;'><div class='kpi-title'>QTD. TOTAL NF</div><div class='kpi-value'>{qtd_total_nf}</div></div>", unsafe_allow_html=True)
    with k2:
        st.markdown(f"<div class='kpi-card' style='background:#1E3A8A;'><div class='kpi-title'>QTD. TOTAL DE ITENS</div><div class='kpi-value'>{qtd_total_itens:,}</div></div>".replace(",", "."), unsafe_allow_html=True)
    with k3:
        st.markdown(f"<div class='kpi-card' style='background:#065F46;'><div class='kpi-title'>QTD. TOTAL NF EM CONFERÊNCIA</div><div class='kpi-value'>{qtd_nf_conf}</div></div>", unsafe_allow_html=True)
    with k4:
        st.markdown(f"<div class='kpi-card' style='background:#047857;'><div class='kpi-title'>QTD. ITENS EM CONFERÊNCIA</div><div class='kpi-value'>{qtd_itens_conf:,}</div></div>".replace(",", "."), unsafe_allow_html=True)
    with k5:
        st.markdown(f"<div class='kpi-card' style='background:#92400E;'><div class='kpi-title'>QTD. ITENS GUARDANDO</div><div class='kpi-value'>{qtd_itens_guard:,}</div></div>".replace(",", "."), unsafe_allow_html=True)

    # Montagem das Linhas da Tabela HTML (14 colunas)
    linhas_html = []
    for _, r in df.iterrows():
        st_raw = r["STATUS_NORM"]
        if "DIVERG" in st_raw:
            status_badge = "<span style='color:#FFD54F;'>⚠️ DIVERGÊNCIA</span>"
        elif "CONFER" in st_raw:
            status_badge = "<span style='color:#64B5F6;'>🔵 EM CONFERÊNCIA</span>"
        elif "GUARDANDO" in st_raw:
            status_badge = "<span style='color:#81C784;'>📦 GUARDANDO</span>"
        else:
            status_badge = "<span style='color:#9E9E9E;'>AGUARDANDO</span>"

        tempo_str = calcular_tempo_decorrido(r.get("INICIO_CONF", ""), agora_dt)
        checkin_curto = str(r.get("CHECKIN", ""))[-5:] if len(str(r.get("CHECKIN", ""))) >= 5 else str(r.get("CHECKIN", ""))
        fornecedor_curto = str(r.get("FORNECEDOR", "")).strip()[:22]

        linhas_html.append(f"""
        <tr>
            <td>#{r['#']}</td>
            <td class="col-nf">{r['NF']}</td>
            <td>{r['EMISSAO']}</td>
            <td>{checkin_curto}</td>
            <td class="celula-quadrada separador-dias" style="{estilo_dias(r['DIAS'])}">{r['DIAS']}</td>
            <td class="celula-quadrada" style="{estilo_curva(r['A'])}">{r['A']}</td>
            <td class="celula-quadrada" style="{estilo_curva(r['B'])}">{r['B']}</td>
            <td class="celula-quadrada" style="{estilo_curva(r['C'])}">{r['C']}</td>
            <td class="celula-quadrada" style="{estilo_curva(r['Z'])}">{r['Z']}</td>
            <td class="col-fornecedor" title="{r['FORNECEDOR']}">{fornecedor_curto}</td>
            <td class="col-obs">{r['OBS']}</td>
            <td>{status_badge}</td>
            <td>{tempo_str}</td>
            <td>{r['QTD_ITENS']}</td>
        </tr>
        """)

    tabela_completa = f"""
    <table class="tv-table">
        <thead>
            <tr>
                <th>#</th>
                <th>NF</th>
                <th>EMISSÃO</th>
                <th>CHECKIN</th>
                <th class="celula-quadrada separador-dias">DIAS</th>
                <th class="celula-quadrada">A</th>
                <th class="celula-quadrada">B</th>
                <th class="celula-quadrada">C</th>
                <th class="celula-quadrada">Z</th>
                <th style="text-align:left; padding-left:12px;">FORNECEDOR</th>
                <th style="text-align:left;">OBS</th>
                <th>STATUS</th>
                <th>TEMPO</th>
                <th>QTD. ITENS</th>
            </tr>
        </thead>
        <tbody>
            {''.join(linhas_html)}
        </tbody>
    </table>
    """
    st.markdown(tabela_completa, unsafe_allow_html=True)

renderizar_painel_tv()  
  
