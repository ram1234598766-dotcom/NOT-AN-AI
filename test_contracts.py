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

    def test_ordered_dispatch_stops_after_match(self):
        registry = ToolRegistry()
        called = []
        for name, result in [('first', None), ('second', {'answer':'found','sources':[],'mode':'local'}), ('third', None)]:
            def handler(q, name=name, result=result):
                called.append(name)
                return result
            registry.register({'name':name,'network':False,'handler':handler})
        self.assertEqual(registry.run_first(('first','second','third'),'query')['answer'],'found')
        self.assertEqual(called,['first','second'])

    def test_offline_dispatch_does_not_call_network_handler(self):
        registry = ToolRegistry()
        called = []
        registry.register({'name':'web','network':True,'handler':lambda q: called.append(q)})
        with self.assertRaises(PermissionError):
            registry.run_first(('web',),'query',offline=True)
        self.assertEqual(called,[])

if __name__ == '__main__':
    unittest.main()
