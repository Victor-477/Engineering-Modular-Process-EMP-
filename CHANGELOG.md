# Histórico de versões

## Não lançado

### Novo — Financeiro e dados cifrados (v0.6.0)
- **Módulo Financeiro**: contas a receber e a pagar, baixa parcial, estorno, cancelamento
  com motivo, multa e juros por atraso, resumo do mês e CSV. Tela **Financeiro** e perfil
  `financeiro`.
- **Cobrança por Pix**: código copia e cola e QR Code com o valor do dia. O EMP não fala
  com o banco: a baixa é manual, conferida no extrato.
- **Boleto a pagar**: a linha digitável preenche valor e vencimento e acusa dígito errado.
- **NF-e autorizada em produção gera os títulos**, um por parcela, iguais às duplicatas do
  XML; cancelar a nota cancela os títulos em aberto e avisa se algum já foi pago.
- **Dados cifrados em repouso** com `ERP_CHAVE` (AES-256-GCM): clientes, notas, contas,
  usuários, auditoria e cópias de segurança. Bancos existentes são convertidos na primeira
  subida; a chave pode ser trocada. Vale também para os plugins. Sem a chave, fica como antes.
- Senhas continuam como PBKDF2-SHA256 (não há como recuperá-las), e o próprio hash agora
  também fica cifrado.
- **Exige `@std/payments` e `@std/qr` do toolchain** (`toolchain/`). As nativas 126-135 já
  estão na `dev`.
- `tests/test_financeiro.cryo` (7 casos), 3 casos novos em `test_persist.cryo`, e
  `tests/sefaz_falsa.py` passa a rodar com o banco cifrado e a conferir os títulos.

### Novo — Nota Fiscal Eletrônica (v0.5.0)
- **Módulo NF-e** (modelo 55, leiaute 4.00 com IBS/CBS): emite a partir do pedido ou
  avulsa, assina com o certificado A1, transmite, e guarda o XML autorizado. Cancelamento,
  carta de correção, inutilização, consulta e DANFE. Tela **Nota fiscal** e perfil `fiscal`.
- **Impostos por regra cadastrada** (operação, destino, NCM); nada é presumido. O que falta
  aparece como lista de pendências antes de numerar. Casos não suportados são recusados.
- **A fábrica não espera a SEFAZ**: a chamada sai em segundo plano. Se a resposta se perder,
  a nota não muda de número: retransmitir manda o mesmo XML e a duplicidade vira autorização.
- CNPJ alfanumérico em chave, validação, eventos e código de barras.
- **Exige as nativas 134-135 do toolchain** (`toolchain/`).
- `tests/test_nfe.cryo` (7 casos) e `tests/sefaz_falsa.py`, ensaio completo contra uma SEFAZ
  de mentira com TLS mútuo, conferindo XSD, assinatura e somas por fora do EMP.
- **Ainda não foi transmitida nenhuma nota a uma SEFAZ de verdade**: comece pela homologação.

### Novo — banco de dados SQLite (v0.4.0)
- **Tudo passa a ser gravado em `dados/emp.db`**, no lugar de um `.json` por coleção.
  Os dados existentes são importados na primeira subida; os `.json` ficam como cópia.
- **Uma operação entra inteira ou não entra**: apontar produção, baixar material,
  gerar lote e registrar a auditoria são uma transação só, confirmada antes da resposta.
- Um segundo `emp.exe` sobre a mesma pasta de dados é recusado ao subir.
- `POST /api/sistema/backup` (cópia com o sistema no ar) e
  `GET /api/sistema/auditoria`, ambos só para admin. Os antigos `dados/auditoria/*.log`
  continuam no lugar, mas não são mais escritos.
- Com 50 mil movimentos, uma entrada de estoque caiu de ~130 ms para ~1,6 ms.
- Coleta: a leitura descartada ao passar de 100 nem sempre era a mais antiga.
- **Exige as natives 126-133 do toolchain** (branch `claude/sqlite-e-certificado`), e
  os plugins também passam a sair por `cryoc bundle`.
- `tests/test_persist.cryo` (5 casos).

### Novo — usuários, senhas e sessões (v0.3.0)
- **Login no painel e no terminal**, no lugar do campo de token. Tela **Usuários**
  (admin): criar, mudar perfil, desativar, redefinir senha. Criar o primeiro
  admin encerra o modo dev.
- Senhas com PBKDF2-SHA256 (600 mil iterações, sal por usuário); sessões
  aleatórias, guardadas só como SHA-256; bloqueio após 5 erros; senha provisória
  obriga a troca; o último admin ativo não pode ser desativado nem rebaixado.
- `ERP_TOKENS` continua valendo, agora para integrações, e aceita o hash do token.
- Logins aceitos e recusados vão para a auditoria.
- **`emp.exe` passa a sair sempre por `cryoc bundle`** e exige o toolchain na
  branch `dev`: o runtime C não tem `pbkdf2_sha256`.
- `tests/test_usuarios.cryo` (7 casos).

### Corrigido — painel
- Listas de posto vazias em turnos, custos, coleta e preventiva: não dava para
  alocar operador nem cadastrar taxa. Nada preenchia `.sel-posto`.
- A tela Histórico & Arquivo dava erro de script ao abrir (faltava o título).
- Cartões de indicador do BI, da coleta e do arquivo sem fundo nem destaque, e
  etiquetas de situação sempre cinza: usavam classes que o estilo não tinha.
- Pedido atrasado há menos de um dia aparecia como "No prazo" no BI.
- O menu lateral cortava os últimos itens e o bloco do operador em telas baixas.

### Corrigido — módulos que ignoravam os eventos em produção
Os testes montavam eventos e pastas à mão e escondiam isto; no `emp.exe` com
dados da demo, o BI mostrava 0 pedidos (havia 5) e custos nulos.
- **Custos, manutenção, turnos e arquivamento não reagiam à produção**: liam
  `e.corpo`, campo que `Evento` não tem (o certo é `dados`), e a linguagem não
  acusa (L-23). Produtividade por operador, desgaste da preventiva, apuração ao
  concluir a OP e arquivamento automático ficavam parados. Agora contam **só** o
  evento da etapa: a última etapa publica também `producao.apontada` com as
  mesmas peças, e somar os dois dobraria.
- **Relatórios liam arquivos que não existem**: cada módulo grava na própria
  pasta, e o BI procurava pedidos, taxas, preços e turnos na dele. OTIF dava
  sempre 100% e o alerta gerencial nunca saía. Passou a usar as funções
  públicas dos módulos; custo real, desvio e desvio % deixaram de ser nulos.
