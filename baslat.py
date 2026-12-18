"""PyInstaller giriş noktası."""
import sys

from otel_bulucu.arayuz import calistir

if __name__ == "__main__":
    sys.exit(calistir())
