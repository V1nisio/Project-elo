"""Coleta de palestras com licença aberta: a agenda da FOSDEM, o vídeo e a licença.

Responsável: Flasio Vinicius.

A FOSDEM publica a agenda de cada ano em XML (fosdem.org/<ano>/schedule/xml):
cada palestra traz título, trilha, autores, duração e os links do vídeo. Toda
gravação sai sob Creative Commons Attribution 2.0 Belgium (CC BY 2.0 BE), e a
licença é lida no rodapé da página de cada palestra, não suposta: se a página
não disser CC BY, a palestra não entra.

As mesmas regras das etapas 1 e 2:
1. Fonte por SISTEMA, nunca por problema. Entra a trilha inteira de APIs
   (APIs: GraphQL, OpenAPI, AsyncAPI), que é sobre como sistemas conversam; buscar
   "timeout" no título faria a amostra nascer com a resposta. Das que têm vídeo,
   as N primeiras da agenda, até 30 min cada: poucas e curtas, para rodar no notebook.
2. Baixou não é baixou certo. O tamanho tem de bater com o Content-Length, e o
   último segundo do vídeo tem de decodificar.
3. Queda de rede não perde trabalho: .part com Range, como o MP3 da etapa 2.

O vídeo fica em dados/video/ (fora do git: tamanho e direito de quem gravou).
No git sobe o manifesto dados/palestras.json: fonte, autor e licença de cada uma.
O áudio sai do vídeo em FLAC mono de 16 kHz, o formato da etapa 2.
"""
import json
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

import requests

from .coleta_audio import gravar, pedir

AGENDA = "https://fosdem.org/{ano}/schedule/xml"
ANO = 2025
TRILHA = "APIs"                       # a trilha "APIs: GraphQL, OpenAPI, AsyncAPI, and friends"
DURACAO_MAX = 30 * 60                 # s
LICENCA = re.compile(r"Creative Commons (Attribution[\w\s.-]*?Licen[cs]e)", re.IGNORECASE)
# O layout da FOSDEM: o quadro principal (slide ou câmera) ocupa esta região; o resto
# é a marca do evento e a câmera pequena. (x0, y0, x1, y1) em fração do quadro.
REGIAO_FOSDEM = (0.012, 0.022, 0.805, 0.775)


def duracao_em_segundos(texto):
    """A agenda dá "00:25" (horas:minutos)."""
    horas, minutos = (int(p) for p in (texto or "0:0").split(":")[:2])
    return 60 * (60 * horas + minutos)


def palestras(xml, trilha=TRILHA, ano=ANO):
    """As palestras da trilha que têm vídeo; o AV1 (webm) é 6 vezes menor que o MP4."""
    saida = []
    for ev in ET.fromstring(xml).iter("event"):
        if not (ev.findtext("track") or "").startswith(trilha):
            continue
        links = [l.get("href") or "" for l in ev.iter("link")]
        videos = [l for l in links if "video.fosdem.org" in l and l.endswith((".webm", ".mp4"))]
        if not videos:
            continue
        video = next((v for v in videos if v.endswith(".av1.webm")), videos[0])
        saida.append({
            "id": f"fosdem{ano % 100}-{ev.get('id')}", "titulo": " ".join((ev.findtext("title") or "").split()),
            "autores": [p.text for p in ev.iter("person")], "trilha": ev.findtext("track"),
            "data": (ev.findtext("date") or "")[:10], "duracao_agenda": duracao_em_segundos(ev.findtext("duration")),
            "url_evento": ev.findtext("url"), "url_video": video,
        })
    return saida


def selecionar(lista, maximo, duracao_max=DURACAO_MAX):
    """As N primeiras da agenda que cabem no tempo: a ordem é a do evento, não a do assunto."""
    return [p for p in lista if p["duracao_agenda"] <= duracao_max][:maximo]


def licenca(sessao, url_evento, log=print):
    """O texto da licença no rodapé da página da palestra (None se não houver)."""
    html = pedir(sessao, url_evento, log=log).text
    achada = LICENCA.search(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)))
    return f"Creative Commons {achada.group(1).strip()}" if achada else None


def baixar(sessao, url, final, log=print):
    """Baixa em .part; se já existe um pedaço, pede só o que falta (Range)."""
    if final.exists():
        return final
    parcial = final.with_name(final.name + ".part")
    ja = parcial.stat().st_size if parcial.exists() else 0
    r = pedir(sessao, url, headers={"Range": f"bytes={ja}-"} if ja else {}, stream=True, log=log)
    if ja and r.status_code != 206:           # o servidor ignorou o Range: recomeça
        ja = 0
    with open(parcial, "ab" if ja else "wb") as f:
        for bloco in r.iter_content(1 << 20):
            f.write(bloco)
    parcial.replace(final)
    return final


