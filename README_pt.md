# Ondolar · Respostas de plantão de TI em uma caixa de chat

> **Português.** Versão principal em inglês: [README.md](README.md). O app abre em inglês;
> o seletor **EN | PT** no topo troca o idioma no mesmo endereço.

A Ondolar (varejista fictícia) guarda os dados de TI em um lugar e os procedimentos em
outro. Quando um incidente começa, o analista de plantão precisa de duas coisas: o
número (quantos incidentes P1 nos últimos 30 dias, qual aplicação mais estoura o SLA) e
o procedimento (o que fazer quando o site de e-commerce cai). Hoje isso significa um
dashboard de BI, uma wiki e uma ferramenta de chamados, e o diretor pede o mesmo número
de novo na manhã seguinte.

Este build põe as duas coisas atrás de uma caixa de texto. Um roteador de LLM lê cada
pergunta e a manda para um Genie space sobre as tabelas de incidentes, alertas, custo de
nuvem, SLA e mudanças (dados), para um Knowledge Assistant sobre dez runbooks
operacionais (procedimento), ou para os dois quando a resposta precisa do número e dos
passos. Um dashboard executivo fica acima do chat. A rota aparece em cada resposta, para
que quem pergunta veja de onde ela veio, e uma rota errada fica visível em vez de
passar em silêncio.

Tudo roda em dados sintéticos: a empresa, os incidentes, os custos, os runbooks e os
números são fictícios, gerados com semente fixa e um pico de Black Friday.

> **Idioma.** O app abre em inglês. O seletor **EN | PT** no topo troca o idioma no mesmo
> endereço (ou use `?lang=pt`). O README principal está em [README.md](README.md). Os
> valores das tabelas (unidades de negócio como "Lojas Fisicas", categorias e status)
> continuam em português, porque são os dados de um varejista brasileiro. A interface, os
> runbooks, o roteador e os prompts estão em inglês, e as respostas do LLM seguem o idioma
> escolhido no app.

Um minuto do app ([vídeo, MP4](docs/media/ondolar-infraops-copilot-demo-en.mp4), com
legendas e cartões em inglês): as abas de visão geral, incidentes e custos, uma pergunta
de dados roteada para o Genie e uma pergunta de procedimento roteada para o Knowledge
Assistant, com a rota mostrada em cada resposta.

## Resultados

Retrato do dashboard em 29/12/2026, últimos 30 dias, no conjunto sintético:

| Medida | Valor no dashboard |
|---|---|
| Incidentes | 958, sendo 218 P1 |
| MTTR médio (incidentes resolvidos) | 20,8 h |
| Alertas ativos (todas as severidades) | 3.196 |
| Custo de nuvem, AWS + Azure + GCP | R$ 634 mil |
| Violações de SLA | 24 dias-serviço em violação |
| Sucesso de mudanças | 96,0% |

Os números vêm das tabelas sintéticas: mostram o app funcionando, não a operação de
uma empresa real.

## Arquitetura

![Arquitetura: o Databricks App, o LLM roteador, o Genie space e o Knowledge Assistant sobre o warehouse, as tabelas Delta e o Volume de runbooks](docs/img/arquitetura.svg)

1. Uma pergunta no chat vai para o roteador, uma chamada ao Foundation Model com
   temperatura 0 que responde DATA, RUNBOOK ou BOTH em JSON. Se a resposta não puder ser
   lida, o roteador assume RUNBOOK.
2. **DATA**: o Genie space escreve o SQL sobre as seis tabelas Delta, o SQL warehouse
   executa, e a resposta vem com a tabela e, se pedido, o SQL gerado.
3. **RUNBOOK**: o Knowledge Assistant responde a partir dos runbooks no Volume, na
   estrutura sintomas, diagnóstico, mitigação, pós-incidente, e cita o ID do runbook.
4. **BOTH**: primeiro o runbook, depois o número, na mesma resposta.
5. O dashboard consulta o warehouse diretamente, com um cache curto (TTL), para a demo
   não bater no warehouse a cada clique.

## O app

**Visão geral.** KPIs principais, incidentes por dia e por prioridade, e o inventário de
servidores por provedor.

