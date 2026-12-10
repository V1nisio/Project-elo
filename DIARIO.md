# Diário de bordo da etapa 1

Erros reais encontrados durante a implementação, com o conserto e o número que
provou o conserto. Todos de 06/10/2026. Cada integrante apresenta os seus.

## Flasio Vinicius (coleta e corpus de campo)

| sintoma | causa | conserto |
|---|---|---|
| A amostra ia nascer com a resposta | A primeira sondagem buscava `pagination` e `"rate limit"` no n8n | Fontes escolhidas por **sistema** (Salesforce, ERP), nunca por problema |
| O formulário falava mais que o desenvolvedor | Template da issue: `Deployment: Docker` (Airbyte), `concurrency: -1` no *Debug info* do n8n. "docker" aparecia em 124 issues | BeautifulSoup tira a seção sob título de metadados (respeitando o nível do título) e manda `<details>` para o código. Ambiente 299 → 212, ordem 101 → 61 |
| Código no meio da prosa | O GitHub renderiza permalink de código como `<table class="highlight">`, não `<pre>` | `sopa.select("pre, table.highlight")` |
| Coleta parada 51 minutos | Sem token, os comentários usam a cota *core* (60 por hora); o coletor dormiu 3.081 s esperando o reset | Teto de espera de 120 s (o mesmo do motor da integração). Acima disso, `LimiteEsgotado`: segue só com as issues e registra a lacuna no JSON |
| A API mudou durante a leitura | No ERPNext o `total_count` caiu de 379 para 378 entre a página 1 e a 2, e a página 1 veio com 99 itens | Conferência por ids únicos (300 de 300), como a integração faz com a Moderna |
| Log da coleta vazio enquanto rodava | O Python acumula a saída quando ela vai para arquivo | `sys.stdout.reconfigure(line_buffering=True)` |
| Documento sem data entrou na linha do tempo em 02/06 | Os documentos "explicados" citam datas antigas no texto | Só handoff tem data de escrita |

## Theo Haiek (expressões regulares e casos sintéticos)

| sintoma | causa | conserto |
|---|---|---|
| Segredo de API de produção em texto puro no diário | Um handoff tinha o `client_secret` num comando `curl` | `anonimizar()` roda antes de qualquer outra coisa; o texto de campo nunca sai da memória. Mascarou 6 segredos, 4 CPFs, 13 e-mails, 1 telefone e 1.624 ids do Salesforce |
| O próprio teste vazava dado | O primeiro teste de anonimização foi escrito com o começo de um segredo real e um CPF real copiados das fontes | Valores sintéticos no teste e varredura com `grep` no projeto inteiro |
| `99999999999,` não era mascarado | O lookahead de `DIGITOS` barrava qualquer vírgula depois do número | Só barra vírgula ou ponto **seguidos de dígito**: `(?![\d/-]\|[.,]\d)` |
| O anonimizador contaminava a extração | O marcador `<ID_SF>` casava como identificador em caixa alta (1.571 nos logs) | Lookbehind negativo `(?<!<)` |
| `SalesforceLogin` contado como exceção | É uma função do simple-salesforce, não exceção | Lista explícita das exceções da biblioteca |
| A saída do `extrair` no campo mostrava chaves reais de registro | Uma chave `MOD-PAC-<id>` carrega o id de um paciente no ERP: não é nome nem CPF, mas é identificador ligado a pessoa | No campo, a chave aparece só como contagem por tipo (`ORC: 41, AGD: 32, ATD: 7, PAC: 5`) |

## Belarmino Neto (spaCy e comparação)

