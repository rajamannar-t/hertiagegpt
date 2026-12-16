# Andhra historical evidence expansion — Phase 3.6

Collection review date: 2026-12-16. Version 1.3.3.

This is the first 100-record batch of the proposed 500-record expansion, not
a comprehensive history of Andhra Pradesh. It adds **100** independently
worded, attributed evidence items to the existing 88 curated items and 108
original tourism records. The historical records are in
`datasets/ap_history_expansion.json`. Every row has a stable ID, title,
period, record type, category, factual description, publisher, source URL,
source locator, source date when established, consultation date and reuse note.
The 18 archaeology entries preserve individual catalogue accession numbers.
Their category remains History for compatibility with existing filtering.

| Period / grouping | Records |
|---|---:|
| Ancient and early medieval | 25 |
| Medieval | 24 |
| Early modern and colonial | 16 |
| Freedom movement and state formation | 10 |
| Modern | 7 |
| Archaeological evidence (objects and inscriptions) | 18 |
| Total | 100 |

These are evidence records, not necessarily different people, sites or
dynasties, and historical eras overlap. The archaeological-evidence grouping
is a record grouping rather than a chronological era; dates/periods for
objects are stated in their descriptions where the catalogue establishes them.
Narrative records use official district histories, academic teaching modules,
government historical documents, and historical Census records; archaeology
uses museum catalogue records. This release uses 60 distinct source URLs
across 33 named source publishers (district administrations are counted
separately). Facts are paraphrased, not full source texts. Some catalogues
were consulted via indexed excerpts, not all entire pages were available.
No scans, images or publisher prose are redistributed. The collection review
date is a consultation date, not an expert or on-site verification. Source
dates refer to documents/statements, not the date of the events. Undated
sources have an empty source date. No affirmative licence clearance is
claimed; verify publisher terms before external publication.

### Scope and uncertainty

- Interpretive dates and attributions are labelled as such. The corpus includes
  selected dynasties, political transitions, early Buddhist evidence, local
  historical and administrative events, and the independence movement; it is
  not a complete chronology or gazetteer.
- Old district boundaries and ancient territorial names cannot be treated as
  the current district map. No current district, GPS coordinates or historical
  district metadata are inferred for these records. Locality is a historical
  place label where supported; the location of a museum is not an excavation
  site. Explicit district filtering therefore excludes these entries.
- The timeline contains dated administrative facts, not a claim about the
  present number or boundaries of districts. Some records reinforce or extend
  topics in the tourism and Phase 3.5 files without modifying them.
- Historic and secondary accounts may conflict. The RAG system should
  attribute disputed interpretations and abstain where evidence is insufficient.
  Review all records with a domain expert before using in a research publication.

### Tests and reproducibility

Run `python -m preprocessing.validate_corpus` then
`python -m preprocessing.ingest_knowledge_base`. Historical period
metadata is preserved through indexing, prompt context and citation UI.
No new dependency or Groq key is required for retrieval benchmarking.

`python -m test.evaluate_corpus --suite phase36 --modes dense hybrid reranked --k 5`
compares the same 24 authored English questions across all rankers. These are
development pilot questions with exact evidence record labels and expected
facts for human review, not a blinded held-out question set. Report Hit@5,
record Recall@5, MRR@5, errors and median latency for each mode. Parallel sources
may be semantically relevant despite not matching the single label. Neither
retrieval scores nor format validation establish factual accuracy of a
generated answer. The Phase 3.5 suite remains unchanged.

### Source register

Each row includes its source locator; this list groups the 100 records by direct
source URL. Museum accession numbers distinguish records. The source URLs and
publishers are preserved exactly in the dataset.