- **O id de uma OP arquivada se repetia após reiniciar** (reproduzido: OP 10
  arquivada, reinício, OP nova com id 10). O arquivamento informa à produção até
  onde os ids já foram usados.
- **Pulso de CLP com OP não avançava a OP**: a coleta publicava
  `producao.apontada` por conta própria. Agora aponta pela produção, com as
  mesmas regras (posto parado, etapa atual, quantidade). Se a OP recusar, o
  pulso continua contado e a resposta traz `apontamento_erro`.
- **Parada de segurança não podia ser encerrada** e sumia ao reiniciar: a coleta
  só publicava `maquina.parada`. Agora a manutenção assina
  `coleta.alerta_critico` e abre uma parada `SEGURANCA` de verdade.
- Apurar o custo ao concluir não marca mais a OP como fechada: só `/fechar`.
- **Novo** `tests/test_integracao.cryo` (7 casos): todos os módulos, cada um na
  sua pasta, pelo barramento real. Contra o código anterior, falha nos 7.
- **Novo** `tools/verificar_campos.py`, no `build.ps1`: acha acesso a campo que
  a struct não tem.

### Corrigido — problemas achados na verificação dos `.exe` empacotados
- **Auditoria perdia linhas ao parar o serviço.** Até 20 linhas ficavam só na
  memória e a linguagem não avisa o desligamento (L-08). Agora cada linha vai
  ao disco na hora: o segmento atual (até 20 linhas) é regravado
  atomicamente e, cheio, fecha para sempre. Conferido: 5 linhas no disco
  depois de matar o `emp.exe`. Teste em `test_eventos`.
- **`recebido_em` virava texto** no pedido de compra recebido. O plugin de
  compras passou a usar uma struct `PedidoCompra` (com atribuição a campo);
  o campo continua número. Pedidos gravados antes carregam normalmente.
- **Item recusado pelo estoque sumia sem rastro no pedido de compra.** O
  plugin assina `estoque.compra_item_rejeitado` e anota no campo
  `rejeitados` do pedido (ex.: `PARAF:2.5 (quantidade de PARAF deve ser
  inteira (unidade UN))`); o pedido segue `RECEBIDO`.
- `_com(...)` em produção **fica**: structs têm semântica de referência, e
  trocar por atribuição a campo alteraria a OP/etapa original. Os
  comentários agora dizem isso em vez de culpar a L-07.

### Build sem compilador C
- **`build.ps1` gera os `.exe` sem gcc.** Se não acha `gcc`, compila cada
  programa para `.pyro` e o anexa à VM Go com `cryoc bundle` (~10,4 MB por
  `.exe`, sem Python, Go ou C para rodar); com gcc continua pela rota AOT C.
  Conferido com os quatro `.exe` empacotados: suítes verdes, landing 11/11,
  fluxo de compra por HTTP e `test_realtime_llm.py` 12/12.
- `/api/saude` da landing deixou de afirmar "C-AOT (MinGW GCC)" — diz que o
  executável vem de uma das duas rotas.
- ESCOPO: L-07 ✅ (atribuição a campo funciona em pyro, go e node); L-08 🟡 (o
  log do `.exe` empacotado não se perde ao matar o processo; sinais e
  desligamento gracioso continuam faltando).

### Corrigido — pendências das fases 2 e 3
- **Recebimento de compra perdia a entrada no estoque.** O plugin de compras
  chamava `POST /api/estoque/entrada` no meio do próprio `/req`, mas o
  servidor do EMP atende uma requisição por vez e estava esperando esse `/req`:
  a chamada só terminava no tempo-limite, o usuário via 502, o pedido ficava
  **RECEBIDO** e o saldo **não mudava** (reproduzido: 5 s, saldo 0). Agora o
  plugin não chama o EMP: a resposta traz o evento `compras.pedido_recebido` e
  o estoque dá a entrada (`ENTRADA_COMPRA`, origem `COMPRA-n`) — conferido por
  HTTP: 24 ms, saldo correto. Itens de produto inexistente ou com fração em
  unidade contável não entram e geram `estoque.compra_item_rejeitado`. Sem a
  chamada de volta, também deixa de importar se `ERP_TOKENS` está ligado.
- **Protocolo de plugin: eventos.** A resposta do `/req` pode trazer linhas
  `@evento <tipo>|<dados>` entre o cabeçalho e o corpo; o núcleo as publica no
  barramento com origem = id do plugin. Só são aceitos tipos `<id>.*` (um
  plugin não forja `maquina.parada`). Plugins antigos continuam iguais.
  `src/nucleo/plugins.cryo` (`ler_resposta`, testado em `test_eventos`).
- **O disjuntor voltou às chamadas de plugin** (`_proxy`): só os eventos o
  usavam desde a migração para este repositório.
- **Sugestões de reposição COMPRAR descontam o que está em compra**: o
  estoque acompanha `compras.pedido_criado`/`recebido`/`cancelado`
  (`estoque::em_compra`, coleção `compras_abertas`, sobrevive ao reinício). As
  sugestões trazem `em_compra`; no painel a coluna vira "A caminho"
  (em produção + em compra).
- **"Em produção" contava peças duas vezes**: somava a OP inteira, inclusive as
  boas já apontadas, que já estão no saldo — a reposição e o **MRP** sugeriam
  de menos. Agora é a quantidade da OP menos as boas apontadas
  (`producao.apontada`), nunca negativo.
- **Fração em unidade contável também é recusada no estoque**: entrada,
  ajuste (saldo contado) e transferência (422 "deve ser inteira").
- `tests/test_landing_http.py` iniciava `build/landing.exe` por caminho
  relativo com barra, que o Windows não resolve: o `build.ps1` falhava sempre
  no último passo. Agora usa o caminho absoluto.
- Testes: +3 em `test_estoque` (15), +2 em `test_eventos` (4).

