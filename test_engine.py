import unittest
from engine import calculate,rank,respond
class Tests(unittest.TestCase):
 def test_arithmetic(self):
  self.assertEqual(calculate('(2+3)*4'),20)
  self.assertEqual(calculate('2**10'),1024)
 def test_reject(self):
  for x in ['2**1000','__import__("os")','1/0']:
   with self.assertRaises((ValueError,SyntaxError,ArithmeticError)):calculate(x)
 def test_help(self):self.assertEqual(respond('hello')['sources'],[])
 def test_rank(self):
  p=[{'title':'Gravity','extract':'Gravity attracts objects. Light travels fast.','fullurl':'https://en.wikipedia.org/wiki/Gravity'}]
  self.assertEqual(rank('what is gravity',p)[0]['text'],'Gravity attracts objects.')
  self.assertEqual(rank('banana',p),[])
if __name__=='__main__':unittest.main()
