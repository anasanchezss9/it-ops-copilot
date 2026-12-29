# Ondolar · IT on-call answers in one chat box

Ondolar (fictitious retailer) keeps its IT data in one place and its procedures in
another. When an incident starts, the on-call analyst needs two things: the number
(how many P1 incidents in the last 30 days, which application breaches the SLA the
most) and the procedure (what to do when the e-commerce site is down). Today that
means a BI dashboard, a wiki and a ticket tool, and the director asks for the same
number again the next morning.

This build puts both behind one text box. An LLM router reads each question and sends
it to a Genie space over the incident, alert, cloud-cost, SLA and change tables (data),
to a Knowledge Assistant over ten operational runbooks (procedure), or to both when the
answer needs the number and the steps. An executive dashboard sits above the chat. The
route is shown on every answer, so the user can see where it came from and a wrong
route is visible instead of silent.

Everything runs on synthetic data: the company, the incidents, the costs, the runbooks
and the numbers are fictitious, generated with a fixed seed and one Black Friday peak.

> **Languages.** The app opens in English. The **EN | PT** switch in the header changes
> the language at the same address (or use `?lang=pt`). The Portuguese README is
> [README_pt.md](README_pt.md). The table values (business units such as "Lojas Fisicas",
> categories and statuses) stay in Portuguese, because they are the data of a Brazilian
> retailer. The interface, the runbooks, the router and its prompts are in English, and
> the LLM answers follow the language selected in the app.

One minute of the app ([video, MP4](docs/media/ondolar-infraops-copilot-demo-en.mp4)):
the overview, the incidents and cost tabs, a data question routed to Genie and a
procedure question routed to the Knowledge Assistant, with the route shown on each answer.

## Results

Snapshot of the dashboard on 29 Dec 2026, last 30 days, on the synthetic dataset:

| Measure | Value on the dashboard |
|---|---|
| Incidents | 958, of which 218 are P1 |
| Average MTTR (resolved incidents) | 20.8 h |
| Active alerts (all severities) | 3,196 |
| Cloud cost, AWS + Azure + GCP | R$ 634 K |
| SLA breaches | 24 service-days in breach |
| Change success | 96.0% |

The numbers come from the synthetic tables, so they show the app working, not the
operation of a real company.

## Architecture

![Architecture: the Databricks App, the router LLM, the Genie space and the Knowledge Assistant over the warehouse, the Delta tables and the runbooks Volume](docs/img/arquitetura.svg)

1. A question in the chat goes to the router, a Foundation Model call at temperature 0
   that answers DATA, RUNBOOK or BOTH in JSON. If the answer does not parse, the router
   falls back to RUNBOOK.
2. **DATA**: the Genie space writes the SQL over the six Delta tables, the SQL warehouse
   runs it, and the answer comes with the table and, on request, the generated SQL.
3. **RUNBOOK**: the Knowledge Assistant answers from the runbooks in the Volume, in the
   structure symptoms, diagnosis, mitigation, post-incident, and cites the runbook ID.
4. **BOTH**: the runbook first, then the number, in the same answer.
5. The dashboard queries the warehouse directly, with a short TTL cache, so the demo does
   not hit it on every click.

## The app

**Overview.** Headline KPIs, incidents per day by priority, and the server inventory by
provider.

![Overview tab with KPIs, incidents per day and server inventory](docs/img/app-overview.png)

**Incidents.** Category by priority over 30 days, and the applications with the most
incidents.

![Incidents tab with category by priority and the top applications](docs/img/app-incidents.png)

**Cloud costs.** Daily cost by provider over 90 days, cost by business unit and the top
cloud services.

![Cloud Costs tab with daily cost by provider](docs/img/app-costs.png)

## How to run

Set the values in `app/app.yaml` (warehouse, Genie space, Knowledge Assistant endpoint,
router endpoint, catalog and schema), then:

```bash
# 1. Data: generate the six tables and upload the runbooks
#    run scripts/generate_infra_data.py in a notebook or job with a Spark session
#    upload runbooks/ to a Unity Catalog Volume named runbooks

# 2. Genie space over the six tables and Knowledge Assistant over the Volume
#    create both in the workspace and note their IDs and endpoint name

# 3. App: create it, bind the SQL warehouse as the app resource "sql-warehouse", and
#    give the service principal CAN_USE on the warehouse, CAN_QUERY on the router and
#    Knowledge Assistant endpoints, and read access to the Genie space and its tables

# 4. Deploy
databricks apps deploy <app-name> --source-code-path <workspace-path-to-app-folder>

# Local run (optional)
cd app && pip install -r requirements.txt
export DATABRICKS_CONFIG_PROFILE=<your-cli-profile>
export DATABRICKS_WAREHOUSE_ID=<warehouse-id> GENIE_SPACE_ID=<genie-space-id>
export KA_ENDPOINT=<ka-endpoint-name> ROUTER_LLM_ENDPOINT=databricks-claude-sonnet-4-5
export CATALOG=<catalog> SCHEMA=infra_ti
python app.py          # http://localhost:8080
```

## How it was built

- **The router only picks a route.** It returns one label, and the chosen tool does the
  work. Each path can then be checked on its own: the Genie answer against its SQL, the
  Knowledge Assistant answer against the runbook it cites.
- **Business rules live in the Genie space.** Business units, criticality and the target
  MTTR are instructions in the space, not in the app, so "P1" and "breach" mean the same
  thing in every answer, and the conversation continues between questions.
- **Resources instead of hard-coded IDs.** The warehouse is bound to the app as a
  resource, so the app code has no warehouse ID and the grants travel with the app.
- **A date pitfall.** The generated data ended on 1 Oct 2026, so "last 30 days" was
  empty during the demo. The dates of the event tables were shifted forward; the values
  and the Black Friday pattern stayed the same.
- **Language in three places.** The choice is kept in the browser and `?lang=` forces
  it; the Knowledge Assistant gets a language instruction with each question; the router
  and its prompts stay in English with JSON output, so the route does not depend on the
  language of the question.

## Caveats

- Synthetic data and a fictitious brand. The runbooks were written for the demo and are
  not operating procedures.
- The demo runs in one workspace, without row-level security or on-behalf-of-user access.
  In production, cost data and runbooks would need different access profiles.
- The router was checked on a handful of questions per language, not on a labeled set, so
  its accuracy is not measured. The route tag on each answer is there to catch misroutes.
- Answers in Portuguese may keep some English runbook titles, such as "E-commerce Outage".
- The data is a stand-in for real sources. Connecting ServiceNow, Datadog and the cloud
  billing usage table is the first step to production.
