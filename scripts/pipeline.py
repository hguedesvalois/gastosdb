# =============================================================================
# pipeline.py — o "coração" do workflow
# =============================================================================
  # O que é este arquivo?
  #   É um "script": um texto com instruções que o computador executa de cima
  #   para baixo, como uma receita de bolo ou uma linha de montagem.
  #
  # O que ele faz, em uma frase:
  #   Pega 3 arquivos de origem, transforma todos no mesmo formato e gera
  #   um único arquivo: output/financeiro.csv.
  #
  # IMPORTANTE:
  #   As regras de classificação NÃO ficam aqui. Elas ficam em rules.py.
  #   Assim você ajusta o "que é gasto" sem precisar entender este arquivo.
  # =============================================================================

  # "from __future__ import annotations" é uma permissão para usarmos nomes de
  # tipos (como list[dict]) antes de eles serem definidos. Não muda o resultado;
  # só evita um erro em versões mais antigas do Python.
from __future__ import annotations

# "import" significa: "pegue uma ferramenta pronta e deixe disponível aqui".
import csv          # ferramenta para ler e escrever arquivos CSV (tabelas em texto)
from collections import Counter  # ferramenta para contar quantas vezes cada coisa aparece
from datetime import date, datetime  # ferramentas para trabalhar com datas
from pathlib import Path            # ferramenta para montar caminhos de arquivos

# "pandas" é a biblioteca que lê planilhas e CSVs e os transforma em "tabelas"
# dentro do programa ( chamamos essas tabelas de "DataFrame" ).
import pandas as pd

# Aqui importamos as regras do arquivo vizinho (rules.py).
from rules import (
    CONTAS_RULES,            # contas de luz/água/gás/aluguel pagas por transferência
    EXCLUDE_SANTANDER_RULES, # padrões do Santander que NÃO são gasto
    EXCLUDE_WISE_RULES,      # padrões da Wise que NÃO são gasto
    MERCHANT_RULES,          # lojas e estabelecimentos conhecidos
    WISE_CATEGORY_MAP,       # tradução das categorias da Wise para as nossas
    WISE_TRANSFER_RULES,     # transferências da Wise que parecem contas
    corresponde,             # função que responde "este texto casa com algum padrão?"
    primeira_regra,          # função que responde "qual é a primeira regra que casa?"
)


# -----------------------------------------------------------------------------
# 1) ONDE ESTÃO OS ARQUIVOS
# -----------------------------------------------------------------------------
  # __file__ é o caminho deste próprio arquivo.
  # ".parents[1]" significa: suba duas pastas a partir daqui.
  #   scripts/pipeline.py  ->  pasta "scripts"  ->  pasta raiz do projeto
  # Isso garante que o programa funcione mesmo se você rodar de outra pasta.
RAIZ = Path(__file__).resolve().parents[1]

# Agora montamos os caminhos completos usando a raiz como ponto de partida.
PASTA_ORIGEM = RAIZ / "source-files"          # onde os arquivos brutos ficam
ARQUIVO_SAIDA = RAIZ / "output" / "financeiro.csv"  # onde o resultado será salvo

# Nomes exatos dos arquivos que já conhecemos.
NOME_HISTORICO = "Financeiro2025-2026.xlsx - Gastos.csv"
NOME_WISE = "transaction-history.csv"

# O arquivo do Santander tem data e hora no nome (ex.: ...2026-11-19T14_19...).
  # Por isso usamos um "curinga": SANTANDER*.xls quer dizer
  # "qualquer arquivo que comece com SANTANDER e termine com .xls".
PADRAO_SANTANDER = "SANTANDER*.xls"

# Cabeçalho do arquivo final. Precisa ser igual ao do histórico para que
# o dashboard e o Excel reconheçam as colunas.
# "€" é o símbolo do euro; "Descrição" é a categoria (comida, pessoal, casa...).
CABECALHO = ["Gastos", "Valor(€)", "Descrição", "Data"]

