# gastosDB — workflow de limpeza de gastos

## Como rodar

```bash
./run.sh
```

Na primeira execução o `run.sh` cria `.venv/` e instala as bibliotecas de `requirements.txt`. Nas próximas, só roda o pipeline.

Saída: `output/financeiro.csv`, com exatamente as colunas do arquivo de referência:

```text
Gastos,Valor(€),Descrição,Data
```

## O que o pipeline faz (em ordem)

1. Lê `source-files/Financeiro2025-2026.xlsx - Gastos.csv` (histórico já tratado).
2. Lê a aba `Movimientos` de `source-files/SANTANDER-transactions_*.xls`.
3. Lê `source-files/transaction-history.csv` (Wise).
4. Descarta entradas, salários, reembolsos, conversões em BRL e transferências internas.
5. Classifica cada gasto com as regras de `scripts/rules.py`.
6. Remove duplicatas (mesma data + mesmo valor + mesmo estabelecimento).
7. Ordena tudo por data e escreve o CSV final em `output/`.

O resumo no terminal mostra quantas linhas foram descartadas e por quê, além das classificações que precisam de revisão.

## Decisões tomadas

- **Categorias:** mantive as quatro do arquivo de referência (`comida`, `pessoal`, `casa`, `produtos-limpeza`). Categorias da Wise como `Eating out` e `Entertainment` foram mapeadas para elas.
- **Valor:** sempre positivo, com vírgula decimal (ex.: `30,61`), igual ao histórico.
- **Data:** `MM-DD-YY`, igual ao histórico (`11-19-26` = 19 de novembro de 2026).
- **Atenção especial nas datas da Wise:** a exportação mistura `MM/DD` e `DD/MM`. A função `data_wise()` explica o critério usado.
- **Codificação:** `utf-8-sig` (BOM), para o Excel abrir os acentos corretamente.
- **Histórico preservado:** os arquivos em `source-files/` nunca são alterados.

## Pontos que vale você conferir

O resumo sinaliza classificações com `revisar`:

- `Transporte-Metro` (10 linhas): o conceito `MPASS`/`CRTM` parece recarga de transporte, mas confirme.
- `Transferencia-JuanPablo` (2 linhas): parece pagamento de conta, mas o extrato não diz qual.
- `TaxaMunicipal` (1 linha): conceito `Empresa Municip`, não tenho certeza da natureza.
- Transferências mensais para **Shirley Peixoto Guedes Raupp** (233,33) foram **descartadas** como transferência interna. Se forem um gasto real, me avise que eu incluo.

## Como ajustar uma regra

Abra `scripts/rules.py` e edite apenas a lista `MERCHANT_RULES`. Exemplo:

```python
_rule(r"NOME_NOVO", "EtiquetaCerta", "comida"),
```

Para excluir algo que não é gasto, acrescente um padrão em `EXCLUDE_SANTANDER_RULES` ou `EXCLUDE_WISE_RULES`. Depois rode `./run.sh` de novo.

## Dashboard

O painel está em `dashboard/` e usa apenas **HTML, CSS e JavaScript puros** — sem bibliotecas, sem `npm`, sem etapa de build. Isso foi escolhido de propósito: dá para ler todos os arquivos de ponta a ponta e entender cada parte.

### Como abrir

```bash
./start-dashboard.sh
```

Depois acesse **http://localhost:8000/dashboard/** no navegador. Para parar, aperte `Ctrl+C` no terminal.

> Não abra `dashboard/index.html` com duplo clique. O navegador bloqueia a leitura do CSV por segurança. O `start-dashboard.sh` cria um servidor local só para isso.

### O que aparece

- Cartões com total gasto, período, média por mês e categoria principal;
- gráfico de barras com gastos por mês;
- gráfico de barras com gastos por categoria, cada categoria com uma cor.

### Arquivos do dashboard

| Arquivo | Função |
|---|---|
| `dashboard/index.html` | estrutura da página (títulos, cartões, áreas dos gráficos). |
| `dashboard/styles.css` | cores, espaçamentos e layout responsivo. |
| `dashboard/app.js` | lê `output/financeiro.csv`, soma os valores e cria as barras. |

Todos têm comentários detalhados em português, explicando até conceitos básicos como `for`, `Map`, `fetch` e `grid`.

### Por que não usei Chart.js?

Porque o objetivo é um primeiro projeto de estudo. Fazer as barras com `div` e CSS mostra como a página é montada e evita depender de internet. Se depois você quiser algo mais avançado, trocar por Chart.js é fácil — a parte de leitura e soma dos dados continua igual.