### Novo — Testes de Interação Cognitiva em Tempo Real do Agente LLM & Documentação Completa
- **Suíte de Testes Fim a Fim em Tempo Real** (`tests/test_realtime_llm.py`):
  - **Validação Concorrente Multi-Serviço**: 12 etapas automáticas cruzando simultaneamente o ERP Core (`emp.exe`, porta 8080) e o servidor da Landing Page (`landing.exe`, porta 8088).
  - **Healthcheck Duplo**: Verificação de disponibilidade e prontidão dos dois servidores nativos compilados em Cryo (latências de 3 ms a 11 ms).
  - **Despacho Cognitivo via Prompt**: Envio e interpretação semântica de comandos em linguagem natural pelo console interativo (`POST /api/prompt`), validando diagnósticos operacionais, KPIs analíticos e governança.
  - **Telemetria Crítica e Intertravamento de Segurança**: Injeção de leitura analógica extrema (98°C) em sensor IoT gerando alarme imediato `coleta.alerta_critico` e parada automática do posto (`maquina.parada`).
  - **Bloqueio Concorrente de Chão de Fábrica**: Validação de segurança garantindo que apontamentos em postos parados sejam categoricamente rejeitados com HTTP 409 (Conflito).
  - **Apontamento Automático via CLP**: Criação de Ordem de Produção dedicada e envio de pulsos de contagem de peças boas e refugo, avançando etapas automaticamente no chão.
  - **Apropriação Contábil e Custos**: Fechamento de custos reais vs. padrão com apuração de materiais, mão de obra, taxas horárias e desvio percentual.
  - **Arquivamento Histórico Definitivo**: Migração da OP concluída para as tabelas imutáveis `tblFinOrder` e `tblFinStep`, validando a imutabilidade e a presença íntegra na consulta de arquivo.
  - **Resultado**: 12/12 etapas aprovadas com 0 falhas e latências ultra-baixas (3 ms a 99 ms).
- **Documentação Técnica Consolidada**:
  - Criação de [`docs/LANDING_PAGE_E_PROMPT.md`](docs/LANDING_PAGE_E_PROMPT.md): Arquitetura do binário `landing.exe`, design tokens Forja, rotas HTTP, dicionário semântico de prompts e suite de testes.
  - Criação de [`docs/FASE10_ARQUIVAMENTO.md`](docs/FASE10_ARQUIVAMENTO.md): Arquitetura de separação ativa/histórica, garantia de IDs monotônicos anti-colisão, reversibilidade total (desarquivamento) e persistência.
  - Atualização de [`README.md`](README.md): Tabela de 10 módulos internos + 2 plugins + landing/prompt, guia de compilação multi-binário, catálogo completo de rotas da API e instruções de execução.
  - Atualização de [`ESCOPO.md`](ESCOPO.md): Árvore completa do repositório, diretórios de persistência JSON por módulo, catálogo unificado de eventos do barramento pub/sub.

### Novo — Landing Page e Terminal Interativo de Prompt do Agente em Cryo
- **Servidor Web e Landing Page Nativa** (`src/landing.cryo`, binário `build/landing.exe` de 422 KB):
  - **Showcase Completo do EMP**: Apresentação visual ultra-moderna (Design System Forja) de todas as 10 fases modulares do ERP, arquitetura de eventos desacoplada, compilador nativo Pyro e métricas industriais de alta performance.
  - **Terminal / Prompt do Agente Integrado**: Console visual com suporte a comandos em linguagem natural e pills rápidas de teste (`status fábrica`, `otif e kpis`, `arquivar ops`, `sensores iot`, `turnos e operadores`, `ajuda`).
  - **Endpoint de Prompt Cognitivo**: Rota `POST /api/prompt` que interpreta as solicitações do usuário e responde com mensagens em linguagem natural, badges de ação e payloads técnicos formatados.
  - **Geração Estática Automática**: Exporta a landing page como HTML estático autônomo (`build/landing.html`, 34 KB) com fallback dinâmico para visualização local `file:///`.
  - **Suíte de Testes de Integração**: Arquivo `tests/test_landing_http.py` exercitando 11 cenários de requisições HTTP (GET da página, verificação de saúde e chamadas ao terminal de prompt).

### Novo — fase 10: Arquivamento Histórico e Fechamento de Produção (`tblFin*`)
- **Módulo de Arquivamento Histórico de OPs** (`src/modulos/arquivamento/`, prefixo `/api/arquivamento`, escrita por admin/pcp):
  - **Padrão de Engenharia MES/ERP (FactoryViews/MES4)**: separação entre coleções operacionais ativas e histórico finalizado (`tblFinOrder`, `tblFinStep`), mantendo o chão de fábrica, consultas e algoritmos (PCP, APS) velozes com latência mínima.
  - **Arquivamento Individual sob Demanda**: rota `POST /api/arquivamento/op?id=N` com validação de status terminal (`CONCLUIDA` ou `CANCELADA`), bloqueando tentativas de expurgar OPs em andamento (409) e gravando metadados (`arquivado_em`, `motivo_arquivamento`, `usuario`, `custo_total_real`, `lead_time_min`).
  - **Arquivamento em Lote Periódico**: rota `POST /api/arquivamento/lote?dias=N` para expurgo em massa por política de retenção temporal (dias desde a conclusão), emitindo o evento `arquivamento.lote_concluido`.
  - **Desarquivamento e Restauração Transacional**: rota `POST /api/arquivamento/desarquivar?id=N` (restrita a `admin` e `pcp`), permitindo reversibilidade total e restauração de ordens e etapas para a base ativa em casos de auditoria ou retificação contábil, emitindo `arquivamento.op_desarquivada`.
  - **Consulta e Auditoria Histórica Transparente**: rotas `GET /api/arquivamento/ordens` (com filtros por produto, status e período) e `GET /api/arquivamento/ordem?id=N` com recuperação completa das etapas (`tblFinStep`), apontamentos, medições e operadores.
  - **Resumo e Métricas Comparativas de Base**: rota `GET /api/arquivamento/resumo` apurando volume de OPs ativas vs. OPs arquivadas, etapas arquivadas e retenção configurada.
  - **Garantia de IDs Monotônicos**: persistência e inicialização de `producao.cryo` aprimoradas para conferir o maior ID entre ordens ativas e arquivadas, impedindo colisão de IDs após reinicializações.
- **Painel Web**:
  - Nova aba e seção **Histórico & Arquivo** no menu de navegação e no dashboard inicial, com Big Numbers comparativos de ordens históricas vs. chão de fábrica, formulários de arquivamento em lote e individual, configuração de retenção, tabela interativa de ordens arquivadas com visualização modal de etapas (`tblFinStep`) e botão de restauração.
  - Botão de atalho rápido "Arquivar" diretamente na tabela de Ordens de Produção ativas para ordens concluídas ou canceladas.
  - Badge dinâmico na barra lateral (`qt-arq`) indicando OPs concluídas no chão prontas para arquivamento.
