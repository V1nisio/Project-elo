"""Elo: o que quebra entre dois sistemas. Etapa 1 lida em texto; etapa 2 ouvida em áudio;
etapa 3 vista em vídeo.

Cada subcomando chama o módulo de um integrante. Etapa 1:
  coletar    Flasio Vinicius   issues do GitHub pela API REST              elo/coleta.py
  campo      Flasio Vinicius   diário e logs da integração, anonimizados   elo/campo.py
  sintetico  Theo Haiek        casos sintéticos com os defeitos reais      elo/sintetico.py
  extrair    Theo Haiek        expressões regulares sobre um corpus        elo/padroes.py
  analisar   Belarmino Neto    spaCy: lemas, sintagmas, entidades          elo/analisador.py
  comparar   Belarmino Neto    comunidade x campo, gráficos e relatório    elo/comparacao.py
  tudo       a equipe          a etapa inteira, de ponta a ponta
Etapa 2:
  podcasts         Flasio Vinicius   API da Apple, RSS e MP3 conferidos   elo/coleta_audio.py
  sintetico-audio  Theo Haiek        falas sintéticas com 4 defeitos      elo/sintetico_audio.py
  sinal            Theo Haiek        energia, silêncio, pausas, ritmo     elo/sinal.py
  transcrever      Belarmino Neto    faster-whisper e WER                 elo/transcricao.py
  comparar-audio   Belarmino Neto    fala x escrita x campo; a fala muda? elo/comparacao_audio.py
Etapa 3:
  palestras        Flasio Vinicius   agenda da FOSDEM, vídeo e licença    elo/coleta_video.py
  dashboard        Flasio Vinicius   texto, áudio e vídeo num HTML        elo/dashboard.py
  sintetico-video  Theo Haiek        palestra sintética com gabarito      elo/sintetico_video.py
  quadros          Theo Haiek        troca de slide e tipo do quadro      elo/quadros.py
  ocr              Belarmino Neto    texto da tela e acerto do OCR        elo/ocr.py
  comparar-video   Belarmino Neto    tela x fala x escrita x campo        elo/comparacao_video.py
"""
import argparse
import json
import os
import sys
import time
from collections import Counter
from pathlib import Path

from elo import DADOS, SAIDA, campo, coleta, padroes, sintetico
from elo.categorias import ROTULOS
from elo.comparacao import br

PII = {"cpf", "telefone", "email", "segredo", "nome_repetido", "id_sf", "preenchimento", "chave_mod"}


def tabelas_largas():
    """pandas só carrega nos comandos que imprimem tabela (custa 1,2 s no começo)."""
    import pandas as pd
    pd.set_option("display.width", 200)
    pd.set_option("display.max_colwidth", 60)


def salvar(nome, dados):
    SAIDA.mkdir(exist_ok=True)
    (SAIDA / nome).write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")


def carregar(nome, args):
    """Documentos de um corpus. O de campo é lido na hora e nunca é gravado."""
    if nome == "comunidade":
        if not (DADOS / "comunidade.json").exists():   # a coleta bruta não vai para o git
            raise SystemExit("falta dados/comunidade.json: rode uma vez python elo.py coletar (cerca de 2 min)")
        return coleta.carregar(DADOS / "comunidade.json", getattr(args, "limite", None))["documentos"]
    if nome == "sintetico":
        arquivo = DADOS / "sintetico.json"
        return json.loads(arquivo.read_text(encoding="utf-8")) if arquivo.exists() else sintetico.gerar()
    if nome == "podcasts":
        return documentos_da_fala(getattr(args, "limite", None))
    if nome == "sintetico-falado":
        return documentos_do_sintetico_falado()
    exigir_campo(args)
    documentos, _, _ = campo.ler_diario(args.origem)
    return documentos


def exigir_campo(args):
    """O diário e os logs só existem no notebook da integração. Sem eles, nada roda nem é gravado:
    antes, o programa lia zero arquivos e sobrescrevia os números agregados de saida/ com zeros."""
    if not Path(args.origem).is_dir():
        raise SystemExit(f"o corpus de campo não está neste computador ({args.origem}); os números agregados "
                         f"em saida/ (campo_estatisticas.json, analise_campo.json) continuam valendo. "
                         f"Aponte a pasta com --origem ou ELO_CAMPO.")


FALA = DADOS / "sintetico_falado"
AUDIO = DADOS / "audio"
TRANSCRICOES = DADOS / "transcricoes"
VIDEO = DADOS / "video"                          # vídeos e o som deles: fora do git
TELAS = DADOS / "telas"                          # quadros-chave e texto lido das palestras: fora do git
GABARITO_VIDEO = DADOS / "sintetico_video" / "gabarito.json"


def texto_da_fala(texto):
    """Toda fala passa pelo anonimizador e depois pelos números falados ("four twenty nine" -> 429)."""
    texto, _ = padroes.anonimizar(texto)
    return padroes.normalizar_numeros_falados(texto)[0]


def mp3(ep):
    """O MP3 de um episódio; sem ele (fora do git, 746 MB), para com aviso em vez de um erro do libsndfile."""
    caminho = AUDIO / f"{ep['id']}.mp3"
    if not caminho.exists():
        raise SystemExit(f"o áudio dos podcasts não está neste computador ({caminho.name} em dados/audio/); "
                         "os números da etapa 2 em saida/ continuam valendo. Para baixar: python elo.py podcasts "
                         "(cerca de 746 MB).")
    return caminho


def episodios():
    return json.loads((DADOS / "podcasts.json").read_text(encoding="utf-8"))["episodios"]


def documentos_da_fala(limite=None):
    """Cada segmento da transcrição (uma frase, mais ou menos) é um documento."""
    documentos = []
    for ep in episodios():
        arquivo = TRANSCRICOES / f"{ep['id']}.json"
        if not arquivo.exists():
            continue
        pacote = json.loads(arquivo.read_text(encoding="utf-8"))
        documentos += [{"id": f"{ep['id']}:{i:04d}", "fonte": ep["fonte"], "data": ep["data"],
                        "prosa": texto_da_fala(s["texto"]), "codigo": ""} for i, s in enumerate(pacote["segmentos"])]
    return documentos[:limite]


def documentos_do_sintetico_falado(versao="limpo"):
    """As palavras transcritas voltam para a frase do gabarito pelo tempo em que foram ditas."""
    gabarito = json.loads((FALA / "gabarito.json").read_text(encoding="utf-8"))
    pacote = json.loads((FALA / f"transcricao_{versao}.json").read_text(encoding="utf-8"))
    palavras = [p for s in pacote["segmentos"] for p in s["palavras"]]
    documentos = []
    for f in gabarito["frases"]:
        dita = " ".join(p for a, b, p in palavras if f["inicio"] - 0.3 <= (a + b) / 2 <= f["fim"] + 0.3)
        documentos.append({"id": f["id"], "fonte": "sintetico-falado", "data": None, "esperada": f["categoria"],
                           "gabarito": f["texto"], "dita": dita, "prosa": texto_da_fala(dita), "codigo": ""})
    return documentos


def cmd_coletar(args):
    # Na demonstração ao vivo, --destino dados/demo.json preserva a coleta completa.
    pacote = coleta.coletar(Path(args.destino), args.max_por_fonte, args.comentarios,
                            token=os.environ.get("GITHUB_TOKEN"))
    abertas = sum(1 for c in pacote["conferencias"].values() if not c["fecha"])
    print(f"conferência geral: {len(pacote['conferencias']) - abertas} fontes fecham, {abertas} não fecham")


