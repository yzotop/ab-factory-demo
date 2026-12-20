# Reproduce the CPU pilot

## Replay the saved responses

Use Python 3.10+ in the repository root. Replay requires neither network nor model files.

```sh
git fetch origin
git switch pab/qwen-pilot
python3 -m llm_eval.pilot verify
python3 -m llm_eval replay --full < research/qwen-pilot/responses.jsonl > /tmp/pilot-full.json
python3 -m unittest -q
```

The [capture plan](plan.md) was committed at [16b3ba6](https://github.com/yzotop/ab-factory-demo/commit/16b3ba6) before inference. Each response refers to a blind message digest. The [runner](../../llm_eval/runner.py) checks input identity, mode, completeness and model consistency before scoring. Use `python3 -m llm_eval export` to inspect the exact messages. The published snapshot preserves original timing and token counts.

## Start a separate local run

The recorded environment used Python 3.12.14, Linux x86-64, Intel Xeon Platinum 8573C, a four-CPU quota, 16 GiB of memory and the Ice Lake CPU backend. The server was llama.cpp b6500 (a7a98e0f), prebuilt Ubuntu x64 archive. The official [Qwen GGUF repository](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/tree/9217f5db79a29953eb74d5343926648285ec7e67) lists the model under Apache 2.0. The binary and weights stay outside Git. The example below downloads both and checks the hashes before running either.

```sh
set -eu
work=$(mktemp -d)
cd "$work"
curl -fLsS https://github.com/ggml-org/llama.cpp/releases/download/b6500/llama-b6500-bin-ubuntu-x64.zip -o llama.zip
curl -fLsS https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/main/qwen2.5-0.5b-instruct-q4_k_m.gguf -o model.gguf
echo '716803084e565fe779bc2d01ea576c418be141f8fabac97509bc6d7c3cd786b2  llama.zip' | sha256sum -c
echo '74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db  model.gguf' | sha256sum -c
unzip -q llama.zip
LD_LIBRARY_PATH="$work/build/bin" build/bin/llama-server -m model.gguf \
  -a qwen2.5-0.5b-instruct-q4_k_m -t 4 -tb 4 -np 6 -c 24576 -s 42 \
  --host 127.0.0.1 --port 8080
```

From another terminal in the repository root, after the health endpoint reports ready, run

```sh
curl -fsS http://127.0.0.1:8080/health
run=$(mktemp -d)
python3 -m llm_eval.pilot capture > "$run/responses.jsonl"
python3 -m llm_eval replay --full < "$run/responses.jsonl" > "$run/report.json"
```

Stop the local server with Ctrl+C after capture. Capture uses six concurrent workers, 4096 context tokens per server slot, temperature zero and a 2048-token output limit. The HTTP timeout is 120 seconds. Output rows follow input order even when requests finish out of order. Failed calls remain as error records and yield a nonzero capture exit. Preserve them when scoring. The original capture used the same function before the explicit capture subcommand was added.

Serving concurrency, cached prefixes, changing hardware and decoding internals may change new output. Replay verifies the recorded run. A new capture is another experiment. Keep results separate and record the server build, weights hash and client revision.
