# =============================================================================
# rules.py
# =============================================================================
  # O que é este arquivo?
  #   É onde você diz, em linguagem simples, coisas como:
  #     "Mercadona é comida"
  #     "Vodafone é pessoal"
  #     "salário não é gasto"
  #
  # Por que ele existe separado?
  #   Porque você pode mexer nele sem precisar entender o pipeline.py.
  #   O pipeline só pergunta para este arquivo: "o que é isto?".
  #
  # Como o programa decide?
  #   Ele lê as regras de CIMA para BAIXO. A primeira que servir, vence.
  #   Por isso as regras mais específicas vêm primeiro.
  # =============================================================================

# "from __future__ import annotations" é só uma permissão para escrevermos
# tipos como tuple[Rule, ...] sem medo de erro em versões antigas do Python.
from __future__ import annotations

# Ferramentas que usamos aqui:
import re           # serve para buscar padrões de texto (expressões regulares)
import unicodedata  # serve para remover acentos ("Nómina" -> "NOMINA")
from dataclasses import dataclass  # serve para criar "caixinhas" com campos nomeados


# -----------------------------------------------------------------------------
# 1) CATEGORIAS PERMITIDAS
# -----------------------------------------------------------------------------
  # Mantemos exatamente as quatro categorias do arquivo de referência.
  # Se o dashboard espera "comida", "pessoal", "casa" e "produtos-limpeza",
  # não inventamos uma quinta categoria aqui — isso quebraria o dashboard.
  #
  # "tuple" é como uma lista que não muda. Usei tuple porque essas categorias
  # são fixas: não queremos que ninguém acrescente uma por engano.
CATEGORIAS = ("comida", "pessoal", "casa", "produtos-limpeza")


# -----------------------------------------------------------------------------
# 2) O QUE É UMA REGRA
# -----------------------------------------------------------------------------
  # @dataclass é um "atalho" que cria uma caixinha com campos já prontos.
  # Em vez de escrever vários parâmetros na mão, nós declaramos os campos.
  #
  # Pense na Rule como um cartão com 4 informações:
  #   pattern   -> o texto que estamos procurando (ex.: "MERCADONA")
  #   gastos    -> o nome bonito que vai na coluna Gastos (ex.: "Mercadona")
  #   descricao -> a categoria (ex.: "comida")
  #   note      -> um aviso opcional (ex.: "revisar" = "confira esta")
@dataclass(frozen=True)
class Rule:
    """Um cartão de regra: o que procurar e o que fazer quando achar."""

    pattern: re.Pattern[str]  # o padrão de busca já preparado pelo Python
    gastos: str               # etiqueta final da coluna "Gastos"
    descricao: str            # categoria final da coluna "Descrição"
    note: str = ""            # vazio = tudo bem; "revisar" = precisa de olho humano


def _rule(pattern: str, gastos: str, descricao: str, note: str = "") -> Rule:
    """Atalho para criar uma Rule sem escrever 'Rule(...)' toda vez.

    O nome começa com "_" para indicar: é um ajudante interno deste arquivo.
    O parâmetro re.IGNORECASE faz o Python ignorar maiúsculas/minúsculas.
    Assim "mercadona", "MERCADONA" e "Mercadona" casam com a mesma regra.
    """
    return Rule(re.compile(pattern, re.IGNORECASE), gastos, descricao, note)


def normalizar(texto: object) -> str:
    """Deixa o texto parecido antes de comparar com as regras.

    O que ele faz, passo a passo:
      1) str(texto)  -> transforma qualquer coisa em texto
      2) NFKD + encode -> separa o acento da letra ("ó" vira "o" + "~")
      3) decode       -> joga o acento fora, ficando só "o"
      4) upper()      -> deixa tudo maiúsculo
      5) split()+join -> tira espaços repetidos e espaços nas bordas

    Resultado: "Nómina  de   setembro" vira "NOMINA DE SETEMBRO".
    Isso evita que a mesma palavra deixe de casar por causa de acento ou espaço.
    """
    if texto is None:
        return ""  # se não veio texto, devolvemos um texto vazio

    sem_acento = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode("ascii")
    return " ".join(sem_acento.upper().split())


# -----------------------------------------------------------------------------
# 3) ENTENDENDO OS "PADRÕES" (expressões regulares)
# -----------------------------------------------------------------------------
  # Um padrão é como uma busca inteligente. Alguns sinais que aparecem abaixo:
  #
  #   MERCADONA        -> ache a palavra em qualquer lugar do texto
  #   A|B              -> "A ou B" (serve para vários nomes na mesma regra)
  #   \s+              -> um ou mais espaços
  #   .*               -> qualquer coisa no meio (usado em "ALQUILER.*INTERNET")
  #   \bDIA\b          -> a palavra "DIA" inteira, não dentro de outra palavra
  #
  # Você NÃO precisa decorar isso. Para adicionar uma loja nova, basta copiar
  # uma linha existente e trocar o nome dentro das aspas.

  # -----------------------------------------------------------------------------
  # 4) CONTAS PAGAS POR TRANSFERÊNCIA
  # -----------------------------------------------------------------------------
  # No Santander, a conta de luz aparece mais ou menos assim:
  #   "Transferencia Inmediata A Favor De Juan Pablo ... Concepto Factura De Luz"
  #
  # Ou seja: é uma transferência, MAS é um gasto de casa.
  # Por isso estas regras vêm ANTES da regra genérica que descarta transferências.
  # Se a ordem fosse trocada, a conta de luz seria jogada fora.
