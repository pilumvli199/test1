import os, requests, json, sys

LOGIN_URL = "https://openapi.angelbroking.com/rest/secure/angelbroking/user/v1/loginByPassword"
LTP_URL = "https://openapi.angelbroking.com/rest/secure/market/v1/getLTP"
CANDLES_URL = "https://openapi.angelbroking.com/rest/secure/market/v1/getCandleData"

API_KEY = os.getenv('ANGEL_API_KEY')
USER = os.getenv('ANGEL_USER')
PASSWORD = os.getenv('ANGEL_PASS')

SYMBOLTOKEN = os.getenv('ANGEL_SYMBOLTOKEN')
SYMBOL_NAME = os.getenv('ANGEL_SYMBOL')

DEFAULT_TOKEN = "99926000"  # fallback NIFTY50

def try_load_instruments(path='instruments.json'):
    if not os.path.exists(path):
        return []
    try:
        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)
            if isinstance(data, dict) and 'data' in data and isinstance(data['data'], list):
                return data['data']
            if isinstance(data, list):
                return data
    except Exception as e:
        print('Failed to load instruments.json:', e)
    return []

def find_token_for_symbol(symbol_upper, instruments):
    candidates = []
    for it in instruments:
        try:
            name_fields = ' '.join(str(it.get(k, '')).upper() for k in ('symbol','tradingsymbol','name'))
            exch = str(it.get('exch_seg') or it.get('segment') or it.get('exchange') or '').upper()
            if symbol_upper in name_fields:
                token = it.get('token') or it.get('instrument_token') or it.get('instrumentToken') or it.get('symboltoken')
                candidates.append((exch, token, name_fields))
        except Exception:
            continue
    for pref in ('MCX','NSE'):
        for c in candidates:
            if c[0].startswith(pref) and c[1]:
                return str(c[1])
    for c in candidates:
        if c[1]:
            return str(c[1])
    return None

def pretty(resp):
    try:
        return json.dumps(resp.json(), indent=2)
    except Exception:
        return resp.text

if not (API_KEY and USER and PASSWORD):
    print('Missing ANGEL_API_KEY / ANGEL_USER / ANGEL_PASS environment variables.')
    sys.exit(1)

if not SYMBOLTOKEN and SYMBOL_NAME:
    print('No ANGEL_SYMBOLTOKEN set — attempting to auto-detect token for symbol:', SYMBOL_NAME)
    instruments = try_load_instruments('instruments.json')
    if instruments:
        token = find_token_for_symbol(SYMBOL_NAME.upper(), instruments)
        if token:
            SYMBOLTOKEN = token
            print('Auto-detected token:', SYMBOLTOKEN)
        else:
            print('Could not find token for', SYMBOL_NAME, 'in instruments.json')
    else:
        print('instruments.json not found or empty; cannot auto-detect token.')

if not SYMBOLTOKEN:
    print('No ANGEL_SYMBOLTOKEN provided; using DEFAULT_TOKEN:', DEFAULT_TOKEN)
    SYMBOLTOKEN = DEFAULT_TOKEN

print('Using symbol token:', SYMBOLTOKEN)
print('== LOGIN ==')
try:
    r = requests.post(LOGIN_URL, json={
        'clientcode': USER,
        'password': PASSWORD,
        'apikey': API_KEY,
        'ip': '0.0.0.0'
    }, timeout=15)
    print('LOGIN status:', r.status_code)
    print(r.text)
except Exception as e:
    print('Login request failed:', e)
    sys.exit(1)

try:
    j = r.json()
except Exception:
    j = {}

token = j.get('data', {}).get('jwtToken') or j.get('data', {}).get('token')
print('Extracted token len:', len(token) if token else None)
if not token:
    print('No session token — exiting.')
    sys.exit(1)

headers = {'Authorization': token, 'x-api-key': API_KEY, 'x-client-code': USER}

print('\n== TRY LTP GET ==')
try:
    g = requests.get(LTP_URL, params={'tokens': SYMBOLTOKEN}, headers=headers, timeout=12)
    print('GET LTP:', g.status_code)
    print(pretty(g))
except Exception as e:
    print('GET LTP error:', e)

print('\n== TRY LTP POST ==')
try:
    p = requests.post(LTP_URL, json={'tokens': SYMBOLTOKEN}, headers=headers, timeout=12)
    print('POST LTP:', p.status_code)
    print(pretty(p))
except Exception as e:
    print('POST LTP error:', e)

print('\n== TRY CANDLES POST ==')
try:
    c = requests.post(CANDLES_URL, json={
        'symboltoken': SYMBOLTOKEN,
        'interval': '5minute',
        'fromtime': '2025-09-17 09:15:00',
        'totime': '2025-09-17 23:30:00'
    }, headers=headers, timeout=20)
    print('CANDLES POST:', c.status_code)
    print(pretty(c)[:4000])
except Exception as e:
    print('CANDLES error:', e)

print('\n--- Diagnostic finished. Review responses above.')