# Os cabeçalhos do histórico podem vir com acento ou com o símbolo do euro.
# Este dicionário funciona como um "tradutor":
  # chave = como veio no arquivo | valor = como queremos chamar no programa.
  # Assim "Valor(€)", "valor(e)" e "valor" viram todos apenas "valor".
RENOMEAR_HISTORICO = {
    "gastos": "gastos",
    "valor(€)": "valor",
    "valor(e)": "valor",
    "valor": "valor",
    "descrição": "descricao",
    "descricao": "descricao",
    "data": "data",
}


# -----------------------------------------------------------------------------
# 2) FUNÇÕES PEQUENAS DE CONVERSÃO
# -----------------------------------------------------------------------------
  # O que é uma função?
  #   É um "aparelho" com nome: você entrega uma coisa (parâmetro), ele faz
  #   um trabalho e devolve outra coisa (return).
  # Cada banco escreve valor e data de um jeito diferente. Estas funções
  # "traduzem" tudo para o mesmo padrão antes de montarmos a tabela final.

def valor_para_numero(valor: object) -> float:
    """Transforma textos como '30,61' no número 30.61.

    Por que isso é necessário?
      No Excel em português, 30,61 é um texto com vírgula decimal.
      O Python, por padrão, entende número com ponto: 30.61.
      Então precisamos trocar a vírgula por ponto antes de somar/ordenar.

    Regrinha usada:
      - "30,61"  -> "30.61"  (vírgula é decimal)
      - "1.234,56" -> "1234.56" (ponto é milhar, vírgula é decimal)
      - 30 (já é número) -> continua 30.0
    """
    # str() transforma python object em texto.
    # strip() tira espaços nas bordas. replace() substitui pedaços do texto.
    texto = str(valor).strip().replace("€", "").replace(" ", "")

    # Se o texto tem os dois sinais, o ponto é milhar e a vírgula é decimal.
    if "," in texto and "." in texto:
        texto = texto.replace(".", "").replace(",", ".")
    # Se só tem vírgula, ela é decimal.
    elif "," in texto:
        texto = texto.replace(",", ".")

    # float() transforma o texto em número com casas decimais.
    return float(texto)


def numero_para_valor(valor: float) -> str:
    """Faz o caminho de volta: 30.61 -> '30,61'.

    Por que arredondamos e tiramos os zeros no fim?
      O arquivo de referência escreve "9,8" e não "9,80".
      Então formatamos com 2 casas e removemos o que sobra:
        30.61 -> "30.61" -> "30,61"
        12.0  -> "12.00" -> "12"   (fica igual ao histórico)
    """
    # f"{valor:.2f}" = escreva o número com exatamente 2 casas decimais.
    # rstrip("0") tira zeros no fim; rstrip(".") tira o ponto se ele sobrar.
    texto = f"{valor:.2f}".rstrip("0").rstrip(".")
    return texto.replace(".", ",")


def data_historico(texto: object) -> date:
    """Converte a data do nosso histórico antigo.

      Formato de lá: 03-09-26
      Leitura correta: mês=03, dia=09, ano=2026 (9 de março).

      "%m-%d-%y" é a "receita" para o Python:
        %m = mês com dois dígitos | %d = dia | %y = ano com dois dígitos.
    """
    return datetime.strptime(str(texto).strip(), "%m-%d-%y").date()


def data_santander(texto: object) -> date:
    """Converte a data do extrato do Santander.

      Formato de lá: 19/11/2026
      Leitura correta: dia=19, mês=11, ano=2026 (19 de novembro).

      "%d/%m/%Y" = dia/mês/ano com o ano completo (4 dígitos).
      """
    return datetime.strptime(str(texto).strip(), "%d/%m/%Y").date()


