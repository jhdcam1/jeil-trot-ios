# 앱스토어 등록정보 넣기: 카테고리·이름·부제·개인정보 URL·연령등급·설명·키워드·스크린샷·심사 메모·빌드 연결
# 사용: python3 asc_store.py KEY_ID ISSUER_ID [submit]
import sys, time, os, glob, json, hashlib, jwt, requests
kid, iss = sys.argv[1], sys.argv[2]
SUBMIT = len(sys.argv) > 3 and sys.argv[3] == 'submit'
key = open(glob.glob(os.path.expanduser('~/.appstoreconnect/private_keys/AuthKey_*.p8'))[0]).read()
def tok():
    return jwt.encode({'iss': iss, 'iat': int(time.time()), 'exp': int(time.time()) + 1100, 'aud': 'appstoreconnect-v1'}, key, algorithm='ES256', headers={'kid': kid})
A = 'https://api.appstoreconnect.apple.com'
def call(m, path, **kw):
    h = {'Authorization': 'Bearer ' + tok(), 'Content-Type': 'application/json'}
    r = requests.request(m, A + path, headers=h, **kw)
    if r.status_code >= 300: print('!!', m, path, r.status_code, r.text[:600])
    return r.json() if r.text else {}
M = json.load(open('store/meta.json', encoding='utf-8'))
app = call('GET', '/v1/apps', params={'filter[bundleId]': 'kr.jmv.trot'})['data'][0]; AID = app['id']; print('app', AID)

# 심사 대기 중인 이전 제출은 취소(새 버전으로 다시 내기)
if SUBMIT:
    for rs in call('GET', '/v1/reviewSubmissions', params={'filter[app]': AID, 'filter[platform]': 'IOS'}).get('data', []):
        if rs['attributes']['state'] in ('WAITING_FOR_REVIEW', 'READY_FOR_REVIEW'):
            print('cancel review', rs['id'], rs['attributes']['state'])
            call('PATCH', f"/v1/reviewSubmissions/{rs['id']}", json={'data': {'type': 'reviewSubmissions', 'id': rs['id'], 'attributes': {'canceled': True}}})
EDIT = ('PREPARE_FOR_SUBMISSION', 'DEVELOPER_REJECTED', 'REJECTED', 'METADATA_REJECTED')
DONE = ('READY_FOR_SALE', 'REPLACED_WITH_NEW_VERSION', 'REMOVED_FROM_SALE', 'DEVELOPER_REMOVED_FROM_SALE', 'READY_FOR_DISTRIBUTION')
for i in range(30):
    st = [v['attributes']['appStoreState'] for v in call('GET', f'/v1/apps/{AID}/appStoreVersions', params={'filter[platform]': 'IOS'})['data']]
    print('version states', st)
    if any(x in EDIT for x in st): break
    if all(x in DONE for x in st):
        # 이전 버전이 이미 출시됨 → 새 버전 만들기
        r = call('POST', '/v1/appStoreVersions', json={'data': {'type': 'appStoreVersions', 'attributes': {'platform': 'IOS', 'versionString': M.get('version', '1.1.0')},
            'relationships': {'app': {'data': {'type': 'apps', 'id': AID}}}}})
        print('new version', r.get('data', {}).get('id')); time.sleep(5); continue
    time.sleep(20)

# 앱 정보: 카테고리·이름·부제·개인정보
infos = call('GET', f'/v1/apps/{AID}/appInfos')['data']
info = ([x for x in infos if x['attributes'].get('appStoreState') not in ('READY_FOR_SALE',) and x['attributes'].get('state') not in ('READY_FOR_DISTRIBUTION',)] or infos)[0]
call('PATCH', f"/v1/appInfos/{info['id']}", json={'data': {'type': 'appInfos', 'id': info['id'], 'relationships': {
    'primaryCategory': {'data': {'type': 'appCategories', 'id': 'MUSIC'}},
    'secondaryCategory': {'data': {'type': 'appCategories', 'id': 'ENTERTAINMENT'}}}}})