CONTAS_RULES: tuple[Rule, ...] = (
    # Cada serviço público com sua etiqueta e categoria "casa".
    _rule(r"FACTURA\s+DE\s+GAS|CONCEPTO\s+GAS", "FacturaGas", "casa"),
    _rule(r"FACTURA\s+DE\s+LUZ|CONCEPTO\s+LUZ", "FacturaLuz", "casa"),
    _rule(r"FACTURA\s+DE\s+AGUA|CONCEPTO\s+AGUA", "FacturaAgua", "casa"),
    _rule(r"FACTURA\s+DE\s+INTERNET|CONCEPTO\s+INTERNET", "FacturaInternet", "casa"),
)


# -----------------------------------------------------------------------------
# 5) LOJAS E ESTABELECIMENTOS
# -----------------------------------------------------------------------------
  # Estas regras servem para os dois bancos.
  # Exemplo: "Dia Supermercado" (Wise) e "Pago Movil En Dia 14043" (Santander)
  # caem na mesma regra e viram "MercadoDia / comida".
  #
  # ORDEM IMPORTANTE:
  #   Regras mais específicas primeiro. Se a regra de "Restaurante" viesse
  #   antes da regra de "MercadoDia", um texto que contém as duas palavras
  #   poderia ser classificado errado.
MERCHANT_RULES: tuple[Rule, ...] = (
    # --- supermercados e comida ------------------------------------------------
    # \b evita que "DIARIO" seja confundido com "DIA".
    _rule(r"\bDIA\b|MERCADO\s?DIA|DI[AA]\s+14", "MercadoDia", "comida"),
    _rule(r"MERCADONA", "Mercadona", "comida"),
    _rule(r"CARREFOUR", "Carrefour", "comida"),
    _rule(r"\bALDI\b|\bLIDL\b", "Aldi", "comida"),
    # Hiper Asia foi colocado em "pessoal" porque foi assim que você classificou
    # no histórico (HiperAsia, 25,58, pessoal). Se mudar de ideia, edite aqui.
    _rule(r"HIPER\s?ASIA", "HiperAsia", "pessoal"),
    _rule(r"ESTANCO|EL\s+KIOSKO", "Estanco-WhatsUp", "comida"),
    # Vários mercados pequenos foram agrupados numa etiqueta só.
    _rule(r"LATINO\s+ALIMENTA|BANGLA\s+ALIMENTA|ALIMENTACION|MINI\s+MARKET|AUTOSERVICIO|MULTISHOP|GS\.\s*EUROPA", "Alimentacion-Barrio", "comida"),
    _rule(r"PLAZA\s+CHINA|CHEESECAKE|SABORES\s+EXPRESS|DELICIAS", "Comida-Outros", "comida"),
    _rule(r"KEBAB|TACO\s?BELL|MCDONALD|BURGER|GUILIGANS|BAR\s+ABRIL|TORRES\s+BERMEJAS|RESTAURANTE|MADRID\s+AL\s+RANCHO|STARBUCKS|POLLOS", "Restaurante", "comida"),

    # --- telefonia e recargas --------------------------------------------------
    # No histórico, Vodafone está em "pessoal" (15,00), por isso mantemos assim.
    _rule(r"VODAFONE|PHONE\s+SHOP|FULLCARGA", "Vodafone", "pessoal"),

    # --- transporte ------------------------------------------------------------
    # "revisar" no fim avisa: esta classificação é uma suposição, confirme.
    _rule(r"\bCRTM\b|APP\s+CRT|MPASS", "Transporte-Metro", "pessoal", "revisar"),
    _rule(r"\bBOLT\b|\bUBER\b|\bFLIX\b", "Transporte-Uber", "pessoal"),

    # --- compras, saúde e serviços pessoais ------------------------------------
    _rule(r"BARBERSHOP|BARBEIRO", "Barbeiro", "pessoal"),
    _rule(r"ALTA\s?FIT|GIMNASIO", "Academia", "pessoal"),
    _rule(r"GAMMA", "GammaApp", "pessoal"),
    _rule(r"MANOMANO", "Manomano", "pessoal"),
    _rule(r"WALLAPOP", "Wallapop", "pessoal"),
    _rule(r"RE\s+READ|LIVROS", "Livros", "pessoal"),
    _rule(r"CIVITATIS|STEAM|SOHO|WHATS\s?UP", "Lazer", "pessoal"),
    _rule(r"CAJERO|RETIRADA\s+DE\s+EFECTIVO|Saque", "Saque_ATM", "pessoal"),
    _rule(r"EMPRESA\s+MUNICIP", "TaxaMunicipal", "pessoal", "revisar"),
)


