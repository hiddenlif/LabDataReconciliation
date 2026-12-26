# Ledger Explorer

Compare reconciliation policies on a synthetic invoice example. Trace each accepted or quarantined entity to its source rows. All amounts are in US dollars (USD).

## Use

1. Keep the files in this folder together and open `index.html` in a current browser.
2. Choose two policies. Filter by key, quarantine or change.
3. Open a key to read its outcome, reason, source rows and dispositions.
4. Download the open record as a JSON receipt, or print the page.

The page works offline and needs no installation.

## Data file

`example.js` assigns the example to `window.EXAMPLE` with `schema_version: 1`. The page checks its structure before showing results. Missing or malformed data produces a message that names the problem.

Raw amounts keep their source format: dollars in `ledger.csv`, cents in `portal.csv`. The page shows the USD reading beside each raw value. Accepted totals are sums of the listed accepted amounts.
