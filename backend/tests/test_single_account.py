async def test_registration_is_disabled_after_first_account(client, auth):
    status = await client.get("/api/auth/setup-status")
    assert status.json() == {"account_exists": True}
    second = await client.post("/api/auth/register", json={"email": "second@example.com", "password": "password123", "full_name": "Second User"})
    assert second.status_code == 409
