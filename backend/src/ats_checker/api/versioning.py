from __future__ import annotations

API_VERSION = "1.0.0"
API_VERSIONS_SUPPORTED = ["1.0.0"]


def get_api_info() -> dict[str, object]:
    return {
        "version": API_VERSION,
        "supported_versions": API_VERSIONS_SUPPORTED,
        "deprecation_notices": [],
    }
