from test_auth import api, db


def test_every_route_is_documented(api):
    schema = api.get("/openapi.json").json()
    for path, methods in schema["paths"].items():
        for method, operation in methods.items():
            name = method.upper() + " " + path
            assert operation.get("description"), name
            # los errores salen como 400 y con nuestro formato
            assert "422" not in operation["responses"], name
            assert "4XX" in operation["responses"], name
