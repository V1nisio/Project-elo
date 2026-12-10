"""Testes da etapa 3. Só quadros desenhados aqui e XML de mentira: nenhum vídeo real."""
import numpy as np
import pytest

from elo import coleta_video, comparacao_video, ocr, quadros, sintetico_video
from elo.categorias import ORDEM

FRASES = [{"id": f"fala-{i + 1:02d}", "categoria": c, "inicio": 6.0 * i, "fim": 6.0 * i + 5.0}
          for i, c in enumerate(ORDEM)]


def pequeno(quadro_rgb):
    """O quadro como o OpenCV entrega (BGR) e no tamanho da análise."""
    import cv2
    return cv2.resize(quadro_rgb[:, :, ::-1].copy(), quadros.TAMANHO, interpolation=cv2.INTER_AREA)


@pytest.fixture(scope="module")
def cenas():
    return sintetico_video.cenas(FRASES)


@pytest.fixture(scope="module")
def fontes():
    return sintetico_video.fontes()


def test_cenas_do_roteiro_cobrem_o_video_sem_buraco(cenas):
    assert cenas[0]["inicio"] == 0.0 and cenas[-1]["fim"] == FRASES[-1]["fim"]
    assert all(a["fim"] == b["inicio"] for a, b in zip(cenas, cenas[1:]))
    assert len(cenas) == sum(len(v) for v in sintetico_video.ROTEIRO.values())
    # a troca entre frases cai no meio da pausa: 5,0 s de fala, pausa até 6,0 -> troca em 5,5
    assert any(c["inicio"] == 5.5 for c in cenas)


def test_gabarito_tem_o_texto_exato_da_tela(cenas):
    for c in cenas:
        if c["tipo"] == "palestrante":
            assert c["texto"] == "" and c["categoria"] is None
        else:
            assert c["texto"].endswith(sintetico_video.RODAPE) and c["categoria"] in ORDEM


def test_tipo_do_quadro_pela_imagem(cenas, fontes):
    por_tipo = {c["tipo"]: c for c in cenas}
    achado = {t: quadros.tipo(quadros.medidas(pequeno(sintetico_video.desenhar(c, 1.0, fontes))))
              for t, c in por_tipo.items()}
    assert achado == {"slide": "slide", "codigo": "codigo", "palestrante": "palestrante"}


def test_liso_separa_camera_de_tela(cenas, fontes):
    slide = next(c for c in cenas if c["tipo"] == "slide")
    camera = quadros.medidas(pequeno(sintetico_video.camera(1.0)))["liso"]
    tela = quadros.medidas(pequeno(sintetico_video.desenhar(slide, 1.0, fontes)))["liso"]
    assert camera < quadros.LISO_MIN < tela


def test_slide_para_slide_so_os_pixels_pegam(cenas, fontes):
    slides = [c for c in cenas if c["tipo"] == "slide"]
    a, b = (pequeno(sintetico_video.desenhar(c, 1.0, fontes)) for c in slides[:2])
    d_hist, d_pixels = quadros.distancias(a, b)
    assert d_hist < quadros.LIMIAR_HIST          # mesmo fundo: o histograma quase não mexe
    assert d_pixels > quadros.LIMIAR_PIXELS      # mas o texto mudou


def test_laser_e_camera_nao_sao_troca(cenas, fontes):
    com_laser = next(c for c in cenas if c["categoria"] in sintetico_video.LASER and c["tipo"] == "slide")
    a, b = (pequeno(sintetico_video.desenhar(com_laser, t, fontes)) for t in (0.5, 1.5))
    d_hist, d_pixels = quadros.distancias(a, b)
    assert d_hist < quadros.LIMIAR_HIST and d_pixels < quadros.LIMIAR_PIXELS
    a, b = (pequeno(sintetico_video.camera(t)) for t in (0.5, 1.5))
    assert quadros.distancias(a, b)[0] < quadros.LIMIAR_HIST


