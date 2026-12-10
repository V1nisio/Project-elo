"""Vídeo sintético: uma palestra de mentira com gabarito, que roda sem internet.

Responsável: Theo Haiek.

O som é o sintético falado da etapa 2 (dados/sintetico_falado/limpo.flac): as 10
frases, uma por categoria, com o tempo de cada uma no gabarito. A imagem é
desenhada aqui, quadro a quadro, e cada cena tem gabarito também: quando começa,
quando acaba, o tipo do quadro (slide, código ou palestrante), a categoria do
que está escrito e o texto exato da tela.

Três armadilhas de propósito, as mesmas de uma palestra gravada:
  slide -> slide   o fundo é o mesmo, só o texto muda (o histograma quase não mexe)
  laser            um ponto vermelho anda sobre o slide (mexe, mas não é troca)
  palestrante      a "câmera" balança e tem chiado (mexe o tempo todo, nunca é troca)

O vídeo (H.264 + AAC, 1280x720, 10 quadros por segundo) fica em dados/video/,
fora do git; o gabarito sobe. Tudo é refeito com `python elo.py sintetico-video`.
"""
import json
from pathlib import Path

import numpy as np

LARGURA, ALTURA, FPS = 1280, 720, 10
FUNDO_SLIDE, TINTA, DESTAQUE = (236, 239, 240), (24, 36, 43), (13, 106, 120)
FUNDO_CODIGO, TINTA_CODIGO = (24, 36, 43), (214, 222, 226)
RODAPE = "Elo synthetic talk | systems integration"     # também está na tela, então entra no gabarito

# Uma entrada por frase do sintético falado: as cenas que aparecem enquanto ela é dita.
# (tipo, segundos depois do início da frase em que a cena começa; None = no meio da pausa anterior)
ROTEIRO = {
    "autenticacao": [("palestrante", None), ("slide", 2.0)],
    "limite_taxa": [("slide", None), ("codigo", 3.0)],
    "paginacao": [("slide", None)],
    "duplicidade": [("codigo", None)],
    "mapeamento": [("slide", None)],
    "formato": [("slide", None), ("codigo", 3.2)],
    "ordem": [("palestrante", None), ("slide", 2.4)],
    "silenciosa": [("slide", None)],
    "rede": [("codigo", None)],
    "ambiente": [("slide", None), ("palestrante", 3.0)],
}
LASER = {"paginacao", "silenciosa"}          # slides com o ponto do laser andando

SLIDES = {
    "autenticacao": ("After the deploy: 401 everywhere",
                     ["Unauthorized on every request", "the access token had expired", "refresh token never requested"]),
    "limite_taxa": ("The nightly sync and the rate limit",
                    ["HTTP 429 Too Many Requests", "daily quota of API calls", "throttle the batch"]),
    "paginacao": ("Reading accounts with offset pagination",
                  ["two pages came back swapped", "use a cursor instead", "keep a fixed page size"]),
    "mapeamento": ("The field mapping kept the old name",
                   ["custom field renamed in the CRM", "the old field name was still sent", "check the schema first"]),
    "formato": ("Day, month, year?",
                ["the date format differs", "02/03 is March 2 or February 3", "always send ISO 8601 in UTC"]),
    "ordem": ("Child before parent",
              ["the opportunity came before its parent account", "a race condition between parallel jobs",
               "put the child record in a queue"]),
    "silenciosa": ("Success, but nothing arrived",
                   ["the job returned 200 OK", "the records were lost silently", "no error at all in the logs"]),
    "ambiente": ("It worked in the sandbox",
                 ["production had another configuration", "same variable, other environment",
                  "compare the config before go-live"]),
}
CODIGO = {
    "limite_taxa": ["for batch in batches:", "    r = session.post(url, json=batch)",
                    "    if r.status_code == 429:  # rate limit", "        throttle(r.headers['X-RateLimit-Reset'])"],
    "duplicidade": ["# upsert by external id, never insert", "sf.Account.upsert(", "    'ERP_Id__c/' + customer.erp_id,",
                    "    {'Name': customer.name})", "# no external id: duplicate account"],
    "formato": ["from datetime import datetime", "# the ERP sends 02/03/2026, day first",
                "d = datetime.strptime(raw, '%d/%m/%Y')", "payload['Birthdate'] = d.date().isoformat()"],
    "rede": ["try:", "    r = requests.post(url, json=data, timeout=10)", "except requests.Timeout:",
             "    log.warning('503 Service Unavailable, retry later')"],
}


def fontes():
    """As fontes DejaVu que vêm dentro do matplotlib: as mesmas no Windows e no Linux."""
    import matplotlib
    from PIL import ImageFont
    pasta = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
    return {"titulo": ImageFont.truetype(str(pasta / "DejaVuSans-Bold.ttf"), 46),
            "texto": ImageFont.truetype(str(pasta / "DejaVuSans.ttf"), 34),
            "codigo": ImageFont.truetype(str(pasta / "DejaVuSansMono.ttf"), 30),
            "rodape": ImageFont.truetype(str(pasta / "DejaVuSans.ttf"), 20)}


