"""O que aparece na tela: troca de slide e tipo do quadro, com OpenCV.

Responsável: Theo Haiek.

O vídeo é lido com o OpenCV (cv2.VideoCapture) e amostrado a cada PASSO
segundos. Cada amostra é reduzida para 320 x 180, o bastante para comparar
quadros e barato na CPU. Na palestra da FOSDEM, só a região do quadro principal
entra (o layout tem a marca do evento e uma janela pequena da câmera).

Troca de cena, entre duas amostras seguidas a e b:
  histograma   distância de Bhattacharyya entre os histogramas de matiz e
               saturação (HSV, 18 x 8 faixas): d_B = raiz(1 - soma(raiz(h_a * h_b)))
               0 é igual, 1 não tem nada em comum. Pega troca de cor e de tipo.
  pixels       fração de pixels cuja diferença de cinza passa de 30 (em 255),
               depois de um borrão gaussiano que apaga o chiado. Pega o
               slide -> slide, em que o fundo é o mesmo e só o texto muda.
  troca        d_B > 0,25 ou pixels > 2%, e pelo menos 1 s depois da última.
Câmera para câmera não é troca de slide: entre dois quadros de palestrante só
o histograma vale (quem anda na frente da lousa mexe pixel o tempo todo).

Tipo do quadro, em dois passos:
  1. câmera ou tela, pela imagem. liso = fração de pixels em que o laplaciano
     (a segunda derivada da imagem, |d²I/dx² + d²I/dy²|) não passa de 2 níveis.
     Slide e código são desenhados por computador: grandes áreas sem variação
     nenhuma, mesmo com fundo em degradê. A câmera filma uma sala: tecido, gente,
     chiado do sensor. Nos 48 quadros conferidos a olho, câmera de 0,50 a 0,60 e
     tela de 0,64 a 0,93: liso < 0,62 -> palestrante.
  2. código ou slide, pelo texto. Fundo escuro (luz, o tom de cinza mais comum,
     abaixo de 100) dá um primeiro palpite de código, mas tema escuro de slide
     engana; quem decide é o OCR (ocr.py), pelas linhas com cara de código.
"""
import numpy as np

PASSO = 0.5               # s entre amostras
TAMANHO = (320, 180)
LIMIAR_HIST = 0.25
LIMIAR_PIXELS = 0.02
DIFERENCA = 30            # em 255
MINIMO = 1.0              # s entre duas trocas
LISO_MIN = 0.62          # abaixo disso é câmera
LAPLACIANO = 2           # níveis de cinza: "não varia"
LUZ_CODIGO = 100
TIPOS = ["slide", "codigo", "palestrante"]


def recortar(quadro, regiao):
    """regiao = (x0, y0, x1, y1) em fração da largura e da altura."""
    altura, largura = quadro.shape[:2]
    x0, y0, x1, y1 = regiao
    return quadro[int(y0 * altura):int(y1 * altura), int(x0 * largura):int(x1 * largura)]


def amostrar(caminho, passo=PASSO, regiao=(0, 0, 1, 1), ate=None):
    """(t, quadro BGR 320x180, recorte em resolução cheia) a cada `passo` segundos.

    Lê em sequência: grab() decodifica todo quadro, retrieve() só converte o que vai
    ser usado. Não usa seek: no webm AV1 da FOSDEM, o OpenCV diz que pulou para
    93,0 s mas entrega o quadro do keyframe anterior.
    """
    import cv2
    video = cv2.VideoCapture(str(caminho))
    if not video.isOpened():
        raise RuntimeError(f"o OpenCV não abriu {caminho}")
    fps = video.get(cv2.CAP_PROP_FPS) or 30
    n, proximo = 0, 0.0
    while video.grab():
        t = n / fps
        n += 1
        if ate is not None and t > ate:
            break
        if t + 1e-6 < proximo:
            continue
        ok, quadro = video.retrieve()
        if not ok:
            break
        proximo += passo
        grande = recortar(quadro, regiao)
        yield round(t, 2), cv2.resize(grande, TAMANHO, interpolation=cv2.INTER_AREA), grande


def para_ocr(grande, largura=1280):
    """O quadro-chave guardado para o OCR: até 1280 px de largura."""
    import cv2
    escala = min(1.0, largura / grande.shape[1])
    return cv2.resize(grande, None, fx=escala, fy=escala, interpolation=cv2.INTER_AREA) if escala < 1 else grande.copy()


def histograma(quadro):
    import cv2
    hsv = cv2.cvtColor(quadro, cv2.COLOR_BGR2HSV)
    h = cv2.calcHist([hsv], [0, 1], None, [18, 8], [0, 180, 0, 256])
    return cv2.normalize(h, h, 1, 0, cv2.NORM_L1)


def medidas(quadro):
    """liso, luz (o tom de cinza mais comum) e bordas de um quadro."""
    import cv2
    cinza = cv2.cvtColor(quadro, cv2.COLOR_BGR2GRAY)
    liso = (np.abs(cv2.Laplacian(cinza, cv2.CV_16S, ksize=1)) <= LAPLACIANO).mean()
    bordas = (cv2.Canny(cinza, 100, 200) > 0).mean()
    luz = int(np.bincount(cinza.ravel(), minlength=256).argmax())
    return {"liso": round(float(liso), 3), "luz": luz, "bordas": round(float(bordas), 4)}


