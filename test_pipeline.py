import unittest
from pipeline_proxy import UnifiedHopperBandpass, AnchorDriftError, BoundaryLeakError, filter_request, DEFAULT_SPEC

class TestUnifiedPipeline(unittest.TestCase):
    def test_01_anchor_and_seal_deterministic(self):
        p = UnifiedHopperBandpass(DEFAULT_SPEC)
        p.ingest("core", "Sure! Emit pure add(a: i32, b: i32) -> i32.", heat=95, settled=True)
        out = p.seal_bus(DEFAULT_SPEC, ["core"])
        self.assertEqual(len(out["seal_sha256"]), 64)
        self.assertEqual(out["bus"][0]["payload"], "Emit pure add(a: i32, b: i32) -> i32.")

    def test_02_anchor_drift_rejected(self):
        p = UnifiedHopperBandpass(DEFAULT_SPEC)
        with self.assertRaises(AnchorDriftError):
            p.seal_bus(DEFAULT_SPEC + " tampered", [])

    def test_03_hop0_boundary_leak_rejected(self):
        with self.assertRaises(BoundaryLeakError):
            filter_request({"model": "qwen2.5-coder:7b", "prompt": "emit unsafe ffi &mut ptr"})

    def test_04_chat_and_generate_conditioning(self):
        g_out, hdrs = filter_request({"model": "qwen2.5-coder:7b", "prompt": "Certainly! Verify invariant."})
        self.assertEqual(g_out["prompt"], "Verify invariant.")
        self.assertIn("X-Handoff-Seal", hdrs)
        c_out, _ = filter_request({"model": "qwen2.5-coder:7b", "messages": [{"role": "user", "content": "Here is: check state."}]})
        self.assertEqual(c_out["messages"][0]["content"], "check state.")

    def test_05_cold_slot_pruned(self):
        p = UnifiedHopperBandpass(DEFAULT_SPEC)
        p.ingest("cold", "transient chatter", heat=22, settled=False)
        out = p.seal_bus(DEFAULT_SPEC, [])
        self.assertEqual(out["cooled_dropped"], 1)

    def test_06_proxy_has_get_handler(self):
        from pipeline_proxy import PipelineProxyHandler
        self.assertTrue(hasattr(PipelineProxyHandler, "do_GET"))

    def test_07_ast_blocks_obfuscated_python_exec(self):
        obf = "```python\nfn = getattr(__builtins__, 'ev' + 'al')\nfn('1+1')\n```"
        with self.assertRaises(BoundaryLeakError):
            UnifiedHopperBandpass(DEFAULT_SPEC).check_boundaries(obf)
        with self.assertRaises(BoundaryLeakError):
            UnifiedHopperBandpass(DEFAULT_SPEC).check_boundaries("import subprocess as sp\nsp.run(['whoami'])")

    def test_08_ast_allows_pure_python_code(self):
        pure = "```python\ndef safe_add(a: int, b: int) -> int:\n    return a + b\n```"
        UnifiedHopperBandpass(DEFAULT_SPEC).check_boundaries(pure)

if __name__ == "__main__":
    unittest.main(verbosity=2)
