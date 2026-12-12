def readiness(required, documents):
    missing=sorted(set(required)-{d["type"] for d in documents if d.get("approved") is True})
    return {"ready":not missing,"missing":missing}

import unittest
class EngineTests(unittest.TestCase):
    def test_core(self):
        self.assertFalse(readiness(["quality"],[])["ready"])
        self.assertTrue(readiness(["quality"],[{"type":"quality","approved":True}])["ready"])
if __name__ == '__main__':
    unittest.main()
