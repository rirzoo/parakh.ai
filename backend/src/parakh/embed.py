"""Text embeddings from a local model, mxbai-embed-large-v1, run with OpenVINO (D8).

The model is exported once to an int8 OpenVINO model in data/models/ (see backend/README.md).
On the laptop it runs on the Arc iGPU (`GPU`); the NPU gave wrong vectors for this model, so it
is not used. A server without a GPU runs the same model file on `CPU`.

The model gives 1024 numbers per text; it was trained so the first ones carry most of the
meaning (Matryoshka), so we keep the first 768 and rescale to length 1. Questions (Phase 3) must
start with QUERY_PREFIX; passages are embedded as they are.
"""

from pathlib import Path

import numpy as np
import openvino as ov
from tokenizers import Tokenizer

from parakh.db import EMBEDDING_DIM

MODEL_NAME = "mixedbread-ai/mxbai-embed-large-v1"
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "
MAX_TOKENS = 512  # the model reads no more; longer passages are embedded from their first 512
BATCH = 256  # passages per database round trip (embed_missing commits after each)
GPU_BATCH = 16  # passages per model call
# Each batch is padded up to the smallest of these widths that fits its longest text. A model
# compiled for fixed shapes is fast and stable on the iGPU; letting every batch have its own
# width made the GPU plugin compile new kernels again and again (slow) and crashed reading output.
WIDTHS = (128, 256, 384, 512)


class Embedder:
    def __init__(self, model_dir: Path, device: str = "GPU"):
        self.tokenizer = Tokenizer.from_file(str(model_dir / "tokenizer.json"))
        self.tokenizer.enable_truncation(MAX_TOKENS)
        self.pad_id = self.tokenizer.token_to_id("[PAD]")
        core = ov.Core()
        # One compiled model per width, each with a few requests so batches overlap on the GPU.
        self.requests = {}
        for width in WIDTHS:
            model = core.read_model(model_dir / "openvino_model.xml")
            model.reshape({i.get_any_name(): [GPU_BATCH, width] for i in model.inputs})
            compiled = core.compile_model(model, device, {"PERFORMANCE_HINT": "THROUGHPUT"})
            n = compiled.get_property("OPTIMAL_NUMBER_OF_INFER_REQUESTS")
            self.requests[width] = [compiled.create_infer_request() for _ in range(n)]

    def __call__(self, texts: list[str]) -> list[list[float]]:
        encoded = [e.ids for e in self.tokenizer.encode_batch(texts)]
        # Batch texts of similar length together, so most batches fit a narrow width. Padding
        # is masked out (it doesn't change a vector), but it still costs time.
        order = sorted(range(len(texts)), key=lambda i: len(encoded[i]))
        out = np.empty((len(texts), EMBEDDING_DIM), dtype=np.float32)
        in_flight = {}  # (width, request index) -> rows that request is computing

        def collect(key):
            request = self.requests[key[0]][key[1]]
            request.wait()
            rows = in_flight.pop(key)
            # First token ([CLS]) of each real row, first 768 numbers; copied into `out`.
            out[rows] = request.get_output_tensor(0).data[: len(rows), 0, :EMBEDDING_DIM]

        for k, start in enumerate(range(0, len(texts), GPU_BATCH)):
            rows = order[start : start + GPU_BATCH]
            longest = max(len(encoded[i]) for i in rows)
            width = next(w for w in WIDTHS if w >= longest)
            ids = np.full((GPU_BATCH, width), self.pad_id, dtype=np.int64)
            for r, i in enumerate(rows):
                ids[r, : len(encoded[i])] = encoded[i]
            key = (width, k % len(self.requests[width]))
            if key in in_flight:  # that request is still busy with an earlier batch
                collect(key)
            self.requests[width][key[1]].start_async(
                {
                    "input_ids": ids,
                    "attention_mask": (ids != self.pad_id).astype(np.int64),
                    "token_type_ids": np.zeros_like(ids),
                }
            )
            in_flight[key] = rows
        for key in list(in_flight):
            collect(key)
        out /= np.linalg.norm(out, axis=1, keepdims=True)
        return out.tolist()
