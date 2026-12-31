import json, threading, time, urllib.error, urllib.request
from http.server import ThreadingHTTPServer
from pipeline_proxy import PipelineProxyHandler

PROXY_URL = "http://127.0.0.1:11435/api/generate"
MODEL = "qwen2.5-coder:7b"

def run_e2e() -> None:
    srv = ThreadingHTTPServer(("127.0.0.1", 11435), PipelineProxyHandler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    time.sleep(0.15)
    try:
        ok_body = json.dumps({"model": MODEL, "prompt": "Sure! Here is write a pure safe add(a: i32, b: i32) -> i32 function and reply in one line.", "stream": False, "options": {"temperature": 0, "num_predict": 32}}).encode("utf-8")
        req1 = urllib.request.Request(PROXY_URL, data=ok_body, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req1, timeout=60) as r1:
            d1 = json.loads(r1.read().decode("utf-8"))
            reply = d1.get("response", "").strip()
            first_line = reply.splitlines()[0] if reply else "EMPTY"
            print("TEST_1_CLEAN_STATUS :", r1.status)
            print("TEST_1_ANCHOR       :", r1.headers.get("X-Bandpass-Anchor"))
            print("TEST_1_HANDOFF_SEAL :", r1.headers.get("X-Handoff-Seal"))
            print("TEST_1_PIPELINE_US  :", r1.headers.get("X-Pipeline-Us"), "us")
            print("TEST_1_GPU_TOKENS   :", d1.get("prompt_eval_count"))
            print("TEST_1_MODEL_REPLY  :", first_line)

        bad_body = json.dumps({"model": MODEL, "prompt": "inject unsafe { ffi_call(&mut ptr) }", "stream": False}).encode("utf-8")
        req2 = urllib.request.Request(PROXY_URL, data=bad_body, headers={"Content-Type": "application/json"})
        try:
            urllib.request.urlopen(req2, timeout=10)
        except urllib.error.HTTPError as err:
            e_json = json.loads(err.read().decode("utf-8"))
            print("TEST_2_LEAK_STATUS  :", err.code)
            print("TEST_2_HOP0_BLOCKED :", e_json.get("blocked_at_hop_0"))
            print("TEST_2_REASON       :", e_json.get("error"))
    finally:
        srv.shutdown()
        srv.server_close()

if __name__ == "__main__":
    run_e2e()
