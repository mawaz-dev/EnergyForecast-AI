# Analytics API

The standard-library server binds only to 127.0.0.1 and checks the request
Host. Do not expose it through a proxy or tunnel: it has no user authentication.
All database reads use SQLite read-only mode. No CORS headers or write routes.

| GET route | Response |
|---|---|
| /api/health | Database readiness |
| /api/runs?limit=50&offset=0 | Ordered run IDs and provenance |
| /api/runs/{id} | Summary metrics and units |
| /api/runs/{id}/series?limit=100&offset=0&method=seasonal168 | Prediction evidence page |

For backtests omit method to select the lowest-MAE method; interval studies
have a fixed method and accept no method parameter. Maximum page size is 100.
Errors use JSON; invalid parameters return 400, missing runs return 404,
write requests return 405 and unavailable databases return 503.
