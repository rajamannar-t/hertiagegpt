# AP-Heritage Corpus: pilot v1

**Collection review date:** 2026-12-16. **Corpus status:** research starter, not an audited complete inventory.

The pilot adds 88 evidence records to the existing 108 tourism records and
`politica.txt`. A record is an annotated evidence item, not necessarily a new
entity: some GI products, sites and arts overlap the tourism corpus and add
different evidence. The four added JSON files contain independently worded,
short factual summaries. No raw publisher PDFs, photographs, logos or long
passages are committed. The original tourism file is unchanged and its
previous reuse and data-quality limitations remain.

| File | Records | Scope |
|---|---:|---|
| datasets/ap_monuments.json | 44 | Selected centrally protected monument records from the 24 March 2022 parliamentary reply |
| datasets/ap_gi_products.json | 20 | Andhra Pradesh single-state entries in the 31 December 2025 GI register snapshot |
| datasets/ap_culture.json | 18 | Dance, puppetry, music, festivals, literature and cuisine, including some catalogue-only records |
| datasets/ap_history.json | 6 | State formation/reorganisation and selected Amaravati/Andhra historical periods |
| **Total** | **88** | **Pilot only** |

## Source and reuse register

All records have a source publisher, URL, document/entry locator, date when
available, record review date, record type, original summary, and reuse note.
The source review date is the date the references were consulted; it does not
imply a site was physically inspected, assessed by an expert, or that the
publisher granted a new licence. Empty `source_date` means no precise date was
established; values such as `2010-12` indicate month precision.

- Ministry of Culture: [Rajya Sabha question 2421, 24 March 2022](https://sansad.in/getFile/annex/256/AU2421.pdf?source=pqars). Selected, independently annotated fact records; the annexure is not duplicated in its original wording or entirety. ASI's website [copyright policy](https://www.asi.nic.in/pages/Copyright-Policy/) restricts reproduction, so do not add its complete documents or photos without appropriate permission. The district column in the reply predates the April 2022 district reorganisation.
- Office of the Controller General of Patents, Designs and Trade Marks, Government of India (ipindia.gov.in): [state-wise GI snapshot](https://ipindia.gov.in/frontend/pdf/gi/registered/State_wise_Registered_GI_of_India.pdf). Consult the [copyright policy](https://www.ipindia.gov.in/copyright-policy) and applicable later notices. Only dated factual annotations and product names are included. Application filing dates are not registration dates; multi-state entries and later registrations are not covered. No claim of current registration or official endorsement is made.
- [AP Shilparamam folk arts](https://shilparamam.ap.gov.in/artisanal-heritage/folk-performing-arts) and [South Central Zone Cultural Centre catalogue](https://www.sczcc.gov.in/index.php?RID=51&depid=10&lang=Eng&option=commonpage). These provide cultural listings, not necessarily comprehensive descriptions. SCZCC lists some historical undivided-Andhra associations; Telangana-only rows are not included. Source text and images are not republished.
- [CCRT cultural package](https://ccrtindia.gov.in/publication-and-audio-visual-productions/cultural-packages/), [ASR district culture](https://allurisitharamaraju.ap.gov.in/cultural-tourism/), and [Sri Sathya Sai places of interest](https://srisathyasai.ap.gov.in/places-of-interest/): brief independently written cultural facts. Local names and older administrative labels are not promoted to verified current district boundaries.
- [Ministry of Education cultural mapping annexure](https://www.education.gov.in/sites/upload_files/mhrd/files/ebsb%20letter%2020.11.2020.pdf): selected illustrative festivals and food association; this 2020 list is not definitive.
- [TTD's 2026 Brahmotsavam release](https://news.tirumala.org/twin-brahmotsavams-to-bless-devotees-_-%E0%B0%B8%E0%B0%BE%E0%B0%95%E0%B1%8D%E0%B0%B7%E0%B0%BE%E0%B0%A4%E0%B1%8D%E0%B0%A4%E0%B1%81-%E0%B0%AC%E0%B1%8D%E0%B0%B0%E0%B0%B9%E0%B1%8D%E0%B0%AE%E0%B0%A6/): historical festival description, not an upcoming event schedule.
- [Ministry of Home Affairs committee report](https://www.mha.gov.in/files/commissions_committees_documents/CCSAP_REPORT_060111.pdf), [CAG state finances report](https://www.cag.gov.in/ag/andhra-pradesh/en/audit-report/details/3774), and [APCRDA Amaravati historical timeline](https://crda.ap.gov.in/APCRDADOCS/DataModuleFIles/History/01~10531.Historical%20timeline.pdf): selected timeline facts; political and historical accounts require corroboration where interpretations differ.

For a public dataset release, review both source rights and the scope of any
applicable policy; no blanket open licence is asserted for underlying works.
Do not include copyrighted source prose or photos without compatible permission.
If later using genuinely open datasets, record the exact licence (e.g. GODL or
CC0) and required attribution. The project's software licence does not determine
rights in third-party source material.

## Metadata and geography

- The dated monument record IDs are `AP-ASI-2022-<annexure number>`; GI records
  are `AP-GI-<application number>`; others use topic-based IDs. Preserve
  identifiers when correcting a record.
- `district_as_reported` records a historical district label. `district` is
  reserved for independently verified current administrative placement, so it is
  blank on the starter records. `locality` may be supplied as a separate fact.
  Explicit district filters will not match these unverified district records.
- Coordinates are intentionally null. No maps will fabricate pins from these
  records; existing tourism coordinates continue to work.
- The validator checks identifiers, required attribution, dates, HTTPS URLs,
  coordinate validity and district separation. It cannot verify a claim,
  a URL's continued accessibility, or legal permission.
- Old tourism records can still contain historical or incorrect districts.
  The new field distinction does not retroactively fix those records.

## Evaluation and maintenance

```bash
python -m preprocessing.validate_corpus
python -m preprocessing.ingest_knowledge_base
python -m test.evaluate_corpus --modes dense hybrid reranked --k 5
```

The pilot benchmark includes 24 English source-targeted questions with primary
record labels and expected facts for manual review. It was designed alongside
the corpus and is not an independent held-out benchmark. Compare hit@5,
record recall@5 and MRR@5 on the same questions and old Phase 2 benchmark.
The 24 questions test the new sources, not every relevant passage; they do
not establish answer accuracy, translation quality or generalization.

Before research publication, expand historical and geographic coverage,
seek expert review of a stratified sample, establish redistribution terms,
freeze a corpus snapshot with hashes and create an independent bilingual
holdout with relevant-record labels and per-claim evidence. Include failures,
source conflicts, missing answers and citation faithfulness in the evaluation.
