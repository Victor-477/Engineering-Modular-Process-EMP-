# Alterações da linguagem que o EMP 0.6 precisa

A branch `dev` de Burnout, Cryo e pyro já tem as nativas de banco, certificado e
HTTP (126-135) que as versões 0.4 e 0.5 pediam. Falta só a biblioteca nova:

- `@std/payments`: código Pix (copia e cola), leitura de boleto, multa e juros;
- `@std/qr`: QR Code em SVG ou texto.

São Cryo puro: a VM não muda. Os commits estão na branch `claude/sqlite-e-certificado`
de Cryo e Burnout, e aqui como patches para a `dev`
(bases: Cryo 565fea6, Burnout 8fde885):

    git -C ..\Cryo    am ..\EMP\toolchain\cryo.patch
    git -C ..\Burnout am ..\EMP\toolchain\burnout.patch

O do Burnout é documentação e um teste; o EMP compila sem ele. Esta pasta deixa de ser
necessária quando a `dev` tiver esses commits.