- **Testes**: +5 casos em `test_arquivamento.cryo`, totalizando **101 testes automatizados** passando no `build.ps1` e compilação nativa Windows de `emp.exe` (5.10 MB), `compras.exe` (382 KB) e `qualidade.exe` (297 KB).

### Novo — fase 9: Coleta Automática de Chão de Fábrica e Sensores / IoT (`coleta`)
- **Módulo de Coleta Automática e IoT** (`src/modulos/coleta/`, prefixo `/api/coleta`, escrita por admin/pcp/manutencao/operador):
  - **Cadastro de Dispositivos e Sensores**: suporte a contadores de peças de CLP, sensores analógicos (temperatura, pressão, vibração) e sensores de estado com limites de alerta e crítico (`POST /api/coleta/dispositivos`).
  - **Recepção de Pulsos de Máquina / CLP**: endpoint de alta frequência `POST /api/coleta/pulso` com contagem automática de peças boas e refugo, acumulação contínua e disparo de apontamento automático de lotes para a produção do EMP.
  - **Telemetria e Intertravamento de Segurança**: endpoint `POST /api/coleta/telemetria` para medições analógicas contínuas; detecção de sobreaquecimento ou anomalias críticas com disparo imediato do alarme `coleta.alerta_critico` e intertravamento de segurança com parada automática do posto (`maquina.parada` com categoria `SEGURANCA`).
  - **Heartbeat e Monitoramento de Conectividade**: monitoramento contínuo de conectividade das máquinas (`POST /api/coleta/heartbeat`) com transição de estados (`OPERANDO`, `PARADA`, `OCIOSA`) e registro do motivo de parada.
  - **Dashboard IoT em Tempo Real**: visão integrada do chão de fábrica conectado (`GET /api/coleta/status`) com status de cada posto, contadores acumulados, últimas leituras de grandezas físicas e alertas ativos.
- **Painel Web**:
  - Nova aba e seção **Coleta & IoT** no menu principal e no dashboard inicial, com cards visuais de monitoramento em tempo real das máquinas, simulador interativo de pulsos de CLP, transmissor manual de telemetria analógica e tabelas de sensores e leituras.
- **Testes**: +5 casos em `test_coleta.cryo`, totalizando **96 testes automatizados** passando no `build.ps1` e compilação nativa Windows de `emp.exe`, `compras.exe` e `qualidade.exe`.

### Novo — fase 8: Relatórios Executivos e BI Industrial (Analytics)
- **Módulo de Relatórios e BI Industrial** (`src/modulos/relatorios/`, prefixo `/api/relatorios`, leitura ampla e escrita restrita por admin/pcp/diretoria):
  - **KPIs Executivos Consolidados**: rota `GET /api/relatorios/kpis` integrando pedidos, produção, custos, perdas, capacidade e turnos.
  - **Nível de Serviço e Cumprimento de Prazos (OTIF)**: apuração do On-Time In-Full ($(\text{pedidos no prazo} / \text{total avaliados}) \times 100$) e lead time em dias de cada pedido (`GET /api/relatorios/pedidos_otif`).
  - **Desempenho e Custos Operacionais por Posto**: apuração de OPs processadas, horas reais apontadas vs. horas padrão da engenharia, taxa de eficiência, taxa de refugo e custo de máquina apropriado com base nas taxas horárias do módulo de custos (`GET /api/relatorios/postos`).
  - **Ranking de Perdas e Refugos Industriais**: agrupamento analítico por produto e posto com cálculo da taxa de refugo e impacto financeiro estimado em R$ das perdas (`GET /api/relatorios/refugos`).
  - **Central de Exportações Analíticas em CSV**: geração sob demanda de arquivos CSV para planilhas (`GET /api/relatorios/exportar?tipo=kpis|postos|pedidos|refugos`).
  - **Alertas Executivos Automáticos**: emissão do evento `relatorios.alerta_gerencial` quando o OTIF cair abaixo da meta de 85% ou o refugo global ultrapassar o teto de 5%.
- **Painel Web**:
  - Nova aba e seção **BI & Relatórios** no menu principal e no dashboard inicial, com Big Numbers de OTIF, refugo global e custo real, tabelas interativas de postos, refugos e pedidos com badges de status e botões de exportação direta em CSV via Blob URL.
- **Testes**: +5 casos em `test_relatorios.cryo`, totalizando **91 testes automatizados** passando no `build.ps1` e compilação nativa Windows de `emp.exe`, `compras.exe` e `qualidade.exe`.

### Novo — fase 7: Gestão de Turnos, Operadores e Eficiência Operacional
- **Módulo de Turnos e Operadores** (`src/modulos/turnos/`, prefixo `/api/turnos`, escrita por admin/pcp/qualidade):
  - **Cadastro de Turnos e Horários**: turnos industriais com início, fim e horas de jornada planejadas (`T1`, `T2`, `T3`), com definição de turno ativo da fábrica (`POST /api/turnos/definir_atual`).
  - **Cadastro e Matrícula de Operadores**: operadores de chão de fábrica com matrícula, nome, turno base e status de atividade.
  - **Alocação de Operadores nos Postos de Trabalho**: mapeamento dinâmico posto × operador (`POST /api/turnos/alocacoes`), emitindo o evento `turnos.alocacao_alterada` e possibilitando liberação do posto.
  - **Acúmulo Automático de Métricas Operacionais**: assinatura dos eventos `producao.etapa_apontada` e `producao.apontada` para acumular horas reais, peças boas, refugo e cálculo de horas padrão da engenharia associados ao operador alocado no posto e ao turno vigente.
  - **Eficiência e Qualidade por Operador**: apuração da taxa de eficiência operacional ($(\text{horas padrão} / \text{horas reais}) \times 100$) e taxa de qualidade ($(\text{boas} / \text{total}) \times 100$).
  - **Comparativo e Painel de Turnos**: métricas agregadas por turno e por operador para benchmark de produtividade e análise de rendimento por equipe (`GET /api/turnos/comparativo`).
- **Painel Web**:
  - Nova aba e seção **Turnos & Operadores** com seletor de turno ativo no topo, cards comparativos por turno, formulários de alocação rápida no posto e de cadastro de operadores, tabela de alocações vigentes com botão Liberar e tabela de eficiência e qualidade por operador com badges de desempenho e exportação CSV.
- **Testes**: +5 casos em `test_turnos.cryo`, totalizando **86 testes automatizados** passando no `build.ps1` e compilação nativa Windows de `emp.exe`, `compras.exe` e `qualidade.exe`.

