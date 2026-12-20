# CPU pilot plan

Run the P1.4 prompt, evidence checks and scoring policy from 41cc6ee on all 30 frozen inputs.
Use Qwen/Qwen2.5-0.5B-Instruct-GGUF, qwen2.5-0.5b-instruct-q4_k_m.gguf
(SHA-256 74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db)
and llama.cpp b6500 Ubuntu x64 CPU. Use six concurrent workers on a four-CPU quota.
Each submits direct then tools for one memo. Capture the first response without retries
or output repair. Request JSON object mode, temperature zero and up to 2048 output tokens.
The controller reuses the tools response. No third inference call.

Keep the original denominators and report development and test separately.
Measure usable output, exact claims, missed errors, false alarms, correctly scoped
abstention, unsupported launch signals and latency. Count failures and truncations.
Treat missing proposals as misses. Zero launch proposals leave endorsement risk undefined.
Report the model's actual prompt and completion token usage. Timing includes contention,
warmup and prefix caching. Fixed call order prevents causal attribution of latency differences.