def cmd_campo(args):
    exigir_campo(args)
    documentos, mascaras, est = campo.ler_diario(args.origem)
    logs, mascaras_logs, est_logs = campo.ler_logs(args.origem)
    print(f"origem: {args.origem}")
    print(f"diário: {est['arquivos']} arquivos, {est['palavras']:,} palavras, {est['handoffs_datados']} handoffs "
          f"datados ({est['primeira_data']} a {est['ultima_data']}), {est['blocos']:,} blocos".replace(",", "."))
    print(f"logs:   {est_logs['arquivos']} arquivos, {est_logs['linhas']:,} linhas, {est_logs['linhas_de_erro']:,} "
          f"de erro, {est_logs['mensagens_distintas']} mensagens distintas".replace(",", "."))
    print("máscaras aplicadas antes de qualquer análise:")
    for tipo, n in (mascaras + mascaras_logs).most_common():
        print(f"  {tipo:15} {n:6}")
    salvar("campo_estatisticas.json", {"diario": est, "logs": est_logs,
                                       "mascaras": dict(mascaras + mascaras_logs)})


def cmd_sintetico(args):
    documentos = sintetico.gerar(args.n, args.semente)
    DADOS.mkdir(exist_ok=True)
    (DADOS / "sintetico.json").write_text(json.dumps(documentos, ensure_ascii=False, indent=1), encoding="utf-8")
    for d in documentos:
        print(f"{d['id']}  [{d['defeito']}]\n    {d['prosa']}")
    print(f"{len(documentos)} casos em dados/sintetico.json (semente {args.semente})")


def resumo_achados(achados, mostra_valores):
    por_tipo = Counter(a.tipo for a in achados)
    for tipo, n in por_tipo.most_common():
        linha = f"  {tipo:16} {n:6}"
        if tipo == "cpf" or (tipo == "chave_mod" and not mostra_valores):
            # no campo, a chave real (MOD-PAC-<id> aponta um paciente) aparece só como contagem por tipo
            linha += "   " + ", ".join(f"{k}: {v}" for k, v in Counter(a.detalhe for a in achados if a.tipo == tipo).items())
            repetidos = [v for v, q in Counter(a.valor for a in achados if a.tipo == "cpf").items() if q > 1]
            if tipo == "cpf" and repetidos:
                linha += f"; mesmo CPF em mais de um documento: {len(repetidos)}"
        elif mostra_valores or tipo not in PII:
            linha += "   " + ", ".join(f"{v} ({q})" for v, q in Counter(a.valor for a in achados if a.tipo == tipo).most_common(4))
        print(linha)
    return dict(por_tipo)


def cmd_extrair(args):
    documentos = carregar(args.corpus, args)
    if args.corpus == "sintetico":
        for d in documentos:
            achados = padroes.extrair(d["prosa"])
            limpo, _ = padroes.anonimizar(d["prosa"])
            print(f"\n{d['id']} [{d['defeito']}] {d['prosa']}")
            for a in achados:
                print(f"    {a.tipo:15} {a.valor:32} {a.detalhe}")
            print(f"    anonimizado: {limpo}")
    elif args.corpus == "sintetico-falado":
        for d in documentos:
            print(f"\n{d['id']} [{d['esperada']}] ouvido: {d['dita']}")
            print(f"    depois das regex: {d['prosa']}")
            for a in padroes.extrair(d["prosa"]):
                print(f"    {a.tipo:15} {a.valor:32} {a.detalhe}")
    elif args.corpus == "podcasts":
        trocas = sum(padroes.normalizar_numeros_falados(padroes.anonimizar(s["texto"])[0])[1]
                     for ep in episodios() if (TRANSCRICOES / f"{ep['id']}.json").exists()
                     for s in json.loads((TRANSCRICOES / f"{ep['id']}.json").read_text(encoding="utf-8"))["segmentos"])
        print(f"códigos HTTP ditos por extenso e trocados por dígitos: {trocas}")
    elif args.corpus == "comunidade":
        for d in documentos[:args.exemplos]:
            print(f"\n{d['fonte']} #{d['numero']}: {d['titulo']}")
            for a in padroes.extrair(d["prosa"] + "\n" + d["codigo"])[:8]:
                print(f"    {a.tipo:15} {a.valor[:40]:40} {a.detalhe}")
    achados = [a for d in documentos for a in padroes.extrair(d["prosa"] + "\n" + d.get("codigo", ""))]
    print(f"\n{args.corpus}: {len(documentos)} documentos, {len(achados)} achados")
    resultado = {"diario": resumo_achados(achados, args.corpus != "campo")}
    if args.corpus == "campo":                # campo: valores pessoais nunca aparecem, só contagem
        logs, _, _ = campo.ler_logs(args.origem)
        achados_logs = [a for d in logs for a in padroes.extrair(d["codigo"])]
        print(f"\nlogs do motor: {len(logs)} linhas de erro, {len(achados_logs)} achados")
        resultado["logs"] = resumo_achados(achados_logs, False)
    salvar(f"achados_{args.corpus}.json", resultado)


def resumos_dos_logs(logs):
    """Logs não têm prosa: categoria só pelas regex, sem passar pelo spaCy."""
    for d in logs:
        achados = padroes.extrair(d["codigo"])
        categorias = sorted(padroes.sinais_de_categoria(achados))
        yield {"id": d["id"], "fonte": "log", "data": None, "categorias": categorias,
               "mecanismos": {c: ["regex"] for c in categorias}, "n_tokens": 0,
               "lemas": [], "sintagmas": [], "entidades": [], "achados": achados}


def cmd_analisar(args):
    from elo.analisador import Analisador
    from elo.comparacao import agregar
    tabelas_largas()
    inicio = time.time()
    documentos = carregar(args.corpus, args)[:args.limite]
    analisador = Analisador("pt" if args.corpus in ("campo", "sintetico") else "en")
    if args.mostrar or args.doc:
        if args.corpus == "campo":
            print("campo não mostra texto: só números saem do diário (regra fixa do projeto)")
        else:
            escolhidos = [d for d in documentos if d["id"] == args.doc] if args.doc else documentos[:args.mostrar]
            for d in escolhidos:
                print(f"\n{d['id']}: {d['prosa'][:200]}")
                print(analisador.tabela(d["prosa"][:600]).to_string(index=False))
    sem_nomes = args.corpus == "campo"
    agregado = agregar(analisador.analisar(documentos, sem_nomes=sem_nomes), sem_nomes=sem_nomes)
    if args.corpus == "campo":
        logs, _, _ = campo.ler_logs(args.origem)
        agregado["logs"] = agregar(resumos_dos_logs(logs), sem_nomes=True)
    # Uma amostra (--limite) não pode substituir a análise completa que o comparar lê.
    arquivo = f"analise_{args.corpus}{'_amostra' if args.limite else ''}.json"
    salvar(arquivo, agregado)
    print(f"\n{args.corpus}: {agregado['n_documentos']} documentos, {agregado['n_tokens']:,} tokens, "
          f"{100 * agregado['cobertura']:.0f}% com categoria, {time.time() - inicio:.1f} s".replace(",", "."))
    print("categorias (documentos que citam):")
    for c, n in sorted(agregado["categorias"].items(), key=lambda x: -x[1]):
        print(f"  {ROTULOS[c]:32} {n:6}")
    print("lemas:", ", ".join(f"{t} ({n})" for t, n in agregado["lemas"][:15]))
    print("sintagmas:", ", ".join(f"{t} ({n})" for t, n in agregado["sintagmas"][:10]))
    print("entidades:", ", ".join(f"{t} ({n})" for t, n in agregado["entidades"][:8]))
    print(f"mecanismos: {agregado['mecanismos']}; marcações que só a forma literal achou: "
          f"{agregado['so_pela_forma']}; só a regex: {agregado['so_pela_regex']}")
    if args.corpus == "sintetico-falado":
        acertos = sum(d["esperada"] in r["categorias"] for d, r in zip(documentos, agregado["por_documento"]))
        print(f"categoria do gabarito achada na fala transcrita: {acertos} de {len(documentos)} frases")
    print(f"gravado em saida/{arquivo}")