for loc in call('GET', f"/v1/appInfos/{info['id']}/appInfoLocalizations")['data']:
    call('PATCH', f"/v1/appInfoLocalizations/{loc['id']}", json={'data': {'type': 'appInfoLocalizations', 'id': loc['id'], 'attributes': {
        'name': M['name'], 'subtitle': M['subtitle'], 'privacyPolicyUrl': M['privacyUrl']}}})
# 연령등급(모두 없음)
ar = call('GET', f"/v1/appInfos/{info['id']}/ageRatingDeclaration")['data']
attrs = {}
for k, v in ar['attributes'].items():
    if isinstance(v, bool) or v is None and k.startswith(('is', 'contains', 'advertising', 'ageAssurance', 'gambling', 'healthOrWellness', 'lootBox', 'messaging', 'parental', 'unrestricted', 'userGenerated')):
        attrs[k] = False
    elif isinstance(v, str) or v is None:
        if k not in ('kidsAgeBand', 'koreaAgeRatingOverride', 'ageRatingOverride', 'ageRatingOverrideV2'):
            attrs[k] = 'NONE'
attrs['advertising'] = True if 'advertising' in ar['attributes'] else attrs.get('advertising')
attrs = {k: v for k, v in attrs.items() if v is not None}
call('PATCH', f"/v1/ageRatingDeclarations/{ar['id']}", json={'data': {'type': 'ageRatingDeclarations', 'id': ar['id'], 'attributes': attrs}})
print('age rating set', len(attrs))

# 버전
vers = call('GET', f'/v1/apps/{AID}/appStoreVersions', params={'filter[platform]': 'IOS'})['data']
ver = [v for v in vers if v['attributes']['appStoreState'] in ('PREPARE_FOR_SUBMISSION', 'DEVELOPER_REJECTED', 'REJECTED', 'METADATA_REJECTED')][0]; VID = ver['id']
call('PATCH', f'/v1/appStoreVersions/{VID}', json={'data': {'type': 'appStoreVersions', 'id': VID, 'attributes': {'versionString': M.get('version', '1.1.0'), 'copyright': M['copyright'], 'releaseType': 'AFTER_APPROVAL'}}})
vl = call('GET', f'/v1/appStoreVersions/{VID}/appStoreVersionLocalizations')['data']
for l in vl:
    call('PATCH', f"/v1/appStoreVersionLocalizations/{l['id']}", json={'data': {'type': 'appStoreVersionLocalizations', 'id': l['id'], 'attributes': {
        'description': M['description'], 'keywords': M['keywords'], 'promotionalText': M['promotionalText'],
        'supportUrl': M['supportUrl'], 'marketingUrl': M['marketingUrl'], **({'whatsNew': M['whatsNew']} if M.get('whatsNew') and vers and len(vers) > 1 else {})}}})
    LID = l['id']
print('version', VID, 'loc', LID)

# 스크린샷 (6.7/6.9인치)
sets = call('GET', f'/v1/appStoreVersionLocalizations/{LID}/appScreenshotSets')['data']
ss = [s for s in sets if s['attributes']['screenshotDisplayType'] == 'APP_IPHONE_67']
if ss:
    SID = ss[0]['id']
    for old in call('GET', f'/v1/appScreenshotSets/{SID}/appScreenshots')['data']: call('DELETE', f"/v1/appScreenshots/{old['id']}")
else:
    SID = call('POST', '/v1/appScreenshotSets', json={'data': {'type': 'appScreenshotSets', 'attributes': {'screenshotDisplayType': 'APP_IPHONE_67'},
        'relationships': {'appStoreVersionLocalization': {'data': {'type': 'appStoreVersionLocalizations', 'id': LID}}}}})['data']['id']
for f in sorted(glob.glob('store/shots/*.jpg')):
    b = open(f, 'rb').read()
    r = call('POST', '/v1/appScreenshots', json={'data': {'type': 'appScreenshots', 'attributes': {'fileName': os.path.basename(f), 'fileSize': len(b)},
        'relationships': {'appScreenshotSet': {'data': {'type': 'appScreenshotSets', 'id': SID}}}}})['data']
    for op in r['attributes']['uploadOperations']:
        requests.request(op['method'], op['url'], headers={h['name']: h['value'] for h in op['requestHeaders']}, data=b[op['offset']:op['offset'] + op['length']])
    call('PATCH', f"/v1/appScreenshots/{r['id']}", json={'data': {'type': 'appScreenshots', 'id': r['id'], 'attributes': {'uploaded': True, 'sourceFileChecksum': hashlib.md5(b).hexdigest()}}})
    print('shot', os.path.basename(f))

