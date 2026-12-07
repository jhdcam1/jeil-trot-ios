# TestFlight 내부 테스트: '사장님 테스트' 그룹을 만들고 앱스토어 커넥트 사용자 전원 + 최신 빌드를 넣음
# 사용: python3 asc_beta.py KEY_ID ISSUER_ID
import sys, time, os, glob, jwt, requests
kid, iss = sys.argv[1], sys.argv[2]
key = open(glob.glob(os.path.expanduser('~/.appstoreconnect/private_keys/AuthKey_*.p8'))[0]).read()
def tok(): return jwt.encode({'iss': iss, 'iat': int(time.time()), 'exp': int(time.time()) + 1100, 'aud': 'appstoreconnect-v1'}, key, algorithm='ES256', headers={'kid': kid})
A = 'https://api.appstoreconnect.apple.com'
def call(m, path, **kw):
    r = requests.request(m, A + path, headers={'Authorization': 'Bearer ' + tok(), 'Content-Type': 'application/json'}, **kw)
    if r.status_code >= 300: print('!!', m, path, r.status_code, r.text[:400])
    return r.json() if r.text else {}
AID = call('GET', '/v1/apps', params={'filter[bundleId]': 'kr.jmv.trot'})['data'][0]['id']
groups = call('GET', f'/v1/apps/{AID}/betaGroups').get('data', [])
print('groups', [(g['attributes']['name'], g['attributes'].get('isInternalGroup')) for g in groups])
g = next((x for x in groups if x['attributes'].get('isInternalGroup')), None)
if not g:
    g = call('POST', '/v1/betaGroups', json={'data': {'type': 'betaGroups', 'attributes': {'name': '사장님 테스트', 'isInternalGroup': True, 'hasAccessToAllBuilds': True},
        'relationships': {'app': {'data': {'type': 'apps', 'id': AID}}}}}).get('data')
GID = g['id']; print('group', GID, g['attributes'].get('name'))
users = call('GET', '/v1/users', params={'limit': 50}).get('data', [])
for u in users:
    em = u['attributes'].get('username'); print('user', em, u['attributes'].get('roles'))
    t = call('GET', '/v1/betaTesters', params={'filter[email]': em, 'filter[apps]': AID}).get('data', [])
    if t: call('POST', f'/v1/betaGroups/{GID}/relationships/betaTesters', json={'data': [{'type': 'betaTesters', 'id': t[0]['id']}]})
    else: call('POST', '/v1/betaTesters', json={'data': {'type': 'betaTesters', 'attributes': {'email': em, 'firstName': u['attributes'].get('firstName', ''), 'lastName': u['attributes'].get('lastName', '')},
        'relationships': {'betaGroups': {'data': [{'type': 'betaGroups', 'id': GID}]}}}})
b = call('GET', '/v1/builds', params={'filter[app]': AID, 'sort': '-uploadedDate', 'limit': 1, 'include': 'preReleaseVersion'})
bd = b['data'][0]; print('build', bd['attributes']['version'], bd['attributes']['processingState'], [x['attributes'].get('version') for x in b.get('included', [])])
call('POST', f'/v1/betaGroups/{GID}/relationships/builds', json={'data': [{'type': 'builds', 'id': bd['id']}]})
for t in call('GET', f'/v1/betaGroups/{GID}/betaTesters').get('data', []): print('tester', t['attributes'].get('email'), t['attributes'].get('state'))
print('done')