def cmd_comparar(args):
    from elo import comparacao
    tabelas_largas()
    comunidade = json.loads((SAIDA / "analise_comunidade.json").read_text(encoding="utf-8"))
    de_campo = json.loads((SAIDA / "analise_campo.json").read_text(encoding="utf-8"))
    tabela, rho = comparacao.comparar(comunidade, de_campo)
    print(tabela.round(1).to_string(index=False))
    print(f"\nρ de Spearman = {comparacao.br(rho, 2)}  (1 = mesma ordem de prioridades; 0 = nenhuma relação)")
    tabela.round(2).to_csv(SAIDA / "comparacao.csv", index=False, encoding="utf-8")
    comparacao.grafico_categorias(tabela, rho, SAIDA / "categorias.png")
    semanal = comparacao.grafico_evolucao(de_campo, SAIDA / "evolucao_campo.png")
    semanal.index = semanal.index.strftime("%Y-%m-%d")          # os números por trás do mapa de calor
    semanal.round(1).to_csv(SAIDA / "evolucao_campo.csv", index_label="semana", encoding="utf-8")
    comparacao.grafico_termos(comunidade["lemas"], "Lemas mais frequentes: comunidade",
                              comparacao.COR["comunidade"], SAIDA / "termos_comunidade.png")
    comparacao.grafico_termos(de_campo["lemas"], "Lemas mais frequentes: campo",
                              comparacao.COR["campo"], SAIDA / "termos_campo.png")
    comparacao.grafico_termos(de_campo["logs"]["achados_valores"]["erro_plataforma"],
                              "Códigos de erro nos logs do motor", comparacao.COR["logs"], SAIDA / "logs.png", 8)
    extras = {}
    if (DADOS / "comunidade.json").exists():
        pacote = coleta.carregar(DADOS / "comunidade.json")
        extras["coleta"] = f"{pacote['coletado_em']}, {pacote['chamadas']} chamadas à API"
        extras.update({f"conferência {k}": f"{v['unicos']}/{v['esperado']} ({'fecha' if v['fecha'] else 'NÃO FECHA'})"
                       for k, v in pacote["conferencias"].items()})
    elif (SAIDA / "relatorio.md").exists():   # sem a coleta bruta (fica fora do git), vale o registro anterior
        anterior = (SAIDA / "relatorio.md").read_text(encoding="utf-8").split("## Coleta e proteção")[-1]
        extras.update(dict(linha[2:].split(": ", 1) for linha in anterior.splitlines()
                           if linha.startswith(("- coleta: ", "- conferência "))))
    if (SAIDA / "campo_estatisticas.json").exists():
        extras["máscaras no campo"] = json.loads((SAIDA / "campo_estatisticas.json").read_text(encoding="utf-8"))["mascaras"]
    texto = comparacao.relatorio(tabela, rho, comunidade, de_campo, de_campo["logs"], extras)
    (SAIDA / "relatorio.md").write_text(texto, encoding="utf-8")
    print("gravados em saida/: comparacao.csv, categorias.png, evolucao_campo.png e .csv, termos_*.png, logs.png, relatorio.md")


def cmd_tudo(args):
    if not (args.offline and (DADOS / "comunidade.json").exists()):
        cmd_coletar(args)
    for etapa, extra in ((cmd_campo, {}), (cmd_sintetico, {}), (cmd_analisar, {"corpus": "comunidade"}),
                         (cmd_analisar, {"corpus": "campo"}), (cmd_comparar, {})):
        print(f"\n===== {etapa.__name__[4:]} {extra.get('corpus', '')}")
        etapa(argparse.Namespace(**{**vars(args), **extra}))


def cmd_podcasts(args):
    from elo import coleta_audio
    destino = Path(args.destino)
    if args.conferir:
        pacote = coleta_audio.reconferir(destino, AUDIO)
    else:
        pacote = coleta_audio.coletar(destino, AUDIO, args.max_por_fonte, args.so_listar, args.offline)
    eps = pacote["episodios"]
    if "duracao" in eps[0]:
        print(f"conferência: {sum(e.get('confere', False) for e in eps)} de {len(eps)} episódios conferem; "
              f"{br(sum(e['duracao'] for e in eps) / 3600, 1)} h, {sum(e['bytes'] for e in eps) / 1e6:.0f} MB")
    else:
        print(f"{len(eps)} episódios escolhidos, {br(sum(e['duracao_rss'] for e in eps) / 3600, 1)} h no RSS; "
              f"gravado em {destino}")


def cmd_sintetico_audio(args):
    from elo import sintetico_audio
    if sintetico_audio.voz_instalada():
        pacote = sintetico_audio.gerar(FALA)
    else:                                      # Linux e macOS: sem a Zira, não regrava o que veio do Windows
        print(f"a voz {sintetico_audio.VOZ} (Windows) não está neste sistema: os arquivos gravados com ela "
              f"ficam como estão, e os números da etapa 2 continuam valendo\n")
        pacote = sintetico_audio.carregar(FALA)
    for f in pacote["frases"]:
        print(f"{f['id']} {f['inicio']:6.2f} a {f['fim']:6.2f} s  [{f['categoria']}]  {f['texto']}")
    print(f"pausas inseridas: {', '.join(br(b - a, 1) for a, b in pacote['pausas'])} s")
    print(f"versões em dados/sintetico_falado: {', '.join(v + '.flac' for v in pacote['versoes'])}")