# 심사 정보
R = M['review']; rd = call('GET', f'/v1/appStoreVersions/{VID}/appStoreReviewDetail').get('data')
ra = {'contactFirstName': R['firstName'], 'contactLastName': R['lastName'], 'contactEmail': R['email'], 'contactPhone': R['phone'], 'demoAccountRequired': False, 'notes': R['notes']}
if rd: call('PATCH', f"/v1/appStoreReviewDetails/{rd['id']}", json={'data': {'type': 'appStoreReviewDetails', 'id': rd['id'], 'attributes': ra}})
else: call('POST', '/v1/appStoreReviewDetails', json={'data': {'type': 'appStoreReviewDetails', 'attributes': ra, 'relationships': {'appStoreVersion': {'data': {'type': 'appStoreVersions', 'id': VID}}}}})


# 인앱 상품(소모성 크레딧): 만들기·한국어 이름·가격·판매 국가·심사 스크린샷
IAPS = []
def upload(path, attrs_path, rel):
    b = open(path, 'rb').read()
    r = call('POST', attrs_path, json={'data': {'type': attrs_path.split('/')[-1], 'attributes': {'fileName': os.path.basename(path), 'fileSize': len(b)}, 'relationships': rel}})
    if 'data' not in r: return
    r = r['data']
    for op in r['attributes']['uploadOperations']:
        requests.request(op['method'], op['url'], headers={h['name']: h['value'] for h in op['requestHeaders']}, data=b[op['offset']:op['offset'] + op['length']])
    call('PATCH', f"{attrs_path}/{r['id']}", json={'data': {'type': attrs_path.split('/')[-1], 'id': r['id'], 'attributes': {'uploaded': True, 'sourceFileChecksum': hashlib.md5(b).hexdigest()}}})
if M.get('iap'):
    have = {x['attributes']['productId']: x for x in call('GET', f'/v1/apps/{AID}/inAppPurchasesV2', params={'limit': 200}).get('data', [])}
    terr = [{'type': 'territories', 'id': t['id']} for t in call('GET', '/v1/territories', params={'limit': 200})['data']]
    for it in M['iap']:
        x = have.get(it['id'])
        if not x:
            x = call('POST', '/v2/inAppPurchases', json={'data': {'type': 'inAppPurchases', 'attributes': {'name': it['name'], 'productId': it['id'], 'inAppPurchaseType': 'CONSUMABLE', 'reviewNote': 'Consumable credits for the 24시 트롯방송 app (hearts, story priority, song making). Buy on the 내 정보 tab.', 'familySharable': False},
                'relationships': {'app': {'data': {'type': 'apps', 'id': AID}}}}}).get('data')
            if not x: continue
        IID = x['id']; IAPS.append(IID); print('iap', it['id'], IID, x['attributes'].get('state'))
        locs = call('GET', f'/v2/inAppPurchases/{IID}/inAppPurchaseLocalizations').get('data', [])
        if not any(l['attributes']['locale'] == 'ko' for l in locs):
            call('POST', '/v1/inAppPurchaseLocalizations', json={'data': {'type': 'inAppPurchaseLocalizations', 'attributes': {'locale': 'ko', 'name': it['name'], 'description': it['desc']},
                'relationships': {'inAppPurchaseV2': {'data': {'type': 'inAppPurchases', 'id': IID}}}}})
        pts = []; nxt = f'/v2/inAppPurchases/{IID}/pricePoints'; params = {'filter[territory]': 'KOR', 'limit': 8000}
        pts = call('GET', nxt, params=params).get('data', [])
        cand = sorted(pts, key=lambda p: abs(float(p['attributes']['customerPrice']) - it['krw']))
        if cand:
            pp = cand[0]; print('  price KRW', pp['attributes']['customerPrice'], 'wanted', it['krw'])
            call('POST', '/v1/inAppPurchasePriceSchedules', json={'data': {'type': 'inAppPurchasePriceSchedules', 'relationships': {
                'inAppPurchase': {'data': {'type': 'inAppPurchases', 'id': IID}}, 'baseTerritory': {'data': {'type': 'territories', 'id': 'KOR'}},
                'manualPrices': {'data': [{'type': 'inAppPurchasePrices', 'id': '${p0}'}]}}},
                'included': [{'type': 'inAppPurchasePrices', 'id': '${p0}', 'attributes': {'startDate': None}, 'relationships': {'inAppPurchasePricePoint': {'data': {'type': 'inAppPurchasePricePoints', 'id': pp['id']}}}}]})
        av = call('GET', f'/v2/inAppPurchases/{IID}/inAppPurchaseAvailability')
        if not av.get('data'):
            call('POST', '/v1/inAppPurchaseAvailabilities', json={'data': {'type': 'inAppPurchaseAvailabilities', 'attributes': {'availableInNewTerritories': True},
                'relationships': {'inAppPurchase': {'data': {'type': 'inAppPurchases', 'id': IID}}, 'availableTerritories': {'data': terr}}}})
        sc = call('GET', f'/v2/inAppPurchases/{IID}/appStoreReviewScreenshot')
        if not sc.get('data') and os.path.exists('store/iap-review.jpg'):
            upload('store/iap-review.jpg', '/v1/inAppPurchaseAppStoreReviewScreenshots', {'inAppPurchaseV2': {'data': {'type': 'inAppPurchases', 'id': IID}}})
        print('  state', call('GET', f'/v2/inAppPurchases/{IID}').get('data', {}).get('attributes', {}).get('state'))

