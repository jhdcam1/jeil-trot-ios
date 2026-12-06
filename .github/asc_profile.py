# App Store Connect API: 번들 ID kr.jmv.trot 과 배포 프로필 'TrotBangsong AppStore' 를 만들거나 찾아서 설치
import sys, time, os, glob, base64, jwt, requests
kid, iss = sys.argv[1], sys.argv[2]
key = open(glob.glob(os.path.expanduser('~/.appstoreconnect/private_keys/AuthKey_*.p8'))[0]).read()
tok = jwt.encode({'iss': iss, 'iat': int(time.time()), 'exp': int(time.time()) + 1100, 'aud': 'appstoreconnect-v1'}, key, algorithm='ES256', headers={'kid': kid})
H = {'Authorization': 'Bearer ' + tok, 'Content-Type': 'application/json'}
A = 'https://api.appstoreconnect.apple.com/v1'
BID, PNAME, CERT = 'kr.jmv.trot', 'TrotBangsong AppStore', 'L3955NGBXR'
r = requests.get(A + '/bundleIds', headers=H, params={'filter[identifier]': BID}).json()
b = [x for x in r.get('data', []) if x['attributes']['identifier'] == BID]
if b: bid = b[0]['id']
else:
    r = requests.post(A + '/bundleIds', headers=H, json={'data': {'type': 'bundleIds', 'attributes': {'identifier': BID, 'name': 'TrotBangsong', 'platform': 'IOS'}}})
    print('bundle create', r.status_code); bid = r.json()['data']['id']
print('bundle', bid)
r = requests.get(A + '/profiles', headers=H, params={'filter[name]': PNAME}).json()
p = [x for x in r.get('data', []) if x['attributes']['profileState'] == 'ACTIVE']
if p: content = p[0]['attributes']['profileContent']
else:
    for x in r.get('data', []): requests.delete(A + '/profiles/' + x['id'], headers=H)
    r = requests.post(A + '/profiles', headers=H, json={'data': {'type': 'profiles', 'attributes': {'name': PNAME, 'profileType': 'IOS_APP_STORE'},
        'relationships': {'bundleId': {'data': {'type': 'bundleIds', 'id': bid}}, 'certificates': {'data': [{'type': 'certificates', 'id': CERT}]}}}})
    print('profile create', r.status_code, r.text[:300] if r.status_code >= 300 else '')
    content = r.json()['data']['attributes']['profileContent']
d = os.path.expanduser('~/Library/MobileDevice/Provisioning Profiles'); os.makedirs(d, exist_ok=True)
open(os.path.join(d, 'trot.mobileprovision'), 'wb').write(base64.b64decode(content))
print('profile installed')
# 앱 레코드 확인(없으면 App Store Connect 웹에서 먼저 만들어야 업로드 가능)
r = requests.get(A + '/apps', headers=H, params={'filter[bundleId]': BID}).json()
print('app record', [x['id'] for x in r.get('data', [])])
