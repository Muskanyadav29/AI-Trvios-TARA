const searchForm = document.getElementById("search-form");
const originInput = document.getElementById("origin");
const destInput = document.getElementById("destination");
const dateInput = document.getElementById("dep-date");
const flightsContainer = document.getElementById("flights-container");

const promptState = document.getElementById("prompt-state");
const loadingState = document.getElementById("loading-state");
const resultsState = document.getElementById("results-state");

// Helper to format currency
function formatCurrency(value, currency = "INR") {
  return new Intl.NumberFormat(currency === "INR" ? "en-IN" : "en-US", {
    style: "currency",
    currency: currency,
    maximumFractionDigits: 0,
  }).format(value);
}

// Helper to parse time and calculate duration
function getFlightTiming(depIso, arrIso) {
  const depDate = new Date(depIso);
  const arrDate = new Date(arrIso);
  
  // Format times as HH:MM
  const formatTime = (date) => {
    return date.toLocaleTimeString("en-US", {
      hour: "2-digit",
      minute: "2-digit",
      hour12: false,
    });
  };
  
  const depTime = formatTime(depDate);
  const arrTime = formatTime(arrDate);
  
  // Duration calculation
  const diffMs = arrDate - depDate;
  const diffHrs = Math.floor(diffMs / 3600000);
  const diffMins = Math.round((diffMs % 3600000) / 60000);
  const duration = `${diffHrs}h ${diffMins}m`;
  
  return { depTime, arrTime, duration };
}

// Map airline name to a 2-letter code for the logo avatar
function getAirlineLogoText(airlineName) {
  const words = airlineName.split(" ");
  if (words.length >= 2) {
    return (words[0][0] + words[1][0]).toUpperCase();
  }
  return airlineName.slice(0, 2).toUpperCase();
}

async function handleSearch(e) {
  e.preventDefault();
  
  const origin = originInput.value.trim().toUpperCase();
  const destination = destInput.value.trim().toUpperCase();
  const date = dateInput.value;
  
  if (!origin || !destination || !date) {
    alert("Please fill in all search fields.");
    return;
  }
  
  // Show Loading state
  promptState.classList.add("hidden");
  resultsState.classList.add("hidden");
  loadingState.classList.remove("hidden");
  
  try {
    const url = `/api/flights/compare?origin=${encodeURIComponent(origin)}&destination=${encodeURIComponent(destination)}&date=${encodeURIComponent(date)}`;
    const response = await fetch(url);
    if (!response.ok) {
      const errData = await response.json();
      throw new Error(errData.detail || "Failed to retrieve flight listings.");
    }
    
    const data = await response.json();
    renderResults(data);
  } catch (error) {
    console.error(error);
    renderError(error.message);
  } finally {
    loadingState.classList.add("hidden");
  }
}

// Helper to format segment times
function formatTime(isoStr) {
  if (!isoStr) return "";
  const date = new Date(isoStr);
  return date.toLocaleTimeString("en-US", {
    hour: "numeric",
    minute: "2-digit",
    hour12: true
  });
}

// Helper to format durations
function formatDuration(mins) {
  const hrs = Math.floor(mins / 60);
  const m = mins % 60;
  if (hrs > 0) {
    return `${hrs} hr ${m > 0 ? m + ' min' : ''}`;
  }
  return `${m} min`;
}

// Helper to format ISO date to readable string (e.g., Tue, Mar 03)
function formatDateText(isoStr) {
  if (!isoStr) return "";
  const date = new Date(isoStr);
  return date.toLocaleDateString("en-US", {
    weekday: "short",
    month: "short",
    day: "2-digit"
  });
}

