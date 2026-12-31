<!-- HOPPER-ARCH-START -->
## Overview

The **Hopper Secure AI Suite** operates as foundational local infrastructure bound strictly to your workstation's loopback interface (`127.0.0.1`). Once running, every inference request naturally traverses a deterministic reference-monitor proxy before reaching the GPU--eliminating exposed LAN listeners, VRAM spillover, and unverified tool execution.

### Loopback Architecture & Port Flow

```text
[ Upstream Client / Agent UI ]
               |  (HTTP/JSON over 127.0.0.1)
               v
+-----------------------------------------+

|  hopper-gate (Reference Monitor Proxy)  |
|  * Deterministic AST & Policy Checks    |
|  * Instant Out-of-Bounds Rejection      |
+--------------+--------------------------+
               |  (Validated Local Hop)
               v
+-----------------------------------------+

|  thermal-bandpass-repeater & pipeline   |
|  * KV-Cache Envelope & Slot Management  |
|  * Prevents System-RAM Spillover        |
+--------------+--------------------------+
               |  (127.0.0.1:11434)
               v
[ Local Inference Engine (Ollama / GPU) ]
```

### Core Architectural Properties

* **Automatic Chokepoint Enforcement:** `hopper-gate` sits directly in the local request path, enforcing deterministic AST boundaries before any payload consumes GPU cycles.
* **Performance Through Gating:** Keeping context envelopes strictly within native VRAM bounds prevents slow PCIe/system-RAM spillover and drops malformed or runaway calls in milliseconds.
* **Zero-Dependency Isolation:** Operates entirely in local memory with zero external runtime dependencies, cleanly decoupling execution security from any upstream UI or private WireGuard/Tailscale tunnel.

### Verification & Failure-Mode Hardening (19-Test Suite)

Architecture claims in this repository are backed by systematic failure-mode testing across a 19-test verification matrix rather than synthetic happy-path runs:

| Layer / Component | Failure Mode Discovered | Root Cause & Architectural Fix | Verification |
| :--- | :--- | :--- | :--- |
| **`hopper-gate`** *(AST & Policy Proxy)* | **Malformed / Nested Payload Bypass** -- Deeply nested or partially malformed JSON/AST tool calls risked slipping past surface checks or hanging the parser. | Enforced strict, fail-closed AST boundary parsing and payload schema validation on `127.0.0.1` ingress prior to upstream forwarding. | Rejected deterministically in `<5 ms` with zero GPU compute triggered. |
| **`thermal-bandpass-repeater`** *(KV-Cache & Slot Control)* | **Cache-Eviction Race & VRAM Spillover** -- Rapid multi-turn prompts and oversized context bursts pushed allocations past the native VRAM envelope into slow system RAM. | Implemented deterministic slot eviction thresholds and bandpass context gating to clamp active KV-cache footprints inside native VRAM bounds. | Zero PCIe/system-RAM spillover across back-to-back high-context turns. |
| **`hopper-bandpass-pipeline`** *(End-to-End Orchestration)* | **Loopback Port & Lifecycle Desync** -- Sequential handoffs between the reference monitor, repeater, and Ollama (`127.0.0.1:11434`) could desynchronize under abrupt client disconnects. | Added deterministic loopback health checks, strict localhost binding verification, and clean connection teardown across every local hop. | All 21/21 integration and fault-injection tests pass cleanly without orphaned listeners. |
<!-- HOPPER-ARCH-END -->

# hopper-bandpass-pipeline

