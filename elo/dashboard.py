"""O dashboard: texto, áudio e vídeo num arquivo HTML só, que abre sem internet.

Responsável: Flasio Vinicius.

Tudo o que aparece aqui sai dos arquivos que o programa gravou em saida/ e do
manifesto das palestras: nenhum número é digitado à mão. As figuras entram no
próprio HTML em base64 (reduzidas para 1400 px de largura), sem CSS, fonte ou
script de fora: o arquivo funciona no pendrive, sem rede, em qualquer navegador.

Três abas, uma por etapa, e a quarta junta as três modalidades:
  Texto   etapa 1: comunidade (GitHub) x campo (diário da integração)
  Áudio   etapa 2: podcasts, sinal, transcrição; fala x escrita x campo
  Vídeo   etapa 3: palestras da FOSDEM; troca de slide, tipo do quadro, OCR; o som (transcrição e sinal)
  Juntas  as quatro ordens de categoria lado a lado e os rho de cada etapa
"""
import base64
import html
import io
import json

from .categorias import ORDEM, ROTULOS
from .comparacao import br


def imagem(caminho, largura=1400):
    """PNG em data URI, reduzido para o HTML não pesar."""
    from PIL import Image
    figura = Image.open(caminho)
    if figura.width > largura:
        figura = figura.resize((largura, round(figura.height * largura / figura.width)), Image.LANCZOS)
    buffer = io.BytesIO()
    figura.save(buffer, "PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode()


def ler(pasta, nome):
    arquivo = pasta / nome
    return json.loads(arquivo.read_text(encoding="utf-8")) if arquivo.exists() else None


def numero(valor, rotulo):
    return f'<div class="numero"><b>{valor}</b><span>{html.escape(rotulo)}</span></div>'


def figura(saida, nome, legenda):
    if not (saida / nome).exists():
        return f'<p class="falta">falta {nome}: rode o comando que o gera</p>'
    return f'<figure><img src="{imagem(saida / nome)}" alt="{html.escape(legenda)}"><figcaption>{html.escape(legenda)}</figcaption></figure>'


def tabela(cabecalho, linhas):
    topo = "".join(f"<th>{html.escape(c)}</th>" for c in cabecalho)
    corpo = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in linha) + "</tr>" for linha in linhas)
    return f"<table><thead><tr>{topo}</tr></thead><tbody>{corpo}</tbody></table>"


def rho_da_etapa1(saida):
    """O rho da etapa 1 vem do comparacao.csv (participações de comunidade e campo)."""
    import pandas as pd
    from .comparacao import spearman
    tabela_csv = pd.read_csv(saida / "comparacao.csv")
    return spearman(tabela_csv.p_comunidade, tabela_csv.p_campo)


def aba_texto(saida):
    comunidade, campo = ler(saida, "analise_comunidade.json"), ler(saida, "analise_campo.json")
    return ("<h2>Etapa 1: o que se escreve e o que nos derrubou</h2><div class='numeros'>"
            + numero(f"{comunidade['n_documentos']:,}".replace(",", "."), "issues do GitHub (6 projetos)")
            + numero(f"{campo['n_documentos']:,}".replace(",", "."), "blocos do diário da integração")
            + numero(br(rho_da_etapa1(saida), 2), "ρ de Spearman, comunidade × campo") + "</div>"
            + figura(saida, "categorias.png", "Participação das 10 categorias: comunidade × campo")
            + figura(saida, "logs.png", "Códigos de erro nos logs do motor da integração"))


def aba_audio(saida, dados):
    audio = ler(saida, "comparacao_audio.json")
    podcasts = ler(dados, "podcasts.json")
    horas = sum(e.get("duracao", 0) for e in podcasts["episodios"]) / 3600
    linhas = [[html.escape(l["medida"]), br(l["mediana_com_falha"], 2), br(l["mediana_sem_falha"], 2),
               "&lt; 0,001" if l["p"] < 0.001 else br(l["p"], 3), br(l["efeito_r"], 2)] for l in audio["fala_muda"]]
    return ("<h2>Etapa 2: o que se fala</h2><div class='numeros'>"
            + numero(str(len(podcasts["episodios"])), f"episódios de podcast, {br(horas, 1)} h")
            + numero(br(audio["rho"]["fala x escrita"], 2), "ρ fala × escrita")
            + numero(br(audio["rho"]["fala x campo"], 2), "ρ fala × campo") + "</div>"
            + figura(saida, "tres_corpus.png", "Fala, escrita e campo: participação das categorias")
            + "<h3>A fala muda quando o assunto é falha? (Mann-Whitney)</h3>"
            + tabela(["medida", "mediana com falha", "mediana no resto", "p", "r"], linhas)
            + figura(saida, "ritmo.png", "Ritmo, pausa e energia: trechos de falha × o resto"))


