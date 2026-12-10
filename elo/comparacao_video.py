"""Etapa 3: o que se fala, o que aparece na tela, o que se escreve e o que nos derrubou.

Responsável: Belarmino Neto.

H1, as ordens. Cada cena com texto lido pelo OCR é um documento da tela; cada
trecho da transcrição é um documento da fala. Os dois passam pelo mesmo
anonimizador e pelo mesmo analisador spaCy das etapas 1 e 2. Para cada corpus,
a participação de cada categoria (p_c = 100 * n_c / soma_j n_j) e o rho de
Spearman entre cada par: tela, fala, escrita (GitHub, etapa 1) e campo.
E a coincidência no tempo: das cenas cuja tela cita uma categoria, em quantas a
fala dita durante a cena cita a mesma?

H2, a tela muda na falha? A palestra é cortada em janelas de 30 s. Uma janela é
"de falha" se algum trecho falado nela cita uma categoria de problema. Em cada
janela, duas medidas da tela: a fração de amostras com código e as trocas de cena
por minuto. Falha contra o resto pelo Mann-Whitney da etapa 2, com o efeito
r = 1 - 2U / (n_1 n_2).
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from .categorias import ORDEM, ROTULOS
from .comparacao import br, spearman, tabela_md
from .comparacao_audio import mann_whitney, texto_p

COR = {"tela": "#a8371f", "fala": "#e8836a", "escrita": "#3d4a8f", "campo": "#0d6a78"}
NOMES = {"tela": "Tela (OCR das palestras)", "fala": "Fala (transcrição das palestras)",
         "escrita": "Escrita (GitHub)", "campo": "Campo (diário)"}
COR_TIPO = {"slide": "#3d4a8f", "codigo": "#18242b", "palestrante": "#e8836a"}
JANELA = 30.0           # s
PARES = [("tela", "fala"), ("tela", "escrita"), ("fala", "escrita"), ("tela", "campo"), ("fala", "campo")]


def documentos_da_tela(cenas, fonte, limpar):
    """Uma cena com texto vira um documento; `limpar` é o anonimizador da etapa 1."""
    return [{"id": f"{fonte}:{c['id']}", "fonte": fonte, "data": None, "prosa": limpar(c["texto"]), "codigo": "",
             "inicio": c["inicio"], "fim": c["fim"]} for c in cenas if c.get("texto")]


def ordens(corpora):
    """corpora: nome -> agregado (comparacao.agregar). Tabela de participação e posição, e o rho dos pares."""
    tabela = pd.DataFrame({f"n_{k}": v["categorias"] for k, v in corpora.items()}).reindex(ORDEM)
    for k in corpora:
        tabela[f"p_{k}"] = 100 * tabela[f"n_{k}"] / max(tabela[f"n_{k}"].sum(), 1)
        tabela[f"posicao_{k}"] = tabela[f"p_{k}"].rank(ascending=False, method="min").astype(int)
    rhos = {f"{a} x {b}": spearman(tabela[f"p_{a}"], tabela[f"p_{b}"]) for a, b in PARES if a in corpora and b in corpora}
    tabela.insert(0, "categoria", [ROTULOS[c] for c in tabela.index])
    return tabela.sort_values("p_tela", ascending=False), rhos


def coincidencia(cenas_tela, trechos_fala):
    """cenas_tela e trechos_fala: dicts com inicio, fim e categorias. Cenas com categoria e as que a fala repete."""
    com_categoria = [c for c in cenas_tela if c["categorias"]]
    iguais = 0
    for c in com_categoria:
        ditas = {cat for t in trechos_fala if t["inicio"] < c["fim"] and t["fim"] > c["inicio"] for cat in t["categorias"]}
        iguais += bool(ditas & set(c["categorias"]))
    return {"cenas_com_categoria": len(com_categoria), "fala_cita_a_mesma": iguais,
            "fracao": round(iguais / max(len(com_categoria), 1), 3)}


def janelas(fonte, amostras, trocas, trechos_fala, tamanho=JANELA):
    """Uma linha por janela de `tamanho` s: falha na fala, fração de código e trocas por minuto na tela."""
    fim = amostras[-1]["t"] if amostras else 0.0
    linhas = []
    for a in np.arange(0, fim - tamanho / 2, tamanho):
        b = a + tamanho
        dentro = [m for m in amostras if a <= m["t"] < b]
        if not dentro:
            continue
        falado = [t for t in trechos_fala if a <= (t["inicio"] + t["fim"]) / 2 < b]
        linhas.append({"fonte": fonte, "inicio": float(a), "falha": any(t["categorias"] for t in falado),
                       "trechos": len(falado), "codigo": sum(m["tipo"] == "codigo" for m in dentro) / len(dentro),
                       "camera": sum(m["tipo"] == "palestrante" for m in dentro) / len(dentro),
                       "trocas_por_minuto": 60 * sum(a <= t < b for t in trocas) / tamanho})
    return linhas


def tela_muda(linhas):
    """Mann-Whitney de cada medida da tela: janelas com falha na fala contra o resto."""
    df = pd.DataFrame(linhas)
    df = df[df.trechos > 0]                    # janela sem fala (aplauso, pergunta inaudível) fica fora
    saida = []
    for medida, rotulo in (("codigo", "fração de código na tela"), ("trocas_por_minuto", "trocas de cena por minuto")):
        com, sem = df[df.falha][medida], df[~df.falha][medida]
        u, p, r = mann_whitney(com, sem) if len(com) and len(sem) else (float("nan"),) * 3
        saida.append({"medida": rotulo, "media_com_falha": com.mean(), "media_sem_falha": sem.mean(),
                      "n_com": len(com), "n_sem": len(sem), "U": u, "p": p, "efeito_r": r})
    return pd.DataFrame(saida)


def grafico_ordens(tabela, rhos, caminho):
    lados = [k for k in ("tela", "fala", "escrita", "campo") if f"p_{k}" in tabela]
    fig, ax = plt.subplots(figsize=(13, 7.4))
    y, altura = np.arange(len(tabela)), 0.8 / len(lados)
    for i, lado in enumerate(lados):
        barras = ax.barh(y + (i - (len(lados) - 1) / 2) * altura, tabela[f"p_{lado}"], height=altura,
                         color=COR[lado], label=NOMES[lado],
                         hatch="///" if lado == "campo" else None, edgecolor="#f8fafa", linewidth=0)
        # a hachura separa o campo da escrita, cujas cores (as mesmas das etapas 1 e 2) ficam próximas
        ax.bar_label(barras, labels=[f"{br(v)}%" for v in tabela[f"p_{lado}"]], padding=3, fontsize=9)
    ax.set_yticks(y, tabela.categoria)
    ax.invert_yaxis()
    ax.set_xlim(0, 1.25 * tabela[[f"p_{k}" for k in lados]].max().max())
    ax.set_xlabel("participação entre as categorias citadas (%)")
    ax.set_title(f"Tela × fala × escrita × campo (ρ tela×fala = {br(rhos['tela x fala'], 2)}; "
                 f"tela×escrita = {br(rhos['tela x escrita'], 2)})", loc="left", fontsize=15)
    ax.legend(loc="lower right", frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(caminho, dpi=200)
    plt.close(fig)


def grafico_janelas(linhas, resultado, caminho):
    df = pd.DataFrame(linhas)
    df = df[df.trechos > 0]
    fig, eixos = plt.subplots(1, 2, figsize=(13, 5.2))
    for eixo, (medida, rotulo), linha in zip(eixos, (("codigo", "fração de código na tela"),
                                                     ("trocas_por_minuto", "trocas de cena por minuto")),
                                             resultado.itertuples()):
        grupos = [df[df.falha][medida], df[~df.falha][medida]]
        caixa = eixo.boxplot(grupos, tick_labels=[f"fala cita falha (n={len(grupos[0])})", f"o resto (n={len(grupos[1])})"],
                             showfliers=False, patch_artist=True, widths=0.55,
                             medianprops={"color": "#18242b", "linewidth": 2})
        for parte, cor in zip(caixa["boxes"], (COR["tela"], "#ccd6d9")):
            parte.set_facecolor(cor)
        for i, g in enumerate(grupos, 1):
            eixo.scatter(np.random.default_rng(i).normal(i, 0.05, len(g)), g, s=9, color="#18242b", alpha=0.35, zorder=3)
        eixo.set_title(rotulo, fontsize=14)
        eixo.set_xlabel(f"{texto_p(linha.p)}; r = {br(linha.efeito_r, 2)}", fontsize=12)
        eixo.spines[["top", "right"]].set_visible(False)
    fig.suptitle(f"A tela muda quando a fala é de falha? (janelas de {JANELA:.0f} s)", x=0.01, ha="left", fontsize=17)
    fig.tight_layout()
    fig.savefig(caminho, dpi=200)
    plt.close(fig)


def faixa(eixo, y, intervalos, rotulo):
    """Uma faixa horizontal colorida pelo tipo de quadro: intervalos = [(inicio, fim, tipo)]."""
    for a, b, tipo in intervalos:
        eixo.barh(y, b - a, left=a, height=0.62, color=COR_TIPO[tipo], linewidth=0)
    eixo.text(-0.01, y, rotulo, transform=eixo.get_yaxis_transform(), ha="right", va="center", fontsize=12)


def grafico_linha_do_tempo(linhas, trocas, caminho, titulo, marcas=None):
    """linhas: [(rótulo, intervalos)] de cima para baixo; trocas: [(rótulo, tempos)] em traços;
    marcas: tempos em que a fala cita uma categoria (pontos embaixo)."""
    from matplotlib.patches import Patch
    altura = 1.0 + 0.62 * (len(linhas) + len(trocas) + (1 if marcas is not None else 0))
    fig, ax = plt.subplots(figsize=(13, max(altura, 3.0)))
    y = 0
    for rotulo, intervalos in linhas:
        faixa(ax, y, intervalos, rotulo)
        y += 1
    for rotulo, tempos in trocas:
        ax.vlines(tempos, y - 0.3, y + 0.3, color="#a8371f", linewidth=1.6)
        ax.text(-0.01, y, rotulo, transform=ax.get_yaxis_transform(), ha="right", va="center", fontsize=12)
        y += 1
    if marcas is not None:
        ax.scatter(marcas, [y] * len(marcas), s=14, color="#0d6a78")
        ax.text(-0.01, y, "fala cita falha", transform=ax.get_yaxis_transform(), ha="right", va="center", fontsize=12)
        y += 1
    ax.set_ylim(y - 0.5, -0.5)
    ax.set_yticks([])
    ax.set_xlabel("tempo (s)")
    ax.set_title(titulo, loc="left", fontsize=15)
    fig.legend(handles=[Patch(color=c, label=t if t != "codigo" else "código") for t, c in COR_TIPO.items()],
               loc="lower center", ncol=3, frameon=False, fontsize=11)
    ax.spines[["top", "right", "left"]].set_visible(False)
    fig.tight_layout(rect=(0, 0.1, 1, 1))
    fig.savefig(caminho, dpi=200)
    plt.close(fig)


def relatorio(tabela, rhos, juntos, resultado_h2, extras):
    colunas = ["categoria", *[c for c in tabela.columns if c.startswith("p_")]]
    linhas = ["# Elo, etapa 3: relatório da tela", "", *[f"- {k}: {v}" for k, v in extras.items()], "",
              "## H1: as ordens", "", tabela_md(tabela[colunas].round(1)), "",
              *[f"- ρ {par} = {br(valor, 2)}" for par, valor in rhos.items()], "",
              f"- Coincidência no tempo: das {juntos['cenas_com_categoria']} cenas cuja tela cita uma categoria, "
              f"em {juntos['fala_cita_a_mesma']} a fala dita durante a cena cita a mesma ({br(100 * juntos['fracao'])}%).", "",
              "## H2: a tela muda quando a fala é de falha?", "", tabela_md(resultado_h2.round(4))]
    return "\n".join(linhas)
