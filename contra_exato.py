#!/usr/bin/env python3
"""contra_exato.py — mede cada implementação contra a resposta EXATA.

    python3 contra_exato.py bem
    python3 contra_exato.py bem --limiar 1e-12

## A pergunta que este programa responde, e que o compara.py não responde

O `compara.py` mede quanto as implementações divergem **entre si**. É a
pergunta certa para "elas concordam?", e o `TOLERANCIA.md` explica por que a
comparação tem de ser com tolerância: ponto flutuante de 64 bits, soma não
associativa, cada BLAS somando em ordem diferente.

Mas concordância não é correção.

Se todas as treze compartilhassem um erro — a mesma fórmula mal condicionada,
o mesmo algoritmo ingênuo, o mesmo sinal trocado — a concordância seria
perfeita e o resultado, errado. O projeto não tinha como notar.

O Maxima resolve o mesmo OLS em **racionais exatos**: os dados são decimais
exatos, lidos como frações, e a solução fechada sai sem um único
arredondamento. Com esse referencial, "concordam dentro de 1e-10" vira **"cada
uma está a tanto do valor verdadeiro"**.

## O que isto NÃO é

Não é uma décima quarta implementação a comparar entre pares. O Maxima não
está na tabela do `compara.py` e não deve estar: ele é o eixo, não um ponto.
"""

import json
import subprocess
import sys
import os
from decimal import Decimal, getcontext

getcontext().prec = 60

RAIZ = os.path.dirname(os.path.abspath(__file__))
CAMPOS = (("b0", "beta0"), ("b1", "beta1"), ("b2", "beta2"),
          ("r2", "r2"), ("sigma", "sigma"))


def exato(caso):
    """Os valores do Maxima, como Decimal de alta precisão."""
    saida = subprocess.run(
        [os.path.join(RAIZ, "maxima", "roda.sh"), caso],
        capture_output=True, text=True, timeout=400)
    if saida.returncode != 0:
        raise SystemExit("o Maxima falhou:\n" + saida.stderr.strip())
    vals, fracoes = {}, {}
    for linha in saida.stdout.splitlines():
        if "|" not in linha:
            continue
        k, v = linha.split("|", 1)
        if k.endswith("_bfloat"):
            vals[k[:-7]] = Decimal(v.strip())
        elif k.endswith("_exato"):
            fracoes[k[:-6]] = v.strip()
    return vals, fracoes


def main():
    caso = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith("-") else "bem"
    limiar = None
    if "--limiar" in sys.argv:
        limiar = Decimal(sys.argv[sys.argv.index("--limiar") + 1])

    vals, fracoes = exato(caso)

    medido = subprocess.run(
        ["python3", os.path.join(RAIZ, "compara.py"), "--json"],
        capture_output=True, text=True, timeout=1200)
    if medido.returncode != 0:
        raise SystemExit("o compara.py falhou:\n" + medido.stderr.strip()[-800:])
    dados = json.loads(medido.stdout)

    print("caso %s — a resposta EXATA, em fração:" % caso)
    for curto, longo in CAMPOS:
        if longo in fracoes:
            print("  %-6s %s" % (curto, fracoes[longo]))
        elif longo in vals:
            print("  %-6s (irracional) %s" % (curto, vals[longo]))
    print()

    # A forma do JSON foi LIDA do compara.py, nao suposta:
    #   {caso: {"caso":…, "referencia": {…}, "linhas": [{"impl":…, "valores": {…}}]}}
    #
    # A primeira versao deste arquivo supunha um dicionario de implementacoes e
    # teria percorrido zero linhas -- imprimindo uma tabela vazia e um "pior de
    # todas: 0", que passa por sucesso.
    pior_geral = Decimal(0)
    pior_quem = ""
    linhas = []
    for linha in dados[caso]["linhas"]:
        nome = linha["impl"]
        campos = linha.get("valores")
        if campos is None:
            linhas.append((nome + " (falhou)", None))
            continue
        pior = Decimal(0)
        for curto, longo in CAMPOS:
            if curto not in campos or longo not in vals:
                continue
            verdade = vals[longo]
            obtido = Decimal(str(campos[curto]))
            if verdade == 0:
                erro = abs(obtido)
            else:
                erro = abs((obtido - verdade) / verdade)
            pior = max(pior, erro)
        linhas.append((nome, pior))
        if pior > pior_geral:
            pior_geral, pior_quem = pior, nome

    if not linhas:
        raise SystemExit("nenhuma implementação medida — o JSON do compara.py "
                         "não tem a forma esperada")

    print("erro relativo MÁXIMO de cada implementação, contra o exato:")
    for nome, pior in sorted(linhas, key=lambda t: (t[1] is None, t[1] or 0)):
        if pior is None:
            print("  %-14s —" % nome)
        else:
            print("  %-14s %.3e" % (nome, pior))

    print()
    print("pior de todas: %s, %.3e" % (pior_quem, pior_geral))

    # A SEPARACAO ENTRE AS FAMILIAS DE ALGORITMO.
    #
    # Este e o numero com conteudo cientifico, e so existe porque ha um
    # referencial exato. Comparando implementacoes entre si nao da para
    # dize-lo: as equacoes normais concordam ENTRE SI muito bem, e estao todas
    # erradas juntas.
    #
    # As equacoes normais formam XtX, o que ELEVA AO QUADRADO o numero de
    # condicao: o erro relativo cresce com kappa^2 em vez de kappa. A
    # literatura numerica diz isso desde Golub; aqui ele e medido.
    #
    # A familia e lida do campo `algoritmo` do proprio compara.py, e nao de
    # uma lista de nomes mantida a mao -- que ficaria velha na primeira
    # implementacao nova e ninguem notaria.
    estavel, normal = [], []
    for linha in dados[caso]["linhas"]:
        if linha.get("valores") is None:
            continue
        alvo = normal if "normais" in linha["algoritmo"] else estavel
        for nome, pior in linhas:
            if nome == linha["impl"] and pior is not None:
                alvo.append((linha["impl"], pior))

    if estavel and normal:
        pior_estavel = max(p for _, p in estavel)
        melhor_normal = min(p for _, p in normal)
        print()
        print("separação entre as famílias de algoritmo:")
        print("  pior  QR/SVD           %.3e" % pior_estavel)
        print("  melhor eq. normais     %.3e" % melhor_normal)
        if pior_estavel > 0:
            fator = melhor_normal / pior_estavel
            print("  fator|%.4g" % fator)

    return 0 if limiar is None or pior_geral <= limiar else 1

    if limiar is not None:
        if pior_geral > limiar:
            print("ACIMA do limiar %s" % limiar)
            return 1
        print("dentro do limiar %s" % limiar)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
