import json
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

APP_DIR = os.path.dirname(os.path.abspath(__file__))
MEMORY_DIR = os.path.join(APP_DIR, "memory_store")
DEFAULT_EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"


def _import_torch():
    import torch

    return torch


def _import_transformers() -> tuple:
    from transformers import AutoModel, AutoTokenizer

    return AutoModel, AutoTokenizer


def ensure_memory_dir():
    os.makedirs(MEMORY_DIR, exist_ok=True)


def normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def tokenize_text(text: str) -> List[str]:
    text = normalize_text(text)
    return [token for token in re.findall(r"[\u4e00-\u9fffA-Za-z0-9]+", text) if len(token) > 1]


def compute_text_similarity(text_a: str, text_b: str) -> float:
    tokens_a = set(tokenize_text(text_a))
    tokens_b = set(tokenize_text(text_b))
    if not tokens_a or not tokens_b:
        return 0.0
    intersection = tokens_a & tokens_b
    union = tokens_a | tokens_b
    return len(intersection) / max(len(union), 1)


class EmbeddingClient:
    def __init__(self, model_name: str = DEFAULT_EMBEDDING_MODEL, device: Optional[str] = None):
        torch = _import_torch()
        AutoModel, AutoTokenizer = _import_transformers()
        self.model_name = model_name
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.tokenizer = AutoTokenizer.from_pretrained(self.model_name, use_fast=True)
        self.model = AutoModel.from_pretrained(self.model_name).to(self.device)
        self.model.eval()

    @staticmethod
    def mean_pooling(model_output, attention_mask):
        torch = _import_torch()
        token_embeddings = model_output.last_hidden_state
        input_mask_expanded = attention_mask.unsqueeze(-1).expand(token_embeddings.size()).float()
        return torch.sum(token_embeddings * input_mask_expanded, 1) / torch.clamp(input_mask_expanded.sum(1), min=1e-9)

    def embed_texts(self, texts: List[str]) -> Any:
        torch = _import_torch()
        if not texts:
            return torch.empty((0, self.model.config.hidden_size), device=self.device)
        encoded = self.tokenizer(texts, padding=True, truncation=True, return_tensors="pt", max_length=512)
        encoded = {k: v.to(self.device) for k, v in encoded.items()}
        with torch.no_grad():
            output = self.model(**encoded)
        embeddings = self.mean_pooling(output, encoded["attention_mask"])
        return embeddings.cpu()


def save_memory_record(session_id: str, session_data: Dict) -> str:
    ensure_memory_dir()
    memory_path = os.path.join(MEMORY_DIR, f"memory_{session_id}.json")
    try:
        with open(memory_path, "w", encoding="utf-8") as f:
            json.dump(session_data, f, ensure_ascii=False, indent=2, default=str)
    except Exception as e:
        raise RuntimeError(f"保存记忆记录失败: {e}")
    return memory_path


def list_memory_files() -> List[str]:
    ensure_memory_dir()
    return sorted([
        os.path.join(MEMORY_DIR, fname)
        for fname in os.listdir(MEMORY_DIR)
        if fname.endswith(".json")
    ], reverse=True)


def count_memory_entries() -> int:
    return len(list_memory_files())


def retrieve_relevant_memory(query: str, max_entries: int = 3, use_embeddings: bool = False) -> str:
    if not query:
        return ""
    memory_files = list_memory_files()
    if not memory_files:
        return ""

    candidates = []
    for memory_path in memory_files:
        try:
            with open(memory_path, "r", encoding="utf-8") as f:
                session = json.load(f)
        except Exception:
            continue

        for message in session.get("messages", []):
            content = message.get("content", "")
            if not content:
                continue
            score = compute_text_similarity(query, content)
            candidates.append({
                "score": score,
                "role": message.get("role", "unknown"),
                "content": content,
                "source": os.path.basename(memory_path),
            })

    if use_embeddings:
        try:
            torch = _import_torch()
            embedder = EmbeddingClient()
            query_embedding = embedder.embed_texts([query])[0]
            for candidate in candidates:
                candidate_embedding = embedder.embed_texts([candidate["content"]])[0]
                candidate["score"] = float(torch.nn.functional.cosine_similarity(query_embedding, candidate_embedding, dim=0).item())
        except Exception:
            pass

    candidates = [item for item in candidates if item["score"] > 0]
    candidates.sort(key=lambda x: x["score"], reverse=True)
    top_entries = candidates[:max_entries]
    if not top_entries:
        return ""

    lines = []
    for item in top_entries:
        prefix = "用户" if item["role"] == "user" else "助手" if item["role"] == "assistant" else item["role"]
        lines.append(f"[{prefix}] {item['content']}")
    return "\n\n".join(lines)
