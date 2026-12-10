# Elo, etapas 1, 2 e 3

Um analisador do que quebra entre dois sistemas que precisam conversar.

**Pergunta:** quais problemas de integração entre sistemas os desenvolvedores mais
discutem, e como eles aparecem num caso real de integração ERP × CRM rodando em
produção (ModernaNet × Salesforce)?

**Etapa 1 (texto):** processamento de linguagem natural com expressões regulares e
spaCy, sobre dados coletados pela web API do GitHub. Arquivo para o SIGAA:
`etapa1-elo.pdf`.

**Etapa 2 (áudio):** podcasts sobre integração coletados pela API de busca da Apple e
pelo RSS, sinal medido com librosa (energia, silêncio, pausas, ritmo), transcrição com
faster-whisper e o mesmo analisador da etapa 1 sobre a fala. Arquivo para o SIGAA:
`etapa2-elo.pdf`. Detalhes na seção [Etapa 2: áudio](#etapa-2-áudio).

**Etapa 3 (vídeo):** palestras da FOSDEM 2025 com licença aberta, quadros analisados com
OpenCV (troca de slide e tipo do quadro: slide, código ou palestrante), texto da tela lido
com OCR (RapidOCR) e a transcrição e o sinal da etapa 2 sobre o som do vídeo. Um dashboard
em HTML junta texto, áudio e vídeo. Arquivo para o SIGAA: `etapa3-elo.pdf`. Detalhes na
seção [Etapa 3: vídeo](#etapa-3-vídeo).

## Etapa 3: vídeo

O que se FALA numa palestra sobre integração de sistemas contra o que APARECE NA TELA,
com as mesmas 10 categorias de `elo/categorias.py`. Duas perguntas: **H1**, a tela segue a
mesma ordem de problemas da fala, da escrita (issues do GitHub, etapa 1) e do caso real
(campo)? **H2**, a tela muda quando a fala é de falha (mais código, mais trocas de slide)?

| integrante | frente | arquivos | comandos |
|---|---|---|---|
| Flasio Vinicius | coleta das palestras e dashboard | `elo/coleta_video.py`, `elo/dashboard.py` | `palestras` (`--so-listar`, `--conferir`, `--offline`), `dashboard` |
| Theo Haiek | vídeo sintético, troca de cena e tipo do quadro | `elo/sintetico_video.py`, `elo/quadros.py` | `sintetico-video`, `quadros` |
| Belarmino Neto | OCR e comparação das modalidades | `elo/ocr.py`, `elo/comparacao_video.py` | `ocr`, `comparar-video` |

Linhas de código da etapa 3 (sem linha em branco, comentário ou docstring): Flasio 261,
Theo 269, Belarmino 211. A transcrição (`transcrever --corpus palestras`) e o sinal
(`sinal --corpus palestras`) reaproveitam os módulos da etapa 2.

```
python elo.py                  # menu da etapa 3 (11 itens); python elo.py 4 roda o item 4
python elo.py etapa2           # menu da etapa 2;  python elo.py etapa1: menu da etapa 1
python elo.py palestras        # agenda da FOSDEM, 3 vídeos (245 MB, fora do git), licença conferida
python elo.py sintetico-video  # palestra sintética com gabarito, sem internet
python elo.py quadros --video sintetico     # troca de cena e tipo, contra o gabarito
python elo.py ocr --video sintetico         # texto da tela, WER contra o gabarito
python elo.py quadros --video palestras     # as 3 palestras: cerca de 1,5 min de CPU cada
python elo.py ocr --video palestras         # os quadros-chave das cenas
python elo.py transcrever --corpus palestras
python elo.py sinal --corpus palestras
python elo.py comparar-video   # saida/video_ordens.png, video_janelas.png, relatorio_video.md
python elo.py dashboard --abrir             # saida/dashboard.html, abre sem internet
```

**Corpus.** A trilha de APIs da FOSDEM 2025 ("APIs: GraphQL, OpenAPI, AsyncAPI, and friends"),
escolhida por sistema e não por problema, como nas etapas 1 e 2: das 5 palestras com vídeo,
as 3 primeiras da agenda, curtas para rodar neste notebook. Fonte, autor e licença de cada
uma ficam em `dados/palestras.json`. A licença (Creative Commons Attribution 2.0 Belgium) é
lida na página de cada palestra; sem ela, o vídeo não é baixado.

| palestra | autor | duração |
|---|---|---|
| The OpenAPI Standards Landscape: A Year of Innovation | Lorna Mitchell | 25,2 min |
| Harmonizing APIs: a comparison of OpenAPI and GraphQL using the Spotify schema | Martin Bonnin | 19,7 min |
| AsyncAPI for Event-Driven World 101 | Lukasz Gornicki | 26,7 min |

O vídeo sintético usa a fala sintética da etapa 2 (`dados/sintetico_falado/limpo.flac`) e
desenha 15 cenas por cima dela, com gabarito em `dados/sintetico_video/gabarito.json`:
slides, código e uma "câmera" que balança, com três armadilhas (slide para slide com o mesmo
fundo, um laser que anda, a câmera com chiado).

Vídeos, som extraído, quadros-chave e texto lido das palestras ficam em `dados/video/` e
`dados/telas/`, fora do git. Toda tela lida passa por `anonimizar()` antes da análise.

### Resultado da etapa 3

- **Coleta:** 3 palestras, 71,6 min, 245 MB em AV1 (o MP4 da primeira tinha 580 MB);
  3 de 3 conferem (tamanho e último segundo decodificado).
- **Sintético:** 14 de 14 trocas de cena achadas, nenhuma falsa (F1 = 1,00); tipo do quadro
  certo em 117 de 117 amostras; OCR com WER de 0,0% sobre as 314 palavras do gabarito
  (0,6% antes da correção de "l" por "I" e "1"); categoria do gabarito achada no texto lido
  em 12 de 12 telas.
- **Palestras:** 32, 40 e 55 trocas de tela (1,3, 2,0 e 2,1 por minuto), depois de juntar
  32 trocas de layout com o mesmo texto. Conferência a olho de 72 quadros sorteados (fora dos
  48 usados para calibrar): tipo certo em 65 (90%); os erros são código em letra miúda lido
  como slide e imagem de tela cheia lida como câmera (`saida/conferencia_tipos.json`).
- **Som:** 775 trechos transcritos com o Whisper base e medidos um a um com o `sinal.py` da
  etapa 2. Fala em 76% a 83% do tempo, 6,4 a 12,1 pausas por minuto, 163 a 199 palavras por
  minuto, energia de −16,2 a −15,0 dB (`saida/sinal_palestras.json`, `saida/onda_palestra.png`).
- **H1:** a tela segue a fala das mesmas palestras (ρ = 0,75), pouco a escrita (ρ = 0,35) e
  nada o caso real (ρ = −0,15). "Mapeamento de campo e esquema" lidera na tela (67,7%) e na
  fala (55,3%), puxado por "schema": na trilha de APIs, schema é o assunto (OpenAPI, AsyncAPI),
  não um campo que quebrou. Das 27 telas que citam uma categoria, em 15 (55,6%) a fala dita
  enquanto a tela está no ar cita a mesma.
- **H2:** não muda. Em 142 janelas de 30 s, as 47 em que a fala cita falha têm a mesma fração
  de código na tela (0,09 contra 0,10; p = 0,97) e as mesmas trocas por minuto (1,4 contra 1,6;
  p = 1,00); |r| < 0,01. Na fala, com as medidas da etapa 2 por trecho: antes de falar de
  falha a pausa é maior (mediana de 0,20 s contra 0,10 s; p = 0,002) e a voz um pouco mais
  baixa (−18,0 contra −16,9 dB; p = 0,034); o ritmo não muda (169 contra 177 palavras por
  minuto; p = 0,39). Efeitos pequenos (|r| de 0,06 a 0,23), em 71 trechos com falha contra
  cerca de 700 (`saida/video_ritmo.png`).
- **Limites:** 3 palestras, de uma trilha só; só 27 telas e 71 trechos falados citam uma categoria, e
  a ordem de categorias tem muito empate (o ρ é frágil). Palestra de conferência mostra mais
  conceito do que falha.

Relatório completo em `saida/relatorio_video.md`; tudo junto em `saida/dashboard.html`.

## Etapa 2: áudio

Duas perguntas: **H1**, o que se fala sobre integração segue a mesma ordem de
categorias do que se escreve (issues do GitHub) e do que derrubou a nossa integração
(campo)? **H2**, a fala muda (ritmo, pausa, energia) quando o assunto é falha?

| integrante | frente | arquivos | comandos |
|---|---|---|---|
| Flasio Vinicius | coleta dos podcasts | `elo/coleta_audio.py` | `podcasts` (`--so-listar`, `--conferir`, `--offline`) |
| Theo Haiek | sinal, sintético falado e números falados | `elo/sinal.py`, `elo/sintetico_audio.py`, `elo/padroes.py` | `sintetico-audio`, `sinal`, `extrair` |
| Belarmino Neto | transcrição e comparação | `elo/transcricao.py`, `elo/comparacao_audio.py` | `transcrever`, `analisar`, `comparar-audio` |

Corpus novos: `--corpus podcasts` (20 episódios de 4 podcasts, 14 h) e
`--corpus sintetico-falado` (10 frases ditas pela voz do Windows, uma por categoria,
com pausas conhecidas e 4 defeitos: ruído, estéreo a 44,1 kHz, volume baixo, clipping).

```
python elo.py                  # menu da etapa 2 (9 itens); python elo.py 5 roda o item 5
python elo.py etapa1           # menu da etapa 1
python elo.py podcasts         # coleta completa: 20 MP3 em dados/audio/ (746 MB, fora do git)
python elo.py transcrever --corpus podcasts     # faster-whisper base; retoma de onde parou
python elo.py analisar --corpus podcasts
python elo.py sinal --corpus podcasts
python elo.py comparar-audio   # saida/tres_corpus.png, ritmo.png, espectrograma.png, relatorio_audio.md
```

O áudio e as transcrições ficam em `dados/audio/` e `dados/transcricoes/`, fora do git
(direito autoral e tamanho); sobem o manifesto `dados/podcasts.json`, o sintético falado
e os resultados agregados. Toda fala transcrita passa por `anonimizar()` antes da análise.
Não precisa de ffmpeg nem de placa de vídeo: o PyAV, que vem com o faster-whisper, decodifica
o MP3, e o modelo roda em int8 na CPU.

### Resultado da etapa 2

- **Coleta:** 4 feeds, 1.400 episódios lidos, 20 escolhidos pelo sistema no título, 14,0 h;
  20 de 20 conferem com o RSS (tamanho e duração decodificada).
- **Transcrição:** faster-whisper base em int8, 7,5x o tempo real (14,0 h em 1,9 h de CPU),
  12.213 trechos. No sintético, o tiny erra 6,6% das palavras na voz limpa, 9,0% com
  clipping e 9,6% com ruído; estéreo e volume baixo não mudam nada. A categoria do gabarito
  é achada em 10 de 10 frases.
- **Sinal:** fala em 82% do tempo, 9,6 pausas por minuto de 0,48 s. No sintético, as 9
  pausas inseridas são achadas em todas as versões, menos com ruído (0 de 9).
- **H1:** a fala segue a ordem da escrita (ρ = 0,94) e quase não segue a do nosso campo
  (ρ = 0,22). Só 4,1% dos trechos falados citam alguma categoria (64% nas issues). No
  podcast, "Ambiente e configuração" lidera, puxada por "production" no sentido de colocar
  em produção: limite do léxico, que veio do texto escrito.
- **H2:** muda, mas pouco. Nos trechos que citam falha, a fala é um pouco mais lenta (190
  contra 198 palavras por minuto), tem menos silêncio antes (0,06 contra 0,08 s) e é 0,8 dB
  mais alta. Mann-Whitney dá p < 0,05 nas três, mas o efeito é pequeno (|r| ≤ 0,10).
- **Números falados:** nenhum código HTTP dito por extenso nos 20 episódios; o Whisper já
  escreve em dígitos. A regex fica como rede de segurança.

Relatório completo em `saida/relatorio_audio.md`.

## Equipe e divisão

| integrante | frente | arquivos | linhas de código |
|---|---|---|---|
| Flasio Vinicius | coleta pela API do GitHub e leitura do corpus de campo | `elo/coleta.py`, `elo/campo.py` | 255 |
| Theo Haiek | expressões regulares, anonimização e casos sintéticos | `elo/padroes.py`, `elo/sintetico.py` | 254 |
| Belarmino Neto | spaCy, comparação, gráficos e relatório | `elo/analisador.py`, `elo/comparacao.py` | 213 |

Linhas contadas sem linha em branco, comentário ou docstring. O léxico das categorias
(`elo/categorias.py`) foi definido pela equipe e é mantido pelo Belarmino. A interface
`elo.py` e os testes foram escritos em conjunto: cada subcomando é do dono do módulo
que ele chama.

## Apresentação

Etapa 3: os slides (`etapa3-elo.pptx` e `etapa3-elo.pdf`, 18 slides com notas do
apresentador) e o guia de estudo (`guia_de_estudo.md`) ficam na pasta `entrega/`, ao lado
do repositório e fora do git. O `.gitignore` barra vídeo, áudio novo, slides e o guia.

Etapas 1 e 2: os slides e as falas ficam só no notebook, fora do repositório:

- `apresentacao/etapa1-elo.pptx` e `etapa2-elo.pptx`: os 18 slides de cada etapa, editáveis
  no PowerPoint, com notas do apresentador (quem fala e quanto tempo, em cada slide).
- `apresentacao/etapa1-elo.pdf` e `etapa2-elo.pdf`: os mesmos decks em PDF, com as fontes
  embutidas, para o SIGAA.
- `falas_grupo/`: as falas de cada integrante, slide a slide, e o roteiro completo, para
  ensaiar (as regras proíbem ler cola na hora).

A ordem segue as regras da disciplina, e cada integrante fala cerca de 4 min 45 s:

| parte | slides | quem |
|---|---|---|
| 1. Tema, teoria, fórmulas e parâmetros | 1 a 9 | Flasio (tema e web API), Theo (regex e dígito verificador), Belarmino (spaCy e fórmulas da comparação) |
| 2. Implementação e comandos | 10 a 12 | Flasio, Theo, Belarmino, um código cada |
| 3. Diário de bordo | 13 | os três, dois erros cada |
| 4. Programa rodando e resultados | 14 a 18 | os três na demonstração; Theo nos logs; Belarmino na comparação e no fechamento |

## Instalação

```
python -m venv .venv
.venv\Scripts\activate          # Windows
source .venv/bin/activate       # Linux
pip install -r requirements.txt
```

Testado com Python 3.13 no Windows (etapas 1 e 2) e 3.12 no Linux (etapa 3). No Linux, a
voz Zira do sintético falado não existe: `sintetico-audio` mostra os arquivos gravados no
Windows em vez de regravar (os números da etapa 2 dependem deles). O corpus de campo só
existe no notebook da integração; sem ele, `campo` e `--corpus campo` param com aviso, e os
números agregados em `saida/` continuam valendo.

O `requirements.txt` instala também os dois modelos do spaCy (`en_core_web_sm` e
`pt_core_news_sm`, versão 3.8.0). Testado com Python 3.13.

A coleta bruta do GitHub (`dados/comunidade.json`) não vai para o repositório, porque
traz e-mails e chaves que terceiros colaram nas issues. Depois de clonar, rode uma vez
`python elo.py coletar` (cerca de 2 minutos). As análises agregadas em `saida/` já vêm
prontas, então `python elo.py comparar` funciona direto.

## Comandos

| comando | responsável | o que faz |
|---|---|---|
| `python elo.py coletar` | Flasio | issues e comentários de 6 projetos de integração pela API REST do GitHub, com paginação pelo cabeçalho `Link`, retry, espera de limite de taxa e conferência contra o total |
| `python elo.py campo` | Flasio | lê o diário (handoffs) e os logs da integração, anonimiza e mostra só números |
| `python elo.py sintetico` | Theo | gera 17 casos sintéticos com os defeitos de formato reais da integração |
| `python elo.py extrair --corpus X` | Theo | roda as 12 expressões regulares; no sintético mostra cada achado e a linha anonimizada |
| `python elo.py analisar --corpus X` | Belarmino | spaCy: lemas, sintagmas, entidades e as 10 categorias de problema |
| `python elo.py comparar` | Belarmino | participação, diferença em pontos percentuais, ρ de Spearman, gráficos e `saida/relatorio.md` |
| `python elo.py tudo --offline` | equipe | a etapa inteira, usando a coleta já gravada |

`X` é `comunidade`, `campo` ou `sintetico`. `python elo.py --help` e
`python elo.py <comando> --help` listam todas as opções. Com a variável de ambiente
`GITHUB_TOKEN`, a coleta sobe de 10 para 30 buscas por minuto e de 60 para 5.000
pedidos por hora.

### Roteiro da demonstração

```
python elo.py --help
python elo.py coletar --max-por-fonte 20 --comentarios 0 --destino dados/demo.json
python elo.py campo
python elo.py sintetico
python elo.py extrair --corpus sintetico
python elo.py extrair --corpus campo
python elo.py analisar --corpus sintetico --doc sint-016
python elo.py analisar --corpus comunidade --limite 100
python elo.py comparar
```

`--destino dados/demo.json` preserva a coleta completa, e `--limite` grava a análise em
`saida/analise_comunidade_amostra.json`, sem substituir a completa que o `comparar` lê.

## Os três corpus

- **Comunidade:** 1.278 issues e 688 comentários de simple-salesforce, jsforce,
  Airbyte, n8n, tap-salesforce e ERPNext, em inglês (`dados/comunidade.json`, com o HTML
  bruto guardado). As fontes foram escolhidas por sistema, nunca por problema: buscar
  "pagination" faria a amostra nascer com a resposta.
- **Campo:** o diário da integração (30 handoffs datados, 90.295 palavras, 3.107 blocos)
  e os logs do motor (108 arquivos, 18.440 linhas de erro), em português. Lido no lugar,
  na pasta da integração (`--origem` ou a variável `ELO_CAMPO`), nunca copiado.
- **Sintético:** 17 casos gerados por script (`dados/sintetico.json`), sem nenhum dado
  real, para a execução ao vivo.

## Dado sensível não sai daqui

O diário real tem dado de paciente e chegou a ter credencial de API em texto puro. Por
isso:

1. `anonimizar()` roda antes de qualquer outra análise e troca segredo, e-mail, CPF,
   telefone e id do Salesforce por marcadores. No campo, mascarou 6 segredos, 4 CPFs,
   13 e-mails, 1 telefone e 1.624 ids.
2. O texto do campo só vive em memória. Para o disco vão números: contagens,
   categorias por bloco (sem texto) e termos sem nome próprio.
3. `analisar --corpus campo` nunca mostra texto, e `extrair --corpus campo` mostra
   valores só dos tipos que não são pessoais (código HTTP, código de erro, campo).
4. O `.gitignore` barra qualquer arquivo de campo que alguém grave por engano.

## Resultado

| categoria | comunidade | campo | diferença |
|---|---|---|---|
| Duplicidade e identidade | 5,6% (7º) | 19,1% (1º) | +13,6 p.p. |
| Mapeamento de campo e esquema | 15,9% (3º) | 16,4% (2º) | +0,4 p.p. |
| Ambiente e configuração | 16,3% (2º) | 15,7% (3º) | −0,6 p.p. |
| Falha silenciosa e divergência | 6,3% (6º) | 13,3% (4º) | +7,0 p.p. |
| Paginação e leitura em lotes | 3,9% (10º) | 8,8% (5º) | +4,9 p.p. |
| Autenticação e acesso | 22,0% (1º) | 8,6% (6º) | −13,4 p.p. |
| Ordem e concorrência | 5,1% (8º) | 6,4% (7º) | +1,3 p.p. |
| Formato de dado | 11,1% (4º) | 4,4% (8º) | −6,7 p.p. |
| Rede e disponibilidade | 9,5% (5º) | 4,3% (9º) | −5,2 p.p. |
| Limite de taxa e cota | 4,3% (9º) | 3,1% (10º) | −1,1 p.p. |

ρ de Spearman = 0,24. Em público, discute-se a porta de entrada (autenticação); no caso
real, o que derrubou foi identidade, falha silenciosa e paginação. Nos logs, 1.284 de
1.284 erros `REQUIRED_FIELD_MISSING` eram o mesmo campo, `RG_ou_Passapote__c`.

Limitações: é um caso só; o léxico das categorias foi feito pela equipe; os modelos do
spaCy são os pequenos e erram em texto técnico (por exemplo, marcam "Salesforce" como
lugar).

## Estrutura

```
elo.py               interface de linha de comando
elo/coleta.py        API do GitHub: paginação, limite de taxa, conferência, BeautifulSoup
elo/campo.py         diário e logs da integração, lidos no lugar e anonimizados
elo/padroes.py       as 12 expressões regulares, o dígito verificador e o anonimizador
elo/sintetico.py     casos sintéticos com os defeitos reais
elo/categorias.py    as 10 categorias e os termos em inglês e português
elo/analisador.py    pipeline do spaCy, PhraseMatcher, Matcher
elo/comparacao.py    agregação, fórmulas, gráficos e relatório
elo/coleta_audio.py  etapa 2: API da Apple, RSS, download retomável e conferido
elo/sinal.py         etapa 2: RMS, dB, silêncio, pausas, ritmo, gráfico da onda
elo/sintetico_audio.py  etapa 2: falas sintéticas com gabarito e 4 defeitos
elo/transcricao.py   etapa 2: faster-whisper com cache por episódio e WER
elo/comparacao_audio.py  etapa 2: fala x escrita x campo, Mann-Whitney, espectrograma
elo/coleta_video.py  etapa 3: agenda da FOSDEM, vídeo AV1, licença, som em FLAC
elo/sintetico_video.py  etapa 3: palestra sintética com gabarito (cenas, tipo, texto)
elo/quadros.py       etapa 3: OpenCV, troca de cena, tipo do quadro, quadros-chave
elo/ocr.py           etapa 3: RapidOCR, WER da tela, código pelo texto, troca de layout
elo/comparacao_video.py  etapa 3: tela x fala x escrita x campo, janelas, linha do tempo
elo/dashboard.py     etapa 3: as três modalidades num HTML sem internet
tests/               testes das expressões regulares, do áudio e do vídeo (pytest)
dados/               coleta do GitHub e casos sintéticos
saida/               análises agregadas, gráficos e relatório
apresentacao/        os slides das etapas 1 e 2 (.pptx e PDF), só no notebook
../entrega/          etapa 3: etapa3-elo.pptx, etapa3-elo.pdf e guia_de_estudo.md, fora do git
falas_grupo/         as falas de ensaio de cada integrante e o roteiro completo
DIARIO.md            diário de bordo: os erros da implementação e os consertos
```

## Testes

```
python -m pytest tests -q
```
