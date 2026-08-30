# AI Marketing Intelligence

An AI-powered marketing intelligence and decision-support system designed to help small and medium-sized businesses (SMEs) understand their market, competitors, customers, and marketing opportunities using publicly available information.


## 1. Project Overview

Small businesses often lack dedicated marketing teams and market-research resources. Important information about competitors, customers, products, reviews, pricing, positioning, and marketing practices is scattered across different online platforms.

AI Marketing Intelligence aims to bring this information together into a single system.

The system collects publicly accessible information from multiple sources, organizes and processes the collected data, performs marketing-oriented analysis, and presents the findings in a simple and human-readable form.

The system is designed around the idea of automated source discovery and marketing intelligence rather than relying on a single website or data source.

---

## 2. Problem Statement

Small and medium-sized businesses commonly face challenges such as:

- Identifying their real competitors
- Understanding competitor positioning
- Finding customer opinions and pain points
- Comparing products and services
- Understanding pricing and offerings
- Identifying target customer segments
- Selecting suitable marketing channels
- Understanding competitor marketing strategies
- Planning campaigns
- Improving customer acquisition and retention

The required information may exist across official websites, search results, customer discussions, reviews, marketplaces, business directories, and other publicly accessible sources.

Manually collecting and analyzing this information is time-consuming and difficult for small businesses.

This project aims to automate the initial stages of this process.

---

## 3. Proposed Solution

The system accepts basic information about a business and uses it to discover relevant sources and collect market information.

A simplified workflow is:

Business Information
        |
        v
Query Generation
        |
        v
Source Discovery
        |
        v
Data Collection
        |
        v
Data Cleaning and Structuring
        |
        v
Marketing Analysis
        |
        v
LLM-based Explanation
        |
        v
Human-readable Marketing Intelligence

The system is designed to support marketing analysis such as:

- Market segmentation
- Targeting
- Positioning
- STP analysis
- 4Ps / 7Ps
- AIDA
- Branding
- Competitor analysis
- Customer acquisition
- Customer retention
- Marketing channel selection
- Campaign planning
- SME-focused marketing recommendations

---

## 3.1 Week 2: Competitor Relevance Scoring

`competitor_scoring.py` ranks candidate competitors against a Business DNA
profile using an explainable 100-point rubric:

| Criterion | Maximum points |
|---|---:|
| Same industry | 30 |
| Similar product or service | 25 |
| Same location | 15 |
| Similar price range | 15 |
| Same target audience | 15 |

Each result includes the total score and an attribute-level breakdown showing
the business value, competitor value, match type, and points. Text fields
support exact and partial matches; overlapping price ranges receive full or
partial credit. Missing competitor data is reported as `missing_data` rather
than guessed.

Run the supplied demo from the repository root:

```bash
python competitor_scoring.py examples/business_profile.json examples/candidate_competitors.json
```

Run the tests with:

```bash
python -m unittest discover -s tests -v
```

---

## 4. Key Innovation

The main innovation is not simply using an LLM to generate marketing advice.

The system focuses on automated information discovery and evidence-based marketing analysis.

### 4.1 Multi-source Source Discovery

Instead of depending only on Google Reviews or one website, the system can discover relevant information from multiple publicly accessible sources.

Search discovery is handled through SearXNG, which provides a metasearch layer over configured search engines.

This allows the system to discover:

- Competitor websites
- Product and service pages
- Customer discussions
- Reddit discussions
- Business information
- Marketplace listings
- Reviews and public opinions
- Marketing-related articles and case studies

### 4.2 Query Generation

The system does not depend on the user manually writing every search query.

Business information can be converted into multiple targeted search queries.

For example:

Input:

- Business: ABC Cafe
- Industry: Cafe
- Location: Pune
- Target Customer: College Students

Possible generated queries:

- ABC Cafe competitors Pune
- cafe competitors Pune
- best cafe businesses Pune
- affordable cafe Pune
- cafe for college students Pune
- ABC Cafe reviews
- ABC Cafe alternatives
- cafe customer reviews Pune

These queries are then passed to the source-discovery layer.

### 4.3 Evidence-based Analysis

Marketing analysis is intended to be based on collected information rather than relying entirely on generic LLM knowledge.

The collected information can be used as evidence for later analysis and recommendations.

### 4.4 Source Traceability

Collected information retains source-related information such as:

- Search query
- Title
- URL
- Content/snippet
- Source/search engine

This allows the system to maintain a connection between analysis and the sources from which information was discovered.

---

## 5. System Architecture

```text
                         USER / SME
                             |
                             v
                  +----------------------+
                  | Business Information |
                  +----------+-----------+
                             |
                             v
                  +----------------------+
                  |   Query Generator    |
                  +----------+-----------+
                             |
                             v
                  +----------------------+
                  |      SearXNG         |
                  |   Source Discovery   |
                  +----------+-----------+
                             |
             +---------------+---------------+
             |               |               |
             v               v               v
        Web Search       Reddit/API       Other Sources
             |               |               |
             +---------------+---------------+
                             |
                             v
                  +----------------------+
                  |  Data Acquisition    |
                  |   & Web Scraping      |
                  +----------+-----------+
                             |
                             v
                  +----------------------+
                  | Data Cleaning &      |
                  | Structuring          |
                  +----------+-----------+
                             |
                             v
                  +----------------------+
                  | Marketing Analysis   |
                  |                      |
                  | STP                  |
                  | 4Ps / 7Ps            |
                  | AIDA                 |
                  | Positioning          |
                  | Branding             |
                  | Competitor Analysis  |
                  | Acquisition          |
                  | Retention            |
                  | Campaign Planning    |
                  +----------+-----------+
                             |
                             v
                  +----------------------+
                  | LLM Explanation      |
                  | & Response Formatting |
                  +----------+-----------+
                             |
                             v
                  +----------------------+
                  | Human-readable       |
                  | Marketing Report     |
                  +----------------------+
