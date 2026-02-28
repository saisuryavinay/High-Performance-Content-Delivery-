import requests


class CdnInvalidationClient:
    def __init__(self, provider: str, api_base_url: str, api_token: str):
        self.provider = provider.lower()
        self.api_base_url = api_base_url.rstrip('/')
        self.api_token = api_token

    def purge_url(self, url: str) -> None:
        if self.provider in {'', 'none'}:
            return

        if self.provider == 'cloudflare':
            endpoint = f'{self.api_base_url}/purge_cache'
            response = requests.post(
                endpoint,
                headers={
                    'Authorization': f'Bearer {self.api_token}',
                    'Content-Type': 'application/json',
                },
                json={'files': [url]},
                timeout=10,
            )
            response.raise_for_status()
            return

        if self.provider == 'fastly':
            endpoint = f'{self.api_base_url}/purge/{url}'
            response = requests.post(endpoint, headers={'Fastly-Key': self.api_token}, timeout=10)
            response.raise_for_status()
            return

        raise ValueError(f'Unsupported CDN provider: {self.provider}')
