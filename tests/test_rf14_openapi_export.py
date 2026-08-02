from tools.rf14_export_openapi import build_schema


def test_rf14_openapi_export_matches_production_route_shape():
    schema = build_schema()
    paths = schema["paths"]
    assert "/v1/ask" in paths
    assert "/health/ready" in paths
    assert "/api/chat" not in paths
    assert schema["servers"][0]["url"] == "http://127.0.0.1:8000"
    assert schema["x-rf14-authorized-target-only"] is True