def data_wise(texto: object) -> date:
    """Converte a data da Wise — este é o caso mais complicado.

      A Wise exportou datas MISTURADAS no mesmo arquivo:
        11/16/26  -> 16 de novembro (aqui é mês/dia, porque 16 não pode ser mês)
        10/11/26  -> 10 de novembro (aqui é dia/mês, porque 11 pode ser mês)
        8/30/26   -> 30 de agosto   (30 não pode ser mês)

      Como sabemos? As linhas vêm em ordem decrescente de data.
      Se lêssemos "10/11/26" como 10 de outubro, a ordem quebraria.

      O código abaixo decide pelo número que passa de 12:
        se o SEGUNDO número é > 12, ele é o dia -> formato mês/dia;
        se o PRIMEIRO número é > 12, ele é o dia -> formato mês/dia invertido;
        se os dois são <= 12, assumimos dia/mês (formato europeu).
    """
    # Cada linha vem como "11/16/26 14:19". split()[0] pega só "11/16/26".
    pedaco = str(texto).strip().split()[0]

    # Separamos os três números por "/" e guardamos em a, b e ano.
    a, b, ano = (int(x) for x in pedaco.split("/"))

    # Ano de dois dígitos: 26 -> 2026.
    ano = 2000 + ano if ano < 100 else ano

    # Agora decidimos qual número é o mês e qual é o dia.
    if b > 12 and a <= 12:
        mes, dia = a, b     # exemplo: 11/16 -> mês 11, dia 16
    elif a > 12 and b <= 12:
        mes, dia = b, a     # exemplo: 30/11 -> mês 11, dia 30
    else:
        dia, mes = a, b     # exemplo: 10/11 -> dia 10, mês 11

    # date() monta uma data completa (ano, mês, dia).
    return date(ano, mes, dia)


# -----------------------------------------------------------------------------
# 3) AS LINHAS DA NOSSA TABELA
# -----------------------------------------------------------------------------
  # O que é um dicionário?
  #   É uma "caixa com etiquetas". Em vez de guardar coisas pela posição,
  #   guardamos pelo nome: linha["gastos"], linha["valor"], etc.
  #   Fica muito mais fácil de ler do que uma lista de números soltos.
  #
  # Toda linha que passa pelo programa vira um dicionário com estas etiquetas:
  #   gastos    -> nome da loja/conta (ex.: "Mercadona")
  #   valor     -> número positivo (ex.: 30.61)
  #   descricao -> categoria (comida, pessoal, casa, produtos-limpeza)
  #   data      -> uma data do tipo date
  #   origem    -> de onde veio (historico, santander ou wise)
  #   incluida  -> True se entra na tabela final, False se foi descartada
  #   motivo    -> por que foi descartada ou por que precisa de revisão
  #   raw       -> o texto original, para conferência

def linha_gasto(
    gastos: str,
    valor: float,
    descricao: str,
    data: date,
    origem: str,
    raw: object,
    motivo: str = "",
) -> dict:
    """Monta uma linha que VAI para a tabela final.

      - abs() garante que o valor seja positivo. No extrato do Santander as
        saídas vêm com sinal de menos (-52.85), mas na tabela queremos 52.85.
      - round(..., 2) arredonda para 2 casas decimais (centavos).
      - motivo fica vazio na maioria dos casos. Quando não está vazio, é um
        aviso: "confira esta classificação".
    """
    return {
        "gastos": str(gastos).strip(),
        "valor": round(abs(float(valor)), 2),
        "descricao": descricao,
        "data": data,
        "origem": origem,
        "incluida": True,
        "motivo": motivo,
        "raw": str(raw),
    }


def linha_descartada(data: date, origem: str, raw: object, motivo: str) -> dict:
    """Monta uma linha que NÃO vai para a tabela final.

    Por que guardar algo que foi descartado?
      Para podermos contar e mostrar no final: "descartamos 19 entradas,
      8 transferências internas...". Assim você confere se o filtro está certo.
      O campo "incluida" é que decide se ela aparece ou não no CSV final.
    """
    return {
        "gastos": "",
        "valor": 0.0,
        "descricao": "",
        "data": data,
        "origem": origem,
        "incluida": False,
        "motivo": motivo,
        "raw": str(raw),
    }


# -----------------------------------------------------------------------------
# 4) LEITURA DOS ARQUIVOS
# -----------------------------------------------------------------------------
# Cada função abaixo lê um arquivo e devolve uma LISTA de linhas.
# O que é uma lista? Uma sequência de coisas: [linha1, linha2, linha3...].
# No final nós juntamos as três listas com o sinal de "+".