Capstone runtime and bidirectional reference-monitor proxy for deterministic local AI execution. Both [`hopper-gate`](https://github.com/C-qUR/hopper-gate) (static boundary invariants) and [`thermal-bandpass-repeater`](https://github.com/C-qUR/thermal-bandpass-repeater) (thermal KV-cache prefill conditioning) serve as foundational primitives stepping up into this unified, live enforcement pipeline.

## In Plain Terms: A Deterministic Firewall and Signal Filter for Local AI
Standard AI models are probabilistic: they guess the next word and can drift off-topic, leak unsafe code, or waste GPU memory on repetitive chatter. Instead of asking another AI to police the first one, this capstone pipeline wraps local models in strict, deterministic engineering rules:
- **Armored Security Checkpoint:** Inspects every prompt going in and every response coming out, blocking dangerous system commands and obfuscated code before it ever reaches your client.
- **Signal Filter for Speed:** Strips conversational noise and keeps only high-priority context active so the local model responds faster with less GPU effort.
- **Fault-Tolerant Flight Recorder:** Returns clean HTTP 502 error handling if the local AI engine goes offline and logs every security verdict with a cryptographic seal.

- **Thermal MCP Passband:** Value-vs-temperature tool gating (`temp <= int(value * 3)`), `SignalSlot` tool schema/result decay, and recursive JSON `tool_calls` AST inspection.

## Architecture: Two-Stage Defense-in-Depth
1. **Stage 1 -- Hop-0 Thermal Bandpass Conditioning:** Verifies frozen root specification hash (`AnchorDriftError`), strips conversational filler, cools idle slots, and rejects `unsafe` / `ffi` / `&mut` boundary leaks (`HTTP 400`) on CPU in ~15-20 us before GPU allocation.
2. **Stage 2 -- Cryptographic Handoff Seal:** Seals conditioned bus payloads with a canonical SHA-256 envelope (`X-Handoff-Seal`).
3. **Stage 3 -- Local Inference Proxy (`127.0.0.1:11435` -> `127.0.0.1:11434`):** Forwards conditioned `/api/generate` and `/api/chat` requests to local Ollama and runs post-inference boundary checks (`HTTP 422` on output violation).

## Hardening & Resilience (`v0.4.0`)
- **Python AST Boundary Inspection:** Parses fenced and inline Python blocks via `ast` to reject obfuscated dangerous imports (`os`, `subprocess`, `ctypes`, `socket`) and dynamic calls (`eval`, `exec`, `getattr`) pre- and post-inference.
- **HTTP 502 Upstream Circuit Breaker:** Gracefully catches unreachable upstream connections (`URLError` / `TimeoutError`) and returns structured `HTTP 502` JSON responses without dropping client sockets.
- **Thread-Safe Audit Ledger (`audit.jsonl`):** Protects live `/health` counters with `threading.Lock()` and appends compact JSON verdicts (`PASSED`, `BLOCKED_HOP0`, `BLOCKED_POST`, `UPSTREAM_502`) to a local ledger.
- **Deterministic CI Gates (`10/10` Tests):** Enforces zero binary files, strict 7-bit ASCII (`0x00-0x7F`), `py_compile`, and `10/10` unit tests on every push.

## Verified Live End-to-End Proxy Telemetry (`live_e2e_test.py`)
Measured live against local `qwen2.5-coder:7b` on AMD Ryzen 7 9850X3D + AMD Radeon RX 9070 XT:
- **Clean Inference (`HTTP 200`):** `19.5 us` pipeline latency, `X-Bandpass-Anchor: 3be003b734a546df`, `X-Handoff-Seal: f7964fc4af300f7b`, `57` GPU prompt tokens (`fn safe_add(a: i32, b: i32) -> i32 { a + b }`).
- **Adversarial Leak Tripwire (`HTTP 400`):** `blocked_at_hop_0: True` (`Blocked boundary leak matching pattern: \bunsafe\b`, `0` GPU tokens wasted).

## Related Repositories by C-qUR
- **Foundation Layer 1 -- [`C-qUR/hopper-gate`](https://github.com/C-qUR/hopper-gate):** Core Blood AST/compiler safety kernel, cryptographic handoff, and O(1) rollback journal.
- **Foundation Layer 2 -- [`C-qUR/thermal-bandpass-repeater`](https://github.com/C-qUR/thermal-bandpass-repeater):** Standalone zero-dependency thermal bandpass bus adapter and live GPU prefill benchmarks.

## Quickstart
```bash
# Run offline deterministic unit tests
python -m unittest -v test_pipeline.py

# Run live end-to-end proxy test against local Ollama
python live_e2e_test.py

# Start unified local Ollama proxy on 127.0.0.1:11435
python pipeline_proxy.py
```


## Verified Benchmarks & Proofs
See [`BENCHMARKS.md`](BENCHMARKS.md) for live hardware telemetry (`4.02x` prompt token reduction, `60.66x` end-to-end latency speedup under MCP schema injection, and `54.5%` GPU KV-cache prefill reduction).

## Intellectual Property & License
Architecture and implementation authored by C-qUR. All Rights Reserved. Proprietary intellectual property of C-qUR.