def test_analisar_acha_as_trocas_e_guarda_um_quadro_por_cena(cenas, fontes):
    slides = [c for c in cenas if c["tipo"] == "slide"][:2]
    roteiro = [sintetico_video.desenhar(slides[0], 0, fontes)] * 4 + [sintetico_video.desenhar(slides[1], 0, fontes)] * 4 \
        + [sintetico_video.camera(t) for t in range(4)]
    amostras = ((i * 0.5, pequeno(q), q) for i, q in enumerate(roteiro))
    resultado, chaves = quadros.analisar(amostras)
    assert resultado["trocas"] == [2.0, 4.0]
    assert [c["tipo"] for c in resultado["cenas"]] == ["slide", "slide", "palestrante"]
    assert sorted(chaves) == [0, 1, 2]
    assert [c["t_chave"] for c in resultado["cenas"]] == [1.5, 3.5, 5.5]     # a última amostra antes da troca


def test_avaliar_conta_acerto_erro_e_perda():
    gabarito = {"trocas": [2.0, 6.0, 9.0], "cenas": [{"inicio": 0, "fim": 2, "tipo": "slide"},
                                                     {"inicio": 2, "fim": 6, "tipo": "codigo"},
                                                     {"inicio": 6, "fim": 9, "tipo": "slide"},
                                                     {"inicio": 9, "fim": 12, "tipo": "palestrante"}]}
    resultado = {"trocas": [2.5, 4.0, 9.0], "amostras": [{"t": 1.0, "tipo": "slide"}, {"t": 3.0, "tipo": "slide"}]}
    nota = quadros.avaliar(resultado, gabarito)
    assert (nota["certas"], nota["precisao"], nota["revocacao"]) == (2, 0.667, 0.667)
    assert nota["acerto_tipo"] == 0.5 and nota["confusao"]["codigo"]["slide"] == 1


def test_ocr_corrige_l_por_i_e_por_um():
    assert ocr.corrigir("daily quota of APl calls") == "daily quota of API calls"
    assert ocr.corrigir("timeout=l0)") == "timeout=10)"
    assert ocr.corrigir("all rules apply") == "all rules apply"


def test_cara_de_codigo():
    linha = lambda *ts: [{"texto": t} for t in ts]      # noqa: E731
    assert ocr.parece_codigo(linha("try:", "r = requests.post(url, timeout=10)", "except requests.Timeout:"))
    assert ocr.parece_codigo(linha("overlay: 1.0.0", "info:", "  title: Tag delete operations"))
    assert not ocr.parece_codigo(linha("Common use cases:", "remove private endpoints", "add extensions"))
    assert not ocr.parece_codigo(linha("x = 1"))           # uma linha só não basta


def test_troca_de_layout_com_o_mesmo_texto_vira_uma_cena():
    cenas = [{"id": "a", "inicio": 0, "fim": 10, "tipo": "slide", "texto": "Arazzo describes workflows steps",
              "confianca": 0.9, "t_chave": 9.5},
             {"id": "b", "inicio": 10, "fim": 20, "tipo": "slide", "texto": "Arazzo describes workflows and steps",
              "confianca": 0.9, "t_chave": 19.5},
             {"id": "c", "inicio": 20, "fim": 30, "tipo": "slide", "texto": "What is next in OpenAPI",
              "confianca": 0.9, "t_chave": 29.5}]
    juntas = ocr.juntar_iguais(cenas)
    assert [(c["inicio"], c["fim"]) for c in juntas] == [(0, 20), (20, 30)]
    assert juntas[0]["texto"] == "Arazzo describes workflows and steps"     # fica a leitura mais completa


def test_ocr_le_o_slide_desenhado(cenas, fontes):
    slide = next(c for c in cenas if c["tipo"] == "slide")
    lido = "\n".join(l["texto"] for l in ocr.ler(sintetico_video.desenhar(slide, 0, fontes)[:, :, ::-1].copy()))
    assert ocr.avaliar([{"id": "x", "t_chave": slide["inicio"], "texto": lido}], [slide])["wer"] <= 0.05


