"""Exercise synthetic registrations offline. No hosted client is contacted."""
import asyncio
import sys
import time
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from Backend.app.mcp_oauth import Provider, auth, AuthorizeError, TokenError


async def check(name):
    base = "https://omni.invalid"
    callback = f"https://{name}.invalid/callback"
    provider = Provider(base, callback, client_id=name, client_name=name)
    client = await provider.get_client(name)
    foreign = client.model_copy(update={"client_id": "foreign"})
    args = dict(resource=provider.resource, redirect_uri_provided_explicitly=True,
                redirect_uri=client.redirect_uris[0], state="test", scopes=["runs"],
                code_challenge="a"*43)
    for who, changes in [(foreign, {}), (client, dict(resource=base)),
                         (client, dict(redirect_uri=callback+"/other")),
                         (client, dict(scopes=["admin"])), (client, dict(code_challenge=""))]:
        try:
            await provider.authorize(who, SimpleNamespace(**(args | changes)))
        except AuthorizeError:
            continue
        raise AssertionError("invalid request accepted")
    auth.sessions[name] = (None, time.monotonic()+60)
    try:
        url = await provider.authorize(client, SimpleNamespace(**args))
        redirect = provider.consent(url.split("/")[-1], name, True)
        code = parse_qs(urlsplit(redirect).query)["code"][0]
        assert await provider.load_authorization_code(foreign, code) is None
        grant = await provider.load_authorization_code(client, code)
        for who, item in [(foreign, grant), (client, grant.model_copy(update={"scopes":["reports"]}))]:
            try:
                await provider.exchange_authorization_code(who, item)
            except TokenError:
                continue
            raise AssertionError("grant substitution accepted")
        reply = await provider.exchange_authorization_code(client, grant)
        assert await provider.load_authorization_code(client, code) is None
        access = await provider.load_access_token(reply.access_token)
        assert access.resource == provider.resource and access.scopes == ["runs"]
        assert await Provider(base, callback, client_id=name).load_access_token(access.token) is None
        await provider.revoke_token(access)
        assert await provider.load_access_token(access.token) is None
        print(name, "synthetic grant passed - real client pending")
    finally:
        del auth.sessions[name]


if __name__ == "__main__":
    for profile in ("chatgpt", "claude", "gemini-cli"):
        asyncio.run(check(profile))