def conferir(p, caminho, esperado=None):
    """Tamanho contra o Content-Length e o último segundo decodificado (o arquivo não veio cortado)."""
    import av
    p["bytes"] = caminho.stat().st_size
    with av.open(str(caminho)) as c:
        p["duracao"] = round(c.duration / 1_000_000, 1)
        c.seek(int((p["duracao"] - 1) * 1_000_000))
        p["fim_decodifica"] = any(True for _ in zip(range(1), c.decode(video=0)))
    p["confere"] = bool(p["fim_decodifica"] and (esperado is None or p["bytes"] == esperado))
    return p["confere"]


def extrair_audio(video, destino):
    """A trilha de som em FLAC mono de 16 kHz. O PyAV decodifica o Opus do webm e reamostra.

    Não usa o decode_audio do faster-whisper: a versão 1.2.1 passa um argumento
    (metadata_errors) que o PyAV 19 não aceita mais.
    """
    import av
    import numpy as np
    import soundfile as sf
    if destino.exists():
        return destino
    reamostrador = av.AudioResampler(format="s16", layout="mono", rate=16_000)
    pedacos = []
    with av.open(str(video)) as c:
        for quadro in c.decode(audio=0):
            pedacos += [q.to_ndarray().ravel() for q in reamostrador.resample(quadro)]
    pedacos += [q.to_ndarray().ravel() for q in reamostrador.resample(None)]      # o que ficou no buffer
    tmp = destino.with_name(destino.stem + ".tmp.flac")
    sf.write(tmp, np.concatenate(pedacos), 16_000, subtype="PCM_16")
    tmp.replace(destino)
    return destino


def coletar(destino, pasta, maximo=3, so_listar=False, offline=False, ano=ANO, log=print):
    sessao = requests.Session()
    sessao.headers["User-Agent"] = "elo-etapa3 (projeto de disciplina)"
    pasta.mkdir(parents=True, exist_ok=True)
    copia = pasta / f"agenda_fosdem{ano}.xml"
    if offline and copia.exists():
        xml, origem = copia.read_bytes(), "(cópia local)"
    else:
        origem = AGENDA.format(ano=ano)
        xml = pedir(sessao, origem, log=log).content
        copia.write_bytes(xml)                # a cópia permite listar sem internet (--offline)
    lista = palestras(xml, ano=ano)
    escolhidas = selecionar(lista, maximo)
    log(f"agenda FOSDEM {ano}: trilha {TRILHA}, {len(lista)} palestras com vídeo, {len(escolhidas)} escolhidas")
    for p in escolhidas:
        p["licenca"] = None if offline else licenca(sessao, p["url_evento"], log)
        p["regiao"] = list(REGIAO_FOSDEM)
        log(f"  {p['id']}  {p['duracao_agenda'] // 60} min  {', '.join(p['autores'])}: {p['titulo'][:60]}")
        log(f"      licença: {p['licenca'] or '(não lida: --offline)'}")
    pacote = {"coletado_em": datetime.now(timezone.utc).isoformat(timespec="seconds"), "agenda": origem,
              "trilha": TRILHA, "palestras": escolhidas}
    if so_listar:
        gravar(destino, pacote)
        return pacote
    fora = [p["id"] for p in escolhidas if not (p["licenca"] or "").lower().startswith("creative commons attribution")]
    if fora:
        raise RuntimeError(f"sem licença CC BY confirmada: {fora}")
    for i, p in enumerate(escolhidas, 1):
        caminho = pasta / f"{p['id']}{'.webm' if p['url_video'].endswith('.webm') else '.mp4'}"
        esperado = int(sessao.head(p["url_video"], allow_redirects=True, timeout=60).headers.get("Content-Length", 0)) or None
        log(f"[{i}/{len(escolhidas)}] {p['id']}: baixando {esperado / 1e6 if esperado else 0:.0f} MB")
        baixar(sessao, p["url_video"], caminho, log)
        conferir(p, caminho, esperado)
        p["arquivo"] = caminho.name
        extrair_audio(caminho, pasta / f"{p['id']}.flac")
        log(f"    {p['bytes'] / 1e6:.0f} MB, {p['duracao'] / 60:.1f} min -> {'confere' if p['confere'] else 'NÃO CONFERE'}")
        gravar(destino, pacote)               # a cada palestra: nada se perde se cair
    return pacote


def reconferir(destino, pasta, log=print):
    """Confere, sem internet, os vídeos já baixados."""
    pacote = json.loads(destino.read_text(encoding="utf-8"))
    for p in pacote["palestras"]:
        caminho = pasta / p.get("arquivo", f"{p['id']}.webm")
        if not caminho.exists():
            p["confere"] = False
            log(f"  {p['id']}: FALTA o arquivo")
            continue
        conferir(p, caminho, p.get("bytes"))
        log(f"  {p['id']}: {p['bytes'] / 1e6:5.0f} MB  {p['duracao'] / 60:5.1f} min  último segundo decodifica: "
            f"{'sim' if p['fim_decodifica'] else 'NÃO'}  {'confere' if p['confere'] else 'NÃO CONFERE'}  ({p['licenca']})")
    return pacote
