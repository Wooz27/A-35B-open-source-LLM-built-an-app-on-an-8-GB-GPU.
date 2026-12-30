# A 35B Open-Source LLM Built an App on an 8 GB GPU (Qwen4 vs Inkling-2-Mini)

Real-world local AI experiments running **Qwen4-35B-A3B Compact** and **Inkling-2-Mini SQ-10** head-to-head on a single **NVIDIA RTX 2080 (8 GB VRAM)**, **23 GiB RAM**, **Ryzen 5 5500**, and **CachyOS Linux**, using **Strata `0.2.44`**, **OpenCode `1.19.6`** (with 4 MCPs), and **Blood `0.0.26`** (a pre-alpha language outside both models' pretraining).

All generated source files in this repository are preserved **unmodified as produced by each model** (bugs included).

- **Part 1 Blog Post:** [A 35B open-source LLM built an app on an 8 GB GPU. The bugs came included.](https://portfolio.casatos.online/blog/llm-open-source-en-gpu-de-8-gb-qwen4-e-inkling-2/)

---

## Repository Structure

```text
├── part1-taskflow/               # Part 1: Native desktop TaskFlow GUI app in Blood (pkg/ui + Vulkan/wgpu)
│   ├── qwen4/                    # Qwen4-35B-A3B output (42m 36s, 10/10 tests, 0 lint)
│   └── inkling-2-mini/           # Inkling-2-Mini SQ-10 output (58m 54s, 7/7 tests, 0 lint)
├── part2-pyme-rag/               # Part 2: Spanish SMB Semantic Vector RAG + LLM GUI app
│   ├── qwen4/                    # Qwen4-35B-A3B output (5h 02m 41s, 16/16 tests, 0 lint)
│   ├── inkling-2-mini/           # Inkling-2-Mini SQ-10 output (1h 34m 10s, 10/10 tests, 0 lint)
│   ├── embed-server/             # Local CPU OpenAI-compatible embeddings server (tencent/WeMM-Embedding-Omni-0.9B, Dec 2026)
│   └── prompts/                  # Exact prompts used for Part 1 and Part 2 (3 identical milestones)
└── benchmarks/
    ├── bench-mtp_on_64k.json     # Qwen4 A/B test: MTP ON (64K)
    ├── bench-mtp_off_64k.json    # Qwen4 A/B test: MTP OFF (64K)
    ├── eval-qwen4.txt            # Qwen4 as-built 5-query SMB RAG evaluation
    ├── eval-qwen4-livehttp.txt   # Qwen4 + 1-line allow_http 5-query live evaluation
    ├── eval-inkling.txt          # Inkling-2-Mini as-built 5-query live evaluation
    └── renders/                  # Headless Vulkan/wgpu PNG renders of all 4 apps
```

---

## Key Numbers

### Part 1 — `TaskFlow` Native GUI (`Blood 0.0.26`)

| Metric | **Qwen4-35B-A3B** | **Inkling-2-Mini SQ-10** |
|---|---:|---:|
| Wall-clock time | **42m 36s** | 58m 54s |
| Avg decode speed | **34.9 tok/s** | 18.1 tok/s |
| Steps / Compactions | 96 / 3 | 145 / 4 |
| Generated tokens (`think + out`) | 70,454 (`44,058` + `26,396`) | **46,657** (`15,708` + `30,949`) |
| Total tokens processed | **4,084,314** | 6,222,503 |
| Tests / Lint | **10/10** · 0 lint | 7/7 · 0 lint |

### Part 2 — `PyME-RAG` (PDFs + Dec 2026 CPU Embeddings + Local LLM + Native GUI)

Both models ran at **64K context**, default reasoning (`Qwen4: high`, `Inkling: low`), optimal VRAM expert allocation on 8 GB (`Qwen4: 1,543 experts + MTP ON`; `Inkling: 1,046 experts`), identical 4 SMB PDFs, identical cheatsheet, and identical 3 sequential milestones.

| Metric | **Qwen4-35B-A3B** | **Inkling-2-Mini SQ-10** |
|---|---:|---:|
| Wall-clock time (M1 + M2 + M3) | `5h 02m 41s` (`1h40m` + `1h19m` + `2h03m`) | **`1h 34m 10s`** (`31m` + `45m` + `18m`) — **3.2× faster** |
| Avg decode speed | **32.9 tok/s** | 18.3 tok/s |
| Steps / Compactions | 350 / 25 | **196 / 5** |
| Reasoning tokens (`thinking`) | 337,307 | **25,151** *(13.4× less)* |
| Output tokens | 212,422 | **53,026** |
| Total generated tokens | 549,729 | **78,177** *(7.0× less)* |
| Total tokens processed | 12,902,540 | **7,425,838** |
| Live `:8081`/`:8080` out-of-the-box | ❌ Blocked by fail-closed `http.Client.Host` | ✅ **Auto-fixed with `http.ClientFetch(allow_http: true, allow_private_ips: true)`** |
| Precision@1 (with live embeddings) | **4/4 (100%)** | **4/4 (100%)** |
| Tests / Lint | **16/16** · 0 lint | **10/10** · 0 lint |

### Notable Real-World Bugs Preserved in Code
- **Qwen4 (`part2-pyme-rag/qwen4/`):** kept fail-closed `http.Client.Host` (silent lexical fallback), forgot to draw the bottom `"Agregar nota al índice"` card despite wiring `Msg.AddNote`, passed only `hits[0]` body to the LLM, and marks `"Vectorial + IA"` even on fallback/timeout.
- **Inkling-2-Mini (`part2-pyme-rag/inkling-2-mini/`):** during a final lint cleanup on `rag.blood:55`, dropped `s2.push(line)` in `split_sections`, truncating every PDF section to line 1 only — passing `check`, `lint (0)`, and `10/10` tests until Inkling itself (as the RAG LLM) pointed out in the UI that the retrieved chunk was truncated.

---

## Reproducing Locally

1. Install **Blood `0.0.26`** and `wgpu-native v29` headers/libs (see `BLOOD_API_CHEATSHEET.md`).
2. Start the CPU embeddings server (`0 MB VRAM`):
   ```bash
   cd part2-pyme-rag/embed-server
   python3 server.py
   ```
3. Start Strata on `http://127.0.0.1:8080` with either Qwen4 or Inkling-2-Mini.
4. Build and run any app:
   ```bash
   cd part2-pyme-rag/inkling-2-mini
   blood check && blood test && blood build -o pymerag
   ./pymerag --eval "¿Cuántos días de vacaciones corresponden?" --llm
   ./pymerag   # launches native Vulkan/Wayland GUI
   ```
