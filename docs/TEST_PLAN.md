# Test Plan (V1)

## Automated tests
- URL normalization behavior.
- SQLite schema and repository persistence.
- HTML parser extraction baseline.

Command:

```bash
python -m unittest discover -s tests -v
```

## Manual smoke tests
1. Start app: `python -m app.main`
2. Enter start URL (with and without protocol).
3. Click Start and confirm pages increase and UI stays responsive.
4. Click Pause then Resume.
5. Click Stop and confirm crawl status changes.
6. Export CSV and verify files in `exports_output/`.

## Performance checks
- Ensure table updates come in batches (not per event repaint).
- Ensure long URLs are truncated in table view.
- Confirm event feed keeps bounded recent history.
