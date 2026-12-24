# IT Operations Copilot (Databricks App)

Databricks App para um time de infraestrutura de TI. Uma única caixa de chat responde dois tipos de pergunta: perguntas analíticas vão para um espaço **Genie** sobre as tabelas de incidentes, alertas, custos de cloud, SLA e mudanças; perguntas de procedimento vão para um **Knowledge Assistant** sobre os runbooks operacionais. Um roteador com LLM decide para onde cada pergunta vai. Acima do chat há um dashboard executivo.

A empresa da demo é a **Ondolar**, um varejista fictício. Todos os dados são sintéticos, gerados por script, com um pico deliberado (incidente e custo na Black Friday). A interface abre em inglês por padrão e tem um seletor **EN | PT** no topo.

Versão em inglês (principal): [README.md](README.md)

## O que a demo mostra

- **Databricks Apps não é só dashboard.** Um app Dash que também hospeda um agente.
- **Roteamento entre dado estruturado e documento.** O roteador manda cada pergunta para o Genie (dados) ou para o Knowledge Assistant (runbooks); o mesmo app atende o diretor que quer o número e o analista de plantão que quer o procedimento.
- **Recursos em vez de IDs fixos.** O SQL warehouse e os endpoints de serving são declarados como recursos do app.
- **Interface bilíngue.** Inglês por padrão, português sob demanda; as respostas do LLM seguem o idioma escolhido.

## Arquitetura

```
                 +--------------------------------------------------+
                 |        Databricks App (Dash + Bootstrap)          |
                 |                                                  |
   Dashboard  <--+  KPIs, gráficos, tabelas  -->  SQL Warehouse      |
                 |                                                  |
   Chat       <--+  Roteador LLM (Foundation Model)                  |
                 |       |                  |                       |
                 |       v                  v                       |
                 |    Espaço Genie    Knowledge Assistant           |
                 +--------------------------------------------------+
                          |                     |
                          v                     v
                 Tabelas Unity Catalog    Volume Unity Catalog
                 (incidents, alerts,      (10 runbooks, Markdown)
                  cloud_costs, sla_metrics,
                  change_requests, servers)
```

## Estrutura do repositório

| Caminho | O que é |
|---------|---------|
| `app/app.py` | Layout Dash, callbacks, textos em EN / PT, interface do chat |
| `app/agent.py` | Roteador, cliente da Genie Conversation API, cliente do Knowledge Assistant, mensagens bilíngues |
| `app/data.py` | Camada de acesso ao SQL, com cache simples por tempo |
| `app/app.yaml` | Comando e variáveis do app (placeholders para preencher) |
| `app/requirements.txt` | Dependências extras (o runtime do Apps já traz Dash, pandas, requests e o SDK do Databricks) |
| `runbooks/` | Dez runbooks operacionais em inglês (resposta a incidentes, DR, gestão de mudanças, política de segurança, política de custos, arquitetura). Escritos para a demo; suba para um Volume do Unity Catalog que o Knowledge Assistant indexa |
| `scripts/generate_infra_data.py` | Gerador de dados sintéticos das seis tabelas (seed fixa, um pico de Black Friday, um incidente crítico). Rode num notebook ou job do Databricks com sessão Spark |

## Componentes

| Componente | Papel |
|------------|-------|
| Schema Unity Catalog `<catálogo>.infra_ti` | Seis tabelas Delta com dados sintéticos (`servers`, `incidents`, `alerts`, `cloud_costs`, `sla_metrics`, `change_requests`) |
| Volume Unity Catalog `runbooks` | Os dez runbooks em Markdown indexados pelo Knowledge Assistant |
| SQL warehouse (serverless) | Consultas do dashboard e o Genie |
| Espaço Genie | Linguagem natural para SQL sobre as seis tabelas, com instruções de negócio e perguntas de exemplo |
| Knowledge Assistant (Agent Bricks) | Responde a partir dos runbooks, citando o ID do runbook |
| Foundation Model `databricks-claude-sonnet-4-5` | Roteador de intenção (DATA / RUNBOOK / BOTH) |
| Databricks Apps | Hospeda o app Dash |

## Configuração

Definida em `app/app.yaml`. O warehouse entra como recurso do app (`sql-warehouse`).

| Variável | Valor |
|----------|-------|
| `DATABRICKS_WAREHOUSE_ID` | do recurso `sql-warehouse` do app |
| `GENIE_SPACE_ID` | ID do seu espaço Genie |
| `KA_ENDPOINT` | endpoint de serving do seu Knowledge Assistant |
| `ROUTER_LLM_ENDPOINT` | endpoint do Foundation Model usado pelo roteador |
| `CATALOG`, `SCHEMA` | catálogo e schema com as seis tabelas |

O service principal do app precisa de `CAN_USE` no warehouse, `CAN_QUERY` nos endpoints do roteador e do Knowledge Assistant, e leitura no espaço Genie e nas tabelas.

## Rodar localmente

```bash
export DATABRICKS_CONFIG_PROFILE=<seu-perfil-do-cli>
export DATABRICKS_WAREHOUSE_ID=<warehouse-id>
export GENIE_SPACE_ID=<genie-space-id>
export KA_ENDPOINT=<nome-do-endpoint-ka>
export ROUTER_LLM_ENDPOINT=databricks-claude-sonnet-4-5
export CATALOG=<catalogo> SCHEMA=infra_ti

cd app
pip install -r requirements.txt
python app.py          # http://localhost:8080
```

## Deploy

1. Gere os dados com `scripts/generate_infra_data.py` e suba `runbooks/` para um Volume.
2. Crie o espaço Genie sobre as seis tabelas e o Knowledge Assistant sobre o Volume.
3. Crie o app, adicione os recursos acima e preencha os valores em `app/app.yaml`.
4. Sincronize a pasta do app para o workspace e faça o deploy (`databricks apps deploy <nome-do-app> --source-code-path <caminho-no-workspace>`).

## Como usar a demo

- **Overview, Incidentes, Custos Cloud, SLA & Disponibilidade, Mudanças**: as abas do dashboard, com gráficos e tabelas dos últimos 30 a 90 dias.
- **Chat, pergunta de dados**: "How many P1 incidents did we have in the last 30 days?" (ou a versão em português). Vai para o Genie; a resposta mostra a tabela e o bloco "Ver SQL gerado".
- **Chat, pergunta de procedimento**: "What should we do when the e-commerce site is down?" Vai para o Knowledge Assistant; a resposta segue a estrutura do runbook (Sintomas, Diagnóstico, Mitigação, Pós-incidente).
- **Idioma**: o seletor EN | PT no topo. A escolha fica salva no navegador, e `?lang=en` ou `?lang=pt` força o idioma.

## Observações

- Os dados são sintéticos. A marca fictícia, os runbooks e os cenários de incidente foram escritos para a demo e não são procedimentos operacionais.
- Os valores dos dados (unidades de negócio como "Lojas Fisicas", categorias e status) ficam em português; a interface, os runbooks e as instruções estão em inglês.
- A demo roda em um único workspace, sem row-level security nem acesso on-behalf-of-user. Num cenário real, quem vê custo de cloud e quem vê runbook não tem o mesmo perfil de acesso.