def aba_video(saida, dados):
    video, quadros, tela = ler(saida, "comparacao_video.json"), ler(saida, "quadros_sintetico.json"), ler(saida, "tela_sintetico.json")
    palestras = ler(dados, "palestras.json")["palestras"]
    nota = quadros["avaliacao"]
    fontes = [[html.escape(p["titulo"]), html.escape(", ".join(p["autores"])), f"{br(p['duracao'] / 60, 1)} min",
               f'<a href="{html.escape(p["url_evento"])}">{html.escape(p["url_evento"])}</a>', html.escape(p["licenca"] or "")]
              for p in palestras]
    h2 = [[html.escape(l["medida"]), br(l["media_com_falha"], 2), br(l["media_sem_falha"], 2),
           f"{l['n_com']} / {l['n_sem']}", "&lt; 0,001" if l["p"] < 0.001 else br(l["p"], 3), br(l["efeito_r"], 2)]
          for l in video["tela_muda"]]
    partes = ["<h2>Etapa 3: o que aparece na tela e o que se ouve</h2><div class='numeros'>",
              numero(str(len(palestras)), f"palestras da FOSDEM 2025, {br(sum(p['duracao'] for p in palestras) / 60, 1)} min"),
              numero(f"{nota['certas']}/{nota['trocas_verdadeiras']}", "trocas de cena achadas no vídeo sintético"),
              numero(f"{br(100 * nota['acerto_tipo'])}%", "tipo do quadro certo no sintético"),
              numero(f"{br(100 * tela['wer']['wer'])}%", "WER do OCR no sintético")]
    conferencia = ler(saida, "conferencia_tipos.json")
    if conferencia:
        partes.append(numero(f"{conferencia['certos']}/{conferencia['amostras']}",
                             "quadros reais sorteados com o tipo certo (conferência a olho)"))
    partes += ["</div>",
              figura(saida, "video_sintetico.png", "Vídeo sintético: o gabarito e o que o programa achou"),
              "<h3>As palestras</h3>", tabela(["título", "autor", "duração", "fonte", "licença"], fontes)]
    partes += [figura(saida, f"video_{p['id']}.png", f"{p['titulo']}: tipo da tela, trocas e fala de falha") for p in palestras]
    partes += som_das_palestras(saida, dados, palestras, video)
    partes += ["<h3>H2: a tela muda quando a fala é de falha? (janelas de 30 s, Mann-Whitney)</h3>",
               tabela(["medida da tela", "média com falha", "média no resto", "janelas", "p", "r"], h2),
               figura(saida, "video_janelas.png", "Código na tela e trocas por minuto: janelas de falha × o resto")]
    return "".join(partes)


def som_das_palestras(saida, dados, palestras, video):
    """A etapa 2 sobre o som do vídeo: transcrição (Whisper) e sinal (pausas, ritmo, energia)."""
    sinal = ler(saida, "sinal_palestras.json")
    if not sinal:
        return []
    linhas = []
    for p in palestras:
        m = sinal["palestras"][p["id"]]
        transcricao = ler(dados / "transcricoes", f"{p['id']}.json")
        trechos = len(transcricao["segmentos"]) if transcricao else "?"
        linhas.append([html.escape(p["titulo"].split(":")[0]), str(trechos), f"{100 * m['razao_de_fala']:.0f}%",
                       br(m["pausas_por_minuto"], 1), f"{br(m['pausa_media'], 2)} s", br(m["palavras_por_minuto"], 0),
                       f"{br(m['energia_db_fala'], 1)} dB"])
    partes = ["<h3>O som das palestras: transcrição e sinal (os módulos da etapa 2)</h3>",
              tabela(["palestra", "trechos transcritos", "fala", "pausas/min", "pausa média", "palavras/min", "energia"],
                     linhas),
              figura(saida, "onda_palestra.png", "Um minuto de palestra: a onda, a energia e as pausas")]
    if video.get("fala_muda"):
        h2 = [[html.escape(l["medida"]), br(l["mediana_com_falha"], 2), br(l["mediana_sem_falha"], 2),
               f"{l['n_com']} / {l['n_sem']}", "&lt; 0,001" if l["p"] < 0.001 else br(l["p"], 3), br(l["efeito_r"], 2)]
              for l in video["fala_muda"]]
        partes += ["<h3>A fala muda quando o assunto é falha? (trechos da transcrição, Mann-Whitney)</h3>",
                   tabela(["medida da fala", "mediana com falha", "mediana no resto", "trechos", "p", "r"], h2),
                   figura(saida, "video_ritmo.png", "Ritmo, pausa antes e energia: trechos de falha × o resto")]
    return partes


