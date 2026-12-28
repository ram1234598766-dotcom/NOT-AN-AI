import unittest
from text_replace import handle
class ReplaceTests(unittest.TestCase):
 def test_multiple(self):
  self.assertEqual(handle('/replace a\nb\na a')['answer'],'2 replacement(s):\n\nb b')
 def test_no_match(self):
  self.assertIn('unchanged',handle('/replace a\nb\nc')['answer'])
 def test_delete(self):
  self.assertEqual(handle('/replace a\n\na')['answer'],'1 replacement(s):\n\n')
 def test_invalid(self):
  with self.assertRaises(ValueError):handle('/replace \nb\na')
 def test_other(self):
  self.assertIsNone(handle('/stats x'))
if __name__=='__main__':unittest.main()
