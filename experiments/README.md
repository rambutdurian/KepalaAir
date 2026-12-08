# Experiment data

* `calibration/` : strip calibration logs, depth files and the calibration runs used to choose thresholds
* `validation/`  : runs recorded **after** freezing `config.h`; only these go into the report's results

Name files `YYYYMMDD_HHMM_<type>_<n>.csv` (type = slowpour | surge | splash | high | disconnect).
See `docs/calibration.md` for the procedure and `docs/test_results.md` for the summary tables.
