# Data Sources

## Hierarchy and implementation

| Source | Tier | Metrics | Endpoint/type | Frequency | Implementation | Fallback and limits |
| --- | --- | --- | --- | --- | --- | --- |
| Federal Reserve / FRED | National central-bank dissemination | CPI/core growth, unemployment, policy rate, M2, IP, retail, yield curve, real GDP | `fredgraph.csv`, CSV | Daily–quarterly | `FredAdapter` | Currently revised FRED history; observation-level release timestamps absent; strict historical work needs ALFRED vintages. |
| ECB Data Portal | Supranational central bank | Deposit facility rate | SDMX REST, CSV | Daily/event | `EcbPolicyAdapter` | Shared euro-area policy, not a national rate; release timestamp absent in data response. |
| Bank of Canada Valet | National central bank | Overnight-rate target | Valet JSON | Daily/event | `BankOfCanadaAdapter` | Series V39079; release timestamp absent in observation response. |
| Banco Central do Brasil SGS | National central bank | Selic target | SGS JSON | Daily/event | `BrazilSgsAdapter` | Series 432; release timestamp absent in observation response. |
| World Bank WDI, WGI, FAO, Global Findex, and PIP series | International official auxiliary | Macro/labour series; Gini and societal poverty; severe food insecurity and undernourishment; financial access; private credit, bank NPLs, market capitalization, debt, fiscal/current-account balances; governance; FX depreciation; reserves/GDP | Indicators API v2, batched JSON | Annual / survey wave | `WorldBankAdapter` | Auxiliary and lower-frequency; many observations are modeled, surveyed, or revised; release timestamps are unavailable. FX depreciation and reserves/GDP are transparently derived from official component series. |
| Manual verified JSON | Manual verified | Any registered feature | Local strict JSON | User-declared | Application boundary | Requires provenance metadata for auditability; central-bank-only eligibility requires central-bank source type. |
| Documented seed fixtures | Seed | Core monetary/activity observations | Package constants | Snapshot | Country provider | Deterministic offline fallback, explicitly penalized and never called live. |

HTTP uses HTTPS, retry/backoff, 10 MB bounds, an official-host allowlist, cache metadata, and conditional validators when supplied. One source failure does not abort a multi-country report.

## Country/source matrix

| Country | Institution and monetary role | Live structured retrieval | Offline primary evidence | Auxiliary coverage | Known limitation |
| --- | --- | --- | --- | --- | --- |
| Iran | Central Bank of Iran | Interface composed; no reliable structured adapter in 1.0 | CBI inflation, liquidity, GDP, interbank seed | WDI live/seed | CBI accessibility/format instability; Persian-calendar seed periods retained as published. |
| United States | Federal Reserve System / FRED | FRED CSV | Fed/BLS/FRED core seed | WDI | FRED source agencies differ; live history is revised, not ALFRED vintage. |
| China | People's Bank of China | No national structured adapter in 1.0 | PBOC policy/M2/context plus NBS CPI seed | WDI | Multi-instrument framework; NBS evidence excluded in central-bank-only mode. |
| Germany | Bundesbank + ECB | ECB SDMX policy rate | Bundesbank HICP/forecast and shared policy seed | WDI | Germany does not independently set the euro policy rate. |
| Japan | Bank of Japan | No national structured adapter in 1.0 | BOJ Outlook, policy, money-stock seed | WDI | Forecast observations are marked estimates. |
| United Kingdom | Bank of England | No national structured adapter in 1.0 | BoE MPR and MPC seed | WDI | Forecast and observed quantities remain distinguished. |
| Türkiye | CBRT | No national structured adapter in 1.0 | CBRT policy seed | WDI | Inflation/growth/money fixtures are annual auxiliary data. |
| France | Banque de France + ECB | ECB SDMX policy rate | Shared ECB policy seed | WDI | National economy plus shared Eurosystem policy. |
| Belgium | National Bank of Belgium + ECB | ECB SDMX policy rate | Shared ECB policy seed | WDI | National economy plus shared Eurosystem policy. |
| Netherlands | De Nederlandsche Bank + ECB | ECB SDMX policy rate | Shared ECB policy seed | WDI | National economy plus shared Eurosystem policy. |
| Spain | Banco de España + ECB | ECB SDMX policy rate | Shared ECB policy seed | WDI | National economy plus shared Eurosystem policy. |
| Italy | Banca d'Italia + ECB | ECB SDMX policy rate | Shared ECB policy seed | WDI | National economy plus shared Eurosystem policy. |
| Azerbaijan | Central Bank of Azerbaijan | No national structured adapter in 1.0 | CBA refinancing-rate seed | WDI | Distribution/basic-needs evidence largely auxiliary or unavailable. |
| Armenia | Central Bank of Armenia | No national structured adapter in 1.0 | CBA policy-rate seed | WDI | Distribution/basic-needs evidence largely auxiliary or unavailable. |
| Finland | Bank of Finland + ECB | ECB SDMX policy rate | Shared ECB policy seed | WDI | National economy plus shared Eurosystem policy. |
| Sweden | Sveriges Riksbank | No national structured adapter in 1.0 | Riksbank policy seed | WDI | CPIF target definition differs from CPI series. |
| Canada | Bank of Canada | Valet JSON policy rate | BoC policy seed | WDI | National labour/distribution data are auxiliary in 1.0. |
| Brazil | Banco Central do Brasil | SGS JSON Selic | BCB policy seed | WDI | IPCA target differs from WDI CPI definition; live auxiliary data are annual. |

## Definition cautions

- CPI/HICP/CPIF/PCE target definitions are not interchangeable. The observation unit/source and target note expose the distinction.
- WDI unemployment and labour participation are ILO modeled estimates and may differ from national releases.
- The poverty feature uses the World Bank societal poverty line, not a country's national poverty definition.
- Severe food insecurity and undernourishment are separate FAO measures. Both are mandatory for the famine-risk concept; one measure alone cannot produce that score.
- World Governance Indicators are perception-based composite estimates and are evidence inputs, not direct measures of institutional quality.
- Money aggregates, credit, debt, poverty, distribution, and governance series differ in definition and may be revised.
- Euro-area national central banks observe national conditions while the ECB sets common monetary policy.
- No API response is assigned an invented release date. Retrieval timestamps are preserved separately.
