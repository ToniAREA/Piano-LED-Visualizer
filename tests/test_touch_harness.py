from touch_harness import make_client


def test_client_serves_profiles(tmp_path):
    client, _ = make_client(str(tmp_path))
    resp = client.get("/api/get_profiles")
    assert resp.status_code == 200
    assert resp.get_json() == {"profiles": []}
