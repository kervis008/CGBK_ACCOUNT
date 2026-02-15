# Rwanda Macroeconomics Dashboard

Live dashboard displaying key macroeconomic indicators sourced from the **National Institute of Statistics of Rwanda (NISR)** and the **National Bank of Rwanda (BNR)**.

## Indicators

| Indicator | Source | Frequency | Details |
|-----------|--------|-----------|---------|
| **GDP Growth** | NISR | Quarterly | Real GDP growth rate, sector composition (Agriculture, Industry, Services) |
| **Inflation / CPI** | NISR | Monthly | Annual & monthly inflation rates, food inflation, CPI index |
| **Interest Rates** | BNR | Per MPC Meeting | Key Repo Rate (CBR), average lending rate, spread analysis |
| **Employment** | NISR | Quarterly | Unemployment rate, labour force participation, gender breakdown |

## Quick Start

```bash
# Install dependencies
pip install -r dashboard/requirements.txt

# Run the dashboard
streamlit run dashboard/app.py

# Or use the run script (auto-installs deps)
./run.sh

# Run with background data scheduler
./run.sh --with-scheduler
```

Open [http://localhost:8501](http://localhost:8501) in your browser.

## Project Structure

```
dashboard/
  app.py                  # Main Streamlit dashboard application
  config.py               # Configuration (URLs, settings, colors)
  scheduler.py            # Background data refresh scheduler
  requirements.txt        # Python dependencies
  scrapers/
    bnr_scraper.py        # BNR web scraper (interest rates)
    nisr_scraper.py       # NISR web scraper (GDP, CPI, employment)
  data/
    database.py           # SQLite database manager
  utils/
    formatters.py         # Display formatting utilities
  .streamlit/
    config.toml           # Streamlit theme configuration
run.sh                    # Startup script
```

## How Live Updates Work

The dashboard fetches data from NISR and BNR through multiple strategies:

1. **Web scraping** - Parses NISR and BNR publication pages for newly released data
2. **PDF parsing** - Extracts data from published monetary policy and statistical reports
3. **Baseline data** - Maintains verified historical data from official publications as fallback

Data refresh can be triggered:
- **Manually** via the "Refresh Data" button in the sidebar
- **Automatically** via the built-in auto-refresh toggle in the sidebar
- **Scheduled** via the background scheduler (`./run.sh --with-scheduler`)

The scheduler checks for new publications every 6 hours (configurable in `config.py`).

## Data Sources

- **NISR**: [statistics.gov.rw](https://www.statistics.gov.rw) - GDP, CPI, Labour Force Surveys
- **BNR**: [bnr.rw](https://www.bnr.rw) - Monetary Policy, Interest Rates
- **Open Data**: [rwanda.opendataforafrica.org](https://rwanda.opendataforafrica.org)

## Features

- **KPI summary cards** with trend indicators and period-over-period changes
- **Interactive Plotly charts** for all indicators with zoom, pan, and export
- **Sector breakdown** of GDP (Agriculture, Industry, Services)
- **BNR inflation target band** overlay on CPI charts
- **Gender unemployment gap** analysis
- **Labour force composition** visualization
- **MPC decision timeline** for interest rate history
- **Data export** - Download any dataset as CSV
- **Dark theme** optimized for data visualization