def ler_historico(caminho: Path) -> list[dict]:
    """Lê o arquivo Financeiro2025-2026.xlsx - Gastos.csv (já tratado por você).

    Este arquivo é nossa referência de formato. Ele não precisa de classificação:
    só precisamos adaptar os nomes das colunas e converter valor/data.
    """
    # pd.read_csv lê o arquivo e devolve uma tabela (DataFrame).
    # encoding="utf-8-sig" — o "sig" é uma marquinha que o Excel usa
    # para saber que há acentos no arquivo. Sem isso, "Descrição" pode virar
    # "DescriÃ§Ã£o".
    tabela = pd.read_csv(caminho, encoding="utf-8-sig")

    # Troca os nomes das colunas pelos nomes simples que usamos no programa.
    tabela.columns = [
        RENOMEAR_HISTORICO.get(str(c).strip().lower(), str(c).strip().lower())
        for c in tabela.columns
    ]

    # O arquivo termina com linhas ", , ," vazias. dropna(how="all") remove
    # linhas em que TODAS as colunas estão vazias.
    tabela = tabela.dropna(how="all")

    # Além disso, garantimos que a coluna "gastos" não esteja vazia.
    # astype(str) transforma o valor em texto; str.strip() tira espaços;
    # str.len() > 0 significa "tem pelo menos uma letra".
    tabela = tabela[tabela["gastos"].astype(str).str.strip().str.len() > 0]

    linhas: list[dict] = []

    # "for ... in ..." é um LAÇO: repete o bloco para cada linha da tabela.
    # iterrows() entrega (índice, linha). O índice não usamos, por isso "_".
    for _, registro in tabela.iterrows():
        # append() coloca a nova linha no fim da nossa lista.
        linhas.append(
            linha_gasto(
                gastos=registro["gastos"],
                valor=valor_para_numero(registro["valor"]),
                descricao=str(registro["descricao"]).strip().lower(),
                data=data_historico(registro["data"]),
                origem="historico",
                raw=registro.to_dict(),
            )
        )
    return linhas


def ler_santander(caminho: Path) -> list[dict]:
    """Lê o arquivo .xls do Santander, aba 'Movimientos'.

    O .xls é um formato antigo de planilha. Por isso usamos o "motor"
    calamine, que sabe abrir esse tipo de arquivo.

    As 7 primeiras linhas da aba são cabeçalho/saldo (não são transações).
    skiprows=7 significa: pule essas 7 linhas e comece na linha 8.
    """
    tabela = pd.read_excel(
        caminho,
        sheet_name="Movimientos",  # nome da aba que contém os movimentos
        skiprows=7,                # pula as 7 linhas de cabeçalho/saldo
        engine="calamine",         # motor que lê .xls antigo
    )

    # Renomeamos as 5 colunas para nomes curtos e previsíveis.
    tabela.columns = ["data", "data_valor", "concepto", "importe", "saldo"]

    # Tiramos linhas sem data ou sem descrição (podem ser separadores vazios).
    tabela = tabela[tabela["data"].notna() & tabela["concepto"].notna()]

    linhas: list[dict] = []

    for _, registro in tabela.iterrows():
        data = data_santander(registro["data"])
        conceito = str(registro["concepto"])  # texto completo do extrato

        # pd.to_numeric tenta transformar o valor em número.
        # errors="coerce" diz: se não der, coloque "NaN" (não é número).
        valor = pd.to_numeric(registro["importe"], errors="coerce")

        # VALOR POSITIVO NÃO É GASTO.
        # No Santander, -52.85 é uma compra (saída). +961.74 é salário (entrada).
        # Então descartamos tudo que é >= 0 (maior ou igual a zero).
        if pd.isna(valor) or float(valor) >= 0:
            linhas.append(linha_descartada(data, "santander", conceito, "entrada/reembolso"))
            continue  # "continue" = pule para a próxima linha do arquivo

        # Agora vem a classificação. A ORDEM importa muito:
        #
        # 1º) CONTAS: "Transferencia ... Concepto Factura De Luz" parece
        #     transferência, mas é conta de luz. Se a regra genérica de
        #     transferência viesse primeiro, perderíamos esse gasto.
        regra = primeira_regra(conceito, CONTAS_RULES)

        # 2º) LOJAS: se não é conta, tentamos reconhecer Mercadona, Dia,
        #     Uber, Vodafone etc. "regra is None" quer dizer "nada casou".
        if regra is None:
            regra = primeira_regra(conceito, MERCHANT_RULES)

        # Se alguma regra casou, criamos a linha do gasto.
        if regra is not None:
            linhas.append(
                linha_gasto(
                    gastos=regra.gastos,
                    valor=float(valor),
                    descricao=regra.descricao,
                    data=data,
                    origem="santander",
                    raw=conceito,
                    motivo=regra.note,  # pode ser "revisar"
                )
            )

        # Se não casou nenhuma regra de gasto, verificamos se é descarte
        # conhecido (salário, bônus ou transferência entre contas).
        elif corresponde(conceito, EXCLUDE_SANTANDER_RULES):
            linhas.append(
                linha_descartada(data, "santander", conceito, "transferência interna/sem natureza de gasto")
            )

        # Último caso: não é entrada, não é conta, não é loja conhecida.
        # Mantemos como "pessoal" e avisamos para você conferir depois.
        else:
            linhas.append(
                linha_gasto(
                    gastos="Outros",
                    valor=float(valor),
                    descricao="pessoal",
                    data=data,
                    origem="santander",
                    raw=conceito,
                    motivo="sem regra — classificado como pessoal",
                )
            )
    return linhas


