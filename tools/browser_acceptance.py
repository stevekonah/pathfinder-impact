"""Synthetic local Chromium acceptance, requires playwright and Chromium."""
import os, subprocess, sys, tempfile, time, urllib.request, json
from playwright.sync_api import sync_playwright
with tempfile.TemporaryDirectory() as d:
    env=dict(os.environ,IMPACT_V5_DB=d+'/test.sqlite3',IMPACT_V5_BOOTSTRAP_KEY='browser-test-secret')
    p=subprocess.Popen([sys.executable,'-m','uvicorn','main:app','--port','18763'],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        url='http://127.0.0.1:18763'
        for _ in range(100):
            try: urllib.request.urlopen(url+'/health'); break
            except Exception: time.sleep(.1)
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH','/usr/bin/chromium'),args=['--no-sandbox'])
            page=browser.new_page(viewport={'width':1280,'height':900}); errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
            page.goto(url+'/v5'); api=page.request
            def post(path,data,headers={}):
                r=api.post(url+'/api/v5/'+path,data=data,headers=headers);assert r.ok,r.text();return r.json()
            post('bootstrap',dict(bootstrap_key='browser-test-secret',organisation_name='Browser test',slug='browser-test',currency='USD',admin_email='admin@example.org',admin_password='browser-test-password'))
            h={'Authorization':'Bearer '+post('auth/login',dict(organisation_slug='browser-test',email='admin@example.org',password='browser-test-password'))['access_token']}
            unit=post('units',dict(name='Kenya',unit_type='country'),h)['id'];uid=post('users',dict(email='manager@example.org',password='browser-test-password',role='country_manager'),h)['id']
            assert api.put(url+'/api/v5/users/'+uid+'/scopes',data={'unit_ids':[unit]},headers=h).ok
            for id,v in [('loginSlug','browser-test'),('loginEmail','manager@example.org'),('loginPassword','browser-test-password')]:page.locator('#'+id).fill(v)
            page.get_by_role('button',name='Sign in',exact=True).click();page.locator('#scopeUnits table').wait_for();page.get_by_role('button',name='Model and submit').click()
            for id,v in [('scopeName','Browser scenario'),('scopeCountry','Kenya'),('scopeEndYear','2027'),('scopeRate','0.44')]:page.locator('#'+id).fill(v)
            for name,v in [('method_name','Pills'),('services','1300,2600'),('units_per_year','13'),('effectiveness','.91')]:page.locator('[name='+name+']').fill(v)
            page.get_by_role('button',name='Calculate and save draft').click();page.locator('#scopeAnnualResults table').wait_for();assert '2027' in page.locator('#scopeAnnualResults').inner_text();page.get_by_role('button',name='Overview',exact=True).click();page.get_by_role('button',name='submit',exact=True).click();page.get_by_text('submitted',exact=True).wait_for()
            page.set_viewport_size({'width':390,'height':844});assert page.evaluate('document.documentElement.scrollWidth <= innerWidth');assert not errors,errors
            print('PASS: Chromium login, scoped multi-year calculation, submission, mobile overview width, no uncaught JS errors');browser.close()
    finally:p.terminate();p.wait()
