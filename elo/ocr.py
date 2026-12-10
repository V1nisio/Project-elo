"""O texto da tela: OCR com o RapidOCR e o acerto contra o gabarito.

Responsável: Belarmino Neto.

O RapidOCR roda os modelos do PaddleOCR (PP-OCR) pelo ONNX Runtime, na CPU,
sem instalar nada fora do pip: os modelos vêm dentro do pacote. São três redes:
  detecção     acha as caixas de texto no quadro (DBNet)
  orientação   desvira a caixa de cabeça para baixo
  reconhecimento  lê cada caixa como uma sequência de caracteres (CRNN + CTC)
Cada linha lida vem com uma confiança de 0 a 1; abaixo de CONFIANCA_MIN fica fora.

Só um quadro por cena é lido (o quadro-chave que quadros.py gravou: a última
amostra antes da troca): a tela não muda dentro da cena, e o OCR custa de 0,5 a
3 s por quadro.

Troca de layout não é troca de slide: a FOSDEM alterna slide grande, câmera
grande e slide em tela cheia, e o mesmo slide em outra escala parece outra cena.
Duas cenas vizinhas do mesmo tipo cujo texto lido tem Jaccard >= 0,6 viram uma:
  J(A, B) = |A ∩ B| / |A ∪ B|, A e B os conjuntos de palavras das duas telas

Medida do acerto, contra o texto exato do gabarito:
  WER da tela = (S + D + I) / N, a mesma função da transcrição (transcricao.wer)
E é o texto que separa código de slide: se metade das linhas lidas (e pelo menos
duas) tem cara de código (=, parênteses, def, import, chave: valor...), a tela é
código; senão é slide, mesmo com fundo escuro (o palpite da imagem, quadros.py).
"""
import re

CONFIANCA_MIN = 0.5
# O modelo troca I maiúsculo e 1 por l minúsculo: "APl", "OpenAPl", "timeout=l0".
L_POR_I = re.compile(r"(?<=[A-Z]{2})l\b")
L_POR_UM = re.compile(r"(?<=\d)l|\bl(?=\d)")
CARA_DE_CODIGO = re.compile(r"[=(){}\[\];]|^\s*(?:def|import|from|for|if|try|except|return|class|const|let|var)\b"
                            r"|^\s*#|^\s*-?\s*[\w$.\"'-]+:(?:\s+\S|$)")      # a última parte: YAML e JSON (chave: valor)
MESMA_TELA = 0.6
_motor = []


def motor():
    """Carrega o RapidOCR uma vez só (os três modelos somam uns 15 MB)."""
    if not _motor:
        import logging
        from rapidocr_onnxruntime import RapidOCR
        logging.getLogger("RapidOCR").setLevel(logging.ERROR)
        _motor.append(RapidOCR())
    return _motor[0]


def corrigir(texto):
    """Só as duas trocas medidas no sintético: l depois de duas maiúsculas é I; l colado em dígito é 1."""
    return L_POR_UM.sub("1", L_POR_I.sub("I", texto))


def ler(imagem):
    """Linhas de texto do quadro, de cima para baixo; cada linha com a confiança do modelo."""
    resultado, _ = motor()(imagem)
    linhas = [(min(p[1] for p in caixa), min(p[0] for p in caixa), texto.strip(), float(confianca))
              for caixa, texto, confianca in (resultado or []) if float(confianca) >= CONFIANCA_MIN and texto.strip()]
    linhas.sort(key=lambda l: (round(l[0] / 12), l[1]))      # mesma linha (12 px) da esquerda para a direita
    return [{"texto": corrigir(texto), "confianca": round(c, 3)} for _, _, texto, c in linhas]


def parece_codigo(linhas):
    """Metade ou mais das linhas (e pelo menos duas) com sinal de código."""
    com_sinal = sum(bool(CARA_DE_CODIGO.search(l["texto"])) for l in linhas)
    return com_sinal >= 2 and com_sinal >= len(linhas) / 2


def ler_cenas(pasta, cenas, log=print):
    """Lê o quadro-chave de cada cena que não é câmera e corrige o tipo pelo texto lido."""
    import cv2
    for cena in cenas:
        cena["texto"], cena["confianca"] = "", None
        arquivo = pasta / f"{cena['id']}.png"
        if cena["tipo"] == "palestrante" or not arquivo.exists():
            continue
        linhas = ler(cv2.imread(str(arquivo)))
        cena["texto"] = "\n".join(l["texto"] for l in linhas)
        cena["confianca"] = round(sum(l["confianca"] for l in linhas) / len(linhas), 3) if linhas else None
        pelo_texto = "codigo" if parece_codigo(linhas) else "slide"
        if pelo_texto != cena["tipo"]:
            cena["tipo_pela_imagem"], cena["tipo"] = cena["tipo"], pelo_texto
        log(f"  {cena['id']} {cena['inicio']:7.1f} s  {cena['tipo']:11} {len(linhas):2} linhas  "
            f"{cena['texto'][:60].replace(chr(10), ' | ')}")
    return cenas


def jaccard(a, b):
    from .transcricao import palavras_normalizadas
    a, b = set(palavras_normalizadas(a)), set(palavras_normalizadas(b))
    return len(a & b) / len(a | b) if a | b else 0.0


def juntar_iguais(cenas):
    """Cenas vizinhas do mesmo tipo com o mesmo texto (troca de layout) viram uma só."""
    saida = []
    for cena in cenas:
        ultima = saida[-1] if saida else None
        if (ultima and cena["texto"] and ultima["tipo"] == cena["tipo"] != "palestrante"
                and jaccard(ultima["texto"], cena["texto"]) >= MESMA_TELA):
            ultima["fim"] = cena["fim"]
            ultima["juntadas"] = ultima.get("juntadas", 1) + 1
            if len(cena["texto"]) > len(ultima["texto"]):          # fica a leitura mais completa
                ultima.update(texto=cena["texto"], confianca=cena["confianca"], t_chave=cena["t_chave"])
            continue
        saida.append(dict(cena))
    return saida


def cena_do_gabarito(cenas_gabarito, t):
    return next((c for c in cenas_gabarito if c["inicio"] <= t < c["fim"]), cenas_gabarito[-1])


def avaliar(cenas_lidas, cenas_gabarito):
    """WER de cada cena lida contra o texto da cena do gabarito no mesmo instante, e o WER geral."""
    from .transcricao import palavras_normalizadas, wer
    linhas, erros, total = [], 0, 0
    for cena in cenas_lidas:
        certa = cena_do_gabarito(cenas_gabarito, cena["t_chave"])
        if not certa["texto"]:
            continue
        taxa, s, d, i, n = wer(certa["texto"], cena["texto"])
        erros, total = erros + s + d + i, total + n
        linhas.append({"cena": cena["id"], "gabarito": certa["id"], "tipo": certa["tipo"], "wer": round(taxa, 3),
                       "palavras": n, "lidas": len(palavras_normalizadas(cena["texto"]))})
    return {"wer": round(erros / max(total, 1), 3), "palavras": total, "por_cena": linhas}