| sintoma | causa | conserto |
|---|---|---|
| Contagem por substring enganava | Na calibração com `grep`, "pai" casou "painel" e ".env" casou "envio" | Contagem sobre tokens e lemas do spaCy |
| O lematizador do português erra | "cota" → "coto", "trava" → "trar", "conta pai" → "contar pai"; no inglês "sandboxes" → "sandboxe" | Cada termo é casado pelo lema **e** pela forma em minúsculas. No diário, 91 marcações só a forma achou |
| Lema que generaliza demais | "paging" → "page" (paginação inflou para 143), "virada" → "virar" (casava "virou"), "caiu" → "cair" (casava "cai no produto genérico") | Termos com `=` casam só pela forma exata. Paginação na comunidade 143 → 51 |
| "SEM FALHA" contado como falha | É o marcador de **sucesso** da carga noturna, e o padrão `sem + falha` o marcava como falha silenciosa | Padrão sem "falha" |
| "reconciliation" contado como divergência | No ERPNext é conciliação bancária | Fora do léxico |
| `<CPF>` virava o lema "cpf" | O tokenizador quebrava o marcador em `<`, `CPF`, `>` | Caso especial no tokenizador: o marcador é um token só |
| Uma issue dominava o ranking de termos | Um log colado dezenas de vezes na prosa ("invalid date-time") | Frequência de documento: cada termo conta uma vez por documento |

## Equipe

| sintoma | causa | conserto |
|---|---|---|
| Acento virando `�` no terminal | O console do Windows não usa UTF-8 por padrão | `sys.stdout.reconfigure(encoding="utf-8")` no início da CLI |
| spaCy não estava instalado | O Python global não tinha spaCy nem os modelos | Ambiente virtual `.venv` com Python 3.13 e modelos fixados no `requirements.txt` |
| O ensaio da demonstração ia apagar os resultados | `coletar` ao vivo sobrescreveria a coleta completa, e `analisar --limite` sobrescreveria a análise que o `comparar` lê | `--destino dados/demo.json` na coleta; análise parcial grava em `_amostra.json` |

# Diário de bordo da etapa 2 (áudio)

Erros reais da sondagem dos feeds e da implementação, de 12/11/2026.

## Flasio Vinicius (coleta dos podcasts)

| sintoma | causa | conserto |
|---|---|---|
| 111 episódios num podcast só | O filtro lia a descrição, e o anúncio de patrocínio cita ferramenta (Airbyte, dlt) em quase todo episódio | Filtro só no título: 6 episódios |
| O Ryan Singer entrou no corpus | `\bsinger\b` casou o autor do Basecamp, no SE Radio | "Singer" só vale seguido de SDK ou tap |
| "Continuous Integration" entrou como integração | É CI/CD, outro assunto (SE Radio 498 e 133) | Lookbehind negativo: `(?<!continuous )\bintegrations?\b` |
| A busca por "Frappe" achou um podcast indonésio sobre alfândega | A API de busca da Apple casa por palavra solta | Podcast escolhido pelo nome exato; feed conhecido como reserva (o Data Engineering Podcast não volta pelo nome) |
| O notebook desligou sem bateria no meio da instalação | 4% de bateria, fora da tomada | Download em `.part` com cabeçalho `Range`; manifesto gravado num temporário e trocado a cada episódio. Coleta refeita: 20 de 20 conferem |

## Theo Haiek (sinal, sintético falado e números falados)

| sintoma | causa | conserto |
|---|---|---|
| Com ruído, 0 de 9 pausas achadas | O limiar de silêncio é relativo ao pico (−35 dB); chiado a 10 dB da fala fica acima dele, e a fala vira 100% | Limitação registrada: o cruzamento por zero denuncia o áudio sujo (0,353 contra 0,118 no limpo) |
| "Pausa antes" com mediana 0 s nos dois grupos | Em 53% dos 12.213 trechos, o Whisper cola o início no fim do anterior (também no tempo por palavra) | `silencio_antes()`: a pausa é o silêncio medido no sinal (abaixo de −35 dB) que termina até 0,4 s do início do trecho. Mediana de 0,13 s num episódio; teste `test_pausa_antes_vem_do_sinal_e_nao_do_whisper` |
| A regex dos números falados não tinha o que trocar | Na voz limpa, o Whisper já escreve "error 429" em dígitos | Teste da regex isolado (`test_numero_falado_vira_codigo_http`). Nos 20 episódios reais também foram 0 trocas: ela fica como rede de segurança |
| "five oh three" não virava código HTTP | A regex de HTTP da etapa 1 exige uma palavra de contexto (error, status, code) antes do número | Frases do sintético com "with error ..."; "five fifty users" continua fora porque só código HTTP real é trocado |
| A voz do Windows sai a 22.050 Hz e com silêncio nas pontas | Formato do SAPI | `librosa.resample` para 16 kHz e `effects.trim` antes de inserir as pausas do gabarito |

