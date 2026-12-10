import sys,tempfile,httpx,multiprocessing
from pathlib import Path
sys.path[:0]=[str(Path.cwd()),str(Path.cwd()/'tests')]
from test_g9f_recovery import _serve_until_interrupted,_open_evidence,_upload,SOURCE,PENDING
from test_g8_offline import stage,workflow_at,post,bootstrap,CRASHED_AT_COMMIT
from test_local_workflow import fixture_git,encoded,REPORT
from test_local_ingress import running_server
from test_local_workflow_browser import BROWSER
from playwright.sync_api import sync_playwright,expect
from contextlib import closing
import sqlite3
def check():
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp).resolve()
        db=root/'audit.db'
        pin=fixture_git(root/'repo')
        with running_server(workflow=workflow_at(db,pin)) as (url,code),httpx.Client(base_url=url,trust_env=False) as c:
            bootstrap(c,url,code).raise_for_status()
            v=stage(c,url,pin).raise_for_status().json()
            b=v['current']
            args={'baseline':b,'version':v['version'],'source':'prior.xml','content':encoded(REPORT)}
            v=post(c,url,'report',args,'prior-report').raise_for_status().json()
            route,=[r['id'] for r in v['artifacts'] if r['kind']=='fastapi-route']
            v=post(c,url,'apply',{'baseline':b,'version':v['version'],'operation_name':'manual_trace','arguments':{'target':'SG-R001-AC01','artifact_id':route,'rationale':'Reviewed the pinned route.'}},'prior-link').raise_for_status().json()
            prior=post(c,url,'export',{'baseline':b}).raise_for_status().json()['export']
        ctx=multiprocessing.get_context('spawn')
        parent,child=ctx.Pipe()
        service=ctx.Process(target=_serve_until_interrupted,args=(child,db,pin))
        service.start()
        child.close()
        try:
            assert parent.poll(25)
            url,code=parent.recv()
            with httpx.Client(base_url=url,trust_env=False) as c:
                bootstrap(c,url,code).raise_for_status()
                try:
                    post(c,url,'report',{'version':v['version'],'baseline':b,'content':encoded(PENDING),'source':SOURCE},'review-api-key')
                except (httpx.RemoteProtocolError, httpx.ReadError):
                    pass
            service.join(20)
            assert service.exitcode==CRASHED_AT_COMMIT
        finally:
            parent.close()
            if service.is_alive():
                service.terminate()
                service.join(5)
            service.close()
        with running_server(workflow=workflow_at(db,pin)) as (url,code),sync_playwright() as pw,pw.chromium.launch(executable_path=BROWSER,args=['--disable-background-networking']) as browser:
            session,page=_open_evidence(browser,url,code)
            with httpx.Client(base_url=url,trust_env=False,cookies={x['name']:x['value'] for x in session.cookies()}) as c:
                assert post(c,url,'export',{'baseline':b}).raise_for_status().json()['export']==prior
                region=page.get_by_role('region',name='Report import recovery')
                expect(region).to_contain_text('Select the same JUnit file')
                before=post(c,url,'view',{'baseline':b}).raise_for_status().json()['report_recovery']
                with page.expect_request('**/api/v1/workflow/report') as retry:
                    _upload(page)
                assert retry.value.headers['idempotency-key']!='review-api-key'
                expect(page.get_by_text('JUnit report imported.',exact=True)).to_be_visible()
                page.reload()
                expect(region).to_contain_text('no longer available for retry')
                after=post(c,url,'view',{'baseline':b}).raise_for_status().json()
                print('exit',CRASHED_AT_COMMIT,'before',before[0]['status'],before[0]['retry_available'],'after',after['report_recovery'][0]['status'],after['report_recovery'][0]['retry_available'],'reports',len(after['audit']['reports']),'links',len(after['audit']['links']))
                assert before[0]['reference']==after['report_recovery'][0]['reference']
                assert after['report_recovery'][0]['status']=='incomplete' and len(after['audit']['reports'])==2
                result=post(c,url,'report',{'version':v['version'],'baseline':b,'content':encoded(PENDING),'source':SOURCE},'review-api-key')
                print('original exact request after advertised UI retry',result.status_code,result.json()['code'])
                assert result.status_code==409
                session.close()
if __name__=='__main__':
    check()
