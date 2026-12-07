# 심사·상품 상태 보기: python3 asc_status.py KEY_ID ISSUER_ID
import sys, time, os, glob, jwt, requests
kid, iss = sys.argv[1], sys.argv[2]
key = open(glob.glob(os.path.expanduser('~/.appstoreconnect/private_keys/AuthKey_*.p8'))[0]).read()
def tok(): return jwt.encode({'iss': iss, 'iat': int(time.time()), 'exp': int(time.time()) + 1100, 'aud': 'appstoreconnect-v1'}, key, algorithm='ES256', headers={'kid': kid})
def call(path, **kw): return requests.get('https://api.appstoreconnect.apple.com' + path, headers={'Authorization': 'Bearer ' + tok()}, **kw).json()
AID = call('/v1/apps', params={'filter[bundleId]': 'kr.jmv.trot'})['data'][0]['id']
for v in call(f'/v1/apps/{AID}/appStoreVersions')['data']: print('STATUS version', v['attributes']['versionString'], v['attributes']['appStoreState'])
for r in call('/v1/reviewSubmissions', params={'filter[app]': AID})['data'][:3]: print('STATUS review', r['attributes']['state'], r['attributes'].get('submittedDate'))
for p in call(f'/v1/apps/{AID}/inAppPurchasesV2', params={'limit': 20})['data']: print('STATUS iap', p['attributes']['productId'], p['attributes']['state'])
