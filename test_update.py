import unittest
from unittest.mock import patch
import update_api
class UpdateTests(unittest.TestCase):
 def test_invalid_sha(self):
  with patch.object(update_api,'run_update',wraps=update_api.run_update):
   self.assertFalse(update_api.apply('main')['ok'])
 def test_check_extracts_exact_candidate(self):
  sha='a'*40
  with patch.object(update_api,'run_update',return_value={'ok':True,'message':'Candidate: '+sha+'\n diff'}):
   self.assertEqual(update_api.check()['candidate'],sha)
 def test_current_has_no_candidate(self):
  with patch.object(update_api,'run_update',return_value={'ok':True,'message':'Already current.'}):
   self.assertIsNone(update_api.check()['candidate'])
if __name__=='__main__':unittest.main()
