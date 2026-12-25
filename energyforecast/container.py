"""Dedicated container entry point; the ordinary CLI remains loopback-only."""
from energyforecast.api import serve


def main():
    # Bind within the isolated container namespace, not the host network.
    # Docker must publish the same port on host loopback only.
    serve("/opt/energy-demo/runs.db", 8765, bind="0.0.0.0")


if __name__ == "__main__":
    main()