![Aba Visão geral com KPIs, incidentes por dia e inventário de servidores](docs/img/app-overview.png)

**Incidentes.** Categoria por prioridade nos últimos 30 dias, e as aplicações com mais
incidentes.

![Aba Incidentes com categoria por prioridade e as principais aplicações](docs/img/app-incidents.png)

**Custos de nuvem.** Custo diário por provedor nos últimos 90 dias, custo por unidade de
negócio e os principais serviços de nuvem.

![Aba Custos de nuvem com custo diário por provedor](docs/img/app-costs.png)

## Como rodar

Preencha os valores em `app/app.yaml` (warehouse, Genie space, endpoint do Knowledge
Assistant, endpoint do roteador, catálogo e schema) e depois:

```bash
# 1. Dados: gere as seis tabelas e suba os runbooks
#    rode scripts/generate_infra_data.py num notebook ou job com sessão Spark
#    suba runbooks/ para um Volume do Unity Catalog chamado runbooks

# 2. Genie space sobre as seis tabelas e Knowledge Assistant sobre o Volume
#    crie os dois no workspace e anote os IDs e o nome do endpoint

# 3. App: crie o app, vincule o SQL warehouse como resource "sql-warehouse" e dê ao
#    service principal CAN_USE no warehouse, CAN_QUERY nos endpoints do roteador e do
#    Knowledge Assistant, e leitura no Genie space e nas tabelas

# 4. Deploy
databricks apps deploy <nome-do-app> --source-code-path <caminho-no-workspace-da-pasta-app>

# Rodar localmente (opcional)
cd app && pip install -r requirements.txt
export DATABRICKS_CONFIG_PROFILE=<seu-perfil-do-cli>
export DATABRICKS_WAREHOUSE_ID=<id-do-warehouse> GENIE_SPACE_ID=<id-do-genie-space>
export KA_ENDPOINT=<nome-do-endpoint-ka> ROUTER_LLM_ENDPOINT=databricks-claude-sonnet-4-5
export CATALOG=<catalogo> SCHEMA=infra_ti
python app.py          # http://localhost:8080
```

## Como foi construído

- **O roteador só escolhe a rota.** Ele devolve um rótulo, e a ferramenta escolhida faz o
  trabalho. Cada caminho pode ser verificado sozinho: a resposta do Genie contra o SQL
  dela, a do Knowledge Assistant contra o runbook que cita.
- **As regras de negócio ficam no Genie space.** Unidades de negócio, criticidade e o MTTR
  alvo são instruções do space, não do app; assim "P1" e "violação" têm o mesmo sentido em
  toda resposta, e a conversa continua entre uma pergunta e outra.
- **Resources em vez de IDs fixos.** O warehouse é vinculado ao app como resource, então
  o código não tem ID de warehouse e as permissões acompanham o app.
- **Armadilha de data.** Os dados gerados terminavam em 1/10/2026, e "últimos 30 dias"
  ficava vazio na demo. As datas das tabelas de eventos foram deslocadas para frente; os
  valores e o padrão da Black Friday ficaram iguais.
- **Idioma em três pontos.** A escolha fica salva no navegador e `?lang=` a força; o
  Knowledge Assistant recebe uma instrução de idioma a cada pergunta; o roteador e os
  prompts ficam em inglês, com saída em JSON, para a rota não depender do idioma da
  pergunta.

## Ressalvas

- Dados sintéticos e marca fictícia. Os runbooks foram escritos para a demo e não são
  procedimentos operacionais.
- A demo roda em um workspace só, sem row-level security nem acesso em nome do usuário
  (on-behalf-of). Em produção, dados de custo e runbooks teriam perfis de acesso diferentes.
- O roteador foi testado com um punhado de perguntas por idioma, não com um conjunto
  rotulado, então a precisão dele não está medida. A tag da rota em cada resposta serve
  para pegar rotas erradas.
- Respostas em português podem manter alguns títulos de runbook em inglês, como "E-commerce
  Outage".
- Os dados são um substituto das fontes reais. Conectar ServiceNow, Datadog e a tabela de
  uso de faturamento da nuvem é o primeiro passo para produção.