def cmd_sinal(args):
    from elo import sinal
    from elo.coleta_audio import carregar_onda
    if args.corpus == "sintetico-falado":
        gabarito = json.loads((FALA / "gabarito.json").read_text(encoding="utf-8"))
        resultado = {}
        print(f"{'versão':13} {'duração':>8} {'fala':>6} {'pausas':>7} {'inseridas achadas':>18} {'energia':>9} {'zcr':>7}")
        for versao in gabarito["versoes"]:
            onda = carregar_onda(FALA / f"{versao}.flac")
            m = sinal.medir(onda)
            achadas = sinal.pausas(sinal.trechos_de_fala(onda))
            m["inseridas_achadas"] = sum(any(abs(a - p[0]) < 0.06 and abs(b - p[1]) < 0.06 for a, b in achadas)
                                         for p in gabarito["pausas"])
            resultado[versao] = m
            print(f"{versao:13} {m['duracao']:7.1f}s {100 * m['razao_de_fala']:5.0f}% {m['pausas']:7} "
                  f"{m['inseridas_achadas']:>13} de {len(gabarito['pausas'])} {m['energia_db_fala']:7.1f}dB "
                  f"{m['cruzamentos_por_zero']:7.3f}")
        sinal.grafico_onda(carregar_onda(FALA / "limpo.flac"), SAIDA / "onda_sintetico.png",
                           "Sintético falado: a onda e a energia", 30)
        salvar("sinal_sintetico.json", resultado)
        return
    if args.corpus == "palestras":            # etapa 3: o som das palestras, com as medidas da etapa 2
        resultado = {"palestras": {}, "segmentos": {}}
        escolhidas = palestras_escolhidas(args)
        for p in escolhidas:
            onda = carregar_onda(VIDEO / f"{p['id']}.flac")
            m = sinal.medir(onda)
            segmentos = ler_json(TRANSCRICOES / f"{p['id']}.json")["segmentos"]
            palavras = sum(len(s["palavras"]) for s in segmentos)
            m["palavras"] = palavras
            m["palavras_por_minuto"] = round(60 * palavras / m["fala"], 1) if m["fala"] else None
            resultado["palestras"][p["id"]] = m
            for i, medidas in enumerate(sinal.medir_segmentos(onda, segmentos)):
                resultado["segmentos"][f"{p['id']}:{i:04d}"] = medidas
            print(f"{p['id']:14} {m['duracao'] / 60:5.1f} min  fala {100 * m['razao_de_fala']:3.0f}%  "
                  f"{m['pausas_por_minuto']:5.1f} pausas/min (média {br(m['pausa_media'], 2)} s)  "
                  f"{m['palavras_por_minuto']:5.0f} palavras/min  energia {br(m['energia_db_fala'])} dB")
        if args.palestra:                     # demonstração: não substitui o arquivo completo
            return
        p = escolhidas[1] if len(escolhidas) > 1 else escolhidas[0]
        sinal.grafico_onda(carregar_onda(VIDEO / f"{p['id']}.flac", 60, 60), SAIDA / "onda_palestra.png",
                           f"Palestra real: 1 minuto de {p['titulo'].split(':')[0][:50]} ({', '.join(p['autores'])})")
        salvar("sinal_palestras.json", resultado)
        print(f"{len(resultado['segmentos'])} trechos medidos (ritmo, pausa antes, energia); "
              "gravados em saida/sinal_palestras.json e saida/onda_palestra.png")
        return
    eps = episodios()
    escolhidos = [eps[args.episodio - 1]] if args.episodio else eps
    resultado = {"episodios": {}, "segmentos": {}}
    for ep in escolhidos:
        onda = carregar_onda(mp3(ep))
        m = sinal.medir(onda)
        resultado["episodios"][ep["id"]] = {"fonte": ep["fonte"], **m}
        print(f"{ep['id']:18} {m['duracao'] / 60:5.1f} min  fala {100 * m['razao_de_fala']:3.0f}%  "
              f"{m['pausas_por_minuto']:5.1f} pausas/min (média {br(m['pausa_media'], 2)} s)  "
              f"energia {br(m['energia_db_fala'])} dB")
        arquivo = TRANSCRICOES / f"{ep['id']}.json"
        if arquivo.exists():
            segmentos = json.loads(arquivo.read_text(encoding="utf-8"))["segmentos"]
            for i, medidas in enumerate(sinal.medir_segmentos(onda, segmentos)):
                resultado["segmentos"][f"{ep['id']}:{i:04d}"] = medidas
    if args.episodio:                         # demonstração: não substitui o arquivo completo
        return
    sinal.grafico_onda(carregar_onda(AUDIO / f"{eps[0]['id']}.mp3", 60, 60), SAIDA / "onda_podcast.png",
                       f"Podcast real: 1 minuto de {eps[0]['titulo'][:48]}...")
    salvar("sinal_podcasts.json", resultado)
    print(f"{len(resultado['segmentos'])} segmentos medidos; gravado em saida/sinal_podcasts.json")


def cmd_transcrever(args):
    from elo import transcricao
    from elo.coleta_audio import carregar_onda
    if args.corpus == "sintetico-falado":
        gabarito = json.loads((FALA / "gabarito.json").read_text(encoding="utf-8"))
        referencia = " ".join(f["texto"] for f in gabarito["frases"])
        resultado = {}
        for versao in gabarito["versoes"]:
            inicio = time.time()
            onda = carregar_onda(FALA / f"{versao}.flac")
            segmentos = transcricao.transcrever(onda, args.modelo)
            hipotese = " ".join(s["texto"] for s in segmentos)
            taxa, s, d, i, n = transcricao.wer(referencia, hipotese)
            resultado[versao] = {"wer": taxa, "trocas": s, "perdidas": d, "inventadas": i, "palavras": n}
            (FALA / f"transcricao_{versao}.json").write_text(json.dumps(
                {"modelo": args.modelo, "segmentos": segmentos}, ensure_ascii=False, indent=1), encoding="utf-8")
            print(f"{versao:13} WER {br(100 * taxa)}%  (S {s}, D {d}, I {i} sobre N = {n})  {time.time() - inicio:.1f} s")
        limpo = json.loads((FALA / "transcricao_limpo.json").read_text(encoding="utf-8"))["segmentos"]
        print(f"\nlimpo, como o modelo {args.modelo} ouviu:\n  " + " ".join(s["texto"] for s in limpo))
        salvar(f"wer_sintetico_{args.modelo}.json", resultado)
        return
    if args.corpus == "palestras":            # etapa 3: a mesma transcrição, sobre o som do vídeo
        if args.trecho:
            p = palestras_escolhidas(args)[0]
            inicio = time.time()
            for s in transcricao.transcrever(carregar_onda(VIDEO / f"{p['id']}.flac", 60, args.trecho), args.modelo):
                print(f"  [{s['inicio']:5.1f} s] {s['texto']}")
            gasto = time.time() - inicio
            print(f"{p['titulo'][:70]}: {args.trecho} s em {gasto:.1f} s ({args.trecho / gasto:.1f}x o tempo real)")
            return
        for p in palestras_escolhidas(args):
            print(p["id"])
            transcricao.transcrever_episodio(VIDEO / f"{p['id']}.flac", TRANSCRICOES, args.modelo)
        return
    eps = episodios()
    if args.trecho:                           # demonstração: um pedaço real, transcrito ao vivo
        ep = eps[(args.episodio or 1) - 1]
        inicio = time.time()
        onda = carregar_onda(mp3(ep), 60, args.trecho)
        for s in transcricao.transcrever(onda, args.modelo):
            print(f"  [{s['inicio']:5.1f} s] {s['texto']}")
        gasto = time.time() - inicio
        print(f"{ep['titulo'][:70]}: {args.trecho} s transcritos em {gasto:.1f} s ({args.trecho / gasto:.1f}x o tempo real)")
        return
    for i, ep in enumerate(eps, 1):
        print(f"[{i}/{len(eps)}] {ep['id']}")
        transcricao.transcrever_episodio(AUDIO / f"{ep['id']}.mp3", TRANSCRICOES, args.modelo)


