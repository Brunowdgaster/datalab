#!/usr/bin/env bash
# roda.sh -- chama o Maxima e devolve os valores EXATOS do caso pedido.
#
#     ./maxima/roda.sh bem
#     ./maxima/roda.sh mal --fracao
#
# ## Por que um invólucro
#
# O Maxima imprime um aviso do sistema de ajuda em stderr a cada execução
# nesta instalação (`maxima-index-html.lisp: File does not exist`), e o
# `--batch-string` exige escapar `$` e `"`. Enterrar isso num invólucro deixa
# o `exato.mac` legível e torna a chamada igual às dos outros nove módulos.
#
# ## O que ele NAO faz
#
# Não converte para float. A saída traz a fração exata e um bfloat de 40
# dígitos, e quem compara decide o que fazer. Reduzir a `double` aqui jogaria
# fora justamente o que o Maxima tem de diferente.
set -u -o pipefail
cd "$(dirname "$0")/.."

caso="${1:-bem}"
csv="dados/${caso}.csv"
[ -r "$csv" ] || { echo "não encontro $csv" >&2; exit 1; }

saida=$(timeout 300 maxima --very-quiet \
    --batch-string="CSV:\"$csv\"\$ batchload(\"maxima/exato.mac\");" 2>/dev/null \
    | grep -E '^(n|gl|beta|sse|r2|sigma)[0-9a-z_]*\|')

if [ -z "$saida" ]; then
    echo "o Maxima não produziu saída para $caso" >&2
    exit 1
fi

# `b-1` é a notação de expoente do bfloat do Maxima (base 10, não hexadecimal).
# Trocar por `e-1` deixa a linha legível por qualquer coisa que leia float --
# e é só isso: o número não muda, só a grafia do expoente.
printf '%s\n' "$saida" | sed 's/b\([-+]\?[0-9]\+\)$/e\1/'