function renderResults(data) {
  resultsState.innerHTML = "";
  resultsState.classList.remove("hidden");
  
  // Render Price Insights banner if present
  if (data.price_insights && data.price_insights.price_level) {
    const insightsCard = document.createElement("div");
    insightsCard.className = "price-insights-card";
    
    const level = data.price_insights.price_level;
    const range = data.price_insights.typical_price_range;
    let icon = "📊";
    let colorClass = "warning";
    let text = "Prices are typical for this route.";
    
    if (level === "low") {
      icon = "🟢";
      colorClass = "success";
      text = "Prices are lower than typical.";
    } else if (level === "high") {
      icon = "🔴";
      colorClass = "danger";
      text = "Prices are higher than typical.";
    }
    
    let rangeText = "";
    if (range && range.length === 2) {
      rangeText = ` Typical price range: <strong>${formatCurrency(range[0], data.currency)} - ${formatCurrency(range[1], data.currency)}</strong>.`;
    }
    
    insightsCard.innerHTML = `
      <div class="insights-content ${colorClass}">
        <span class="insights-icon">${icon}</span>
        <span class="insights-text">
          <strong>${level.toUpperCase()} PRICING:</strong> ${text}${rangeText}
        </span>
      </div>
    `;
    resultsState.appendChild(insightsCard);
  }
  
  if (!data.flights || data.flights.length === 0) {
    const noResults = document.createElement("div");
    noResults.className = "no-results";
    noResults.innerHTML = `
      <div class="no-results-icon">📭</div>
      <h3>No flights found</h3>
      <p>We couldn't find any flights matching ${data.query.origin} to ${data.query.destination} on this date. Try using DEL to BOM.</p>
    `;
    resultsState.appendChild(noResults);
    return;
  }
  
  data.flights.forEach((flight) => {
    const card = document.createElement("div");
    card.className = "flight-card";
    
    const timing = getFlightTiming(flight.departure, flight.arrival);
    const logoText = getAirlineLogoText(flight.airline);
    
    const logoHtml = flight.airline_logo
      ? `<img src="${flight.airline_logo}" class="airline-logo-img" alt="${flight.airline}" />`
      : `<div class="airline-logo-placeholder">${logoText}</div>`;
      
    // Carbon emissions badge
    let carbonBadgeHtml = "";
    if (flight.carbon_emissions) {
      const diff = flight.carbon_emissions.difference_percent;
      if (diff !== null && diff !== undefined) {
        const badgeClass = diff <= 0 ? "better" : "worse";
        const sign = diff > 0 ? "+" : "";
        carbonBadgeHtml = `<span class="carbon-badge ${badgeClass}">${sign}${diff}% emissions</span>`;
      }
    }

    // Build Segments HTML
    let segmentsHtml = "";
    if (flight.segments && flight.segments.length > 0) {
      flight.segments.forEach((seg, sIdx) => {
        const segLogoText = getAirlineLogoText(seg.airline);
        const segLogoHtml = seg.airline_logo
          ? `<img src="${seg.airline_logo}" class="segment-logo-img" alt="${seg.airline}" />`
          : (flight.airline_logo && seg.airline === flight.airline
             ? `<img src="${flight.airline_logo}" class="segment-logo-img" alt="${seg.airline}" />`
             : `<div class="airline-logo-placeholder" style="width: 24px; height: 24px; font-size: 0.7rem; border-radius: 2px;">${segLogoText}</div>`);

        // Timeline circles & dashed line
        segmentsHtml += `
          <div class="segment-leg">
            <div class="segment-logo-col">
              ${segLogoHtml}
            </div>
            <div class="timeline-col">
              <div class="timeline-circle"></div>
              <div class="timeline-line"></div>
              <div class="timeline-circle"></div>
            </div>
            
            <div class="segment-info-col">
              <div class="segment-node">
                <span class="segment-time">${formatTime(seg.departure_time)}</span>
                <span class="segment-dot-sep">·</span>
                <span class="segment-airport">${seg.departure_airport_name} (${seg.departure_airport_id})</span>
              </div>
              
              <div class="segment-duration-row">
                Travel time: ${formatDuration(seg.duration_mins)}
              </div>
              
              <div class="segment-node">
                <span class="segment-time">${formatTime(seg.arrival_time)}</span>
                <span class="segment-dot-sep">·</span>
                <span class="segment-airport">${seg.arrival_airport_name} (${seg.arrival_airport_id})</span>
              </div>
              
              <div class="segment-aircraft-row">
                ${seg.airline} · ${seg.travel_class || 'Economy'} · ${seg.airplane || 'Aircraft'} · ${seg.flight_number}
              </div>
            </div>
            
            <div class="segment-amenities-col">
              ${seg.extensions.map(ext => `<div class="amenity-item">${ext}</div>`).join('')}
              ${seg.legroom ? `<div class="amenity-item">Legroom: ${seg.legroom}</div>` : ''}
            </div>
          </div>
        `;
        
        // Add layover divider if there is a layover after this segment
        if (flight.layovers && flight.layovers[sIdx]) {
          const layover = flight.layovers[sIdx];
          segmentsHtml += `
            <div class="layover-banner">
              <div class="layover-line-decor"></div>
              <div class="layover-text">
                ${formatDuration(layover.duration)} layover · ${layover.name} (${layover.id})
              </div>
              <div class="layover-line-decor"></div>
            </div>
          `;
        }
      });
    } else {
      // Fallback timeline if segments aren't populated
      segmentsHtml = `
        <div class="segment-leg">
          <div class="segment-logo-col">
            ${logoHtml}
          </div>
          <div class="timeline-col">
            <div class="timeline-circle"></div>
            <div class="timeline-line"></div>
            <div class="timeline-circle"></div>
          </div>
          <div class="segment-info-col">
            <div class="segment-node">
              <span class="segment-time">${timing.depTime}</span>
              <span class="segment-dot-sep">·</span>
              <span class="segment-airport">${data.query.origin} Airport</span>
            </div>
            <div class="segment-duration-row">
              Travel time: ${timing.duration}
            </div>
            <div class="segment-node">
              <span class="segment-time">${timing.arrTime}</span>
              <span class="segment-dot-sep">·</span>
              <span class="segment-airport">${data.query.destination} Airport</span>
            </div>
            <div class="segment-aircraft-row">${flight.airline} · ${flight.flight_number}</div>
          </div>
          <div class="segment-amenities-col">
            <div class="amenity-item">Direct flight</div>
          </div>
        </div>
      `;
    }

    // Inclusions & baggage
    let inclusionsHtml = "";
    if (flight.extensions && flight.extensions.length > 0) {
      inclusionsHtml = `
        <div class="flight-inclusions-row">
          ${flight.extensions.map(ext => `<div>✨ ${ext}</div>`).join('')}
        </div>
      `;
    }

    // Compare sellers prices HTML
    let providersHtml = "";
    flight.all_provider_prices.forEach((deal) => {
      const isCheapest = deal.price_inr === flight.cheapest_price_inr;
      const cheapestTag = isCheapest ? '<span class="provider-tag" style="background: rgba(129,201,149,0.15); color: #81c995; margin-left: 8px;">Cheapest</span>' : '';
      
      providersHtml += `
        <div class="provider-row">
          <div class="provider-meta">
            <span class="provider-dot" style="background-color: ${isCheapest ? "#81c995" : "#8ab4f8"}"></span>
            <span class="provider-name-label">${deal.provider}</span>
            ${cheapestTag}
          </div>
          <div class="provider-deal">
            <span class="provider-price">${formatCurrency(deal.price_inr, data.currency)}</span>
            <a href="${deal.deep_link}" target="_blank" rel="noopener noreferrer" class="btn btn-book stop-propagation">
              Book Deal
            </a>
          </div>
        </div>
      `;
    });

    const dateLabel = formatDateText(flight.departure) || timing.depTime;

    // Card Content HTML
    card.innerHTML = `
      <!-- Header Row (Summary) -->
      <div class="flight-header-row">
        <div class="flight-header-left">
          <div class="airline-logo-box">
            ${logoHtml}
          </div>
          <div class="flight-summary-text">
            <div class="flight-route-title">Departure • ${dateLabel}</div>
            <div class="flight-airline-meta">${flight.airline} · ${flight.flight_number} · ${flight.travel_class || 'Economy'}</div>
          </div>
        </div>
        
        <div class="flight-header-middle">
          <div class="carbon-summary">
            <div class="carbon-amount">${flight.carbon_emissions ? flight.carbon_emissions.this_flight_kg + ' kg CO₂' : 'N/A'}</div>
            ${carbonBadgeHtml}
          </div>
        </div>
        
        <div class="flight-header-right">
          <a href="${flight.all_provider_prices[0].deep_link}" target="_blank" class="btn btn-primary btn-select stop-propagation">Select flight</a>
          <div class="flight-price">${formatCurrency(flight.cheapest_price_inr, data.currency)}</div>
          <button class="btn-toggle-detail">
            <svg class="chevron-icon" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <polyline points="6 9 12 15 18 9"></polyline>
            </svg>
          </button>
        </div>
      </div>
      
      <!-- Expandable Detail Body (Hidden by default) -->
      <div class="flight-detail-body hidden">
        <div class="timeline-container">
          ${segmentsHtml}
        </div>
        
        ${inclusionsHtml}
        
        <div class="provider-comparison-list">
          <div class="comparison-header">
            <span>Compare Deals from all Sellers:</span>
          </div>
          ${providersHtml}
        </div>
      </div>
    `;

    // Click handler for toggle expand details
    const headerRow = card.querySelector(".flight-header-row");
    const detailBody = card.querySelector(".flight-detail-body");
    
    headerRow.addEventListener("click", () => {
      card.classList.toggle("expanded");
      detailBody.classList.toggle("hidden");
    });
    
    // Stop propagation for select flight and book deal links
    card.querySelectorAll(".stop-propagation").forEach((elem) => {
      elem.addEventListener("click", (e) => {
        e.stopPropagation();
      });
    });

    resultsState.appendChild(card);
  });
}

function renderError(message) {
  resultsState.innerHTML = `
    <div class="no-results" style="border-color: rgba(239,68,68,0.2); background: rgba(239,68,68,0.02);">
      <div class="no-results-icon" style="color: var(--danger)">⚠️</div>
      <h3 style="color: var(--danger)">Search Failed</h3>
      <p>${message}</p>
    </div>
  `;
  resultsState.classList.remove("hidden");
}

// Wire form submit
searchForm.addEventListener("submit", handleSearch);
