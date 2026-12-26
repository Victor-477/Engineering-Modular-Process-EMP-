#!/usr/bin/env python3
"""Acha acesso a campo de struct que não existe.

O compilador Cryo aceita `e.corpo` mesmo que `Evento` não tenha `corpo`, e em
execução o valor é nulo, sem erro (ESCOPO.md, L-23). Foi assim que quatro
módulos passaram a ignorar os eventos da produção com todos os testes verdes.

Verificação textual, por função: olha variáveis declaradas com tipo struct
(`k::Evento e`) e literais (`k::Evento { ... }`). Não segue encadeamentos
(`a.b.c`) nem chamadas (`f().x`), então "nada encontrado" não prova ausência.

    python tools/verificar_campos.py        # sai com 1 se achar algo
"""
import glob
import os
import re
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PASTAS = ("src", "tests", "tools", "plugins_src")
TIPO = r"((?:\w+::)?[A-Z]\w+)"


def limpar(texto):
    """Tira strings e comentários, sem mudar o número das linhas."""
    texto = re.sub(r'"(?:\\.|[^"\\\n])*"', '""', texto)
    return re.sub(r"//.*", "", texto)


def structs_de(texto):
    achados = re.finditer(r"struct (\w+)\s*\{(.*?)\}", texto, re.S)
    return {m[1]: set(re.findall(r"(\w+)\s*;", m[2])) for m in achados}


def main():
    arquivos = [f for p in PASTAS
                for f in sorted(glob.glob(os.path.join(RAIZ, p, "**", "*.cryo"), recursive=True))]
    bruto = {f: open(f, encoding="utf-8").read() for f in arquivos}
    fonte = {f: limpar(t) for f, t in bruto.items()}
    structs = {f: structs_de(t) for f, t in fonte.items()}
    problemas = []

    for f in arquivos:
        imports = {m[2]: os.path.normpath(os.path.join(os.path.dirname(f), m[1]))
                   for m in re.finditer(r'import "([^"]+)"\s+as\s+(\w+)', bruto[f])}

        def campos(tipo):
            if "::" in tipo:
                alias, nome = tipo.split("::")
                return structs.get(imports.get(alias), {}).get(nome)
            return structs[f].get(tipo)

        linha = 1
        for trecho in re.split(r"(?m)^(?=(?:pub |test )?fn )", fonte[f]):
            def anotar(m, texto):
                n = linha + trecho.count("\n", 0, m.start())
                problemas.append(f"{os.path.relpath(f, RAIZ)}:{n}: {texto}")

            variaveis = {}
            for m in re.finditer(r"\b" + TIPO + r"(?:\[\])? (\w+)\b(?=\s*[=,;)]|\s+in\b)", trecho):
                if campos(m[1]) is not None:
                    variaveis.setdefault(m[2], []).append(m[1])
            for m in re.finditer(r"(?<![\w.:])(\w+)(?:\[[^\]]*\])?\.(\w+)\b(?!\s*\()", trecho):
                tipos = variaveis.get(m[1])
                if tipos and all(m[2] not in campos(t) for t in tipos):
                    anotar(m, f"{m[1]}.{m[2]}: {tipos[0]} não tem o campo '{m[2]}'")
            for m in re.finditer(r"\b" + TIPO + r"\s*\{([^{}]*)\}", trecho):
                esperado = campos(m[1])
                dados = set(re.findall(r"(?:^|,)\s*(\w+)\s*:(?!:)", m[2]))
                if esperado is None or not dados or dados == esperado:
                    continue
                if trecho[:m.start()].rstrip().endswith("struct"):
                    continue
                sobra, falta = sorted(dados - esperado), sorted(esperado - dados)
                anotar(m, f"{m[1]} {{...}}: sobra {sobra}, falta {falta}")
            linha += trecho.count("\n")

    for p in problemas:
        print(p)
    print(f"{len(arquivos)} arquivos, {len(problemas)} problema(s)")
    return 1 if problemas else 0


if __name__ == "__main__":
    sys.exit(main())