### Novo — fase 6: Custos Industriais e Manutenção Preventiva por Horas e Ciclos
- **Módulo de Custos Industriais e Apropriação** (`src/modulos/custos/`, prefixo `/api/custos`, escrita por admin/pcp):
  - Configuração de tabela de preços de materiais (`POST /api/custos/precos_materiais`) e taxas horárias de postos de trabalho (`POST /api/custos/taxas_postos`).
  - **Custo Padrão da Engenharia**: apuração exata de Material Direto (MD) a partir da estrutura multinível (BOM) e Mão de Obra e Máquina (MOD/GGF) a partir dos tempos do roteiro operacional e taxas horárias dos postos.
  - **Apropriação do Custo Real da OP**: consolidação dos insumos consumidos (incluindo sobreconsumo por refugo) e horas reais apontadas nas etapas.
  - **Análise de Desvio e Refugo**: cálculo da variação de custos (absoluta e percentual), custo financeiro de refugo gerado nas etapas e classificação de situação da OP (`FAVORAVEL` ou `DESFAVORAVEL`).
  - **Fechamento Contábil de Custos**: rota `POST /api/custos/fechar?op=N` com congelamento de snapshot e publicação do evento `custos.op_fechada`.
  - **DRE Industrial / Resumo de Custos**: `GET /api/custos/resumo` com visão agregada de custos da fábrica, desvios acumulados e OPs com estouro de custo.
- **Manutenção Preventiva por Horas e Ciclos** (`src/modulos/manutencao/`, prefixo `/api/manutencao`):
  - Planos de manutenção preventiva (`PlanoPreventiva`) por posto com gatilhos de `HORAS` de operação ou `CICLOS` de produção (peças fabricadas).
  - Assinatura automática de `producao.etapa_apontada` e `producao.apontada` para acumular desgaste contínuo de cada máquina sem acoplamento direto.
  - Alerta antecipado (ao atingir 85% do limite) e marcação de `VENCIDO` com emissão imediata de `manutencao.preventiva_vencida` (ao atingir 100%).
  - Rota de execução de preventiva `POST /api/manutencao/preventivas/executar?id=N` com técnico, observações, registro de histórico (`HistoricoPreventiva`), publicação de `manutencao.preventiva_executada` e reset automático de acumulador.
- **Painel Web**:
  - Nova aba e seção **Custos Industriais** no menu e no dashboard, com KPIs de custo padrão/real/desvio/refugo, formulários de configuração de preços/taxas, tabela de apropriação com ações e modal de detalhamento da OP.
  - Seção de Manutenção enriquecida com cards visuais de planos preventivos, barras de progresso percentual, badges de estado (`OK`, `ALERTA`, `VENCIDO`), botão de execução rápida e tabela de histórico de preventivas.
- **Testes**: +10 casos (+5 em `test_custos.cryo` e +5 em `test_manutencao.cryo`), totalizando **81 testes automatizados** passando no `build.ps1`.

### Novo — fase 5: Rastreabilidade de Lotes e Genealogia Industrial (Recall)
- **Módulo de Lotes e Rastreabilidade** (`src/modulos/lotes/`, prefixo `/api/lotes`, escrita por admin/qualidade/pcp/estoque):
  - Cadastro e controle de lotes de matéria-prima e produtos acabados com controle de status (`LIBERADO`, `QUARENTENA`, `BLOQUEADO`), data de validade, quantidade inicial, quantidade atual e lote do fornecedor.
  - Bloqueio e liberação de lotes (`POST /api/lotes/status`) com publicação imediata de `lote.bloqueado` e `lote.liberado`.
  - Geração automática de lote na conclusão de OP (`LOT-OP-{id}`) vinculando o produto gerado.
  - **Genealogia Industrial**:
    - Gravação contínua dos elos pai-filho (`GenealogiaElo`) registrando insumos consumidos em cada posto/etapa com seus respectivos lotes de origem (`lote_pai`, `lote_filho`, `op`, `componente`, `quantidade`, `posto`).
    - Registro de expedição para clientes (`ExpedicaoCliente`) mapeando `lote` entregue, `pedido`, `cliente` e `quantidade`.
  - **Rastreabilidade Bidirecional**:
    - **Backward Trace (De onde veio)**: inspeciona o lote do produto acabado, identificando a OP produtora, pedido de origem, data de fabricação e a lista completa de insumos utilizados com seus lotes e fornecedores.
    - **Forward Trace / Recall (Para onde foi)**: a partir de um lote suspeito ou defeituoso (ex: matéria-prima contaminada ou fora de especificação), mapeia o saldo restante em fábrica, todas as OPs intermediárias que o consumiram e todos os clientes e pedidos que receberam o produto final.
- **Integração com Estoque e Catálogo**:
  - `catalogo.cryo` registra o módulo `lotes` como interno (`M_INTERNO`).
  - `estoque.cryo` aceita parâmetro opcional `lote` em `POST /api/estoque/entrada` e o propaga no evento `estoque.movimentado`.
- **Painel Web**:
  - Nova aba e seção **Lotes & Rastreio** no menu principal e no dashboard inicial.
  - Cadastro manual de lotes recebidos de fornecedores com data de validade e status inicial.
  - Tabela geral de lotes com saldos, datas, botões de ação rápida para Liberar/Bloquear e atalho de rastreamento.
  - Interface interativa de **Consulta de Rastreabilidade e Genealogia (Recall)** com visualização lado a lado de Origem (Backward) e Destino/Recall (Forward) com alerta visual de clientes afetados.
  - Integração com o sino de notificações e badge de contagem de lotes bloqueados/quarentena.
- **Testes**: +5 casos em `test_lotes`, totalizando 71 testes automatizados passando no `build.ps1`.

### Novo — fase 4: Programação da Produção (APS) e Backflush por Etapa
- **Módulo de Programação da Produção / APS** (`src/modulos/programacao/`, prefixo `/api/programacao`, escrita por admin/pcp):
  - Cálculo de Carga × Capacidade por posto de trabalho com ocupação percentual e identificação automática do Posto Gargalo (`gargalo: bool`).
  - Sequenciamento inteligente por prioridade do PCP, Earliest Due Date (EDD - prazo prometido do pedido comercial) e desempate FIFO.
  - Projeção de cronograma contínuo (início e fim estimados) considerando tempos unitários de roteiro ou capacidade do posto e apontamento atual.
  - Alerta antecipado de atraso previsto (`atraso_previsto: bool`) quando o fim estimado ultrapassa a entrega prometida ao cliente.
  - Rota de priorização manual `POST /api/programacao/priorizar` (`op` e `prioridade`) persistida em `dados/programacao/prioridades.json`.
  - Publica evento `programacao.sobrecarga` com `posto` e `ocupacao_pct` quando a ocupação ultrapassa 100%.
