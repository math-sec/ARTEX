import base64
import importlib.util
import json
from pathlib import Path
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "jwt_none.py"
spec = importlib.util.spec_from_file_location("jwt_none", SCRIPT)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def enc(obj):
    return base64.urlsafe_b64encode(json.dumps(obj).encode()).rstrip(b"=").decode()


class JWTNoneTest(unittest.TestCase):
    def test_preserves_shape_and_replaces_only_owned_claim(self):
        source = f"{enc({'alg': 'HS256', 'kid': 'test'})}.{enc({'sub': 'a', 'aud': 'api'})}.signature"
        result = mod.build_unsigned(source, "sub", "b")
        self.assertTrue(result.endswith("."))
        h, p, _ = result.split(".")
        self.assertEqual(json.loads(mod.b64url_decode(h)), {"alg": "none", "kid": "test"})
        self.assertEqual(json.loads(mod.b64url_decode(p)), {"sub": "b", "aud": "api"})

    def test_rejects_unknown_claim(self):
        source = f"{enc({'alg': 'HS256'})}.{enc({'sub': 'a'})}.signature"
        with self.assertRaises(ValueError):
            mod.build_unsigned(source, "role", "admin")


if __name__ == "__main__":
    unittest.main()
