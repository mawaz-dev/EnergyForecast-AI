# Experiment storage

The version-1 SQLite database stores backtest and interval-study reports generated
directly from verified dataset directories. The identifier is the SHA-256 of
canonical JSON containing the experiment kind and report. The report retains all
prediction-level evidence and dataset provenance. Inserts are transactional and
parameterized. Repeated identical results are deduplicated. Reads open the
database without creating it, validate the schema version, and verify content
addresses when retrieving evidence. SQLite is local storage, not an
authentication mechanism; retain control of the database file.