def cmd_comparar_audio(args):
    from elo import comparacao_audio as ca
    from elo.coleta_audio import carregar_onda

    def ler(nome):
        return json.loads((SAIDA / nome).read_text(encoding="utf-8"))

    fala, escrita, de_campo = ler("analise_podcasts.json"), ler("analise_comunidade.json"), ler("analise_campo.json")
    tabela, rhos = ca.tres_vias(fala, escrita, de_campo)
    print(tabela[["categoria", "p_fala", "p_escrita", "p_campo", "posicao_fala", "posicao_escrita", "posicao_campo"]]
          .round(1).to_string(index=False))
    for par, rho in rhos.items():
        print(f"ρ {par:16} = {br(rho, 2)}")
    medidas = ler("sinal_podcasts.json")["segmentos"]
    segmentos = [{"categorias": d["categorias"], **medidas[d["id"]]} for d in fala["por_documento"] if d["id"] in medidas]
    ritmo = ca.fala_muda(segmentos)
    print("\nA fala muda quando o assunto é falha? (Mann-Whitney, segmentos com e sem categoria)")
    print(ritmo.round(3).to_string(index=False))
    tabela.round(2).to_csv(SAIDA / "comparacao_audio.csv", index=False, encoding="utf-8")
    salvar("comparacao_audio.json", {"rho": rhos, "categorias": tabela.round(2).reset_index().to_dict("records"),
                                     "fala_muda": ritmo.to_dict("records")})
    ca.grafico_tres(tabela, rhos, SAIDA / "tres_corpus.png")
    ca.grafico_ritmo(segmentos, ritmo, SAIDA / "ritmo.png")
    ca.espectrograma(carregar_onda(FALA / "limpo.flac", 0, 12), SAIDA / "espectrograma.png",
                     "Espectrograma mel do sintético falado: o que o Whisper recebe")
    pacote = json.loads((DADOS / "podcasts.json").read_text(encoding="utf-8"))
    extras = {"fala": f"{len(pacote['episodios'])} episódios, {br(sum(e['duracao'] for e in pacote['episodios']) / 3600, 1)} h, "
                      f"{fala['n_documentos']} segmentos",
              "escrita": f"{escrita['n_documentos']} issues", "campo": f"{de_campo['n_documentos']} blocos do diário"}
    (SAIDA / "relatorio_audio.md").write_text(ca.relatorio(tabela, rhos, ritmo, extras), encoding="utf-8")
    print("gravados em saida/: comparacao_audio.csv, tres_corpus.png, ritmo.png, espectrograma.png, relatorio_audio.md")


def palestras_escolhidas(args):
    """As palestras do manifesto; com --palestra N, só a N-ésima."""
    lista = json.loads((DADOS / "palestras.json").read_text(encoding="utf-8"))["palestras"]
    return [lista[args.palestra - 1]] if getattr(args, "palestra", None) else lista


def videos(args):
    """(id, arquivo de vídeo, região) do que o comando vai olhar: o sintético ou as palestras."""
    if args.video == "sintetico":
        return [("sintetico", VIDEO / "sintetico.mp4", (0, 0, 1, 1))]
    return [(p["id"], VIDEO / p["arquivo"], tuple(p["regiao"])) for p in palestras_escolhidas(args)]


def ler_json(caminho):
    return json.loads(caminho.read_text(encoding="utf-8"))


def cmd_palestras(args):
    from elo import coleta_video
    destino = Path(args.destino)
    if args.conferir:
        pacote = coleta_video.reconferir(destino, VIDEO)
    else:
        pacote = coleta_video.coletar(destino, VIDEO, args.max, args.so_listar, args.offline)
    lista = pacote["palestras"]
    if "duracao" in lista[0]:
        print(f"conferência: {sum(p.get('confere', False) for p in lista)} de {len(lista)} vídeos conferem; "
              f"{br(sum(p['duracao'] for p in lista) / 60, 1)} min, {sum(p['bytes'] for p in lista) / 1e6:.0f} MB")
    else:
        print(f"{len(lista)} palestras escolhidas, {sum(p['duracao_agenda'] for p in lista) // 60} min na agenda; "
              f"gravado em {destino}")


def cmd_sintetico_video(args):
    from elo import sintetico_video
    if not (FALA / "limpo.flac").exists():
        raise SystemExit("falta dados/sintetico_falado/limpo.flac (python elo.py etapa2, item 3)")
    pacote = sintetico_video.gerar(FALA, VIDEO / "sintetico.mp4", GABARITO_VIDEO)
    for c in pacote["cenas"]:
        print(f"{c['id']}  {c['inicio']:6.2f} a {c['fim']:6.2f} s  {c['tipo']:11} {c['categoria'] or '':13} "
              f"{c['texto'].split(chr(10))[0][:50]}")
    print(f"{len(pacote['cenas'])} cenas, {len(pacote['trocas'])} trocas, {br(pacote['duracao'])} s; "
          f"vídeo em dados/video/sintetico.mp4 (fora do git), gabarito em dados/sintetico_video/gabarito.json")


def cmd_quadros(args):
    from collections import Counter
    from elo import comparacao_video as cv, quadros
    resumo = {}
    for vid, caminho, regiao in videos(args):
        inicio = time.time()
        resultado, chaves = quadros.analisar(quadros.amostrar(caminho, regiao=regiao, ate=args.ate))
        amostras, trocas = resultado["amostras"], resultado["trocas"]
        duracao = amostras[-1]["t"] + quadros.PASSO
        tipos = Counter(m["tipo"] for m in amostras)
        print(f"{vid}: {len(amostras)} amostras ({br(duracao / 60, 1)} min) em {time.time() - inicio:.0f} s; "
              f"{len(trocas)} trocas ({br(60 * len(trocas) / duracao, 2)} por minuto); "
              + ", ".join(f"{t} {100 * tipos[t] / len(amostras):.0f}%" for t in quadros.TIPOS))
        if args.ate:                           # demonstração: mostra e não grava
            for c in resultado["cenas"]:
                print(f"  {c['id']} {c['inicio']:6.1f} a {c['fim']:6.1f} s  {c['tipo']}")
            continue
        quadros.gravar_chaves(chaves, TELAS / vid)
        (TELAS / f"{vid}_quadros.json").write_text(json.dumps(resultado, ensure_ascii=False), encoding="utf-8")
        resumo[vid] = {"duracao": round(duracao, 1), "amostras": len(amostras), "trocas": len(trocas),
                       "tipos": {t: round(tipos[t] / len(amostras), 3) for t in quadros.TIPOS}}
        if vid == "sintetico":
            gabarito = ler_json(GABARITO_VIDEO)
            nota = quadros.avaliar(resultado, gabarito)
            print(f"contra o gabarito: {nota['certas']} de {nota['trocas_verdadeiras']} trocas achadas "
                  f"({nota['trocas_achadas']} apontadas; precisão {br(nota['precisao'], 2)}, revocação "
                  f"{br(nota['revocacao'], 2)}, F1 {br(nota['f1'], 2)}); tipo certo em "
                  f"{br(100 * nota['acerto_tipo'])}% de {nota['amostras_avaliadas']} amostras")
            print("confusão (linha = gabarito, coluna = achado):")
            for real, linha in nota["confusao"].items():
                print(f"  {real:12} " + "  ".join(f"{k} {v:3}" for k, v in linha.items()))
            salvar("quadros_sintetico.json", {**resultado, "avaliacao": nota})
            intervalos = lambda lista: [(c["inicio"], c["fim"], c["tipo"]) for c in lista]   # noqa: E731
            cv.grafico_linha_do_tempo([("gabarito", intervalos(gabarito["cenas"])), ("achado", intervalos(resultado["cenas"]))],
                                      [("trocas do gabarito", gabarito["trocas"]), ("trocas achadas", trocas)],
                                      SAIDA / "video_sintetico.png", "Vídeo sintético: o gabarito e o que o OpenCV achou")
    if resumo and args.video == "palestras" and not args.palestra:
        salvar("quadros_palestras.json", resumo)


def cmd_ocr(args):
    from elo import ocr
    for vid, _, _ in videos(args):
        arquivo = TELAS / f"{vid}_quadros.json"
        if not arquivo.exists():
            raise SystemExit(f"rode antes: python elo.py quadros --video {args.video}")
        cenas = ler_json(arquivo)["cenas"][:args.limite]
        inicio = time.time()
        print(f"{vid}: lendo {sum(c['tipo'] != 'palestrante' for c in cenas)} quadros-chave")
        lidas = ocr.ler_cenas(TELAS / vid, cenas)
        juntas = ocr.juntar_iguais(lidas)
        corrigidas = sum("tipo_pela_imagem" in c for c in lidas)
        print(f"{time.time() - inicio:.0f} s; {corrigidas} telas mudaram de tipo pelo texto (código ou slide); "
              f"{len(lidas) - len(juntas)} trocas de layout juntadas (mesmo texto): {len(juntas) - 1} trocas de tela")
        if args.limite:                        # demonstração: mostra e não grava
            continue
        pacote = {"cenas": juntas, "trocas": [c["inicio"] for c in juntas[1:]], "lidas": len(lidas)}
        (TELAS / f"{vid}_tela.json").write_text(json.dumps(pacote, ensure_ascii=False), encoding="utf-8")
        if vid == "sintetico":
            avaliar_ocr_sintetico(lidas, juntas)


