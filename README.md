# 🎯 AI Event Hunter — Automated Event Discovery Pipeline

---

## 📖 Project Overview

AI Event Hunter is an automated intelligence pipeline that discovers, validates, and structures high-value **in-person** technical events worldwide.

The system leverages Bright Data's full product stack:

| Product | Role |
|---------|------|
| **SERP API** | Search engine queries |
| **Web Unlocker** | Bypass anti-bot protections |
| **Web Scraper** | Extract raw page content |

---

## 🔄 Pipeline A — RSS Monitor (Passive Collection)

**Status:** ✅ LIVE
**Schedule:** Every 48 hours

### How it works

1. Monitors curated RSS feeds from event websites (Lu.ma, Eventbrite, Meetup)
2. Extracts **new** event links (diff against seen URLs)
3. Scrapes each link via Bright Data Web Unlocker
4. Cleans raw HTML → plain text
5. Sends to LLM for validation & extraction

```
RSS Feed → New Links → Web Unlocker → Clean Text → LLM
```

---

## 🔄 Pipeline B — SERP Hunter (Active Discovery)

**Status:** 🚧 IN DEVELOPMENT

### How it works

1. Loads **keywords** from Google Sheet (e.g. "AI events", "Data Summit")
2. Loads **target regions** from Google Sheet (countries + cities)
3. Python generates all permutations: `Keyword × City × Country`
4. Executes searches via Bright Data SERP API
5. Retrieves top 10 results per query
6. Classifies each result:
   - **Single Event Page** → direct scrape
   - **Event Aggregator** → extract sub-links → deep scrape
7. Sends to LLM for validation & extraction

```
Keywords + Regions → Python → SERP API → Top 10 URLs → Classifier → Web Unlocker → LLM
```

---

## 🧠 The AI Brain (LLM Validation)

Every scraped page goes through a strict LLM prompt:

### ✅ Checks relevance
- **Accepted topics:** AI, LLMs, Data Engineering, Web Scraping, Proxies
- **Rejected:** Marketing events, webinars, unrelated industries

### ✅ Verifies in-person
- **Positive signals:** Venue name, "Doors open", Refreshments, Networking
- **Disqualifiers:** "Webinar", "Zoom", "Virtual", "Online"

### ✅ Extracts structured data
Title, Date, Location, City, Country, Speakers, Sponsors, Event Type, Duration, and more.

---

## 🌍 Target Regions (Phase 2)

| Country | Cities |
|---------|--------|
| 🇬🇧 UK | London |
| 🇫🇷 France | Paris, Bordeaux |
| 🇩🇪 Germany | Berlin, Munich |
| 🇯🇵 Japan | Tokyo, Osaka |
| 🇮🇳 India | Bangalore, Mumbai, Delhi |
| 🇺🇸 USA | NYC, SF, Boston, Chicago, DC, Seattle, Houston |
| 🇧🇷 Brazil | São Paulo |

---

## ⚙️ SERP Query Generator

**Purpose:** Generate search queries for the SERP Hunter pipeline.

### Inputs
- `keyword_rows` (Google Sheet) — list of search keywords
- `region_list` (Google Sheet) — countries + cities + `gl`/`hl` codes

### Output
- `serp_payloads` — array of Bright Data SERP API requests

Example payload:
```json
{ "q": "AI events London, United Kingdom", "gl": "gb", "num": 10 }
```

Script: [scripts/serp_query_generator.py](scripts/serp_query_generator.py)

---

## 📂 Repository Structure

```
ai-event-hunter/
├── config/
│   └── ai-event-hunter-config.json   # Agent configuration
├── data-harvester/
│   └── instructions.txt              # LLM prompt — extract from event lists
├── design/
│   └── process.mmd                   # Mermaid process diagram
├── event-scanner/
│   └── instructions.txt              # LLM prompt — validate & extract single events
├── scripts/
│   └── serp_query_generator.py       # SERP query permutation generator
└── README.md                         # ← you are here
```

---

## 📊 Process Diagram

```mermaid
flowchart TD
  subgraph A["Pipeline A — RSS Monitor ✅"]
    A1[Curated RSS feeds] --> A2[New links]
    A2 --> A3[Web Unlocker scrape]
    A3 --> A4[Clean HTML → text]
    A4 --> A5[LLM validation + extraction]
  end

  subgraph B["Pipeline B — SERP Hunter 🚧"]
    B1[Keywords + regions] --> B2[serp_query_generator.py]
    B2 --> B3[SERP API queries]
    B3 --> B4[Top 10 URLs]
    B4 --> B5{Classifier}
    B5 -->|single event| B6[Web Unlocker scrape]
    B5 -->|event list| B7[Extract sub-links]
    B7 --> B6
    B6 --> B8[Clean HTML → text]
    B8 --> B9[LLM validation + extraction]
  end

  A5 --> OUT[Structured event JSON]
  B9 --> OUT

  C1[Hints: title + description + geo buckets] --> A5
  C1 --> B9
```

---

## 📈 Status

| Phase | Status |
|-------|--------|
| Bright Data SDK integration | ✅ Done |
| RSS Pipeline | ✅ Done |
| LLM Prompts | ✅ Done |
| SERP Generator | 🚧 WIP |
| Classifier | 🚧 WIP |
| Region expansion | 🚧 WIP |
| Deep Scrape Loop | ⚪ Todo |
| AWS Lambda deployment | ⚪ Todo |
| QA & monitoring | ⚪ Todo |

---

👤 **Owner:** Eliran Srur
📅 **Updated:** Feb 2026