def tipo(m):
    if m["liso"] < LISO_MIN:
        return "palestrante"
    return "codigo" if m["luz"] < LUZ_CODIGO else "slide"


def distancias(a, b):
    """(d_B dos histogramas, fração de pixels que mudaram) entre duas amostras."""
    import cv2
    d_b = cv2.compareHist(histograma(a), histograma(b), cv2.HISTCMP_BHATTACHARYYA)
    cinza_a, cinza_b = (cv2.GaussianBlur(cv2.cvtColor(q, cv2.COLOR_BGR2GRAY), (5, 5), 0) for q in (a, b))
    mudou = (cv2.absdiff(cinza_a, cinza_b) > DIFERENCA).mean()
    return float(d_b), float(mudou)


def analisar(amostras):
    """Percorre as amostras: tipo de cada uma, trocas, cenas e o quadro-chave de cada cena.

    O quadro-chave é a última amostra antes da troca: o slide já está completo
    (com todos os itens que aparecem aos poucos) e não está no meio da passagem.
    Devolve também {índice da cena: imagem} para o OCR.
    """
    saida, trocas, chaves, anterior = [], [], {}, None
    for t, quadro, grande in amostras:
        m = medidas(quadro)
        m.update(t=t, tipo=tipo(m))
        if anterior is not None:
            d_b, mudou = distancias(anterior[1], quadro)
            m.update(d_hist=round(d_b, 3), d_pixels=round(mudou, 4))
            camera = anterior[0]["tipo"] == m["tipo"] == "palestrante"
            passou = d_b > LIMIAR_HIST or (not camera and mudou > LIMIAR_PIXELS)
            if passou and t - (trocas[-1] if trocas else 0.0) >= MINIMO:
                chaves[len(trocas)] = para_ocr(anterior[2])
                trocas.append(t)
        saida.append(m)
        anterior = (m, quadro, grande)
    if anterior is not None:
        chaves[len(trocas)] = para_ocr(anterior[2])
    return {"amostras": saida, "trocas": trocas, "cenas": cenas(saida, trocas)}, chaves


def cenas(amostras, trocas):
    """Intervalos entre trocas, com o tipo que mais aparece e o instante do quadro-chave."""
    from collections import Counter
    fim = amostras[-1]["t"] + PASSO if amostras else 0.0
    limites = [0.0, *trocas, fim]
    saida = []
    for i, (a, b) in enumerate(zip(limites, limites[1:])):
        dentro = [m for m in amostras if a <= m["t"] < b]
        if not dentro:
            continue
        saida.append({"id": f"cena-{i + 1:03d}", "inicio": a, "fim": round(b, 2),
                      "tipo": Counter(m["tipo"] for m in dentro).most_common(1)[0][0], "t_chave": dentro[-1]["t"]})
    return saida


def gravar_chaves(chaves, pasta):
    """Os quadros-chave em PNG (sem perda, para o OCR), um por cena: cena-001.png..."""
    import cv2
    pasta.mkdir(parents=True, exist_ok=True)
    for antigo in pasta.glob("cena-*.png"):
        antigo.unlink()
    for i, imagem in chaves.items():
        cv2.imwrite(str(pasta / f"cena-{i + 1:03d}.png"), imagem)


def tipo_no_gabarito(cenas_gabarito, t):
    for c in cenas_gabarito:
        if c["inicio"] <= t < c["fim"]:
            return c["tipo"]
    return cenas_gabarito[-1]["tipo"]


def avaliar(resultado, gabarito, tolerancia=0.6, margem=0.3):
    """Acerto contra o gabarito: trocas (precisão, revocação, F1) e tipo de cada amostra.

    Uma troca achada vale se cair até `tolerancia` s de uma troca verdadeira ainda
    não usada. No tipo, amostras a menos de `margem` s de uma troca verdadeira
    ficam fora (o quadro pode estar no meio da passagem).
    """
    verdadeiras, usadas, certas = gabarito["trocas"], set(), 0
    for t in resultado["trocas"]:
        perto = [i for i, v in enumerate(verdadeiras) if i not in usadas and abs(t - v) <= tolerancia]
        if perto:
            usadas.add(perto[0])
            certas += 1
    precisao = certas / max(len(resultado["trocas"]), 1)
    revocacao = certas / max(len(verdadeiras), 1)
    f1 = 2 * precisao * revocacao / max(precisao + revocacao, 1e-9)
    confusao = {real: {achado: 0 for achado in TIPOS} for real in TIPOS}
    for m in resultado["amostras"]:
        if any(abs(m["t"] - v) < margem for v in verdadeiras):
            continue
        confusao[tipo_no_gabarito(gabarito["cenas"], m["t"])][m["tipo"]] += 1
    total = sum(sum(linha.values()) for linha in confusao.values())
    acerto = sum(confusao[k][k] for k in TIPOS) / max(total, 1)
    return {"trocas_verdadeiras": len(verdadeiras), "trocas_achadas": len(resultado["trocas"]), "certas": certas,
            "precisao": round(precisao, 3), "revocacao": round(revocacao, 3), "f1": round(f1, 3),
            "acerto_tipo": round(acerto, 3), "amostras_avaliadas": total, "confusao": confusao}
