"""Single-worker OAuth grants for the opt-in OMNI MCP pilot."""
import re
import secrets
import time
from threading import RLock

from fastapi import HTTPException
from mcp.server.auth.provider import (AccessToken, AuthorizationCode, AuthorizeError,
                                      TokenError, construct_redirect_uri)
from mcp.shared.auth import OAuthClientInformationFull, OAuthToken

from . import auth

SCOPES = {
    'personas': 'Read persona profiles and generate task suggestions',
    'plans': 'Save browser plans for the configured staging site',
    'runs': 'Request evaluations and monitor or stop runs started through this connection',
    'reports': 'Read workspace report summaries and simulated feedback',
}


class Provider:
    def __init__(self, base, callback, *, client_id='omni-local', client_name='OMNI local MCP client'):
        self.base, self.resource = base, base + '/mcp'
        self.client = OAuthClientInformationFull(client_id=client_id, client_name=client_name,
            redirect_uris=[callback], token_endpoint_auth_method='none', grant_types=['authorization_code'],
            scope=' '.join(SCOPES))
        self.pending, self.codes, self.grants = {}, {}, {}
        self.lock = RLock()

    def prune(self):
        now = time.time()
        with auth.lock:
            for store in (self.pending, self.codes, self.grants):
                for key, row in list(store.items()):
                    session = auth.sessions.get(row.get('session'))
                    if row['expires'] <= now or ('session' in row and
                            (not session or session[1] <= time.monotonic())):
                        del store[key]

    async def get_client(self, client_id):
        return self.client if client_id == self.client.client_id else None

    async def authorize(self, client, params):
        if (client.client_id != self.client.client_id or params.resource != self.resource or not params.redirect_uri_provided_explicitly
                or str(params.redirect_uri) != str(self.client.redirect_uris[0])
                or not re.fullmatch('[A-Za-z0-9_-]{43}', params.code_challenge)):
            raise AuthorizeError('invalid_request')
        if not params.scopes or set(params.scopes) - SCOPES.keys():
            raise AuthorizeError('invalid_scope')
        with self.lock:
            self.prune()
            if len(self.pending) >= 128:
                raise AuthorizeError('access_denied')
            key = secrets.token_urlsafe()
            self.pending[key] = dict(params=params, expires=time.time()+300)
            return self.base + '/#connections/' + key

    def consent(self, key, session, allowed):
        with self.lock:
            self.prune()
            row = self.pending.pop(key, None)
            if not row:
                raise HTTPException(410, 'Connection request expired.')
            p = row['params']
            args = dict(state=p.state)
            if allowed:
                code = secrets.token_urlsafe()
                expires = time.time()+60
                self.codes[code] = dict(session=session, expires=expires, code=AuthorizationCode(
                    code=code, client_id=self.client.client_id, scopes=p.scopes, expires_at=expires,
                    code_challenge=p.code_challenge, redirect_uri=p.redirect_uri,
                    redirect_uri_provided_explicitly=True, resource=self.resource))
                args['code'] = code
            else:
                args['error'] = 'access_denied'
            return construct_redirect_uri(str(p.redirect_uri), **args)

    async def load_authorization_code(self, client, authorization_code):
        with self.lock:
            self.prune()
            if client.client_id != self.client.client_id:
                return None
            return self.codes.get(authorization_code, {}).get('code')

    async def exchange_authorization_code(self, client, authorization_code):
        with self.lock:
            self.prune()
            row = self.codes.get(authorization_code.code, None)
            if not row or row['code'] != authorization_code or client.client_id != self.client.client_id:
                raise TokenError('invalid_grant')
            del self.codes[authorization_code.code]
            token = secrets.token_urlsafe()
            expires = int(time.time())+1800
            access = AccessToken(token=token, client_id=client.client_id, scopes=authorization_code.scopes,
                                 resource=self.resource, expires_at=expires)
            self.grants[token] = dict(session=row['session'], expires=expires, access=access,
                                      id=secrets.token_urlsafe(), requests={})
            return OAuthToken(access_token=token, token_type='Bearer', expires_in=1800, scope=' '.join(access.scopes))

    async def load_access_token(self, token):
        with self.lock:
            self.prune()
            return self.grants.get(token, {}).get('access')

    async def load_refresh_token(self, client, refresh_token):
        return None

    async def revoke_token(self, token):
        with self.lock:
            self.grants.pop(token.token, None)
