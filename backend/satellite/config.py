import os
from pathlib import Path
from dotenv import load_dotenv
from sentinelhub import SHConfig
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / '.env')
DATA_DIR = BASE_DIR / 'data' / 'satellite'
DATA_DIR.mkdir(parents=True, exist_ok=True)
def get_config():
    c = SHConfig()
    c.sh_client_id = os.getenv('CDSE_CLIENT_ID', '')
    c.sh_client_secret = os.getenv('CDSE_CLIENT_SECRET', '')
    if not c.sh_client_id or not c.sh_client_secret:
        raise ValueError('Missing Copernicus credentials in .env')
    c.sh_base_url = 'https://sh.dataspace.copernicus.eu'
    c.sh_token_url = 'https://identity.dataspace.copernicus.eu/auth/realms/CDSE/protocol/openid-connect/token'
    return c
