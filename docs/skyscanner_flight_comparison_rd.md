# R&D Report: How Skyscanner Works & How to Source Flight Comparison Data

## Executive Summary

Flight price comparison platforms (Metasearch engines like Skyscanner, Kayak, and Google Flights) operate as **real-time data aggregators**. Unlike Online Travel Agencies (OTAs) or airlines, Skyscanner does not sell tickets directly—it acts as an intelligent search and discovery layer that queries hundreds of travel providers simultaneously, normalizes prices, groups identical itineraries, and redirects users to complete bookings.

This document breaks down:
1. **Skyscanner's System Architecture & Price Comparison Mechanics**
2. **How to Fetch & Source Flight Comparison Data Across Platforms**
3. **Data Normalization, Deduplication & Price Verification**
4. **Architectural Blueprint for Implementation**

---

## 1. How Skyscanner Performs Flight Price Comparison

```mermaid
flowchart TD
    User([User Search Request]) --> Gateway[API Gateway / Query Orchestrator]
    Gateway --> CacheCheck{L1 Redis Cache Hit?}
    CacheCheck -- Yes (Fresh) --> ReturnResults[Stream Cached Results]
    CacheCheck -- No / Partial --> FanOut[Async Worker Pool Fan-Out]
    
    FanOut --> GDS[GDS APIs: Amadeus, Sabre, Travelport]
    FanOut --> NDC[NDC Direct APIs: BA, Lufthansa, Emirates]
    FanOut --> LCC[LCC Aggregators: Navitaire, Travelfusion]
    FanOut --> OTA[OTA Partner APIs: Expedia, Trip.com, Booking]
    
    GDS --> SSE[SSE / WebSocket Streaming Layer]
    NDC --> SSE
    LCC --> SSE
    OTA --> SSE
    
    SSE --> Dedupe[Deduplication & Itinerary Merging Engine]
    Dedupe --> Rank[Scoring & Ranking Engine: Price, Duration, Best]
    Rank --> UserUI[Real-time Streamed UI]
    
    UserUI --> ClickRedirect[User Clicks 'Select Deal']
    ClickRedirect --> Handshake[Live Price Re-Verification Handshake]
    Handshake --> FinalRedirect[Redirect to Partner Checkout]
```

### Key Architectural Components

#### A. Distributed Query Fan-Out
When a user initiates a flight search (e.g., SFO → LHR for Oct 10–20):
* The engine creates a search session and asynchronously dispatches parallel API calls to **1,200+ connected suppliers** (airlines + OTAs).
* Response times vary widely: fast APIs reply in `<500ms`, while legacy systems take `3–10s`.
* Rather than waiting for all suppliers, Skyscanner uses **Server-Sent Events (SSE) or WebSockets** to stream flight deals progressively to the UI as responses arrive.

#### B. Multi-Tiered Caching Strategy
* **L1 Cache (Short TTL 5–15 mins)**: Stores exact origin-destination-date query results in Redis. Flight prices fluctuate rapidly; stale cache leads to "price jumps" on checkout.
* **L2 Historical / Analytics Cache (ClickHouse / Cassandra)**: Captures price trends across historical searches to power features like "Explore Anywhere", "Cheapest Month", and price drop alerts.
* **L3 Live Query Engine**: Triggered for active user searches on specific dates.

#### C. Itinerary Deduplication & Grouping Engine
The same physical flight (e.g., British Airways BA 286) can be sold by 15+ different entities (BA directly, Expedia, Trip.com, Gotogate, Netflights).
* Skyscanner extracts flight segment attributes: `[Carrier, Flight Number, Departure Time, Arrival Time, Aircraft Type]`.
* It groups all identical flight options together under a single card, displaying a breakdown of prices across all sellers so the user can choose based on price, trust score, or payment methods.

#### D. Live Verification Handshake (Redirect Safety)
Before redirecting a user to an OTA or airline site, Skyscanner executes an instantaneous `re-verify` API call to ensure:
1. Seats are still available at the advertised price.
2. Ancillary fees (luggage, seat selection) are accurately depicted.

---

## 2. How to Get Flight Comparison Data Across Platforms

To build a flight price comparison system, you need to aggregate data from **4 primary channels**:

