#!/usr/bin/env bash

# =============================================================================
# start-dashboard.sh — liga o painel no navegador
# =============================================================================
# Por que precisamos de um servidor?
#   O navegador não deixa uma página ler arquivos do computador diretamente
#   quando você abre o HTML com duplo clique (isso é uma regra de segurança).
#   Este script inicia um "servidor local": um programinha que entrega os
#   arquivos da pasta para o navegador, apenas no seu computador.
#
# Como usar:
#   1) rode:  ./start-dashboard.sh
#   2) abra:  http://localhost:8000/dashboard/
#   3) para parar, aperte Ctrl+C no terminal
# =============================================================================

# "set -e" faz o script parar se algo der errado.
set -e

# Vai para a pasta onde este script está (a raiz de gastosDB).
cd "$(dirname "$0")"

echo "A abrir o painel em http://localhost:8000/dashboard/"
echo "Pressione Ctrl+C para parar."

# python3 -m http.server 8000 cria o servidor local na porta 8000.
# A partir daqui, o navegador consegue ler dashboard/index.html e
# também output/financeiro.csv (que está uma pasta acima do dashboard).
python3 -m http.server 8000