def cenas(frases):
    """Junta o roteiro com o tempo das frases: lista de cenas com início, fim, tipo, categoria e texto."""
    saida = []
    for i, frase in enumerate(frases):
        comeco = 0.0 if i == 0 else round((frases[i - 1]["fim"] + frase["inicio"]) / 2, 2)
        for tipo, depois in ROTEIRO[frase["categoria"]]:
            inicio = comeco if depois is None else round(frase["inicio"] + depois, 2)
            if tipo == "palestrante":
                texto, categoria = "", None
            elif tipo == "codigo":
                texto, categoria = "\n".join([*CODIGO[frase["categoria"]], RODAPE]), frase["categoria"]
            else:
                titulo, itens = SLIDES[frase["categoria"]]
                texto, categoria = "\n".join([titulo, *itens, RODAPE]), frase["categoria"]
            saida.append({"inicio": inicio, "tipo": tipo, "categoria": categoria, "frase": frase["id"], "texto": texto})
    fim = frases[-1]["fim"]
    for atual, proxima in zip(saida, saida[1:] + [{"inicio": fim}]):
        atual["fim"] = proxima["inicio"]
    return [{"id": f"cena-{i + 1:02d}", **c} for i, c in enumerate(saida)]


def desenhar(cena, t, f):
    """Um quadro RGB (ALTURA x LARGURA x 3) da cena no instante t (segundos desde o início dela)."""
    from PIL import Image, ImageDraw
    if cena["tipo"] == "palestrante":
        return camera(t)
    escuro = cena["tipo"] == "codigo"
    imagem = Image.new("RGB", (LARGURA, ALTURA), FUNDO_CODIGO if escuro else FUNDO_SLIDE)
    d = ImageDraw.Draw(imagem)
    linhas = cena["texto"].split("\n")[:-1]           # a última linha é o rodapé
    if escuro:
        for i, linha in enumerate(linhas):
            d.text((90, 170 + 62 * i), linha, font=f["codigo"], fill=TINTA_CODIGO)
    else:
        d.rectangle((0, 0, LARGURA, 14), fill=DESTAQUE)
        d.text((90, 110), linhas[0], font=f["titulo"], fill=TINTA)
        for i, item in enumerate(linhas[1:]):
            d.ellipse((96, 262 + 80 * i, 110, 276 + 80 * i), fill=DESTAQUE)
            d.text((130, 248 + 80 * i), item, font=f["texto"], fill=TINTA)
    d.text((90, ALTURA - 60), RODAPE, font=f["rodape"],
           fill=(120, 130, 135) if not escuro else (90, 105, 112))
    if cena["categoria"] in LASER and not escuro:
        x, y = 700 + 260 * np.sin(0.9 * t), 420 + 90 * np.cos(1.3 * t)
        d.ellipse((x - 7, y - 7, x + 7, y + 7), fill=(230, 30, 30))
    return np.asarray(imagem)


def camera(t, semente=7):
    """A palestrante de mentira: parede em degradê, lousa, pessoa que balança e chiado de sensor."""
    from PIL import Image, ImageDraw
    y = np.linspace(0, 1, ALTURA)[:, None, None]
    parede = (np.array([118, 104, 92]) * (1 - y) + np.array([70, 62, 58]) * y) * np.ones((1, LARGURA, 1))
    imagem = Image.fromarray(parede.astype(np.uint8))
    d = ImageDraw.Draw(imagem)
    d.rectangle((140, 90, 700, 420), fill=(46, 72, 58))                     # a lousa
    x = 860 + 18 * np.sin(1.7 * t)                                         # balança devagar
    d.ellipse((x - 55, 210, x + 55, 340), fill=(214, 168, 140))            # rosto
    d.rectangle((x - 120, 345, x + 120, ALTURA), fill=(40, 44, 70))        # roupa
    d.rectangle((0, 600, LARGURA, ALTURA), fill=(92, 60, 40))              # a primeira fila
    rng = np.random.default_rng(semente + int(t * FPS))
    chiado = rng.normal(0, 6, (ALTURA, LARGURA, 3))
    return np.clip(np.asarray(imagem, dtype=np.float32) + chiado, 0, 255).astype(np.uint8)


def gerar(pasta_fala, destino_video, destino_gabarito):
    """Desenha os quadros, junta com a fala sintética e grava MP4 (H.264 + AAC) e o gabarito."""
    import av
    import soundfile as sf
    gabarito_fala = json.loads((pasta_fala / "gabarito.json").read_text(encoding="utf-8"))
    som, taxa = sf.read(pasta_fala / "limpo.flac", dtype="float32")
    lista = cenas(gabarito_fala["frases"])
    duracao = len(som) / taxa
    f = fontes()
    destino_video.parent.mkdir(parents=True, exist_ok=True)
    with av.open(str(destino_video), "w") as saida:
        video = saida.add_stream("libx264", rate=FPS)
        video.width, video.height, video.pix_fmt = LARGURA, ALTURA, "yuv420p"
        video.options = {"crf": "23", "preset": "veryfast"}
        audio = saida.add_stream("aac", rate=taxa)
        audio.layout = "mono"
        for n in range(int(duracao * FPS)):
            t = n / FPS
            cena = next(c for c in lista if c["inicio"] <= t < c["fim"] or c is lista[-1])
            quadro = av.VideoFrame.from_ndarray(desenhar(cena, t - cena["inicio"], f), format="rgb24")
            saida.mux(video.encode(quadro))
        for inicio in range(0, len(som), 1024):
            pedaco = som[inicio:inicio + 1024][None, :]
            quadro = av.AudioFrame.from_ndarray(pedaco, format="flt", layout="mono")
            quadro.sample_rate = taxa
            saida.mux(audio.encode(quadro))
        saida.mux(video.encode())
        saida.mux(audio.encode())
    pacote = {"video": destino_video.name, "largura": LARGURA, "altura": ALTURA, "fps": FPS,
              "duracao": round(duracao, 2), "audio": "dados/sintetico_falado/limpo.flac",
              "trocas": [c["inicio"] for c in lista[1:]], "cenas": lista}
    destino_gabarito.parent.mkdir(parents=True, exist_ok=True)
    destino_gabarito.write_text(json.dumps(pacote, ensure_ascii=False, indent=1), encoding="utf-8")
    return pacote
