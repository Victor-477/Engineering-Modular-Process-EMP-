# Alterações da linguagem que o EMP 0.5 precisa

Nativas novas da Pyro VM: `db_open`, `db_exec`, `db_query`, `db_close` (SQLite),
`digest_b64`, `pfx_info`, `pfx_sign` (certificado A1), `http_request` (TLS mútuo) e `http_start`/`http_poll` (a mesma
requisição em segundo plano).

Cada arquivo traz dois commits para a branch `dev` do repositório de mesmo nome
(bases: Burnout b58bc67, Cryo 8027b93, pyro dd1633b):

    git -C ..\Burnout am ..\EMP\toolchain\burnout.patch
    git -C ..\Cryo    am ..\EMP\toolchain\cryo.patch
    git -C ..\Pyro    am ..\EMP\toolchain\pyro.patch

A primeira compilação baixa duas bibliotecas Go (modernc.org/sqlite e go-pkcs12).
Esta pasta deixa de ser necessária quando a `dev` tiver esses commits.