- [Andhra Pradesh Tourism Department](https://tourism.ap.gov.in/assets/img/Brochures/AP%20Buddhist%20Places%20Brochure.pdf) — `AP-HIST36-MAURYAN-EDICTS`, `AP-HIST36-GHANTASALA-TRADE`.
- [Guntur District Administration](https://guntur.ap.gov.in/district-profile/) — `AP-HIST36-BHATTIPROLU-KUBERA`, `AP-HIST36-PALEOLITHIC-GUNTUR`, `AP-HIST36-PALNADU-BATTLE`.
- [INFLIBNET Centre, e-PG Pathshala](https://epgp.inflibnet.ac.in/epgpdata/uploads/epgp_content/S000829IC/P001738/M028923/ET/1523267306P09-M20-AncientandEarlyMedievalCoinageofAndhraDesha-ET.pdf) — `AP-HIST36-SATAVAHANA-COIN`, `AP-HIST36-IKSHVAKU-FOUNDERS`, `AP-HIST36-IKSHVAKU-SUCCESSION`, `AP-HIST36-IKSHVAKU-COIN`, `AP-HIST36-SALANKAYANA-RULERS`, `AP-HIST36-VENGI-FOUNDATION`.
- [Indira Gandhi National Open University](https://www.egyankosh.ac.in/bitstream/123456789/102528/1/Unit-5.pdf) — `AP-HIST36-IKSHVAKU-CAPITAL`, `AP-HIST36-BRIHATPHALAYANA`, `AP-HIST36-SALANKAYANA-CAPITAL`, `AP-HIST36-ANANDA-GOTRA`, `AP-HIST36-PALLAVA-ANDHAPATA`, `AP-HIST36-VISHNUKUNDIN-SRISAILAM`.
- [East Godavari District Administration](https://eastgodavari.ap.gov.in/about-district/history/) — `AP-HIST36-VISHNUKUNDIN-PITHAPURAM`, `AP-HIST36-VENGI-BHIMA`, `AP-HIST36-VENGI-DANARNAVA`, `AP-HIST36-VENGI-KULOTTUNGA`, `AP-HIST36-VELANATI-CHOLAS`, `AP-HIST36-KAKATIYA-RUDRA`, `AP-HIST36-KAKATIYA-RUDRAMA`, `AP-HIST36-MUSUNURI`.
- [Commissioner and Director of Municipal Administration, Andhra Pradesh](https://cdma.ap.gov.in/sites/default/files/Eluru%20City%20Sanitation%20Plan_0.pdf) — `AP-HIST36-VISHNUKUNDIN-DENDULURU`, `AP-HIST36-ELURU-QUTBSHAHI`.
- [Indira Gandhi National Open University](https://egyankosh.ac.in/bitstream/123456789/96150/1/Block-4.pdf) — `AP-HIST36-NANNAYA-PATRON`.
- [SPSR Nellore District Administration](https://spsnellore.ap.gov.in/history/) — `AP-HIST36-TIKKANA-NELLORE`, `AP-HIST36-NELLORE-SIMHAPURI`, `AP-HIST36-NELLORE-2008`.
- [Palnadu District Administration](https://palnadu.ap.gov.in/about-district/) — `AP-HIST36-REDDI-KONDAVEEDU`, `AP-HIST36-PALNADU-2022`.
- [Census of India](https://censusindia.gov.in/nada/index.php/catalog/30147/download/33328/41956_1961_GUN.pdf) — `AP-HIST36-REDDI-ADDANKI`.
- [NTR District Administration](https://ntr.ap.gov.in/cultural-tourism/) — `AP-HIST36-KONDAPALLI-REDDI`.
- [Visakhapatnam District Administration](https://visakhapatnam.ap.gov.in/history/) — `AP-HIST36-KALINGA-VISAKHA`.
- [Vizianagaram District Administration](https://vizianagaram.ap.gov.in/culture-heritage/) — `AP-HIST36-KALINGA-VIZIANAGARAM`, `AP-HIST36-BOBBILI-1757`, `AP-HIST36-CHANDURTI-1758`, `AP-HIST36-NORTHERN-CIRCARS`.
- [Anakapalli District Administration](https://anakapalli.ap.gov.in/history/) — `AP-HIST36-KALINGA-ANAKAPALLI`, `AP-HIST36-ANAKAPALLE-PAYAKARAO`, `AP-HIST36-SANKARAM-EXCAVATION`.
- [YSR Kadapa District Administration](https://kadapa.ap.gov.in/tourist-place/gandikota/) — `AP-HIST36-VIJ-GANDIKOTA`.
- [Andhra Pradesh Tourism Department](https://tourism.ap.gov.in/assets/img/pdf/mono-cable-ropeway-gandikota.pdf) — `AP-HIST36-GANDIKOTA-PEMMASANI`.
- [Sri Sathya Sai District Administration](https://srisathyasai.ap.gov.in/places-of-interest/) — `AP-HIST36-VIJ-PENUKONDA`.
- [Tirupati District Administration](https://tirupati.ap.gov.in/religious-tourism/) — `AP-HIST36-VIJ-CHANDRAGIRI`, `AP-HIST36-CHANDRAGIRI-1646`.
- [SPSR Nellore District Administration](https://spsnellore.ap.gov.in/udayagiri-fort-udayagiri/) — `AP-HIST36-UDAYAGIRI-GAJAPATI`.
- [Andhra Pradesh Social Welfare Residential Educational Institutions Society](https://swreis.ap.gov.in/Jr.%20History%20-%20Minimum%20Study%20Material.pdf) — `AP-HIST36-KRISHNADEVARAYA-CAMPAIGNS`.
- [Andhra Pradesh Capital Region Development Authority](https://crda.ap.gov.in/APCRDADOCS/DataModuleFIles/History/01~10531.Historical%20timeline.pdf) — `AP-HIST36-KRISHNADEVARAYA-AMARAVATI`, `AP-HIST36-AMARAVATI-LANKA`.
- [Kurnool District Administration](https://kurnool.ap.gov.in/tourist-place/achyutha-devarayala-buruzukonda-reddy-buruzu/) — `AP-HIST36-ACHYUTA-KURNOOL`.
- [Kurnool District Administration](https://kurnool.ap.gov.in/culture-heritage/) — `AP-HIST36-WAHAB-KURNOOL`.
- [Sri Sathya Sai District Administration](https://srisathyasai.ap.gov.in/history/) — `AP-HIST36-ANANTAPUR-TANKS`, `AP-HIST36-ANANTAPUR-1882`.
- [Guntur District Administration](https://guntur.ap.gov.in/history/) — `AP-HIST36-VASIREDDY`, `AP-HIST36-GUNTUR-1788`.
- [YSR Kadapa District Administration](https://kadapa.ap.gov.in/histori/) — `AP-HIST36-KADAPA-NAME`, `AP-HIST36-KADAPA-RENAMING`.
- [Palnadu District Administration](https://palnadu.ap.gov.in/history/) — `AP-HIST36-GUNTUR-1904`, `AP-HIST36-TENALI-1909`, `AP-HIST36-GUNTUR-1970`.
- [Chittoor District Administration](https://chittoor.ap.gov.in/about-district/) — `AP-HIST36-CHITTOOR-1911`.
- [Rajamahendravaram Municipal Corporation](https://rmc.ap.gov.in/about/rajahmundry_history/) — `AP-HIST36-HAVELOCK-BRIDGE`, `AP-HIST36-WIDOW-MARRIAGE-1881`.
- [Rajamahendravaram Municipal Corporation](https://rmc.ap.gov.in/about/prominent_people_in_rajahmundry) — `AP-HIST36-VEERESALINGAM`.
- [Dr MCR HRD Institute of Telangana](https://www.mcrhrdi.gov.in/89fc/week9/H-National%20Movement.pdf) — `AP-HIST36-CHIRALA-PERALA`, `AP-HIST36-PALNADU-PULLARI`, `AP-HIST36-PEDANANDIPADU`, `AP-HIST36-ANDHRA-SALT`.
- [Alluri Sitharama Raju District Administration](https://allurisitharamaraju.ap.gov.in/history/) — `AP-HIST36-ALLURI-RAMPA`.
- [Press Information Bureau, Government of India](https://www.pib.gov.in/PressReleasePage.aspx?PRID=1817967&lang=2&reg=48) — `AP-HIST36-ALLURI-PANDRANGI`.
- [Lok Sabha Secretariat, Parliament of India](https://eparlib.sansad.in/bitstream/123456789/786389/1/lsd_17_01_02-08-2019.pdf) — `AP-HIST36-PINGALI-FLAG`.
- [The Nehru Archive](https://nehruarchive.in/documents/presidential-address-17-january-1953-j9vvdz) — `AP-HIST36-POTTI-SRIRAMULU`.
- [Lok Sabha Secretariat, Parliament of India](https://eparlib.sansad.in/bitstream/123456789/2977535/1/PM_Speeches_Jawaharlal_Nehru_Vol_I_Eng.pdf) — `AP-HIST36-ANDHRA-1952-DECISION`.
- [Prakasam District Administration](https://prakasam.ap.gov.in/history/) — `AP-HIST36-TANGUTURI`.
- [Vizianagaram District Police](https://www.vizianagarampolice.ap.gov.in/History.html) — `AP-HIST36-VIZIANAGARAM-1979`.
- [Dr B R Ambedkar Konaseema District Administration](https://konaseema.ap.gov.in/about-district/history/) — `AP-HIST36-KONASEEMA-2022`.
- [Srikakulam District Administration](https://srikakulam.ap.gov.in/cultural-tourism/) — `AP-HIST36-SALIHUNDAM-TARA`.
- [Visakhapatnam District Administration](https://visakhapatnam.ap.gov.in/how-to-reach/) — `AP-HIST36-THOTLAKONDA-EPIGRAPHY`.
- [Archaeological Survey of India, Nagarjunakonda Museum](https://museumsofindia.gov.in/repository/museum/nkm_hyd) — `AP-HIST36-NAGARJUNAKONDA-RESCUE`.
- [Archaeological Survey of India, Nagarjunakonda Museum](https://museumsofindia.gov.in/repository/record/nkm_hyd-mar-scu-0077-68) — `AP-HIST36-NK-0077`.
- [Archaeological Survey of India, Nagarjunakonda Museum](https://museumsofindia.gov.in/repository/record/nkm_hyd-mar-scu-0013-12) — `AP-HIST36-NK-0013`.
- [Archaeological Survey of India, Nagarjunakonda Museum](https://www.museumsofindia.gov.in/repository/record/nkm_hyd-mar-scu-0088-78) — `AP-HIST36-NK-0088`.
- [Archaeological Survey of India, Nagarjunakonda Museum](https://www.museumsofindia.gov.in/repository/record/nkm_hyd-mar-scu-0087-77) — `AP-HIST36-NK-0087`.
- [Archaeological Survey of India, Nagarjunakonda Museum](https://www.museumsofindia.gov.in/repository/record/nkm_hyd-mar-scu-0007-6) — `AP-HIST36-NK-0007`.
- [Archaeological Survey of India, Nagarjunakonda Museum](https://www.museumsofindia.gov.in/repository/record/nkm_hyd-mar-scu-0592-471) — `AP-HIST36-NK-0592`.
- [Archaeological Survey of India, Nagarjunakonda Museum](https://museumsofindia.gov.in/repository/record/nkm_hyd-mar-scu-0071-62) — `AP-HIST36-NK-0071`.
- [Archaeological Survey of India, Nagarjunakonda Museum](https://museumsofindia.gov.in/repository/record/nkm_hyd-mar-scu-0063-54) — `AP-HIST36-NK-0063`.
- [Archaeological Survey of India, Nagarjunakonda Museum](https://www.museumsofindia.gov.in/repository/record/nkm_hyd-mar-scu-0014-1190) — `AP-HIST36-NK-0014`.
- [Archaeological Survey of India, Nagarjunakonda Museum](https://museumsofindia.gov.in/repository/record/nkm_hyd-mar-scu-0027-25) — `AP-HIST36-NK-0027`.
- [Archaeological Survey of India, Nagarjunakonda Museum](https://museumsofindia.gov.in/repository/record/nkm_hyd-mar-scu-0020-17) — `AP-HIST36-NK-0020`.
- [Archaeological Survey of India, Nagarjunakonda Museum](https://www.museumsofindia.gov.in/repository/record/nkm_hyd-mar-scu-0008-7) — `AP-HIST36-NK-0008`.
- [Archaeological Survey of India, Nagarjunakonda Museum](https://museumsofindia.gov.in/repository/record/nkm_hyd-gsc-coppercoin-reg-0044-5297) — `AP-HIST36-NK-0044-COIN`.
- [Archaeological Survey of India, Nagarjunakonda Museum](https://museumsofindia.gov.in/repository/record/nkm_hyd-gsc-coppercoin-reg-0057-5310) — `AP-HIST36-NK-0057-COIN`.
- [Archaeological Survey of India, Nagarjunakonda Museum](https://museumsofindia.gov.in/repository/record/nkm_hyd-gsc-coppercoin-reg-0010-5234) — `AP-HIST36-NK-0010-COIN`.
- [Indian Museum, Kolkata](https://museumsofindia.gov.in/repository/record/im_kol-11358-19) — `AP-HIST36-CHANDAVALLU-PLATE`.
- [Indian Museum, Kolkata](https://museumsofindia.gov.in/repository/record/im_kol-11359-52) — `AP-HIST36-DHAVALAPETA-PLATE`.
- [The Metropolitan Museum of Art](https://www.metmuseum.org/art/collection/search/75200) — `AP-HIST36-GHANTASALA-MET`.