def ler_wise(caminho: Path) -> list[dict]:
    """Lê o histórico da Wise (transaction-history.csv).

      A Wise já traz uma coluna "Category" (Groceries, Shopping, Transport...).
      Usamos essa categoria como PLANO B, quando o nome da loja não casar
      com nenhuma regra nossa.
    """
    tabela = pd.read_csv(caminho, encoding="utf-8-sig")
    linhas: list[dict] = []

    for _, registro in tabela.iterrows():
        # Pegamos os campos que interessam. Cada um vira uma variável
        # (um nome que guarda um valor).
        data = data_wise(registro["Created on"])
        nome = str(registro["Target name"])          # para quem foi o dinheiro
        identificador = str(registro["ID"])          # tipo de transação
        status = str(registro["Status"])             # COMPLETED, PENDING...
        direcao = str(registro["Direction"])         # IN = entrou, OUT = saiu
        categoria = str(registro["Category"]).upper()  # categoria da Wise
        moeda = str(registro["Target currency"])     # EUR ou BRL
        valor = pd.to_numeric(registro["Target amount (after fees)"], errors="coerce")

        # Cada "if + continue" é um filtro. Se a condição for verdadeira,
        # a linha é descartada e pulamos para a próxima.
        #
        # Filtro 1: só transações CONCLUÍDAS.
        if status != "COMPLETED":
            linhas.append(linha_descartada(data, "wise", nome, f"status {status}"))
            continue

        # Filtro 2: só saídas de dinheiro (OUT). IN e NEUTRAL não são gasto.
        # "MONEY ADDED" é quando você coloca dinheiro na conta Wise.
        if direcao != "OUT" or categoria == "MONEY ADDED":
            linhas.append(linha_descartada(data, "wise", nome, "entrada ou conversão"))
            continue

        # Filtro 3: a tabela final está em EUROS. Linhas em BRL são
        # recargas/conversões, não gastos em euros.
        if moeda != "EUR":
            linhas.append(linha_descartada(data, "wise", nome, "moeda diferente de EUR"))
            continue

        # Filtro 4: valor que não deu para converter em número.
        if pd.isna(valor):
            linhas.append(linha_descartada(data, "wise", nome, "valor inválido"))
            continue

        # Filtro 5: transferências para você ou para a família.
        # startswith("TRANSFER-") identifica transferências pelo ID.
        if identificador.startswith("TRANSFER-") and corresponde(nome, EXCLUDE_WISE_RULES):
            linhas.append(linha_descartada(data, "wise", nome, "transferência interna"))
            continue

        # Depois dos filtros, decidimos a etiqueta do gasto.
        if identificador.startswith("TRANSFER-"):
            # Transferência que sobrou: pode ser pagamento de conta.
            regra = primeira_regra(nome, WISE_TRANSFER_RULES)
            if regra is None:
                # Se não sabemos o que é, descartamos em vez de chutar.
                linhas.append(
                    linha_descartada(data, "wise", nome, "transferência sem natureza de gasto")
                )
                continue
        else:
            # Compra no cartão: tentamos reconhecer o nome da loja.
            regra = primeira_regra(nome, MERCHANT_RULES)

        # Se reconhecemos a loja, usamos a etiqueta e a categoria da regra.
        if regra is not None:
            linhas.append(
                linha_gasto(
                    gastos=regra.gastos,
                    valor=float(valor),
                    descricao=regra.descricao,
                    data=data,
                    origem="wise",
                    raw=nome,
                    motivo=regra.note,
                )
            )
        else:
            # Se não reconhecemos, usamos a categoria que a própria Wise deu.
            # .get(chave, valor_padrao) procura a categoria no dicionário;
            # se não achar, usa ("Outros", "pessoal").
            etiqueta, descricao = WISE_CATEGORY_MAP.get(categoria, ("Outros", "pessoal"))
            linhas.append(
                linha_gasto(
                    gastos=etiqueta,
                    valor=float(valor),
                    descricao=descricao,
                    data=data,
                    origem="wise",
                    raw=nome,
                    motivo="categoria da Wise" if categoria in WISE_CATEGORY_MAP else "categoria da Wise desconhecida",
                )
            )
    return linhas


