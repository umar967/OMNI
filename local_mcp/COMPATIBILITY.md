# 17C.5 client validation

Hosted release remains blocked. Run `.venv/Scripts/python.exe local_mcp/readiness.py` for isolated grant tests and `.venv/Scripts/python.exe local_mcp/oauth_check.py` for the loopback SDK and browser flow. The three synthetic identities run the same server contract independently. They do not emulate vendor software.

| Client | Local grant checks | Real client | Next evidence required |
|---|---|---|---|
| [ChatGPT](https://platform.openai.com/docs/guides/developer-mode) | Pass | Pending | Record workspace permissions, exact callback and tool approval behavior |
| [Claude](https://support.claude.com/en/articles/11175166-getting-started-with-custom-connectors-using-remote-mcp) | Pass | Pending | Record connector registration method, consent and reconnect behavior |
| [Gemini CLI](https://geminicli.com/docs/tools/mcp-server/) | Pass | Pending | Record CLI version, transport and callback behavior separately from Gemini web |

## Release gates

1. Use a separately authorized HTTPS host with isolated test data. Keep the production pilot switch off. Review proxy host and origin checks, request limits and rate limits. Each provider instance accepts one preconfigured registration. Dynamic registration and multi-worker state are unsupported.
2. For each client confirm its actual registration method works, exact callback, resource, S256, minimal scopes and explicit approval. Reject mismatches. Never commit secrets or tokens.
3. Run a scripted objective twice without a separate AI key. Record tool discovery, observation size, turn count, latency, stop, timeout, feedback, dashboard ownership and outcome. Record client version, date and any usage or tool limits.
4. Confirm replay, wrong workspace and revoked sessions fail. Restart the worker and confirm reauthorization is required. Keep unsupported clients pending or blocked until documented live results exist.
