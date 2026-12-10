# Elo, etapa 3: relatório da tela

- palestras: 3 da FOSDEM 2025, 71,6 min, CC BY 2.0 BE
- tela: 96 telas com texto
- fala: 775 trechos transcritos
- escrita: 1278 issues
- campo: 3107 blocos do diário

## H1: as ordens

| categoria | p_tela | p_fala | p_escrita | p_campo |
|---|---|---|---|---|
| Mapeamento de campo e esquema | 67.7 | 55.3 | 15.9 | 16.4 |
| Autenticação e acesso | 6.5 | 5.3 | 22.0 | 8.6 |
| Limite de taxa e cota | 6.5 | 14.5 | 4.3 | 3.1 |
| Formato de dado | 6.5 | 7.9 | 11.1 | 4.4 |
| Ordem e concorrência | 6.5 | 2.6 | 5.1 | 6.4 |
| Falha silenciosa e divergência | 3.2 | 0.0 | 6.3 | 13.3 |
| Ambiente e configuração | 3.2 | 11.8 | 16.3 | 15.7 |
| Duplicidade e identidade | 0.0 | 2.6 | 5.6 | 19.1 |
| Paginação e leitura em lotes | 0.0 | 0.0 | 3.9 | 8.8 |
| Rede e disponibilidade | 0.0 | 0.0 | 9.5 | 4.3 |

- ρ tela x fala = 0,75
- ρ tela x escrita = 0,35
- ρ fala x escrita = 0,39
- ρ tela x campo = -0,15
- ρ fala x campo = 0,06

- Coincidência no tempo: das 27 cenas cuja tela cita uma categoria, em 15 a fala dita durante a cena cita a mesma (55,6%).

## H2: a tela muda quando a fala é de falha?

| medida | media_com_falha | media_sem_falha | n_com | n_sem | U | p | efeito_r |
|---|---|---|---|---|---|---|---|
| fração de código na tela | 0.0943 | 0.0978 | 47 | 92 | 2155.0 | 0.9649 | 0.0032 |
| trocas de cena por minuto | 1.4468 | 1.587 | 47 | 92 | 2162.5 | 1.0 | -0.0002 |
## O som das palestras: a fala muda quando o assunto é falha?

Mesmas medidas e mesmo teste da etapa 2 (sinal.py e comparacao_audio.py), por trecho da transcrição:

| medida | mediana com falha | mediana no resto | trechos | p | r |
|---|---|---|---|---|---|
| palavras por minuto | 169,40 | 176,50 | 70 / 676 | 0,391 | 0,06 |
| pausa antes (s) | 0,20 | 0,10 | 71 / 701 | 0,002 | -0,23 |
| energia (dB) | -18,00 | -16,90 | 71 / 704 | 0,034 | 0,15 |
