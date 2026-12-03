# Prompt para a sessão local (no seu PC, IP do Brasil)

Cole o texto abaixo numa sessão nova do Claude Code aberta no seu computador
(app desktop ou CLI), numa pasta vazia. Se quiser que ela use o navegador para o
INMET, deixe o Claude in Chrome conectado.

---

Contexto: estou montando um pacote de dados de novembro de 2026 para um app de
chuva no trajeto Florianópolis a Curitiba. Uma sessão na cloud já fez a maior
parte, mas duas fontes bloqueiam IP de datacenter: INMET (bloqueio total) e
Open-Meteo (cota diária esgotada no IP compartilhado). Você roda só essas duas,
daqui do meu PC.

Regras:
- Nada de login, chave de API ou token. Se uma fonte exigir, pare e me avise.
- Não altere os arquivos baixados. Downloads idempotentes: rodar de novo não baixa
  o que já existe.
- Não crie CLAUDE.md, .claude/ nem arquivos de ferramenta de IA dentro de
  evita-chuva-data/.
- Commit só na branch `ccr-2de4299c-jqpct5`. Antes de cada push, faça
  `git pull --rebase origin ccr-2de4299c-jqpct5`, porque a sessão da cloud também
  está fazendo push de dados de satélite na mesma branch (são pastas diferentes,
  então não deve haver conflito). Nunca use force push.

## 0. Preparar

    git clone --branch ccr-2de4299c-jqpct5 https://github.com/the-almeida/thealmeida.online.git
    cd thealmeida.online

Precisa de Python 3.10 ou superior. O script do passo 1 só usa a biblioteca padrão.

## 1. Open-Meteo Historical Forecast (best_match)

Rode:

    cd evita-chuva-tools && python3 scripts/03_openmeteo_historical.py

O script lê `evita-chuva-data/route/*.geojson`, monta 366 locais (62 pontos da rota,
19 cidades e uma grade de 0,25° com 285 pontos), faz cerca de 8 chamadas de 50
coordenadas com o mês inteiro e grava em
`evita-chuva-data/openmeteo/historical_forecast/best_match/`. O log fica em
`evita-chuva-tools/logs/03_openmeteo_historical.log`. São cerca de 1.100 calls
ponderados, bem abaixo do limite diário.

Se aparecer HTTP 429 ("Daily API request limit exceeded"), pare e me avise; não
fique tentando.

Verifique: 8 arquivos `.json.gz`, cada um com `request_url`, `retrieved_at`,
`locations` e `response`. O log deve dizer se alguma variável veio vazia: é
esperado que `precipitation_probability` venha vazio ou não, só registre.

## 2. INMET: estações automáticas na caixa, dados horários de novembro de 2026

Caixa: latitude -29 a -24.5, longitude -51 a -47.5. Período: 2026-11-01 a 2026-11-30.

Objetivo:
- `evita-chuva-data/inmet/stations.csv` com código, nome, UF, latitude, longitude,
  altitude e situação, só das estações automáticas (código começa com "A") dentro
  da caixa.
- `evita-chuva-data/inmet/<codigo>_2026-11.csv`: o CSV horário original de cada
  estação, exatamente como o portal entrega, sem alterar nada.

Ordem de tentativa (pare na primeira que funcionar sem token):
1. Catálogo: `https://apitempo.inmet.gov.br/estacoes/T` (JSON público de estações
   automáticas, historicamente sem token). Se exigir token, use a tabela de estações
   do portal `https://portal.inmet.gov.br` ou do `https://tempo.inmet.gov.br`.
2. Dados horários, por estação: a tela "Tabela de Estações" em
   `https://tempo.inmet.gov.br/TabelaEstacoes/<CODIGO>`, que tem um botão para
   baixar CSV do período escolhido. Antes de usar o navegador, abra as ferramentas
   de rede e veja qual URL ela chama. Se for uma URL pública sem token, use-a
   direto com curl ou Python para todas as estações. Se só funcionar pelo navegador,
   use o Claude in Chrome, estação por estação.
3. Alternativa: a página "Dados Históricos" do portal
   (`https://portal.inmet.gov.br/dadoshistoricos`) tem um ZIP por ano. Veja se o
   `2026.zip` já inclui novembro. Se incluir, extraia só os CSVs das estações da
   caixa, sem alterar o conteúdo, e salve como `<codigo>_2026-11.csv`. Nesse caso o
   arquivo é o do ano inteiro: registre isso no log em vez de cortar o arquivo.
4. Se nada funcionar sem token ou sem login, pare e me diga as opções.

Coloque os scripts que escrever em `evita-chuva-tools/scripts/05_inmet*.py` (ou .sh)
e o log em `evita-chuva-tools/logs/05_inmet.log`. No log, registre: qual caminho
funcionou, a URL exata de cada download, o horário do download, e as estações sem
dados ou com dados faltando em novembro.

## 3. Fechar

- Faça commit de `evita-chuva-data/openmeteo/historical_forecast/`,
  `evita-chuva-data/inmet/` e `evita-chuva-tools/` na branch
  `ccr-2de4299c-jqpct5`, faça pull com rebase e depois push.
- Me mostre: nº de arquivos e tamanho do Open-Meteo; nº de estações na caixa;
  nº de estações com CSV; e quais vieram vazias.
