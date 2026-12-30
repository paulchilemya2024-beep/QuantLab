# Market data provenance

`h10_fx_jan_feb_2000.csv` contains a small, manually transcribed excerpt of historical U.S. Federal Reserve Board H.10 spot exchange rates, January 3 through February 29, 2000. These are USD per EUR and USD per GBP, not equities or executable quotes. `ND` is preserved as reported. Source tables consulted December 30, 2026:

- Board of Governors of the Federal Reserve System, [Historical Rates for the EU Euro](https://www.federalreserve.gov/releases/H10/hist/dat00_eu.htm).
- Board of Governors of the Federal Reserve System, [Historical Rates for the Great British Pound](https://www.federalreserve.gov/releases/H10/hist/dat00_uk.htm).

The sample is deliberately small and fixed for educational reproducibility, not representative or suitable for claiming a trading edge. It is not a real-time or point-in-time vintage dataset. For a longer analysis, export series DEXUSEU and DEXUSUK from [FRED](https://fred.stlouisfed.org/series/DEXUSEU) and [FRED](https://fred.stlouisfed.org/series/DEXUSUK), respectively. Check source terms and cite the provider; do not publish restricted third-party data. QuantLab accepts the downloaded files locally; data folders and reports are ignored by Git. Noon spot observations must not be used as OHLC data or interpreted as guaranteed trade execution prices. Availability at a historical decision time is not established by this sample.

`h10_fx_2000_2001.csv` extends the same two official H.10 tables from January 3, 2000 through December 31, 2001. It contains 521 exact dated rows extracted and joined by date from the source tables consulted December 30, 2026, retaining ND values. It is an educational historical excerpt, not a representative sample of current FX conditions, and has no verified point-in-time release timestamps. The original two-month fixture remains unchanged for v0.2 reproducibility.
