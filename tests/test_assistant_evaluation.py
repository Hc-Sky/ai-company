import importlib.util
import sqlite3
import unittest
from pathlib import Path
from unittest.mock import patch

spec=importlib.util.spec_from_file_location('assistant_eval',Path(__file__).resolve().parents[1]/'ops/evaluer-assistant.py')
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)


class AssistantEvaluationTests(unittest.TestCase):
    def test_history_is_scoped_to_engine_and_session(self):
        with sqlite3.connect(':memory:') as db:
            db.execute('CREATE TABLE messages(id INTEGER PRIMARY KEY,engine TEXT,session TEXT,role TEXT,content TEXT)')
            db.executemany('INSERT INTO messages(engine,session,role,content) VALUES(?,?,?,?)',[
                ('ollama','one','user','first'),('hermes','one','user','other engine'),
                ('ollama','two','user','other session'),('ollama','one','assistant','answer')])
            self.assertEqual(module.history(db,'ollama','one'),[
                {'role':'user','content':'first'},{'role':'assistant','content':'answer'}])

    def test_partial_response_is_not_a_success(self):
        with patch.object(module,'local_request',return_value={'done':True,'done_reason':'length','message':{'content':'unfinished'}}):
            with self.assertRaises(RuntimeError):module.worker('ollama',{'history':[],'question':'test'})

    def test_worker_failure_does_not_return_or_log_a_false_answer(self):
        import subprocess
        completed=subprocess.CompletedProcess([],0,stdout='not json',stderr='')
        with patch.object(module.subprocess,'run',return_value=completed):
            with self.assertRaises(ValueError):module.run_worker('ollama',{},'/unused/python')


if __name__=='__main__':unittest.main()