def aba_juntas(saida):
    video = ler(saida, "comparacao_video.json")
    audio = ler(saida, "comparacao_audio.json")
    por_categoria = {l["index"]: l for l in video["categorias"]}
    linhas = [[html.escape(ROTULOS[c]), *[f"{br(por_categoria[c][f'p_{k}'])}%" for k in ("tela", "fala", "escrita", "campo")]]
              for c in sorted(ORDEM, key=lambda c: -por_categoria[c]["p_tela"])]
    rhos = [[html.escape(par), br(valor, 2)] for par, valor in video["rho"].items()]
    rhos.append(["fala dos podcasts × escrita (etapa 2)", br(audio["rho"]["fala x escrita"], 2)])
    rhos.append(["comunidade × campo (etapa 1)", br(rho_da_etapa1(saida), 2)])
    junto = video["coincidencia"]
    return ("<h2>As três modalidades juntas</h2><div class='numeros'>"
            + numero(br(video["rho"]["tela x fala"], 2), "ρ tela × fala (mesmas palestras)")
            + numero(br(video["rho"]["tela x escrita"], 2), "ρ tela × escrita")
            + numero(f"{br(100 * junto['fracao'])}%", f"das {junto['cenas_com_categoria']} telas com categoria: a fala cita a mesma durante a tela")
            + "</div>" + figura(saida, "video_ordens.png", "Participação das categorias: tela, fala, escrita e campo")
            + "<div class='lado'>" + tabela(["categoria", "tela", "fala", "escrita", "campo"], linhas)
            + tabela(["par", "ρ de Spearman"], rhos) + "</div>")


ESTILO = """
body{margin:0;font-family:"Noto Sans","Segoe UI","DejaVu Sans",sans-serif;background:#eceff0;color:#18242b}
header{background:#18242b;color:#eceff0;padding:28px 48px 18px}
header small{font-family:"DejaVu Sans Mono",monospace;letter-spacing:.25em;color:#7fb7bf;font-size:12px}
header h1{font-size:44px;margin:8px 0 4px;font-weight:600}header p{margin:0;color:#c9d3d6}
nav{display:flex;gap:4px;padding:0 48px;background:#18242b}
nav button{background:#26353d;color:#c9d3d6;border:0;padding:10px 20px;font:inherit;cursor:pointer;border-radius:6px 6px 0 0}
nav button.ativa{background:#eceff0;color:#18242b;font-weight:600}
main{padding:12px 48px 48px;max-width:1400px}section{display:none}section.ativa{display:block}
h2{font-weight:500;font-size:28px}h3{font-weight:500;margin-top:28px}
.numeros{display:flex;gap:14px;flex-wrap:wrap;margin:8px 0 18px}
.numero{background:#fff;border:1px solid #d5dcde;border-radius:8px;padding:14px 18px;min-width:180px;flex:1}
.numero b{display:block;font-size:30px;font-weight:600;color:#0d6a78}.numero span{font-size:13px;color:#4b5b62}
figure{background:#f8fafa;border:1px solid #d5dcde;border-radius:8px;margin:14px 0;padding:10px}
figure img{width:100%;height:auto}figcaption{font-size:13px;color:#4b5b62;margin-top:4px}
table{border-collapse:collapse;background:#fff;margin:10px 0;font-size:14px}
th{font-family:"DejaVu Sans Mono",monospace;font-size:11px;letter-spacing:.12em;text-transform:uppercase;color:#4b5b62;
text-align:left;background:#f3f5f6}th,td{border:1px solid #d5dcde;padding:6px 10px}td a{color:#0d6a78}
.lado{display:flex;gap:24px;flex-wrap:wrap;align-items:flex-start}.falta{color:#a8371f}
footer{padding:0 48px 32px;font-size:12px;color:#4b5b62}
"""

SCRIPT = """
document.querySelectorAll('nav button').forEach(b=>b.onclick=()=>{
 document.querySelectorAll('nav button,section').forEach(e=>e.classList.remove('ativa'));
 b.classList.add('ativa');document.getElementById(b.dataset.aba).classList.add('ativa');});
"""


def gerar(saida, dados, destino):
    abas = [("texto", "Texto", aba_texto(saida)), ("audio", "Áudio", aba_audio(saida, dados)),
            ("video", "Vídeo", aba_video(saida, dados)), ("juntas", "As três juntas", aba_juntas(saida))]
    botoes = "".join(f'<button data-aba="{a}"{" class=ativa" if i == 3 else ""}>{t}</button>' for i, (a, t, _) in enumerate(abas))
    secoes = "".join(f'<section id="{a}"{" class=ativa" if i == 3 else ""}>{c}</section>' for i, (a, _, c) in enumerate(abas))
    pagina = f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"><title>Elo: texto, áudio e vídeo</title>
<meta name="viewport" content="width=device-width, initial-scale=1"><style>{ESTILO}</style></head>
<body><header><small>ETAPAS 1, 2 E 3 · TEXTO · ÁUDIO · VÍDEO</small><h1>Elo</h1>
<p>Quais problemas de integração entre sistemas se escrevem, se falam e se mostram, e quais nos derrubaram.</p></header>
<nav>{botoes}</nav><main>{secoes}</main>
<footer>Gerado por <code>python elo.py dashboard</code> a partir de saida/. Vídeos da FOSDEM 2025 sob
Creative Commons Attribution 2.0 Belgium; autores e links na aba Vídeo.</footer>
<script>{SCRIPT}</script></body></html>"""
    destino.write_text(pagina, encoding="utf-8")
    return destino