# 빌드 연결 (가장 최근, 처리 완료된 것)
for i in range(30):
    bl = call('GET', '/v1/builds', params={'filter[app]': AID, 'filter[preReleaseVersion.version]': M.get('version', '1.1.0'), 'sort': '-uploadedDate', 'limit': 5})['data']
    ok = [b for b in bl if b['attributes']['processingState'] == 'VALID']
    if ok: break
    print('waiting build processing', [b['attributes']['processingState'] for b in bl]); time.sleep(60)
if ok:
    B = ok[0]; print('build', B['attributes']['version'])
    if B['attributes'].get('usesNonExemptEncryption') is None:
        call('PATCH', f"/v1/builds/{B['id']}", json={'data': {'type': 'builds', 'id': B['id'], 'attributes': {'usesNonExemptEncryption': False}}})
    call('PATCH', f'/v1/appStoreVersions/{VID}/relationships/build', json={'data': {'type': 'builds', 'id': B['id']}})

if SUBMIT:
    for IID in IAPS:
        st = call('GET', f'/v2/inAppPurchases/{IID}').get('data', {}).get('attributes', {}).get('state')
        if st == 'READY_TO_SUBMIT':
            r = call('POST', '/v1/inAppPurchaseSubmissions', json={'data': {'type': 'inAppPurchaseSubmissions', 'relationships': {'inAppPurchaseV2': {'data': {'type': 'inAppPurchases', 'id': IID}}}}})
            print('iap submit', IID, 'ok' if 'data' in r else 'fail')
    sub = call('POST', '/v1/reviewSubmissions', json={'data': {'type': 'reviewSubmissions', 'attributes': {'platform': 'IOS'},
        'relationships': {'app': {'data': {'type': 'apps', 'id': AID}}}}})
    if 'data' in sub:
        S = sub['data']['id']
        call('POST', '/v1/reviewSubmissionItems', json={'data': {'type': 'reviewSubmissionItems', 'relationships': {
            'reviewSubmission': {'data': {'type': 'reviewSubmissions', 'id': S}}, 'appStoreVersion': {'data': {'type': 'appStoreVersions', 'id': VID}}}}})
        r = call('PATCH', f'/v1/reviewSubmissions/{S}', json={'data': {'type': 'reviewSubmissions', 'id': S, 'attributes': {'submitted': True}}})
        print('SUBMITTED', r.get('data', {}).get('attributes', {}).get('state'))
print('done')
