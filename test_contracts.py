import unittest
from contracts import ToolRegistry

class RegistryTests(unittest.TestCase):
    def test_duplicate_rejected(self):
        registry = ToolRegistry()
        spec = {'name':'local','network':False,'handler':lambda q: None}
        registry.register(spec)
        with self.assertRaises(ValueError):
            registry.register(spec)

    def test_offline_blocks_network(self):
        registry = ToolRegistry()
        registry.register({'name':'web','network':True,'handler':lambda q: None})
        with self.assertRaises(PermissionError):
            registry.run('web','query',offline=True)

    def test_local_handler(self):
        registry = ToolRegistry()
        registry.register({'name':'local','network':False,'handler':lambda q: {'answer':q,'sources':[],'mode':'local'}})
        self.assertEqual(registry.run('local','hello',offline=True)['answer'],'hello')

if __name__ == '__main__':
    unittest.main()