def avaliar_ocr_sintetico(lidas, juntas):
    """WER do OCR, tipo depois do OCR e categoria achada no texto lido, contra o gabarito."""
    from elo import ocr
    from elo.analisador import Analisador
    from elo.comparacao import agregar
    gabarito = ler_json(GABARITO_VIDEO)
    nota = ocr.avaliar(lidas, gabarito["cenas"])
    print(f"\nWER da tela: {br(100 * nota['wer'])}% sobre {nota['palavras']} palavras do gabarito")
    for linha in nota["por_cena"]:
        if linha["wer"]:
            print(f"  {linha['cena']} ({linha['tipo']}): WER {br(100 * linha['wer'])}%")
    certas = [ocr.cena_do_gabarito(gabarito["cenas"], c["t_chave"]) for c in lidas]
    tipo_certo = sum(c["tipo"] == g["tipo"] for c, g in zip(lidas, certas))
    docs = [{"id": c["id"], "fonte": "sintetico", "prosa": padroes.anonimizar(c["texto"])[0], "codigo": ""}
            for c in lidas if c["texto"]]
    esperadas = {c["id"]: g["categoria"] for c, g in zip(lidas, certas)}
    resumos = list(Analisador("en").analisar(docs))
    achadas = sum(esperadas[r["id"]] in r["categorias"] for r in resumos)
    print(f"tipo da cena depois do OCR: {tipo_certo} de {len(lidas)}; categoria do gabarito achada no texto lido: "
          f"{achadas} de {len(resumos)} telas")
    salvar("tela_sintetico.json", {"wer": nota, "tipo_certo": tipo_certo, "cenas": len(lidas),
                                   "categoria_achada": achadas, "telas_com_texto": len(resumos),
                                   "trocas_depois_de_juntar": len(juntas) - 1,
                                   "analise": agregar(resumos)["categorias"]})


def cmd_comparar_video(args):
    from elo import comparacao_video as cv
    from elo.analisador import Analisador
    from elo.comparacao import agregar
    tabelas_largas()
    lista = palestras_escolhidas(args)
    analisador = Analisador("en")
    tela_docs, fala_docs, por_palestra = [], [], {}
    for p in lista:
        tela = ler_json(TELAS / f"{p['id']}_tela.json")
        fala = ler_json(TRANSCRICOES / f"{p['id']}.json")["segmentos"]
        tela_docs += cv.documentos_da_tela(tela["cenas"], p["id"], lambda t: padroes.anonimizar(t)[0])
        fala_docs += [{"id": f"{p['id']}:{i:04d}", "fonte": p["id"], "data": None, "prosa": texto_da_fala(s["texto"]),
                       "codigo": "", "inicio": s["inicio"], "fim": s["fim"]} for i, s in enumerate(fala)]
        por_palestra[p["id"]] = tela
    resumos = {"tela": list(analisador.analisar(tela_docs)), "fala": list(analisador.analisar(fala_docs))}
    corpora = {nome: agregar(r) for nome, r in resumos.items()}
    salvar("analise_palestras_tela.json", corpora["tela"])
    salvar("analise_palestras_fala.json", corpora["fala"])
    corpora["escrita"] = ler_json(SAIDA / "analise_comunidade.json")
    corpora["campo"] = ler_json(SAIDA / "analise_campo.json")
    tabela, rhos = cv.ordens(corpora)
    print(tabela[["categoria", *[f"p_{k}" for k in corpora], *[f"posicao_{k}" for k in corpora]]].round(1).to_string(index=False))
    for par, rho in rhos.items():
        print(f"ρ {par:16} = {br(rho, 2)}")
    # cada documento de volta ao seu tempo, agora com as categorias
    com_tempo = {nome: [{**d, "categorias": r["categorias"]} for d, r in zip(docs, resumos[nome])]
                 for nome, docs in (("tela", tela_docs), ("fala", fala_docs))}
    juntos, linhas, resumo = {"cenas_com_categoria": 0, "fala_cita_a_mesma": 0}, [], {}
    for p in lista:
        cenas = [d for d in com_tempo["tela"] if d["fonte"] == p["id"]]
        trechos = [d for d in com_tempo["fala"] if d["fonte"] == p["id"]]
        c = cv.coincidencia(cenas, trechos)
        juntos = {k: juntos[k] + c[k] for k in juntos}
        amostras = ler_json(TELAS / f"{p['id']}_quadros.json")["amostras"]
        tela = por_palestra[p["id"]]
        tipos = {c["id"]: c["tipo"] for c in tela["cenas"]}
        for m in amostras:                     # o tipo decidido pelo OCR vale para a cena inteira
            cena = next((c for c in tela["cenas"] if c["inicio"] <= m["t"] < c["fim"]), None)
            if cena and m["tipo"] != "palestrante":
                m["tipo"] = tipos[cena["id"]]
        linhas += cv.janelas(p["id"], amostras, tela["trocas"], trechos)
        duracao = amostras[-1]["t"] + 0.5
        resumo[p["id"]] = {"minutos": round(duracao / 60, 1), "trocas": len(tela["trocas"]),
                           "trocas_por_minuto": round(60 * len(tela["trocas"]) / duracao, 2),
                           **{t: round(sum(m["tipo"] == t for m in amostras) / len(amostras), 3)
                              for t in ("slide", "codigo", "palestrante")},
                           "telas_com_texto": len(cenas), "telas_com_categoria": c["cenas_com_categoria"]}
        cv.grafico_linha_do_tempo([("tela", [(c["inicio"], c["fim"], c["tipo"]) for c in tela["cenas"]])],
                                  [("trocas", tela["trocas"])], SAIDA / f"video_{p['id']}.png",
                                  f"{p['titulo'].split(':')[0][:60]} ({', '.join(p['autores'])}, FOSDEM 2025, CC BY 2.0 BE)",
                                  marcas=[(d["inicio"] + d["fim"]) / 2 for d in trechos if d["categorias"]])
    for vid, r in resumo.items():
        print(f"{vid}: {r['minutos']} min, {r['trocas']} trocas de tela ({br(r['trocas_por_minuto'], 2)}/min); "
              f"slide {100 * r['slide']:.0f}%, código {100 * r['codigo']:.0f}%, câmera {100 * r['palestrante']:.0f}%")
    juntos["fracao"] = round(juntos["fala_cita_a_mesma"] / max(juntos["cenas_com_categoria"], 1), 3)
    print(f"\ncoincidência no tempo: das {juntos['cenas_com_categoria']} cenas cuja tela cita uma categoria, "
          f"em {juntos['fala_cita_a_mesma']} a fala dita durante a cena cita a mesma ({br(100 * juntos['fracao'])}%)")
    h2 = cv.tela_muda(linhas)
    print(f"\nA tela muda quando a fala é de falha? (Mann-Whitney, {len(linhas)} janelas de {cv.JANELA:.0f} s)")
    print(h2.round(3).to_string(index=False))
    cv.grafico_ordens(tabela, rhos, SAIDA / "video_ordens.png")
    cv.grafico_janelas(linhas, h2, SAIDA / "video_janelas.png")
    fala_muda = audio_das_palestras(com_tempo["fala"])
    extras = {"palestras": f"{len(lista)} da FOSDEM 2025, {br(sum(p['duracao'] for p in lista) / 60, 1)} min, CC BY 2.0 BE",
              "tela": f"{len(tela_docs)} telas com texto", "fala": f"{len(fala_docs)} trechos transcritos",
              "escrita": f"{corpora['escrita']['n_documentos']} issues", "campo": f"{corpora['campo']['n_documentos']} blocos do diário"}
    salvar("comparacao_video.json", {"rho": rhos, "categorias": tabela.round(4).reset_index().to_dict("records"),
                                     "coincidencia": juntos, "tela_muda": h2.to_dict("records"),
                                     "janelas": len(linhas), "extras": extras, "por_palestra": resumo,
                                     "fala_muda": fala_muda.to_dict("records") if fala_muda is not None else None,
                                     "cobertura": {k: round(corpora[k]["cobertura"], 3) for k in ("tela", "fala")}})
    relatorio = cv.relatorio(tabela, rhos, juntos, h2, extras)
    if fala_muda is not None:
        relatorio += ("\n## O som das palestras: a fala muda quando o assunto é falha?\n\n"
                      "Mesmas medidas e mesmo teste da etapa 2 (sinal.py e comparacao_audio.py), "
                      "por trecho da transcrição:\n\n| medida | mediana com falha | mediana no resto | trechos | p | r |\n"
                      "|---|---|---|---|---|---|\n"
                      + "".join(f"| {l.medida} | {br(l.mediana_com_falha, 2)} | {br(l.mediana_sem_falha, 2)} | "
                                f"{l.n_com} / {l.n_sem} | {br(l.p, 3)} | {br(l.efeito_r, 2)} |\n"
                                for l in fala_muda.itertuples()))
    (SAIDA / "relatorio_video.md").write_text(relatorio, encoding="utf-8")
    print("gravados em saida/: video_ordens.png, video_janelas.png, video_ritmo.png, video_<palestra>.png, "
          "relatorio_video.md")


