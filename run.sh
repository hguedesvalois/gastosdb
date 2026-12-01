#!/usr/bin/env bash

# =============================================================================
# run.sh — o "botão de ligar" do projeto
# =============================================================================
# O que é este arquivo?
#   É um script de terminal (shell). Ele só faz duas coisas:
#     1) preparar o ambiente, se ainda não estiver pronto;
#     2) chamar o pipeline.py.
#
# Como usar:
#   Abra um terminal dentro da pasta gastosDB e digite:  ./run.sh
# =============================================================================

# "set -e" é um cuidado de segurança:
# se algum comando der erro, o script para na hora em vez de continuar
# e gerar um arquivo pela metade.
set -e

# "cd" significa "mude para esta pasta".
# "$(dirname "$0")" descobre onde este arquivo está, mesmo que você tenha
# chamado o script de outro lugar. Assim o caminho fica sempre correto.
cd "$(dirname "$0")"

# "if" é uma decisão: "se a condição for verdadeira, faça isto".
# A condição abaixo pergunta:
#   existe um Python dentro da pasta .venv/bin?
# O "-x" quer dizer "é executável" (pode ser rodado).
#
# O que é .venv?
#   É uma "pasta isolada" com as bibliotecas do projeto.
#   Isso evita misturar com outras bibliotecas instaladas no seu computador.
if [ ! -x .venv/bin/python ]; then
  echo "Criando ambiente virtual (.venv)..."

  # Cria a pasta .venv com um Python dedicado a este projeto.
  python3 -m venv .venv

  # Instala as bibliotecas listadas em requirements.txt.
  # "pip" é o instalador de bibliotecas do Python.
  .venv/bin/pip install -r requirements.txt

# "fi" fecha o "if". Depois dele, o script continua normalmente.
fi

# Agora sim: executa o pipeline usando o Python do .venv.
# Toda a lógica de limpeza está dentro desse arquivo.
.venv/bin/python scripts/pipeline.py
