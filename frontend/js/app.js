'use strict';

// ---------------------------------------------------------------------------
// Configuration
// ---------------------------------------------------------------------------
const API_BASE = 'http://127.0.0.1:8000/api/v1';

const STEP_DELAYS = [0, 2500, 5000, 8000];
const STEP_IDS = ['step-scrape', 'step-ingest', 'step-store', 'step-respond'];

// ---------------------------------------------------------------------------
// DOM Helpers
// ---------------------------------------------------------------------------
const $ = (id) => document.getElementById(id);

const dom = {
  searchForm: $('search-form'),
  searchInput: $('search-input'),
  limitSelect: $('limit-select'),
  btnSearch: $('btn-search'),
  formError: $('form-error'),

  loadingPanel: $('loading-panel'),
  errorPanel: $('error-panel'),
  errorMessage: $('error-message'),
  btnRetry: $('btn-retry'),

  resultsSection: $('results-section'),
  resultsCount: $('results-count'),
  resultsQuery: $('results-query-label'),
  resultsTimestamp: $('results-timestamp'),
  priceTableBody: $('price-table-body'),

  emptyState: $('empty-state'),

  healthBadge: $('health-badge'),
  healthLabel: document.querySelector('.health-label'),
};



// ---------------------------------------------------------------------------
// State
// ---------------------------------------------------------------------------
let lastSearchQuery = '';
let stepTimers = [];
let activeRequest = null; // prevent overlapping searches

// =============================================================================
// Health Check
// =============================================================================
async function checkHealth() {
  try {
    const res = await fetch(`${API_BASE}/health`);
    const data = await res.json();

    if (data.status === 'ok') {
      dom.healthBadge.classList.add('ok');
      dom.healthLabel.textContent = 'API Online';
    } else {
      throw new Error();
    }
  } catch {
    dom.healthBadge.classList.add('error');
    dom.healthLabel.textContent = 'API Offline';
  }
}

// =============================================================================
// Search Handling
// =============================================================================
dom.searchForm.addEventListener('submit', (e) => {
  e.preventDefault();
  triggerSearch();
});

dom.btnSearch.addEventListener('click', () => triggerSearch());

dom.searchInput.addEventListener('keydown', (e) => {
  if (e.key === 'Enter') {
    e.preventDefault();
    triggerSearch();
  }
});

dom.btnRetry.addEventListener('click', () => {
  if (lastSearchQuery) triggerSearch();
});

async function triggerSearch() {
  const query = dom.searchInput.value.trim();
  const limit = parseInt(dom.limitSelect.value, 10);

  if (query.length < 2) {
    showFormError('Please enter at least 2 characters.');
    return;
  }

  hideFormError();
  lastSearchQuery = query;

  await runSearch(query, limit);
}

// =============================================================================
// Core Search Logic (FULLY FIXED)
// =============================================================================
async function runSearch(query, limit) {

  // prevent overlapping calls
  if (activeRequest) return;
  activeRequest = true;

  setSearchUIState('loading');
  startPipelineAnimation();

  try {
    const res = await fetch(
      `${API_BASE}/search-product?q=${encodeURIComponent(query)}&limit=${limit}`
    );

    if (!res.ok) {
      throw new Error(`API Error: ${res.status}`);
    }

    const data = await res.json();

    stopPipelineAnimation();
    markStepDone('step-respond');

    // ✅ Correct validation for YOUR backend
    if (
      data.status !== 'success' ||
      !Array.isArray(data.results)
    ) {
      throw new Error('Invalid API response format');
    }

    if (data.results.length === 0) {
      setSearchUIState('empty');
      return;
    }

    renderSearchResults(data);
    setSearchUIState('results');

  } catch (err) {
    console.error('Search error:', err);
    dom.errorMessage.textContent = err.message || 'Something went wrong.';
    setSearchUIState('error');
  } finally {
    activeRequest = false;
  }
}

// =============================================================================
// UI State Management (STABLE)
// =============================================================================
function setSearchUIState(state) {
  console.log('UI STATE →', state);

  dom.loadingPanel.hidden = true;
  dom.resultsSection.hidden = true;
  dom.errorPanel.hidden = true;
  dom.emptyState.hidden = true;

  if (state === 'loading') dom.loadingPanel.hidden = false;
  if (state === 'results') dom.resultsSection.hidden = false;
  if (state === 'error') dom.errorPanel.hidden = false;
  if (state === 'empty') dom.emptyState.hidden = false;

  dom.btnSearch.disabled = (state === 'loading');
}

// =============================================================================
// Rendering
// =============================================================================
function renderSearchResults(data) {

  dom.resultsCount.textContent = `${data.count} result(s)`;
  dom.resultsQuery.textContent = data.query;
  dom.resultsTimestamp.textContent =
    `Scraped: ${formatTimestamp(new Date())}`;

  dom.priceTableBody.innerHTML = data.results
    .map((p, i) => buildProductRow(p, i + 1))
    .join('');
}

function buildProductRow(p, rank) {
  return `
    <tr>
      <td>${rank}</td>
      <td class="product-name-cell">${escapeHtml(p.product_name)}</td>
      <td>${formatPrice(p.price)}</td>
      <td>${escapeHtml(p.price_category)}</td>
      <td>${escapeHtml(p.availability)}</td>
      <td>${escapeHtml(p.platform)}</td>
      <td>${formatTimestamp(p.timestamp)}</td>
      <td>
        ${p.url && p.url !== 'N/A'
          ? `<a href="${escapeHtml(p.url)}" target="_blank">View</a>`
          : '—'}
      </td>
    </tr>
  `;
}

