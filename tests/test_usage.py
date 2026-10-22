import copy
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch,Mock
from coordination import usage as u

LIMITS={'max_agent_runs':5,'max_reported_tokens':1000,'warning_percent':80}
def step(n=100):return {'run_id':'fixture','status':'succeeded','usage':{'inputTokens':n,'outputTokens':20,'cachedInputTokens':50,'billingType':'subscription_included','costStatus':'unpriced'},'startedAt':'2026-10-22T10:00:00Z','finishedAt':'2026-10-22T10:00:05Z'}
def job():return {'identifier':'LAB-FIXTURE','version':1,'status':'EXECUTING','steps':{},'usage_policy':copy.deepcopy(LIMITS)}

class UsageTests(unittest.TestCase):
    def test_cache_not_added_again_and_cost_never_invented(self):
        j=job();j['steps']['CMO']=step();data=u.summary(j)
        self.assertEqual(data['reported_tokens_known'],120);self.assertEqual(data['cached_input_tokens_known'],50)
        self.assertEqual(data['agent_duration_seconds_known'],5);self.assertIsNone(data['cost_amount']);self.assertIsNone(data['account_quota_remaining'])

    def test_unknown_and_invalid_counters_stop_following_stage(self):
        for value in [None,-1,True,'100']:
            j=job();j['steps']['CMO']=step();j['steps']['CMO']['usage']['inputTokens']=value
            with self.assertRaisesRegex(u.UsageBlocked,'inconnue'):u.guard(j,'WRITER')

    def test_run_limit_and_token_threshold_stop_before_reservation(self):
        for count,tokens in [(5,10),(1,1000)]:
            j=job();j['steps']={str(k):step(tokens) for k in range(count)}
            with self.assertRaises(u.UsageBlocked):u.guard(j,'NEW')
            self.assertNotIn('usage_reservations',j)

    def test_warning_at_eighty_percent(self):
        j=job();j['steps']['CMO']=step(780)
        self.assertEqual(u.notice(j)[0],'WARNING')
        j['steps']['CMO']=step(980);self.assertEqual(u.notice(j)[0],'STOP_NEXT_STAGE')

    def test_reservation_blocks_uncertain_restart_and_duplicate(self):
        j=job();u.guard(j,'CMO')
        for stage in ['CMO','WRITER']:
            with self.assertRaises(u.UsageBlocked):u.guard(j,stage)

    def test_policy_frozen_for_version(self):
        j=job();j.pop('usage_policy')
        with patch.object(u,'policy',return_value=copy.deepcopy(LIMITS)):u.guard(j,'CMO')
        j['steps']['CMO']=step()
        with patch.object(u,'policy',side_effect=AssertionError('must use frozen policy')):u.guard(j,'WRITER')

    def test_reservation_and_step_are_counted_once(self):
        j=job();u.guard(j,'CMO');j['steps']['CMO']=step()
        self.assertEqual(u.summary(j)['agent_runs_or_reservations'],1)

    def test_notifications_deduplicated_in_normal_operation(self):
        j=job();j['steps']['CMO']=step(780);comment=Mock();save=Mock()
        u.publish(j,save,comment);u.publish(j,save,comment)
        self.assertEqual(comment.call_count,1);self.assertIn('WARNING',comment.call_args.args[1])

    def test_missing_duration_is_partial_and_historical_job_read_only(self):
        j=job();j.pop('usage_policy');j['steps']['CMO']=step();j['steps']['CMO'].pop('finishedAt');before=copy.deepcopy(j)
        self.assertFalse(u.summary(j)['durations_complete']);self.assertIn('historique',u.markdown(j));self.assertEqual(j,before)

    def test_budget_stops_worker_before_launch(self):
        path=Path(__file__).resolve().parents[1]/'ops/executer-mission.py'
        spec=importlib.util.spec_from_file_location('worker_usage_test',path);worker=importlib.util.module_from_spec(spec);spec.loader.exec_module(worker)
        j=job();j['steps']['CMO']=step(1000)
        with patch.object(worker,'maintenance',return_value=False),patch.object(worker.m,'current_issue'),patch.object(worker,'check_inputs'),patch.object(worker.isolation,'probe'),patch.object(worker.m,'save'),patch.object(worker.m,'work',return_value=Path('/unused')),patch.object(worker.c,'launch') as launch:
            with self.assertRaises(u.UsageBlocked):worker.run_stage(j,'WRITER',{})
            launch.assert_not_called()

    def test_failed_launch_still_records_uncertain_usage_and_notice(self):
        path=Path(__file__).resolve().parents[1]/'ops/executer-mission.py'
        spec=importlib.util.spec_from_file_location('worker_usage_failure_test',path);worker=importlib.util.module_from_spec(spec);spec.loader.exec_module(worker)
        j=job()
        with patch.object(worker,'maintenance',return_value=False),patch.object(worker.m,'current_issue'),patch.object(worker,'check_inputs'),patch.object(worker.isolation,'probe'),patch.object(worker.m,'save'),patch.object(worker.m,'comment') as comment,patch.object(worker.m,'work',return_value=Path('/unused')),patch.object(worker.c,'launch',side_effect=RuntimeError('simulated')):
            with self.assertRaises(RuntimeError):worker.run_stage(j,'CMO',{})
            self.assertEqual(j['usage_summary']['unknown_usage_stages'],['CMO']);self.assertIn('STOP_NEXT_STAGE',comment.call_args.args[1])

if __name__=='__main__':unittest.main()