def audio_das_palestras(trechos):
    """Etapa 2 sobre o som do vídeo: ritmo, pausa antes e energia dos trechos que citam falha contra o resto."""
    from elo import comparacao_audio as ca
    arquivo = SAIDA / "sinal_palestras.json"
    medidas = ler_json(arquivo)["segmentos"] if arquivo.exists() else {}
    segmentos = [{"categorias": t["categorias"], **medidas[t["id"]]} for t in trechos if t["id"] in medidas]
    if not segmentos:
        print("\nsem saida/sinal_palestras.json com trechos: rode antes python elo.py sinal --corpus palestras")
        return None
    resultado = ca.fala_muda(segmentos)
    print(f"\nA fala muda quando o assunto é falha? (Mann-Whitney, {len(segmentos)} trechos das palestras)")
    print(resultado.round(3).to_string(index=False))
    ca.grafico_ritmo(segmentos, resultado, SAIDA / "video_ritmo.png",
                     "O som das palestras: a fala muda quando o assunto é falha? (trechos da transcrição)")
    return resultado


def cmd_dashboard(args):
    from elo import dashboard
    caminho = dashboard.gerar(SAIDA, DADOS, SAIDA / "dashboard.html")
    print(f"dashboard em {caminho} ({caminho.stat().st_size / 1e6:.1f} MB, abre sem internet)")
    if args.abrir:
        import webbrowser
        webbrowser.open(caminho.as_uri())


MENU1 = [   # etapa 1 (python elo.py etapa1): o roteiro da demonstração
    ("coletar   coleta pequena ao vivo, 20 issues por fonte",
     ["coletar", "--max-por-fonte", "20", "--comentarios", "0", "--destino", "dados/demo.json"]),
    ("campo     diário e logs da integração, só números", ["campo"]),
    ("sintetico os 17 casos sintéticos", ["sintetico"]),
    ("extrair   regex no sintético", ["extrair", "--corpus", "sintetico"]),
    ("extrair   regex no campo", ["extrair", "--corpus", "campo"]),
    ("analisar  spaCy no sintético, token a token do sint-016", ["analisar", "--corpus", "sintetico", "--doc", "sint-016"]),
    ("analisar  spaCy em 100 issues da comunidade", ["analisar", "--corpus", "comunidade", "--limite", "100"]),
    ("comparar  comunidade x campo, gráficos e relatório", ["comparar"]),
]
MENU2 = [   # etapa 2 (python elo.py etapa2): o roteiro da demonstração
    ("podcasts      a API da Apple e o RSS ao vivo, sem baixar",
     ["podcasts", "--max-por-fonte", "2", "--so-listar", "--destino", "dados/demo_podcasts.json"]),
    ("podcasts      confere os 20 MP3 baixados", ["podcasts", "--conferir"]),
    ("sintetico     gera as falas sintéticas e os 4 defeitos", ["sintetico-audio"]),
    ("sinal         energia, silêncio e pausas no sintético", ["sinal", "--corpus", "sintetico-falado"]),
    ("transcrever   Whisper tiny no sintético, com WER", ["transcrever", "--corpus", "sintetico-falado", "--modelo", "tiny"]),
    ("extrair       regex na fala transcrita", ["extrair", "--corpus", "sintetico-falado"]),
    ("analisar      spaCy na fala transcrita", ["analisar", "--corpus", "sintetico-falado"]),
    ("transcrever   30 s reais de um podcast, ao vivo", ["transcrever", "--corpus", "podcasts", "--episodio", "1", "--trecho", "30"]),
    ("comparar      fala x escrita x campo; a fala muda?", ["comparar-audio"]),
]
MENU = [   # etapa 3: o roteiro da demonstração, um número por comando
    ("palestras       a agenda da FOSDEM ao vivo, sem baixar",
     ["palestras", "--so-listar", "--destino", "dados/demo_palestras.json"]),
    ("palestras       confere os vídeos baixados e a licença", ["palestras", "--conferir"]),
    ("sintetico       gera a palestra sintética com gabarito", ["sintetico-video"]),
    ("quadros         troca de slide e tipo do quadro no sintético", ["quadros", "--video", "sintetico"]),
    ("ocr             texto da tela do sintético, com WER", ["ocr", "--video", "sintetico"]),
    ("quadros         2 min de uma palestra real, ao vivo",
     ["quadros", "--video", "palestras", "--palestra", "2", "--ate", "120"]),
    ("ocr             as 6 primeiras telas da mesma palestra", ["ocr", "--video", "palestras", "--palestra", "2", "--limite", "6"]),
    ("transcrever     30 s da fala da mesma palestra, ao vivo",
     ["transcrever", "--corpus", "palestras", "--palestra", "2", "--trecho", "30"]),
    ("sinal           pausas, ritmo e energia das 3 palestras", ["sinal", "--corpus", "palestras"]),
    ("comparar        tela x fala x escrita x campo; a tela e a fala mudam?", ["comparar-video"]),
    ("dashboard       texto, áudio e vídeo num HTML só", ["dashboard", "--abrir"]),
]
ETAPAS = {"etapa1": (MENU1, 1), "etapa2": (MENU2, 2)}


