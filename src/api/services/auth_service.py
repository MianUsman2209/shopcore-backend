from authlib.integrations.starlette_client import OAuth
from fastapi import Request
from src.api.utils.config import settings

oauth = OAuth()

oauth.register(
    name='google',
    client_id=settings.GOOGLE_CLIENT_ID,
    client_secret=settings.GOOGLE_CLIENT_SECRET,
    server_metadata_url='https://accounts.google.com/.well-known/openid-configuration',
    client_kwargs={
        'scope': 'openid email profile'
    }
)

oauth.register(
    name='github',
    client_id=settings.GITHUB_CLIENT_ID,
    client_secret=settings.GITHUB_CLIENT_SECRET,
    access_token_url='https://github.com/login/oauth/access_token',
    access_token_params=None,
    authorize_url='https://github.com/login/oauth/authorize',
    authorize_params=None,
    api_base_url='https://api.github.com/',
    client_kwargs={'scope': 'user:email'},
)

class AuthService:
    @staticmethod
    async def login_google(request: Request, redirect_uri: str):
        return await oauth.google.authorize_redirect(request, redirect_uri)

    @staticmethod
    async def callback_google(request: Request):
        token = await oauth.google.authorize_access_token(request)
        user_info = token.get('userinfo')
        return user_info

    @staticmethod
    async def login_github(request: Request, redirect_uri: str):
        return await oauth.github.authorize_redirect(request, redirect_uri)

    @staticmethod
    async def callback_github(request: Request):
        token = await oauth.github.authorize_access_token(request)
        resp = await oauth.github.get('user', token=token)
        user_info = resp.json()
        
        if not user_info.get('email'):
            emails_resp = await oauth.github.get('user/emails', token=token)
            emails = emails_resp.json()
            primary_email = next((e['email'] for e in emails if e['primary'] and e['verified']), None)
            user_info['email'] = primary_email
            
        return user_info