## Belarmino Neto (transcrição e comparação)

| sintoma | causa | conserto |
|---|---|---|
| O small levaria 6 h para o corpus | 2,3x o tempo real na CPU, sem placa de vídeo | Medido em 60 s reais: tiny 11,2x, base 6,4x, small 2,3x, com o mesmo texto no trecho. Escolhido o base |
| "upsert" virou "absurd" e "sync" virou "sink" | O jargão de integração é raro no treino do Whisper | WER registrado (6,6% no tiny, voz limpa); a categoria ainda é achada em 10 de 10 frases |
| Clipping e ruído pioram a transcrição; estéreo e volume baixo não | A carga converte para mono 16 kHz, e o modelo é robusto a volume | WER por versão no `transcrever --corpus sintetico-falado`: 6,6% limpo, 9,0% clipping, 9,6% ruído |

# Diário de bordo da etapa 3 (vídeo)

Erros reais da implementação, de 09/12/2026, no notebook com Linux (as etapas 1 e 2
foram feitas no Windows).

## Flasio Vinicius (coleta das palestras e dashboard)

| sintoma | causa | conserto |
|---|---|---|
| A busca por "integration" no título da agenda trouxe testes de integração e CI (Nix, systemd, Dapr) | Na FOSDEM, "integration" quase sempre é "integration testing" ou "continuous integration" | Fonte por sistema, como nas etapas 1 e 2: a trilha inteira de APIs (GraphQL, OpenAPI, AsyncAPI), que é sobre sistemas conversando |
| O MP4 de uma palestra de 25 min tinha 580 MB, com 9,8 GB livres no disco | A FOSDEM publica o mesmo vídeo em MP4 (H.264) e em WebM (AV1) | O AV1: 88 MB para a mesma palestra. O OpenCV e o PyAV decodificam (libdav1d) |
| `TypeError: open() got an unexpected keyword argument 'metadata_errors'` ao tirar o som do vídeo | O `decode_audio` do faster-whisper 1.2.1 passa um argumento que o PyAV 19 não aceita mais | Decodificação própria com `av.AudioResampler` (mono, 16 kHz) e gravação em FLAC |

## Theo Haiek (vídeo sintético e quadros)

| sintoma | causa | conserto |
|---|---|---|
| Os pares "antes e depois" de cada troca saíam iguais na conferência | O `set(CAP_PROP_POS_MSEC)` do OpenCV diz que pulou para 93,0 s, mas no webm AV1 entrega o quadro do keyframe anterior (brilho médio 210,29 contra 215,29 na leitura em sequência) | Nada de seek: o quadro-chave de cada cena é guardado durante a própria leitura sequencial (a última amostra antes da troca) |
| A câmera do sintético saía como código | A parede lisa e a lousa davam 46% dos pixels no tom mais comum (faixa de ±12 níveis) | Primeiro, faixa de ±4 níveis; depois a regra inteira mudou (linha abaixo) |
| Numa palestra, 93% dos quadros eram "código"; noutra, 84% eram "palestrante" | Slide de tema escuro passava por código; fundo em degradê roxo não tem um tom dominante e passava por câmera | Câmera × tela pela fração de pixels lisos (laplaciano ≤ 2): câmera de 0,50 a 0,60, tela de 0,64 a 0,93 em 48 quadros conferidos a olho. Código × slide passou para o OCR, pelo texto |

