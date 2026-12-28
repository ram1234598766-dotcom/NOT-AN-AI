import sqlite3
import unittest
from agent import search_history

class HistorySearchTests(unittest.TestCase):
 def setUp(self):
  self.c=sqlite3.connect(':memory:')
  self.c.execute('CREATE TABLE chat_messages(id INTEGER PRIMARY KEY,conversation INTEGER,content TEXT)')
  self.c.executemany('INSERT INTO chat_messages(conversation,content) VALUES(?,?)',[(1,'Alpha notes'),(2,'100% literal'),(2,'under_score')])
 def tearDown(self): self.c.close()
 def test_case(self): self.assertEqual(search_history(self.c,'alpha')[0]['conversation'],1)
 def test_wildcards_literal(self):
  self.assertEqual(len(search_history(self.c,'%')),1)
  self.assertEqual(len(search_history(self.c,'_')),1)
 def test_empty(self):
  with self.assertRaises(ValueError):search_history(self.c,' ')
 def test_limit(self):
  self.c.executemany('INSERT INTO chat_messages(conversation,content) VALUES(1,?)',[('alpha',)]*40)
  self.assertEqual(len(search_history(self.c,'alpha')),30)