# -----------------------------------------------------------------------------
# 6) TRADUÇÃO DAS CATEGORIAS DA WISE
# -----------------------------------------------------------------------------
  # O que é um dicionário?
  #   É uma caixa com "chave: valor". A chave é o que a Wise escreve;
  #   o valor é o que queremos escrever na nossa tabela.
  #
  # Exemplo: a Wise diz "Groceries". O dicionário responde:
  #   etiqueta "Comida-Outros", categoria "comida".
  #
  # Isso é usado só como PLANO B: primeiro tentamos o nome da loja nas regras
  # acima. Se não casar, usamos a categoria da Wise.
WISE_CATEGORY_MAP: dict[str, tuple[str, str]] = {
    "GROCERIES": ("Comida-Outros", "comida"),
    "EATING OUT": ("Restaurante", "comida"),
    "SHOPPING": ("Compras-Outros", "pessoal"),
    "PERSONAL CARE": ("Pessoal-Outros", "pessoal"),
    "TRANSPORT": ("Transporte-Uber", "pessoal"),
    "ENTERTAINMENT": ("Lazer", "pessoal"),
    "GENERAL": ("Outros", "pessoal"),
}


# -----------------------------------------------------------------------------
# 7) O QUE DESCARTAR
# -----------------------------------------------------------------------------
  # Aqui estão palavras que significam "isso NÃO é gasto".
  # No Santander, valores positivos já são descartados antes destas regras
  # (porque salário/reembolso sempre vem com sinal de +).
EXCLUDE_SANTANDER_RULES: tuple[str, ...] = (
    r"NOMINA",        # salário
    r"BONIFICACION",  # desconto ou reembolso do banco
    r"TRANSFERENCIA", # regra geral: o que sobrou como transferência fica de fora
    r"ISIE",
    # "Alquiler + Internet" no mesmo conceito -> uma única etiqueta.
    r"ALQUILER.*INTERNET|ARRIENDO.*INTERNET",
    # Aluguel sozinho.
    r"ALQUILER|ARRIENDO",
)

# Na Wise, estes nomes são transferências entre contas da própria família.
EXCLUDE_WISE_RULES: tuple[str, ...] = (
    r"HENRIQUE\s+GUEDES",
    r"MARIA\s+HELENA\s+GUEDES",
    r"ISIE",
    # "Alquiler + Internet" no mesmo conceito -> uma única etiqueta.
    r"ALQUILER.*INTERNET|ARRIENDO.*INTERNET",
    # Aluguel sozinho.
    r"ALQUILER|ARRIENDO",

)

# Algumas transferências da Wise parecem pagamento de conta (quem recebe é
# a mesma pessoa que recebe as contas no Santander), mas o extrato não diz
# qual conta. Mantemos na tabela com etiqueta própria e aviso de revisão.
WISE_TRANSFER_RULES: tuple[Rule, ...] = (
    _rule(r"JUAN\s+PABLO\s+CORTES", "Transferencia-JuanPablo", "casa", "revisar"),
)


# -----------------------------------------------------------------------------
# 8) FUNÇÕES QUE O PIPELINE USA
# -----------------------------------------------------------------------------

def primeira_regra(texto: object, regras: tuple[Rule, ...]) -> Rule | None:
    """Pergunta: qual é a primeira regra que combina com este texto?

      Passo a passo:
        1) normalizar(texto) deixa tudo maiúsculo e sem acento
        2) percorremos as regras uma por uma (é o "for")
        3) se uma casar, devolvemos ela com "return" e paramos
        4) se nenhuma casar, devolvemos "None" (palavra que quer dizer "nada")

      "Rule | None" na assinatura quer dizer: ou devolvemos uma Rule, ou None.
    """
    alvo = normalizar(texto)
    for regra in regras:
        if regra.pattern.search(alvo):
            return regra
    return None


def corresponde(texto: object, padroes: tuple[str, ...]) -> bool:
    """Responde sim ou não: este texto combina com algum padrão de descarte?

      Diferença em relação à função acima:
        - primeira_regra() devolve a regra inteira (para descobrir etiqueta/categoria)
        - corresponde() devolve só True (sim) ou False (não)

      "bool" é o tipo de True/False.
    """
    alvo = normalizar(texto)
    for padrao in padroes:
        # re.search() procura o padrão em qualquer parte do texto.
        if re.search(padrao, alvo):
            return True
    return False