## Belarmino Neto (OCR e comparação)

| sintoma | causa | conserto |
|---|---|---|
| WER da tela de 24% no primeiro teste do sintético | O rodapé "Elo synthetic talk" estava desenhado na tela, mas não no gabarito: 5 palavras "inventadas" por cena | O gabarito passou a ter o texto exato da tela, rodapé incluído: WER de 0,6% |
| "API" lido como "APl" e "timeout=10" como "timeout=l0"; na FOSDEM, "OpenAPl" | O modelo de reconhecimento confunde I maiúsculo e 1 com l minúsculo | `corrigir()`: l depois de duas maiúsculas vira I; l colado em dígito vira 1. WER de 0,0% no sintético |
| Trocas de cena sem troca de slide nas palestras | A FOSDEM alterna três layouts (slide grande, câmera grande, slide em tela cheia): o mesmo slide em outra escala parece outra cena | Duas cenas vizinhas do mesmo tipo com Jaccard ≥ 0,6 entre as palavras lidas viram uma: 32 trocas de layout juntadas nas 3 palestras |

## Equipe

| sintoma | causa | conserto |
|---|---|---|
| Ao rodar o menu da etapa 1 no Linux, `saida/campo_estatisticas.json` e `achados_campo.json` viraram zeros, e o `relatorio.md` perdeu o registro da coleta | O corpus de campo e a coleta bruta do GitHub não estão neste notebook; o programa lia zero arquivos e gravava por cima dos números reais | `exigir_campo()`: sem a pasta da integração, `campo` e `--corpus campo` param com aviso e não gravam nada; sem `dados/comunidade.json`, o relatório mantém o registro da coleta anterior. Os arquivos foram restaurados da versão do git |
| O item 8 do menu da etapa 2 (`transcrever --corpus podcasts --trecho 30`) parava com `LibsndfileError: Error opening 'salesforce-5feead.mp3'` | Os 746 MB de MP3 dos podcasts ficaram no notebook do Windows | `mp3()`: sem o arquivo, o comando para com aviso e diz como baixar; os números da etapa 2 em `saida/` continuam valendo |
| `sintetico-audio` parava no Linux com `RuntimeError` | O pyttsx3 abre o eSpeak, que não tem a voz Zira do Windows | Sem a Zira, o comando mostra os arquivos gravados no Windows e não regrava: os números da etapa 2 dependem deles |
| `comparar-video` parou com `ImportError: Import tabulate failed` ao gravar o relatório com o teste da fala | `DataFrame.to_markdown()` do pandas depende do pacote `tabulate`, que o projeto não instala | A tabela do relatório é montada à mão, em markdown, sem dependência nova |
| O item 5 da etapa 2 (Whisper tiny) ficou 15 min parado e caiu no limite de tempo | O download do modelo pelo `huggingface_hub` parou com 0 bytes; o mesmo arquivo baixava pelo curl, devagar | Baixado com curl, conferido pelo SHA-256 do nome do arquivo e posto no cache do Hugging Face |
| Com o mesmo `ruido.flac`, o tiny deu WER de 9,0% no Linux e 9,6% no Windows (as outras 4 versões deram igual) | O Whisper na CPU não dá o mesmo resultado bit a bit em máquinas diferentes | Mantidos os números da etapa 2, medidos no Windows; a diferença fica registrada aqui |
| `findfont: Font family 'Segoe UI' not found` a cada texto de gráfico | A fonte dos gráficos era a do Windows | Só entram na lista as fontes instaladas; no Linux fica a DejaVu Sans |
| O notebook Linux não tinha spaCy, faster-whisper nem OpenCV | O ambiente das etapas 1 e 2 ficou no Windows | `.venv` novo com o `requirements.txt`, mais `opencv-python-headless`, `rapidocr_onnxruntime` e `python-pptx` |
