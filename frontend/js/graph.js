/**
 * ============================================================================
 * Module  : graphs.js
 * Purpose : Display price history and trend graphs
 * ============================================================================
 */

/**
 * CRITICAL: Fetch price history and render graph
 * 
 * X-axis: timestamp
 * Y-axis: price
 */
async function fetchAndRenderPriceHistory(productName) {
    try {
        const response = await fetch(`/api/v1/history/${encodeURIComponent(productName)}`);
        
        if (!response.ok) {
            throw new Error(`HTTP ${response.status}: ${response.statusText}`);
        }
        
        const history = await response.json();
        
        if (!history || history.length === 0) {
            console.warn('No price history available');
            return;
        }
        
        // CRITICAL: Extract data for graphing
        const labels = history.map(point => {
            // Parse ISO 8601 timestamp
            const date = new Date(point.timestamp);
            return date.toLocaleDateString() + ' ' + date.toLocaleTimeString();
        });
        
        const prices = history.map(point => {
            // CRITICAL: Use price (float), NOT brand or product_name
            return point.price !== null ? point.price : 0;
        });
        
        // Render graph using Chart.js
        renderPriceGraph(labels, prices, productName);
        
    } catch (error) {
        console.error('Error fetching price history:', error);
    }
}


/**
 * Render price graph using Chart.js
 */
function renderPriceGraph(labels, prices, productName) {
    const ctx = document.getElementById('priceHistoryChart').getContext('2d');
    
    // Destroy existing chart if any
    if (window.priceChart) {
        window.priceChart.destroy();
    }
    
    // Create new chart
    window.priceChart = new Chart(ctx, {
        type: 'line',
        data: {
            labels: labels,  // X-axis: timestamps
            datasets: [{
                label: `Price History: ${productName}`,
                data: prices,  // Y-axis: prices (float)
                borderColor: 'rgb(75, 192, 192)',
                backgroundColor: 'rgba(75, 192, 192, 0.2)',
                tension: 0.1,
                fill: true
            }]
        },
        options: {
            responsive: true,
            plugins: {
                title: {
                    display: true,
                    text: 'Price History Over Time'
                },
                legend: {
                    display: true,
                    position: 'top'
                },
                tooltip: {
                    callbacks: {
                        label: function(context) {
                            return `Price: ₹${context.parsed.y.toFixed(2)}`;
                        }
                    }
                }
            },
            scales: {
                x: {
                    title: {
                        display: true,
                        text: 'Timestamp'
                    }
                },
                y: {
                    title: {
                        display: true,
                        text: 'Price (₹)'
                    },
                    beginAtZero: false,
                    ticks: {
                        callback: function(value) {
                            return '₹' + value.toFixed(2);
                        }
                    }
                }
            }
        }
    });
}


/**
 * Fetch and render trend statistics
 */
async function fetchAndRenderTrendStats(productName) {
    try {
        const response = await fetch(`/api/v1/statistics/${encodeURIComponent(productName)}`);
        
        if (!response.ok) {
            throw new Error(`HTTP ${response.status}`);
        }
        
        const stats = await response.json();
        
        // Display statistics
        document.getElementById('minPrice').textContent = `₹${stats.min_price.toFixed(2)}`;
        document.getElementById('maxPrice').textContent = `₹${stats.max_price.toFixed(2)}`;
        document.getElementById('avgPrice').textContent = `₹${stats.avg_price.toFixed(2)}`;
        document.getElementById('trend').textContent = stats.trend.toUpperCase();
        document.getElementById('dataPoints').textContent = stats.data_points;
        
    } catch (error) {
        console.error('Error fetching statistics:', error);
    }
}