# -----------------------------------------------------------------------------
# 5) CONSOLIDAÇÃO E ESCRITA DO ARQUIVO FINAL
# -----------------------------------------------------------------------------

def remover_duplicatas(linhas: list[dict]) -> tuple[list[dict], int]:
    """Evita contar duas vezes o mesmo gasto.

    O que é uma duplicata?
      Uma linha com a MESMA data, o MESMO valor e o MESMO estabelecimento.
      Exemplo: se o histórico e o Santander têm o mesmo MercadoDia de 5,73
      no dia 16/11, é provavelmente a mesma compra.

    Como o programa detecta isso?
      Montamos uma "chave" com essas três informações e guardamos as chaves
      já vistas num conjunto (set). Se a chave já existe, pulamos a linha.

      O conjunto é como uma lista que só guarda itens únicos e responde
      rapidamente: "eu já vi esta chave?".
    """
    vistos: set[tuple[str, str, str]] = set()
    resultado: list[dict] = []
    duplicatas = 0

    # A ordem da lista "linhas" é: histórico, depois Santander, depois Wise.
    # Portanto, se houver duplicata, o programa mantém a PRIMEIRA que apareceu
    # (a do histórico, que já foi conferida por você).
    for linha in linhas:
        if not linha["incluida"]:
            continue  # descartadas nunca entram na disputa

        # " ".join(...upper().split()) tira espaços repetidos e deixa maiúsculo,
        # para "MercadoDia" e "mercadodia " gerarem a mesma chave.
        chave = (
            linha["data"].isoformat(),          # data como texto "2026-11-16"
            f"{linha['valor']:.2f}",            # valor com 2 casas, para 17 e 17.0 serem iguais
            " ".join(linha["gastos"].upper().split()),
        )

        if chave in vistos:
            duplicatas += 1
            continue

        vistos.add(chave)
        resultado.append(linha)

    # Devolvemos duas coisas: a lista limpa e quantas duplicatas saíram.
    return resultado, duplicatas