def menu(escolha=None, itens=MENU, etapa=3):
    """Sem comando, o Elo mostra o menu da etapa 3: `python elo.py` pergunta, `python elo.py 3` roda direto.
    Os roteiros anteriores continuam em `python elo.py etapa1` e `python elo.py etapa2`."""
    while True:
        if escolha is None:
            print(f"\nElo, etapa {etapa}. Escolha um número:")
            for i, (rotulo, _) in enumerate(itens, 1):
                print(f"  {i:2}  {rotulo}")
            print("   0  sair")
            escolha = input("> ").strip()
        if escolha in ("", "0"):
            return
        if not escolha.isdigit() or not 1 <= int(escolha) <= len(itens):
            print(f"opção inválida: {escolha}")
        else:
            argv = itens[int(escolha) - 1][1]
            print(f"\n$ python elo.py {' '.join(argv)}\n")
            main(argv)
        if not sys.stdin.isatty() or sys.argv[-1].isdigit():   # `python elo.py 3` roda uma vez e sai
            return
        escolha = None


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)   # acento no Windows; log ao vivo
    if argv is None and len(sys.argv) > 1 and sys.argv[1] in ETAPAS:
        itens, etapa = ETAPAS[sys.argv[1]]
        return menu(sys.argv[2] if len(sys.argv) > 2 else None, itens, etapa)
    if argv is None and (len(sys.argv) == 1 or sys.argv[1].isdigit()):
        return menu(sys.argv[1] if len(sys.argv) > 1 else None)
    p = argparse.ArgumentParser(prog="elo", description="Elo: integração em texto (etapa 1), áudio (etapa 2) e vídeo (etapa 3).")
    p.add_argument("--origem", default=campo.ORIGEM_PADRAO, help="pasta da integração (corpus de campo)")
    sub = p.add_subparsers(dest="comando", required=True)
    s = sub.add_parser("coletar", help="issues do GitHub pela API REST")
    s.add_argument("--max-por-fonte", type=int, default=300)
    s.add_argument("--comentarios", type=int, default=5, help="issues por fonte com comentários lidos")
    s.add_argument("--destino", default=DADOS / "comunidade.json", help="onde gravar (a demo usa dados/demo.json)")
    sub.add_parser("campo", help="diário e logs da integração (só números saem)")
    s = sub.add_parser("sintetico", help="casos sintéticos com os defeitos reais")
    s.add_argument("--n", type=int, default=len(sintetico.SEQUENCIA))
    s.add_argument("--semente", type=int, default=42)
    for nome, ajuda in (("extrair", "expressões regulares sobre um corpus"),
                        ("analisar", "spaCy sobre um corpus")):
        s = sub.add_parser(nome, help=ajuda)
        s.add_argument("--corpus", choices=["comunidade", "campo", "sintetico", "podcasts", "sintetico-falado"],
                       required=True)
        if nome == "extrair":
            s.add_argument("--exemplos", type=int, default=3)
        else:
            s.add_argument("--mostrar", type=int, default=0, help="tabela token a token de N documentos")
            s.add_argument("--doc", help="tabela token a token de um documento pelo id (ex.: sint-016)")
            s.add_argument("--limite", type=int, default=None, help="analisa só os N primeiros")
    sub.add_parser("comparar", help="comunidade x campo: tabela, ρ, gráficos, relatório")
    s = sub.add_parser("tudo", help="a etapa 1 inteira")
    s.add_argument("--offline", action="store_true", help="usa a coleta já gravada")
    s.add_argument("--max-por-fonte", type=int, default=300)
    s.add_argument("--comentarios", type=int, default=5)
    s.add_argument("--n", type=int, default=len(sintetico.SEQUENCIA))
    s.add_argument("--semente", type=int, default=42)
    s.set_defaults(mostrar=0, doc=None, limite=None, destino=DADOS / "comunidade.json")
    s = sub.add_parser("podcasts", help="etapa 2: podcasts pela API da Apple e pelo RSS, MP3 conferidos")
    s.add_argument("--max-por-fonte", type=int, default=6)
    s.add_argument("--so-listar", action="store_true", help="mostra a seleção sem baixar")
    s.add_argument("--conferir", action="store_true", help="confere tamanho e duração do que já baixou")
    s.add_argument("--offline", action="store_true", help="usa a cópia dos feeds gravada")
    s.add_argument("--destino", default=DADOS / "podcasts.json", help="manifesto (a demo usa dados/demo_podcasts.json)")
    sub.add_parser("sintetico-audio", help="etapa 2: falas sintéticas com pausas conhecidas e 4 defeitos")
    for nome, ajuda in (("sinal", "etapas 2 e 3: energia, silêncio, pausas e ritmo"),
                        ("transcrever", "etapas 2 e 3: faster-whisper e WER")):
        s = sub.add_parser(nome, help=ajuda)
        s.add_argument("--corpus", choices=["podcasts", "sintetico-falado", "palestras"], required=True)
        s.add_argument("--episodio", type=int, help="só o episódio N do manifesto (demonstração)")
        s.add_argument("--palestra", type=int, help="só a palestra N do manifesto (etapa 3)")
        if nome == "transcrever":
            s.add_argument("--modelo", default="base", choices=["tiny", "base", "small"])
            s.add_argument("--trecho", type=int, help="transcreve só N segundos, ao vivo")
    sub.add_parser("comparar-audio", help="etapa 2: fala x escrita x campo e a fala na falha")
    s = sub.add_parser("palestras", help="etapa 3: palestras da FOSDEM (agenda, vídeo e licença), conferidas")
    s.add_argument("--max", type=int, default=3, help="quantas palestras (poucas e curtas)")
    s.add_argument("--so-listar", action="store_true", help="mostra a seleção sem baixar")
    s.add_argument("--conferir", action="store_true", help="confere tamanho e o fim de cada vídeo já baixado")
    s.add_argument("--offline", action="store_true", help="usa a cópia da agenda gravada")
    s.add_argument("--destino", default=DADOS / "palestras.json", help="manifesto (a demo usa dados/demo_palestras.json)")
    sub.add_parser("sintetico-video", help="etapa 3: palestra sintética com gabarito (usa a fala da etapa 2)")
    for nome, ajuda in (("quadros", "etapa 3: troca de slide e tipo do quadro (OpenCV)"),
                        ("ocr", "etapa 3: texto da tela (RapidOCR)")):
        s = sub.add_parser(nome, help=ajuda)
        s.add_argument("--video", choices=["sintetico", "palestras"], required=True)
        s.add_argument("--palestra", type=int, help="só a palestra N do manifesto")
        if nome == "quadros":
            s.add_argument("--ate", type=float, help="só os primeiros N segundos, sem gravar (demonstração)")
        else:
            s.add_argument("--limite", type=int, help="só as N primeiras cenas, sem gravar (demonstração)")
    s = sub.add_parser("comparar-video", help="etapa 3: tela x fala x escrita x campo, e a tela na falha")
    s.add_argument("--palestra", type=int, help=argparse.SUPPRESS)
    s = sub.add_parser("dashboard", help="etapa 3: as três modalidades num HTML que abre sem internet")
    s.add_argument("--abrir", action="store_true", help="abre no navegador")
    args = p.parse_args(argv)
    {"coletar": cmd_coletar, "campo": cmd_campo, "sintetico": cmd_sintetico, "extrair": cmd_extrair,
     "analisar": cmd_analisar, "comparar": cmd_comparar, "tudo": cmd_tudo, "podcasts": cmd_podcasts,
     "sintetico-audio": cmd_sintetico_audio, "sinal": cmd_sinal, "transcrever": cmd_transcrever,
     "comparar-audio": cmd_comparar_audio, "palestras": cmd_palestras, "sintetico-video": cmd_sintetico_video,
     "quadros": cmd_quadros, "ocr": cmd_ocr, "comparar-video": cmd_comparar_video,
     "dashboard": cmd_dashboard}[args.comando](args)


if __name__ == "__main__":
    main()