// =============================================================================
// Utilities
// =============================================================================
function formatPrice(price) {
  return price == null ? '—' : `₹${Number(price).toLocaleString('en-IN')}`;
}

function formatTimestamp(ts) {
  return ts ? new Date(ts).toLocaleString('en-IN') : '—';
}

function escapeHtml(str) {
  return String(str || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;');
}

function showFormError(msg) {
  dom.formError.textContent = msg;
  dom.formError.hidden = false;
}

function hideFormError() {
  dom.formError.hidden = true;
}

// =============================================================================
// Pipeline Animation (SAFE)
// =============================================================================
function startPipelineAnimation() {
  STEP_IDS.forEach(id => $(id)?.classList.remove('active', 'done'));

  stepTimers = STEP_DELAYS.map((delay, i) =>
    setTimeout(() => {
      if (i > 0) markStepDone(STEP_IDS[i - 1]);
      $(STEP_IDS[i])?.classList.add('active');
    }, delay)
  );
}

function stopPipelineAnimation() {
  stepTimers.forEach(clearTimeout);
  stepTimers = [];
}

function markStepDone(id) {
  $(id)?.classList.remove('active');
  $(id)?.classList.add('done');
}

function renderPriceChart(chartData) {

  const canvas = document.getElementById('priceChart');

  if (!canvas) return;

  const ctx = canvas.getContext('2d');

  // Only destroy if it is actually a Chart instance
  if (window.priceChart && typeof window.priceChart.destroy === 'function') {
    window.priceChart.destroy();
  }

  window.priceChart = new Chart(ctx, {
    type: 'line',
    data: {
      labels: chartData.timestamps.map(t =>
        new Date(t).toLocaleDateString()
      ),
      datasets: [{
        label: 'Price Trend',
        data: chartData.prices,
        borderColor: '#f59e0b',
        backgroundColor: 'rgba(245,158,11,0.15)',
        tension: 0.35,
        fill: true,
        pointRadius: 3
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      scales: {
        y: {
          ticks: {
            callback: value => `₹${value}`
          }
        }
      }
    }
  });
}
// =============================================================================
// Init
// =============================================================================
(async function init() {
  console.log('PriceRadar UI initialized');
  await checkHealth();
})();


// =============================================================================
// PRICE HISTORY MODULE (SECOND PART – FULLY CORRECTED)
// =============================================================================

// -------- DOM references --------
const historyInput = document.getElementById('history-input');
const daysSelect = document.getElementById('days-select');
const historyBtn = document.getElementById('btn-history');

const analyticsGrid = document.getElementById('analytics-grid');
const historyResults = document.getElementById('history-results');
const historyTableBody = document.getElementById('history-table-body');

const historyEmpty = document.getElementById('history-empty');
const historyLoading = document.getElementById('history-loading');
const historyError = document.getElementById('history-error');
const historyErrorMsg = document.getElementById('history-error-msg');

// Stat cards
const valMin = document.getElementById('val-min');
const valMax = document.getElementById('val-max');
const valAvg = document.getElementById('val-avg');
const valTrend = document.getElementById('val-trend');
const valChange = document.getElementById('val-change');
const valRecords = document.getElementById('val-records');

// -------- Event binding --------
if (historyBtn) {
  historyBtn.addEventListener('click', fetchPriceHistory);
}

// -------- Core history logic --------
async function fetchPriceHistory(e) {
  e.preventDefault();

  const product = historyInput.value.trim();
  const days = daysSelect.value;

  if (product.length < 2) return;

  // ---- Reset history UI states ----
  analyticsGrid.hidden = true;
  historyResults.hidden = true;
  historyEmpty.hidden = true;
  historyError.hidden = true;
  historyLoading.hidden = false;

  try {
    const res = await fetch(
      `${API_BASE}/price-history?product=${encodeURIComponent(product)}&days=${days}`
    );

    if (!res.ok) {
      throw new Error(`API Error ${res.status}`);
    }

    const data = await res.json();
    historyLoading.hidden = true;

    // ---- No records case ----
    if (!data.records || data.records.length === 0) {
      historyEmpty.hidden = false;
      return;
    }

    // ---- Records exist: FIXED UI STATE ----
    historyEmpty.hidden = true;
    historyResults.hidden = false;

    // ---- Analytics ----
    const a = data.analytics || {};

    valMin.textContent = a.min_price != null ? `₹${a.min_price}` : '—';
    valMax.textContent = a.max_price != null ? `₹${a.max_price}` : '—';
    valAvg.textContent = a.avg_price != null ? `₹${a.avg_price}` : '—';

    if (!a.trend) {
      valTrend.textContent = '—';
    } else {
      valTrend.textContent = a.trend;
    }

    valChange.textContent =
      typeof a.price_change_pct === 'number'
        ? `${a.price_change_pct}%`
        : '—';

    valRecords.textContent = data.records.length;

    analyticsGrid.hidden = false;
    if (a.chart_data) {
      renderPriceChart(a.chart_data);
    }

    // ---- History table ----
    historyTableBody.innerHTML = data.records.map((r, i) => `
      <tr>
        <td>${i + 1}</td>
        <td>${new Date(r.timestamp).toLocaleString()}</td>
        <td>₹${r.price}</td>
        <td>${r.availability}</td>
        <td>${r.price_category}</td>
        <td>${r.platform}</td>
      </tr>
    `).join('');

  } catch (err) {
    console.error('Price history error:', err);
    historyLoading.hidden = true;
    historyErrorMsg.textContent =
      err.message || 'Failed to load price history.';
    historyError.hidden = false;
  }
}