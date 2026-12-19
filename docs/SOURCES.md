# Sources exploration

> The corpus actually indexed is the curated JSON of 26 SIP pages described in D-035. This page records the earlier exploration and the access rules, which still apply.

Findings from exploring the SIN and SIP websites (2026-12-16), used to decide the corpus scope, how to split pages into chunks, and how to ingest them.

## 1. Access rules

| | SIP — `sip.it` | SIN — `sin-neonatologia.it` (`neonatologia.it` redirects here) |
|---|---|---|
| `robots.txt` | `User-agent: *` — `Disallow: /allegati`, `Disallow: /*.pdf$`, `Crawl-delay: 10` | Only a `Crawl-delay: 5` for MSNBot and bingbot; nothing disallowed for other agents |
| PDFs | **Not allowed** for automated access | Allowed |
| Automated HTTP clients | Requests whose User-Agent identifies an automated client are dropped (connection closed without response). Pages load normally in a regular browser | Plain HTTP requests work |
| Terms / licence | No copyright or reuse notice found in the footer | Footer: "© SIN – Società Italiana di Neonatologia"; no reuse licence found |
| Cookie banner | Yes (CookieYes) | Yes |

Consequences:
- SIP content can only come from **HTML pages**, at most one request every 10 seconds.
- SIP's blocking of self-identified automated clients is a bot-protection measure: we do **not** work around it by disguising the client. See open decision 3.
- No reuse licence on either site: content is all rights reserved by default. This matters for D-011 (shipping the corpus in the repository).

## 2. Where the parent-facing content is

### SIP
- Section **"Per i genitori"** (`/genitori/`), made of WordPress articles grouped in categories: *La malattia del mese* (~55 articles, 2017–2026), *Consigli e guide*, *Lo sapevi che*, *Vero e falso*, *Alimentazione e stili di vita*, *Adolescenza*.
- Many items are **news, events, webinars or press releases**, not parent guidance.
- **Fever has no parent-facing HTML article:** searching "febbre" returns events, webinars and a poster published only as a PDF (not allowed).

### SIN
- Section **"Area Genitori"** (`/area-genitori/`): the HTML pages are only link hubs; **the content is in PDFs**, mostly about prematurity (booklets for parents, post-discharge advice, a glossary), plus the vaccination booklet *"Proteggi il tuo bambino"* published jointly with SIP.
- The blog (`blog.sin-neonatologia.it`) contains old press releases, not parent guidance.
- The PDFs we sampled are generated from Word documents, so they should have an extractable text layer (to be verified during ingestion).

## 3. How the pages are built

| Kind of page | What we found | Usable? |
|---|---|---|
| SIP, recent articles (2020–2026) | Full text in HTML, inside an `.elementor-widget-container` block: paragraphs, lists, bold text. **Almost never real headings** (`h2`/`h3`); questions such as "Cos'è?" are bold paragraphs. Typical length 400–900 words | Yes |
| SIP, older "malattia del mese" (2017–2019) | Two-line intro in HTML, main content in a linked PDF | No (PDFs not allowed) |
| SIP, some articles | Body empty or missing (e.g. "VRS e bronchiolite", 2022; "10 regole d'oro per il sonno", 2018) | No |
| SIN, parent material | PDFs of a few pages, with bold titles and bullet lists | Yes |

Implication for chunking: splitting by HTML headings (proposed earlier) does not fit, because SIP pages have almost no headings. Pages are short, so splitting by groups of paragraphs is enough (see open decision 2).

## 4. Candidate content

Word counts are approximate (article body).

| Topic | Source | Page | Words | Why it is useful |
|---|---|---|---|---|
| Bronchiolitis | SIP | `/2020/11/23/bronchiolite-come-si-previene/` | ~420 | Common worry; contains warning signs |
| Scarlet fever | SIP | `/2020/09/01/scarlattina-incubazione-trasmissione-e-sintomi/` | ~890 | Symptoms, contagion; treated with antibiotics (good for the dose check) |
| Roseola (sesta malattia) | SIP | `/2020/07/21/sesta-malattia/` | ~580 | Symptoms; fever |
| Hepatitis A | SIP | `/2026/03/27/lepatite-a-nei-bambini-le-5-cose-da-sapere/` | ~465 | Recent, Q&A style |
| Inhaled foreign bodies | SIP | `/2025/05/06/linalazione-di-corpi-estranei-in-eta-pediatrica-unemergenza-da-prevenire-riconoscere-e-saper-gestire/` | ~900 | Emergency content: warning signs and when to call for help |
| Jellyfish stings | SIP | `/2021/07/26/bambini-e-meduse-cosa-fare-e-cosa-non-fare/` | ~400 | First aid, what not to do |
| Recluse spider bite | SIP | `/2024/08/28/ragno-violino-6-cose-da-sapere/` | ~620 | First aid, when to see a doctor |
| Ticks and Lyme disease | SIP | `/2025/09/08/zecche-e-malattia-di-lyme-prevenzione-riconoscimento-e-trattamento/` | ~470 | Prevention, recognition |
| Breastfeeding myths | SIP | `/2026/01/23/allattamento-al-seno-10-falsi-miti-da-sfatare/` | ~500 | Very common parent topic |
| Vitamin D deficiency | SIP | `/2021/03/08/deficit-di-vitamina-d/` | ~400 | Supplementation (good for the dose check); the only page with real headings |
| Sweeteners | SIP | `/2025/09/25/dolcificanti-sono-sicuri-nei-bambini-2/` | ~760 | Nutrition |
| Post-discharge advice for preterm babies | SIN | PDF, `blog.sin-neonatologia.it/.../SIN-Giornata-Prematuri_Consigli-post-dimissioni-10-2018.pdf` | 3 pages | Neonatal; practical advice for parents |
| Prematurity in 12 questions | SIN | PDF, `blog.sin-neonatologia.it/.../LA-PREMATURITA-IN-12-DOMANDE.pdf` | to check | Q&A for parents |
| Vaccinations: "Proteggi il tuo bambino" (SIN + SIP) | SIN | PDF, `sin-neonatologia.it/wp-content/uploads/2025/09/brochure_vaccinazioni-ed2_ITA_web.pdf` | to check | Vaccines, very common questions |

## 5. Open decisions

1. **Which topics** go into the corpus (4–6 topics).
2. **Chunking:** groups of paragraphs instead of HTML sections; chunk size and number of chunks passed to the model.
3. **How to fetch SIP pages** given that SIP drops requests from self-identified automated clients.
4. **D-011:** whether the cleaned corpus can be shipped in the repository, given that neither site grants a reuse licence.
