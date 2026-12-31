# hopper-bandpass-pipeline

Unified two-stage local AI guardrail pipeline combining **thermal-bandpass-repeater** (Hop-0 signal conditioning and O(1) token bus) with **hopper-gate** (cryptographic SHA-256 handoff sealing and post-inference boundary verification).

## Architecture: Two-Stage Defense-in-Depth
1. **Stage 1 -- Hop-0 Thermal Bandpass Conditioning:** Verifies frozen root specification hash (`AnchorDriftError`), strips conversational filler, cools idle slots, and rejects `unsafe` / `ffi` / `&mut` boundary leaks (`HTTP 400`) on CPU in ~15 us before GPU allocation.
2. **Stage 2 -- Cryptographic Handoff Seal:** Seals conditioned bus payloads with a canonical SHA-256 envelope (`X-Handoff-Seal`).
3. **Stage 3 -- Local Inference Proxy (`127.0.0.1:11435` -> `127.0.0.1:11434`):** Forwards conditioned `/api/generate` and `/api/chat` requests to local Ollama and runs post-inference boundary checks (`HTTP 422` on output violation).

## Related Repositories by C-qUR
- `C-qUR/hopper-gate`: Core Blood AST/compiler safety kernel, cryptographic handoff, and O(1) rollback journal.
- `C-qUR/thermal-bandpass-repeater`: Standalone zero-dependency thermal bandpass bus adapter and live GPU prefill benchmarks.

## Quickstart
```bash
# Run offline deterministic unit tests
python -m unittest -v test_pipeline.py

# Start unified local Ollama proxy on 127.0.0.1:11435
python pipeline_proxy.py
```

## Intellectual Property & License
Architecture and implementation authored by C-qUR. Released under the MIT License.