| Data Source Category | Key Providers | Pros | Cons | Access Method |
| :--- | :--- | :--- | :--- | :--- |
| **1. Global Distribution Systems (GDS)** | Amadeus, Sabre, Travelport (Galileo, Worldspan) | Legacy standard; covers 400+ full-service airlines globally. | Expensive enterprise contracts; lacks budget carrier (LCC) data. | REST / SOAP APIs (Amadeus Self-Service has free tier). |
| **2. NDC (New Distribution Capability)** | Lufthansa Group NDC, Emirates Gateway, BA NDC, Duffel API | Direct airline pricing, lower booking fees, rich media & ancillaries. | Disparate standards across airlines (mitigated by aggregators). | Direct XML/JSON APIs or unified aggregators like Duffel. |
| **3. Consolidated Flight Search APIs** | **Duffel API**, **Amadeus Flight Search**, **Kiwi.com Tequila**, **Trip.com API** | Modern JSON REST APIs; handles GDS + NDC + LCC behind 1 unified API. | Small fee markup per booking or query rate limits. | Standard REST APIs (JSON + Bearer Tokens). |
| **4. Web Scraping / Headless Automation** | Custom Playwright/Puppeteer pipelines (Targeting budget airlines like Southwest, Ryanair) | Captures niche/budget airlines that don't offer public APIs. | Highly fragile, high proxy/server cost, anti-bot challenges (Akamai/Cloudflare). | Playwright / Selenium + Residential Proxy Networks. |

---

## 3. Detailed Data Sourcing Options & Developer APIs

### Option A: Duffel API (Recommended Modern Choice)
[Duffel](https://duffel.com/) is widely considered the "Stripe for Flight Booking". It consolidates GDS, NDC, and LCC content into a clean, modern REST API.
* **Capabilities**: Live flight search, fare comparison, seat map selection, baggage selection, instant booking.
* **Search Endpoint**: `POST https://api.duffel.com/air/offer_requests`
* **Response**: Standardized JSON array containing offers from multiple airlines with cabin class, baggage rules, and exact price breakdowns.

### Option B: Amadeus Self-Service APIs (Fastest Setup)
[Amadeus for Developers](https://developers.amadeus.com/) provides instant access to global GDS inventory with a free tier (2,000 search requests/month).
* **Key API**: `Flight Offers Search` (`GET /v2/shopping/flight-offers`)
* **Features**: Compares itineraries across dozens of legacy airlines, sorts by price, and provides price metrics.

### Option C: Kiwi.com Tequila API (Best for LCCs & Virtual Interlining)
[Kiwi Tequila API](https://tequila.kiwi.com/) excels at low-cost carriers (Ryanair, EasyJet, Wizz Air, AirAsia) and "virtual interlining" (combining two unpartnered airlines onto one journey).
* **Key API**: `GET https://api.tequila.kiwi.com/v2/search`

### Option D: Skyscanner Partners Live Prices API
Skyscanner operates an official [Skyscanner for Business](https://www.partners.skyscanner.net/) affiliate API network.
* Requires partner approval/registration.
* Allows fetching live pricing streams directly from Skyscanner's backend engine for affiliate integration.

---

## 4. Challenges & Engineering Solutions

### 1. Unbundled Fares & Fee Normalization
Modern airlines split fares into Light / Basic / Standard / Flex (e.g., bare ticket vs. ticket + carry-on + checked bag).
* **Solution**: Standardize baggage and fare features into a normalized entity model (`HandBagIncluded`, `CheckedBagIncluded`, `Changeable`, `Refundable`).

### 2. Multi-Currency & Real-Time FX Rates
Suppliers return quotes in local currencies (EUR, GBP, USD, INR, JPY).
* **Solution**: Maintain an in-memory cache (Redis) of real-time Forex exchange rates (updated hourly via OpenExchangeRates or Fixer.io) to normalize all incoming quotes to the user's selected currency.

### 3. Rate Limiting & High API Costs
Making live GDS search calls on every keystroke or search degrades performance and inflates API usage fees.
* **Solution**: Implement intelligent route-level caching + probabilistic background refresh workers for top 1,000 popular flight corridors.

---

## 5. Architectural Blueprint for Implementation

```text
[User Request]
      │
      ▼
┌─────────────────────────────────────────┐
│        FastAPI Search Controller        │
└────────────────────┬────────────────────┘
                     │ Async Task Pool (asyncio / Celery)
         ┌───────────┼───────────┐
         ▼           ▼           ▼
   ┌──────────┐┌──────────┐┌──────────┐
   │ Amadeus  ││  Duffel  ││   Kiwi   │ (Parallel API Adapters)
   │ Adapter  ││ Adapter  ││ Adapter  │
   └─────┬────┘└─────┬────┘└─────┬────┘
         │           │           │
         └───────────┼───────────┘
                     ▼
┌─────────────────────────────────────────┐
│     Normalized Itinerary Transformer    │ (Transforms supplier JSON into standard schema)
└────────────────────┬────────────────────┘
                     ▼
┌─────────────────────────────────────────┐
│     Deduplication & Grouping Engine     │ (Merges duplicate flight numbers across suppliers)
└────────────────────┬────────────────────┘
                     ▼
┌─────────────────────────────────────────┐
│        Ranking & Analytics Layer        │ (Calculates 'Best' score: Price vs Duration vs Transfers)
└────────────────────┬────────────────────┘
                     ▼
┌─────────────────────────────────────────┐
│      SSE / Stream Response to UI        │
└─────────────────────────────────────────┘
```