- **Backflush com Etapa de Consumo**:
  - `cadastros::ItemEstrutura` agora possui campo `etapa: int` (0 = início/geral, 1..N = etapa específica do roteiro).
  - `estoque.cryo` assina `producao.etapa_apontada` e consome no momento do apontamento os componentes vinculados àquela etapa específica diretamente do endereço `LINHA` do posto correspondente.
  - No encerramento da OP (ou apontamento de etapa única/legada), realiza a baixa final dos componentes de etapa 0 ou remanescentes.
  - Resolve o problema conhecido da fase 3.
- **Painel**:
  - Nova aba e seção **Programação (APS)** com visualização de cards de capacidade por posto, barra de ocupação, badges de `GARGALO` e `SOBRECARGA`.
  - Tabela de fila de sequenciamento com ordenação por prioridade/EDD, filtro por posto, situação (`NO PRAZO`, `EM EXECUÇÃO`, `ATRASO PREVISTO`) e edição rápida de prioridade.
  - Em Cadastros, formulário e tabela de estrutura (BOM) atualizados com campo de etapa de consumo.
  - Indicador de alerta de sobrecargas de postos no sino e badge na navegação.
- **Testes**: +5 casos em `test_programacao` e +1 caso em `test_estoque`, totalizando 66 testes automatizados no `build.ps1`.

### Corrigido (fase 4)
- **Consumo de componentes por etapa no chão de fábrica**: componentes agora saem dos postos onde são efetivamente consumidos durante o fluxo de etapas da OP, e não todos acumulados no posto da última etapa.

### Novo — fase 3: PCP / MRP e compras
- **Módulo de PCP / MRP** (`src/modulos/mrp/`, prefixo `/api/mrp`, escrita por admin/pcp):
  - Explosão de estrutura multinível (BOM) combinando demanda de pedidos comerciais abertos (`pedidos`) e regras de reposição mínima (`estoque`).
  - Cálculo de necessidade líquida: `max(0, demanda_bruta - saldo - em_producao)`.
  - Ação sugerida: `PRODUZIR` para PA e SA (com roteiro e posto padrão) ou `COMPRAR` para MP.
  - `GET /api/mrp/plano`: lista de necessidades com nível, demanda bruta, saldo, em produção, necessidade líquida e ação.
  - `POST /api/mrp/gerar_ordens`: gera automaticamente ordens de produção (`producao::criar_op`) com origem `MRP` para todas as necessidades líquidas de produção.
  - Publica evento `mrp.ordens_geradas` (`total` e lista de `ops`).
- **Plugin de Compras** (`plugins_src/compras/`, manifesto `plugins/compras.plugin`, executável `build/compras.exe`):
  - Cadastro de fornecedores (`GET/POST /api/compras/fornecedores`) com dados de contato e prazo de entrega.
  - Pedidos de compra (`GET/POST /api/compras/pedidos`) com itens, prazo e status.
  - Recebimento de compra (`POST /api/compras/pedidos/receber?id=N`): marca o pedido como `RECEBIDO` e efetua a entrada dos produtos no estoque via `POST /api/estoque/entrada`.
  - Escuta `estoque.abaixo_minimo` e `estoque.falta` gerando sugestões de compra automáticas (`GET /api/compras/sugestoes`).
- **Painel**:
  - Nova aba **MRP / PCP** no menu com tabela de necessidades, filtros por ação (PRODUZIR/COMPRAR), badges de status e botão para "Gerar Ordens de Produção (MRP)".
  - Tabela de Reposição de Estoque enriquecida com colunas "Em Prod." e "Projetado".
- **Testes**: +5 casos em `test_mrp` e +1 caso em `test_estoque`, totalizando 60 testes automatizados no `build.ps1`.

### Corrigido (fase 3)
- **/sugestoes desconta OPs já abertas**: o módulo de estoque agora assina `op.*` e rastreia `_ops_abertas`. Se o saldo projetado (`saldo + em_producao`) atingir o mínimo, a sugestão deixa de ser listada; caso contrário, sugere apenas a quantidade complementar (`maximo - saldo_projetado`). A API devolve `em_producao` e `saldo_projetado` no JSON.

### Problemas conhecidos (resolvidos na fase 4)
- Todos os componentes saíam do endereço do posto da **última** etapa no
  backflush: resolvido na fase 4 com o campo `etapa` na estrutura do produto e consumo imediato a cada etapa apontada.

### Novo — fase 2: comercial, estoque endereçado e OEE ([docs/FASE2.md](docs/FASE2.md))
Inspirada no MES4 (`tblCustomer`/`tblOrder`, `tblBuffer`/`tblBufferPos`,
`tblAutomaticOrder`, `tblMachineReport`). Detalhes, decisões e limites de cada
frente em [`docs/fase2/`](docs/fase2/).

- **Módulo de Pedidos** (`src/modulos/pedidos/`, `/api/pedidos`, escrita por
  admin/comercial/pcp): clientes; pedidos com itens `PRODUTO:qtd;...` e
  `prazo_dias`; `gerar_ops` cria as OPs da **falta** (quantidade − saldo
  livre, com reserva entre pedidos); PRONTO quando as OPs concluem ou o saldo
  cobre; `expedir` (409 com a lista de faltas se não houver saldo); cancelar
  com motivo; `atrasado` calculado. Eventos `pedido.criado`,
  `pedido.ops_geradas`, `pedido.pronto`, `pedido.expedido`, `pedido.cancelado`.
- **Produção**: a OP ganha `origem` (`PED-12`, `REPOSICAO`, vazio para manual),
  `pub fn criar_op(...)` para outros módulos e `&origem=` nos eventos `op.*`.
  OPs gravadas antes continuam sendo lidas.
- **Estoque endereçado**: endereços (`GERAL` fixo, ALMOXARIFADO, LINHA por
  posto, EXPEDICAO, QUARENTENA), saldo por produto × endereço, `GET /posicoes`,
  `POST /transferir` (exige saldo na origem), entrada/ajuste por endereço e
  movimentos com `endereco`. O backflush consome primeiro da LINHA do posto; a
  expedição baixa do endereço EXPEDICAO e depois do `GERAL` (assina
  `pedido.expedido`). `GET /saldos` sem parâmetro **não mudou**; dados antigos
  migram na leitura para o `GERAL`.
