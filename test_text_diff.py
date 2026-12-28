import unittest
from text_diff import handle

class DiffTests(unittest.TestCase):
 def test_change(self):
  out=handle('/diff one\n---\ntwo')
  self.assertIn('-one',out['answer'])
  self.assertIn('+two',out['answer'])
 def test_same(self):
  self.assertIn('No line changes',handle('/diff same\n---\nsame')['answer'])
 def test_invalid(self):
  with self.assertRaises(ValueError): handle('/diff missing separator')
  with self.assertRaises(ValueError): handle('/diff '+ 'a'*18001+'\n---\nb')
 def test_unrelated(self):
  self.assertIsNone(handle('/stats hello'))

if __name__=='__main__': unittest.main()