def escrever_csv(caminho: Path, linhas: list[dict]) -> None:
    """Grava a tabela final em output/financeiro.csv.

    Alguns detalhes importantes:
      - mkdir(parents=True, exist_ok=True) cria a pasta "output" se ela não
        existir. "exist_ok" quer dizer: se já existe, tudo bem, não apague.
      - "with open(...)" abre o arquivo e garante que ele seja fechado
        automaticamente no fim (isso evita arquivo corrompido).
      - encoding="utf-8-sig" coloca a marquinha que o Excel precisa para
        mostrar "Descrição" com acento.
      - csv.writer escreve cada linha separando as colunas por vírgula.
      - strftime("%m-%d-%y") escreve a data como 11-19-26, igual ao histórico.
    """
    caminho.parent.mkdir(parents=True, exist_ok=True)

    with caminho.open("w", encoding="utf-8-sig", newline="") as arquivo:
        escritor = csv.writer(arquivo)

        # Primeira linha do arquivo: os nomes das colunas.
        escritor.writerow(CABECALHO)

        # Depois, uma linha para cada gasto.
        for linha in linhas:
            escritor.writerow(
                [
                    linha["gastos"],
                    numero_para_valor(linha["valor"]),
                    linha["descricao"],
                    linha["data"].strftime("%m-%d-%y"),
                ]
            )


def main() -> None:
    """Função principal: executa as etapas em ordem.

    Pense nela como o "maestro" que chama cada aparelho na hora certa.
    """
    # ETAPA 1 — encontrar o arquivo do Santander.
    # glob() procura arquivos que casam com o curinga e devolve uma LISTA.
    santander = list(PASTA_ORIGEM.glob(PADRAO_SANTANDER))
    if len(santander) != 1:
        # Se encontrar 0 ou 2 arquivos, paramos com uma mensagem clara.
        raise SystemExit(
            f"Esperava 1 arquivo do Santander em {PASTA_ORIGEM}; encontrei {len(santander)}"
        )

    # ETAPA 2 — ler os três arquivos e juntar tudo numa lista só.
    # O sinal de "+" entre listas significa "coloque uma depois da outra".
    linhas = (
        ler_historico(PASTA_ORIGEM / NOME_HISTORICO)
        + ler_santander(santander[0])
        + ler_wise(PASTA_ORIGEM / NOME_WISE)
    )

    # ETAPA 3 — limpar e ordenar.
    # O sort() do Python é "estável": se duas linhas têm a mesma data,
    # elas ficam na ordem em que já estavam (histórico > Santander > Wise).
    finais, duplicatas = remover_duplicatas(linhas)
    finais.sort(key=lambda linha: linha["data"])

    # ETAPA 4 — escrever o CSV final.
    escrever_csv(ARQUIVO_SAIDA, finais)

    # ETAPA 5 — mostrar um resumo no terminal.
    # Nada extra é salvo em disco: só o arquivo financeiro.csv.
    #
    # "list comprehension" é um atalho para filtrar uma lista:
    #   [linha for linha in linhas if not linha["incluida"]]
    # lê-se: "me dê as linhas cujo campo incluida é False".
    descartadas = [linha for linha in linhas if not linha["incluida"]]
    revisar = [linha for linha in finais if linha["motivo"]]

    # f"..." é uma "f-string": permite colocar variáveis dentro do texto
    # usando { }. Por isso {len(finais)} mostra o número de linhas.
    print(f"Arquivo gerado: {ARQUIVO_SAIDA}")
    print(f"Linhas na tabela final: {len(finais)}")

    # Counter conta quantas linhas vieram de cada origem.
    print("Por origem: " + ", ".join(
        f"{origem}={total}"
        for origem, total in sorted(Counter(l["origem"] for l in finais).items())
    ))
    print(f"Descartadas: {len(descartadas)} | Duplicatas removidas: {duplicatas}")

    # most_common() devolve os motivos mais frequentes primeiro.
    for motivo, total in Counter(l["motivo"] for l in descartadas).most_common():
        print(f"  - {motivo}: {total}")

    if revisar:
        print(f"Classificações para revisar ({len(revisar)}):")
        for rotulo, total in Counter(l["gastos"] for l in revisar).most_common(10):
            print(f"  - {rotulo}: {total}")


# Esta parte responde à pergunta: "quando este arquivo deve rodar?".
# Se você executar diretamente (python scripts/pipeline.py), __name__ é "__main__"
# e a função principal é chamada.
# Se outro arquivo importar este, nada acontece automaticamente.
if __name__ == "__main__":
    main()