- **Reposição mín./máx.**: regras por produto (total ou de um endereço),
  `GET /sugestoes` (quantidade = máximo − saldo, tipo COMPRAR ou PRODUZIR) e o
  evento `estoque.abaixo_minimo` só no cruzamento.
- **Módulo de Indicadores** (`src/modulos/indicadores/`, `/api/indicadores`,
  só leitura): histórico de estado do posto (PARADO > OPERANDO > OCIOSO) e
  **OEE** por posto e da linha (`GET /estados`, `/oee`, `/oee/serie`), calculado
  só a partir dos eventos. `indicadores.oee_baixo` quando o OEE da linha em 8 h
  cai abaixo de `EMP_OEE_ALERTA` (padrão 0,6), no máximo um por hora.
- **Eventos mais ricos**: `producao.etapa_*` levam produto, `tempo_min`,
  entrada, `delta_boas`/`delta_refugo` e início/fim; novo
  `producao.etapa_apontada` a cada apontamento; `maquina.parada`/`liberada`
  levam motivo e início/fim reais (inclusive em parada retroativa).
- **Painel**: abas Pedidos (lista com distribuição e atraso, detalhe com itens e
  OPs ligadas), Clientes em Cadastros, Estoque com endereços e posições,
  transferência, reposição com *Criar OP* / *Registrar entrada* e detalhe do
  produto, aba **OEE** (anel da linha, cartões por posto, linha do tempo de
  estados e OEE por hora em SVG feito no próprio painel), KPI de OEE na visão
  geral e contadores no menu. [DESIGN_SYSTEM.md](docs/DESIGN_SYSTEM.md) 1.2.
- Cargas de demonstração `tools/demo_estoque.cryo`, `demo_comercial.cryo` e
  `demo_oee.cryo` (rodar depois de `demo.cryo`, nessa ordem).
- Testes `test_pedidos` (5), `test_estoque` (10) e `test_oee` (11), ligados no
  `build.ps1`. Capturas 14 a 21 em `docs/screenshots/`.

### Corrigido (fase 2)
- **OEE de um posto que produziu não zera mais por falta de tempo.** Com peças
  apontadas mas sem tempo operando registrado (execuções de milissegundos, ou
  uma parada retroativa que cobre a execução inteira) ou sem tempo padrão no
  roteiro (`tempo_min` 0), o desempenho **não é medido**: vale 1 e a API
  devolve `desempenho_medido: false` (em `/oee`, nos postos, na linha e na
  série). Sem produção nenhuma continua 0. O desempenho da **linha** usa só os
  postos medidos. No painel, o fator aparece como "—" no cartão do posto e
  "sem tempo" na série por hora. Na demonstração, a MONT-01 foi de OEE 0 para
  0,96. +4 casos em `test_oee`.
