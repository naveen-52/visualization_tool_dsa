import os
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from run import app
from app.routes.api_routes import LRUCache
from app.algorithms.huffman import build_huffman, decode_huffman


class TestPerformanceAndBounds(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app.config["TESTING"] = True
        cls.client = app.test_client()

    def test_01_concurrent_graph_rendering(self):
        def render_task(idx):
            c = app.test_client()
            m = [
                [0, idx + 1, 0, 2],
                [idx + 1, 0, 3, 0],
                [0, 3, 0, 4],
                [2, 0, 4, 0],
            ]
            r1 = c.post("/api/graph/color", json={"matrix": m})
            r2 = c.post("/api/mst/run", json={"num_vertices": 4, "matrix": m, "algorithm": "prim"})
            return (
                r1.status_code == 200
                and r1.get_json()["graph_url"].startswith("data:image/png;base64,")
                and r2.status_code == 200
                and r2.get_json()["steps"][0]["image_url"].startswith("data:image/png;base64,")
            )

        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(render_task, range(16)))
        self.assertTrue(all(results))

    def test_02_legacy_route_bounds_and_validation(self):
        import re
        page = self.client.get("/graph")
        m = re.search(rb'name="csrf_token"\s+value="([^"]+)"', page.data)
        token = m.group(1).decode("utf-8")

        self.assertEqual(
            self.client.post("/graph-coloring/matrix", data={"num_vertices": "1", "csrf_token": token}).status_code,
            400,
        )
        self.assertEqual(
            self.client.post("/graph-coloring/matrix", data={"num_vertices": "999", "csrf_token": token}).status_code,
            400,
        )
        self.assertEqual(
            self.client.post("/mst/matrix", data={"num_vertices": "abc", "csrf_token": token}).status_code,
            400,
        )

    def test_03_lru_cache_eviction(self):
        cache = LRUCache(capacity=3)
        cache.set("a", 1)
        cache.set("b", 2)
        cache.set("c", 3)
        _ = cache.get("a")  # 'b' is now LRU
        cache.set("d", 4)
        self.assertIsNone(cache.get("b"))
        self.assertEqual(cache.get("a"), 1)
        self.assertEqual(cache.get("c"), 3)
        self.assertEqual(cache.get("d"), 4)

    def test_04_huffman_invalid_bitstreams(self):
        from app.services.huffman_service import process_encode, process_decode

        # 1. Empty original text round-trip at core/service layer
        empty_enc = process_encode("", include_steps=False)
        self.assertEqual(empty_enc["encoded"], "")
        self.assertEqual(empty_enc["codes"], {})
        self.assertEqual(process_decode(empty_enc["encoded"], empty_enc["codes"])["decoded"], "")
        self.assertEqual(decode_huffman("", {}), "")

        # 2-5. Round-trip for single-char, normal, repeated, special characters
        for txt in ["A", "ALGORITHM VISUALIZER", "ZZZZZZZZZZ", "!@#$%^&*()_+-=<>\"'"]:
            enc = process_encode(txt, include_steps=False)
            dec = process_decode(enc["encoded"], enc["codes"])
            self.assertEqual(dec["decoded"], txt)

        # 6-9. Invalid non-binary, whitespace-only, incomplete trailing bits, empty bitstream with non-empty codes
        res = build_huffman("ABRACADABRA", include_steps=False)
        codes = res["codes"]

        with self.assertRaises(ValueError):
            decode_huffman("invalid_bits_xyz", codes)

        with self.assertRaises(ValueError):
            decode_huffman("   ", codes)

        with self.assertRaises(ValueError):
            decode_huffman("", codes)

        with self.assertRaises(ValueError):
            decode_huffman("0", {"A": "00", "B": "01", "C": "1"})

        # API returns 400 on invalid bitstream
        r_api = self.client.post("/api/huffman/decode", json={"encoded": "not_binary!", "codes": codes})
        self.assertEqual(r_api.status_code, 400)

    def test_05_mst_rendering_quality_and_dimensions(self):
        import base64
        import io
        from PIL import Image

        m = [
            [0, 2, 0, 6],
            [2, 0, 3, 8],
            [0, 3, 0, 5],
            [6, 8, 5, 0],
        ]
        r = self.client.post("/api/mst/run", json={"num_vertices": 4, "matrix": m, "algorithm": "prim"})
        self.assertEqual(r.status_code, 200)
        data_url = r.get_json()["steps"][0]["image_url"]
        raw = base64.b64decode(data_url.split(",", 1)[1])
        with Image.open(io.BytesIO(raw)) as im:
            w, h = im.size
            self.assertGreaterEqual(w, 400)
            self.assertGreaterEqual(h, 400)


if __name__ == "__main__":
    unittest.main(verbosity=2)
