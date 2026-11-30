"""Local browser acceptance checks and actual screenshots. Requires Playwright.
Read-only, no accounts, incidents or messages are created. Run after starting both servers.
"""
from pathlib import Path
import argparse,json
from playwright.sync_api import sync_playwright
p=argparse.ArgumentParser();p.add_argument('--base',default='http://127.0.0.1:5173');p.add_argument('--output',type=Path,default=Path('verification_output/browser'));p.add_argument('--executable');a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
checks=[]; errors=[]; external=[]
with sync_playwright() as pw:
    try:
        b=pw.chromium.launch(headless=True,**({'executable_path':a.executable} if a.executable else {}))
        page=b.new_page(viewport={'width':1440,'height':1000});page.set_default_timeout(25000)
        page.goto(a.base,wait_until='domcontentloaded',timeout=20000)
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.on('requestfailed',lambda r: external.append({'url':r.url.split('?')[0],'failure':r.failure}) if not r.url.startswith(a.base) else None)
        def check(name,fn):
            try:fn();checks.append({'check':name,'status':'PASS'})
            except Exception as e:checks.append({'check':name,'status':'FAIL','detail':str(e)[:500]})
        def visit(route,name):
            r=page.goto(a.base+route,wait_until='domcontentloaded');assert r and r.ok
            page.locator('main').wait_for();page.wait_for_function("document.querySelector('main')?.innerText.trim().length > 10")
            page.screenshot(path=str(a.output/(name+'.png')),full_page=True)
        for route,name in [('/','overview'),('/map','map'),('/predictions','predictions'),('/history','history'),('/alerts','alerts'),('/incidents','incidents'),('/model','model'),('/research','research'),('/about','about'),('/login','login')]:
            check('page '+route,lambda r=route,n=name:visit(r,n))
        def research():
            page.goto(a.base+'/research');page.get_by_text('Archived date analysis (2025 only)').wait_for();page.get_by_role('table').first.locator('tbody tr').first.wait_for();
            with page.expect_response(lambda r: '/research/day?day=2025-12-31' in r.url and r.status==200): page.get_by_label('Evaluation date').fill('2025-12-31')
            page.get_by_role('table').first.locator('tbody tr').first.wait_for();assert page.get_by_role('table').first.locator('tbody tr').count()==12;page.get_by_text('Research only.',exact=False).first.wait_for();page.screenshot(path=str(a.output/'research_date.png'),full_page=True)
        check('research date selector and 12 ward scores',research)
        def layers():
            page.goto(a.base+'/map');page.get_by_role('button',name='Ward elevation').click();assert page.get_by_role('button',name='Ward elevation').get_attribute('aria-pressed')=='true';page.get_by_role('button',name='Ward slope').click();assert page.get_by_role('button',name='Ward elevation').get_attribute('aria-pressed')=='false';assert page.get_by_role('button',name='Ward slope').get_attribute('aria-pressed')=='true';page.screenshot(path=str(a.output/'map_slope.png'),full_page=True)
        check('exclusive terrain controls',layers)
        def mobile():
            page.set_viewport_size({'width':390,'height':844});page.goto(a.base+'/');page.get_by_role('button',name='Toggle menu').focus();page.keyboard.press('Enter');assert page.get_by_role('navigation',name='Mobile').is_visible();page.get_by_role('navigation',name='Mobile').get_by_text('Research').click();page.get_by_text('Archived date analysis (2025 only)').wait_for();page.screenshot(path=str(a.output/'mobile_research.png'),full_page=True)
        check('mobile keyboard menu navigation',mobile)
        b.close()
    except Exception as e:checks.append({'check':'browser startup/navigation','status':'BLOCKED','detail':str(e)[:1000]})
record={'checks':checks,'uncaught_page_errors':errors,'external_request_failures':external,'scope':'Basic functional checks; not comprehensive accessibility or external service validation.'};(a.output/'results.json').write_text(json.dumps(record,indent=2));print(json.dumps(record,indent=2));raise SystemExit(1 if errors or any(x['status']=='FAIL' for x in checks) else 3 if any(x['status']=='BLOCKED' for x in checks) else 0)
