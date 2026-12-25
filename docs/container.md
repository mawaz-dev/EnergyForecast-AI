# Isolated local container

The image packages Python 3.12 and an immutable seed-2026 synthetic demo
database. No data volume or external service is required. The process runs
as UID/GID 10001 with an HTTP health check. Run locally with Docker:

```sh
docker build -t energyforecast:local .
docker run --rm --name energyforecast --read-only --cap-drop ALL \
  --security-opt no-new-privileges \
  -p 127.0.0.1:8765:8765 energyforecast:local
```

Open http://127.0.0.1:8765/ and select either experiment. In another
terminal, run `python scripts/smoke_container.py` to check the dashboard,
health, API evidence, and read-only behavior. Stop with Ctrl+C or
`docker stop energyforecast`. A rebuild recreates the synthetic database.

The ordinary CLI binds host loopback; the separate container launcher binds
all interfaces **inside the container only**. Always publish the identical
host port on 127.0.0.1 as above. Do not use host networking, publish on
0.0.0.0, or expose the research API to the Internet. The Host allowlist is
not authentication; the container is a local research demo, not production
infrastructure. It does not operate a real meter or control a grid.
