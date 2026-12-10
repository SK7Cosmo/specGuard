import sys, unittest, sqlite3
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
sys.path[:0] = [str(Path.cwd()), str(Path.cwd()/'tests')]
import test_g9_offline as g9

class Review(g9.G9OfflineTests):
    async def test_transient_commit_interruption(self):
        async with self.authenticated(report_source=g9.SPEC) as client:
            view = await self.ok(client,'stage',self.stage(),'stage')
            view = await self.collect_evidence(client,view,[g9.FIELD_REVIEW])
            route, = [r['id'] for r in view['artifacts'] if r['kind']=='fastapi-route']
            view = await self.review(client,view,'manual_trace',{'target':'SG-R001-AC01','artifact_id':route},'prior-reviewed','Reviewed the pinned route.')
            baseline = view['current']
            prior = await self.export(client,baseline)
            body = {'baseline':baseline,'version':view['version'],'content':g9.encoded(g9.REPORT.replace(b'test_field',b'test_second')),'source':'pending.xml'}
            with patch.object(g9.LocalWorkflow,'_before_commit',side_effect=sqlite3.OperationalError('synthetic interrupted write')):
                reply = await self.send(client,'report',body,'pending-report')
            print('failed response',reply.status_code,reply.json()['code'])
            self.assertEqual(reply.status_code,503)
        async with self.authenticated(report_source=g9.SPEC) as client:
            view = await self.ok(client,'view',{'baseline':baseline})
            self.assertEqual(await self.export(client,baseline),prior)
            with closing(sqlite3.connect(self.database)) as db:
                print('reopened recovery',view.get('report_recovery',[]),'journal entries',db.execute("select count(*) from operations where key='pending-report'").fetchone()[0],'prior links',len(view['audit']['links']))
            self.assertFalse(view.get('report_recovery'))
            for i in range(2):
                view = await self.ok(client,'report',body,'pending-report')
                print('retry/replay',i+1,'report count',len(view['audit']['reports']))
                self.assertEqual(len(view['audit']['reports']),2)

if __name__=='__main__':
    unittest.main(defaultTest='Review.test_transient_commit_interruption')