AGENDA = """<schedule><day><room><event id="1"><title>Intro to OpenAPI</title><track>APIs: GraphQL, OpenAPI</track>
<duration>00:25</duration><date>2025-02-02T09:30:00+01:00</date><url>https://fosdem.org/e1</url>
<persons><person>Ana</person></persons><links><link href="https://video.fosdem.org/x/e1.mp4"/>
<link href="https://video.fosdem.org/x/e1.av1.webm"/></links></event>
<event id="2"><title>Long panel on APIs</title><track>APIs: GraphQL, OpenAPI</track><duration>00:55</duration>
<url>https://fosdem.org/e2</url><links><link href="https://video.fosdem.org/x/e2.mp4"/></links></event>
<event id="3"><title>Kernel talk</title><track>Kernel</track><duration>00:20</duration><url>u</url>
<links><link href="https://video.fosdem.org/x/e3.mp4"/></links></event>
<event id="4"><title>No video</title><track>APIs</track><duration>00:20</duration><url>u</url><links/></event>
</room></day></schedule>"""


def test_agenda_da_fosdem_por_trilha_e_com_video():
    lista = coleta_video.palestras(AGENDA.encode(), ano=2025)
    assert [p["id"] for p in lista] == ["fosdem25-1", "fosdem25-2"]
    assert lista[0]["url_video"].endswith(".av1.webm")          # o AV1 é bem menor
    assert lista[0]["autores"] == ["Ana"] and lista[0]["duracao_agenda"] == 25 * 60
    assert [p["id"] for p in coleta_video.selecionar(lista, 3)] == ["fosdem25-1"]   # 55 min fica fora


def test_licenca_lida_no_rodape():
    rodape = "This work is licensed under the <a>Creative Commons Attribution 2.0 Belgium Licence</a>."
    achada = coleta_video.LICENCA.search(rodape.replace("<a>", "").replace("</a>", ""))
    assert achada and achada.group(1) == "Attribution 2.0 Belgium Licence"


def test_janelas_e_coincidencia():
    amostras = [{"t": t / 2, "tipo": "codigo" if t < 60 else "slide"} for t in range(120)]
    trechos = [{"inicio": 5, "fim": 9, "categorias": ["rede"]}, {"inicio": 40, "fim": 44, "categorias": []}]
    linhas = comparacao_video.janelas("p", amostras, [10.0, 20.0, 45.0], trechos)
    assert [(l["falha"], l["codigo"], l["trocas_por_minuto"]) for l in linhas] == [(True, 1.0, 4.0), (False, 0.0, 2.0)]
    cenas = [{"inicio": 0, "fim": 10, "categorias": ["rede"]}, {"inicio": 30, "fim": 50, "categorias": ["formato"]}]
    assert comparacao_video.coincidencia(cenas, trechos) == {"cenas_com_categoria": 2, "fala_cita_a_mesma": 1, "fracao": 0.5}


def test_ordens_iguais_dao_rho_um():
    base = {c: i + 1 for i, c in enumerate(ORDEM)}
    corpora = {k: {"categorias": base} for k in ("tela", "fala", "escrita", "campo")}
    _, rhos = comparacao_video.ordens(corpora)
    assert all(abs(r - 1) < 1e-9 for r in rhos.values())


def test_voz_do_windows_nao_quebra_fora_dele():
    from elo import sintetico_audio
    assert sintetico_audio.voz_instalada() is None or isinstance(sintetico_audio.voz_instalada(), str)


def test_dashboard_mostra_o_som_das_palestras(tmp_path):
    import json
    from elo import dashboard
    palestras = [{"id": "fosdem25-1", "titulo": "Uma palestra: subtítulo"}]
    video = {"fala_muda": [{"medida": "pausa antes (s)", "mediana_com_falha": 0.2, "mediana_sem_falha": 0.1,
                            "n_com": 3, "n_sem": 9, "p": 0.0004, "efeito_r": -0.3}]}
    assert dashboard.som_das_palestras(tmp_path, tmp_path, palestras, video) == []      # sem sinal: nada
    (tmp_path / "sinal_palestras.json").write_text(json.dumps({"palestras": {"fosdem25-1": {
        "razao_de_fala": 0.8, "pausas_por_minuto": 7.0, "pausa_media": 0.5, "palavras_por_minuto": 170.0,
        "energia_db_fala": -16.0}}, "segmentos": {}}))
    html = "".join(dashboard.som_das_palestras(tmp_path, tmp_path, palestras, video))
    assert "Uma palestra" in html and "170" in html and "&lt; 0,001" in html and "pausa antes" in html
