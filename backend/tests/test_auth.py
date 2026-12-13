from app.services.auth import current_user_id


def test_current_user_uses_shared_local_profile():
    assert current_user_id() == "local"