- **Quantidade fracionada em unidade contável é recusada** (422 "deve ser
  inteira"): pedido e OP (`POST /ordens` e `criar_op`) com 12,5 de um produto em
  `UN`, `PC`, `PÇ`, `CX` ou `PAR`. Frações continuam valendo para KG, M, L etc.
  Regra em `cadastros::quantidade_invalida`. +casos em `test_pedidos`.

### Problemas conhecidos (fase 2)
- `/sugestoes` não descontava OPs abertas nem compras (corrigido na fase 3).
- Todos os componentes saem do endereço do posto da **última** etapa no
  backflush: a estrutura não diz em que etapa cada componente entra.

### Novo — execução por etapas (fase 1 da análise do MES4, [docs/ANALISE_FACTORYVIEWS.md](docs/ANALISE_FACTORYVIEWS.md))
- **Módulo de Roteiros** (`src/modulos/roteiros/`, prefixo `/api/roteiros`,
  depende de cadastros, escrita por admin/pcp): **operações** (código,
  descrição, tipo MANUAL/AUTOMATICA, instrução e parâmetros medidos com
  limites `nome:unidade:min:max;...`), **roteiro por produto** (etapas
  numeradas: operação, posto, tempo em min/unidade, instrução; inserir,
  substituir, remover) e **capacidades** posto × operação (tempo padrão usado
  quando a etapa tem tempo 0). API Cryo: `roteiros::etapas(produto)`,
  `roteiros::operacao_json(codigo)`.
- **Produção executa por etapa** (`producao/etapas.cryo` + `producao.cryo`):
  na liberação a OP copia o roteiro (sem roteiro: etapa única `APONTAMENTO`
  no posto da OP, como antes), com início/fim planejados em sequência.
  `GET /ordem` e `GET /ordens` trazem `etapas` e `etapa_atual`.
  - Rotas novas: `GET /fila?posto=` e `POST /etapa/iniciar|apontar|concluir|erro|reiniciar|pular?op=&etapa=`.
  - Concorrência por **`versao`** da etapa: versão diferente → 409
    "a tarefa foi alterada por outra pessoa", com a etapa atualizada no corpo.
  - Posto parado recusa iniciar, apontar e concluir (409).
  - **Medições** por apontamento (`medicoes=nome=valor;...`), conferidas
    contra os limites da operação (`dentro` verdadeiro/falso).
  - A etapa seguinte recebe como entrada as boas da anterior; a última soma
    em `produzido` e publica `producao.apontada` levando junto o refugo das
    etapas anteriores, para o backflush consumir o material das peças perdidas.
  - `reiniciar` e `pular` só para pcp/admin.
  - Eventos novos: `producao.etapa_iniciada`, `producao.etapa_concluida`,
    `producao.etapa_falhou`.
- `POST /apontar?id=` continua aceito: aponta na etapa atual (iniciando-a se
  estiver aguardando), sem pedir versão. OPs liberadas por versões anteriores
  ganham na leitura uma etapa única com o que já tinham produzido.
- `tools/demo.cryo` cadastra operações, capacidades e roteiros (SUP-02 passa
  por prensa → solda → pintura → montagem) e executa OPs etapa por etapa,
  com erro + reiniciar, medição fora do limite e um 409 por versão velha.
- Testes: `tests/test_etapas.cryo` (15 casos com `test fn`: máquina de
  estados, versão/409, pular, medições e parâmetros), rodado pelo `build.ps1`.

### Alterado (comportamento)
- Uma etapa conclui sozinha quando **boas + refugo** alcançam a entrada (antes
  a OP concluía quando só as boas alcançavam a quantidade).
- Etapas depois da primeira não aceitam apontar mais peças do que entraram (422).

### Novo — interface da fase 1 (terminal do operador e painel)
- **Terminal do operador** (`GET /terminal`, `src/nucleo/terminal.cryo`):
  uma página por posto (`/terminal#PRENSA-01`) para o tablet ao lado da
  máquina, com **uma instrução por vez** (padrão dos terminais manuais do
  MES4, no visual Forja). Título da operação, instrução, OP, produto,
  "etapa n de m", entrada, boas, refugo e o que falta; botões de 84 px:
  *Iniciar* → *Apontar* (boas/refugo com − e +, e os parâmetros medidos com
  "dentro/fora do limite") / *Concluir* / *Concluir com erro* (motivos
  prontos) / *Reiniciar*. Lista de tarefas do posto, "Nenhuma tarefa" quando
  vazia, posto parado em destaque com as ações bloqueadas.
  - Atualiza a cada 1 s (2 s depois de uma mensagem), com o selo
    "atualizado às HH:MM:SS"; um toque desliga os botões na hora.
  - Envia a `versao` da etapa; um 409 de versão vira "a tarefa foi alterada
    por outra pessoa" e a tela recarrega.
  - A página é aberta sem token; a API continua exigindo, com o token do
    painel (`localStorage`). O operador fica salvo no tablet.
- **Painel**:
  - **Estado = ícone + cor** em todas as etiquetas (planejada, aguardando,
    ativa, concluída, falha, pulada) e **faixa de estado** na borda esquerda
    de linhas e cartões; uma falha pisca uma vez.
  - **Detalhe da OP com o fluxo de etapas** (`/#ordens/7`): planejado ×
    real (com atraso), entrada, boas, refugo, operador, erro e as ações
    iniciar / concluir / concluir com erro / reiniciar / pular (as duas
    últimas só para pcp e admin). Na lista de ordens, a etapa atual
    aparece sob o estado e o código da OP abre o detalhe.
  - **Aba Roteiros em Cadastros** (`/#cadastros/roteiros`, aparece quando o
    módulo `roteiros` está ativo): operações com parâmetros medidos, editor
    do roteiro por produto (incluir, editar, remover etapa; endereço próprio,
    `/#cadastros/roteiros/SUP-02`, aberto pelo produto no detalhe da OP) e capacidades
    posto × operação.
  - **Moldura de lista** em ordens, saldos, paradas, NCs, produtos, postos,
    operações e capacidades: filtro de texto e de estado, aviso
    "lista filtrada · limpar" e **Exportar CSV** gerado no navegador.
  - Link para o terminal em cada posto (cartões, cadastro, etapas), no menu
    e na tela inicial.
- Os tokens do Forja ficam em `painel::tokens_css()`, usado pelas duas
  páginas. [DESIGN_SYSTEM.md](docs/DESIGN_SYSTEM.md) 1.1 documenta os
  componentes novos.

### Alterado
- **Novo sistema de design próprio: "Forja"** ([docs/DESIGN_SYSTEM.md](docs/DESIGN_SYSTEM.md)),
  aplicado em todo o painel (`src/nucleo/painel.cryo`). Substitui o visual
  inspirado no MES4/FactoryViews.
  - Fundo de papel técnico com grade de pontos; navegação num console grafite
    flutuante; laranja-forja como única cor de marca.
  - Postos com **medidor circular** de disponibilidade; posto parado com
    **faixa de perigo**; progresso das OPs em **barra de LED** segmentada;
    estado "em produção" com ponto pulsando; eventos numa **linha do tempo**.
  - Tela inicial com um destaque escuro que **resume a linha em uma frase**
    ("1 posto parado e 3 ordens em produção agora") e blocos por módulo.
  - Contadores de paradas e NCs abertas no próprio menu; relógio "ao vivo";
    botão "+ Novo" que leva ao formulário da tela.
  - Tipografia: Space Grotesk (títulos e números), Inter (texto) e
    JetBrains Mono (rótulos e códigos), com fontes do sistema como
    alternativa sem internet.
  - **Modo escuro** automático (segue o sistema) e `prefers-reduced-motion`.
  - Contraste AA medido nos pares de texto; texto grafite sobre o laranja.
- Rotas, IDs dos formulários e chamadas à API continuam os mesmos.
- As capturas em `docs/screenshots/` foram refeitas no visual Forja (fases 1 e 2).

## 0.2.0 — 2026-10-16

### Novo
- **Módulo de Manutenção** (`src/modulos/manutencao/`): paradas de posto com
  categoria (mecânica, elétrica, setup, falta de material, qualidade, outros),
  registro retroativo (`ha_minutos`), encerramento com solução, estado de cada
  posto, disponibilidade numa janela móvel de 8 h, MTTR e minutos por categoria.
- **Integração por evento entre Manutenção e Produção**: `maquina.parada` /
  `maquina.liberada`. Um posto parado recusa apontamento (409). Ao reiniciar,
  a Manutenção reanuncia as paradas abertas e o núcleo entrega esses eventos
  antes da primeira requisição.
- **Painel web completo** (`src/nucleo/painel.cryo`): menu lateral; abas de
  visão geral, ordens, estoque, manutenção, qualidade, cadastros, eventos e
  módulos; formulários para todas as operações; indicadores; atualização a
  cada 6 s; abas de módulos inativos ficam ocultas.
- **Feed de eventos**: `GET /api/sistema/eventos` (últimos 100) e
  `GET /api/sistema/sessao`.
- **Carga de demonstração em Cryo**: `tools/demo.cryo`.
- Produção valida o posto da OP contra o cadastro; Cadastros expõe a API
  pública de postos.
- Capturas de tela em `docs/screenshots/`.

### Corrigido
- **Uma entrada inválida podia derrubar o servidor**: `to_int("abc")` aborta o
  processo e não é capturável. Todo texto vindo de fora agora passa por
  `parse_int`/`parse_number` (devolvem opcional): `?id=abc` dá 404.
- O painel não apaga mais o que o usuário está digitando num campo de tabela
  (apontamento, solução da parada) durante a atualização automática.

### Medido
- O servidor nativo só escuta IPv4: abrir o painel por `localhost` custa
  ~200 ms por requisição no Windows (669 ms contra 67 ms por atualização). A
  documentação e a mensagem de inicialização passam a usar `127.0.0.1`.

## 0.1.0 — 2026-10-16

- Núcleo modular (contrato de módulo, registro, eventos, RBAC, auditoria,
  persistência atômica), módulos de Cadastros, Produção e Estoque, plugin
  externo de Qualidade, build para `.exe` e documento de escopo.
