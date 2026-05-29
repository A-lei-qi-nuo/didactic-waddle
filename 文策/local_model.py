import glob
import json
import os
from collections import OrderedDict
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple, cast

APP_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_LOCAL_MODEL_DIR = os.path.join(APP_DIR, "local_model")
DEFAULT_BASE_MODEL = "gpt2"
DEFAULT_MAX_LENGTH = 768


def _import_transformers() -> tuple:
    from transformers import (
        AutoModelForCausalLM,
        AutoTokenizer,
        DataCollatorForLanguageModeling,
        Trainer,
        TrainingArguments,
    )

    return AutoModelForCausalLM, AutoTokenizer, DataCollatorForLanguageModeling, Trainer, TrainingArguments


def _import_torch():
    import torch

    return torch

TokenizerType = Any
ModelType = Any


@dataclass
class LocalModelConfig:
    base_model: str = DEFAULT_BASE_MODEL
    output_dir: str = DEFAULT_LOCAL_MODEL_DIR
    epochs: int = 2
    batch_size: int = 2
    learning_rate: float = 5e-5
    max_length: int = DEFAULT_MAX_LENGTH
    device: Optional[str] = None
    pad_token: Optional[str] = None


class ChatHistoryDataset:
    def __init__(self, examples: List[Dict[str, List[int]]]):
        self.examples = examples

    def __len__(self):
        return len(self.examples)

    def __getitem__(self, idx):
        return self.examples[idx]


def make_chat_pairs(history_dir: str) -> List[Dict[str, str]]:
    examples = []
    if not os.path.exists(history_dir):
        return examples

    history_files = glob.glob(os.path.join(history_dir, "chat_*.json"))
    for history_file in sorted(history_files):
        try:
            with open(history_file, "r", encoding="utf-8") as f:
                session = json.load(f)
        except Exception:
            continue

        messages = session.get("messages", [])
        last_user = None
        for message in messages:
            role = message.get("role")
            content = message.get("content", "").strip()
            if not content:
                continue
            if role == "user":
                last_user = content
            elif role == "assistant" and last_user:
                prompt = f"用户: {last_user}\n助手:"
                response = f" {content}"
                examples.append({"prompt": prompt, "response": response})
                last_user = None
    return examples


def build_dataset(history_dir: str, tokenizer: TokenizerType, max_length: int = DEFAULT_MAX_LENGTH) -> ChatHistoryDataset:
    records = make_chat_pairs(history_dir)
    examples = []
    for record in records:
        text = record["prompt"] + record["response"] + tokenizer.eos_token  # type: ignore[attr-defined]
        encoded = tokenizer(text, truncation=True, max_length=max_length, padding=False)  # type: ignore[call-arg]
        input_ids = encoded["input_ids"]
        attention_mask = encoded["attention_mask"]
        if len(input_ids) < 2:
            continue
        examples.append({"input_ids": input_ids, "attention_mask": attention_mask, "labels": input_ids})
    return ChatHistoryDataset(examples)


def prepare_tokenizer(model_name: str, pad_token: Optional[str] = None) -> TokenizerType:
    _, AutoTokenizer, _, _, _ = _import_transformers()
    tokenizer = AutoTokenizer.from_pretrained(model_name)  # type: ignore[assignment]
    if tokenizer.pad_token is None:  # type: ignore[attr-defined]
        tokenizer.pad_token = tokenizer.eos_token  # type: ignore[attr-defined]
    if pad_token:
        tokenizer.pad_token = pad_token  # type: ignore[attr-defined]
    return tokenizer


def prepare_model(model_name: str, device: str) -> ModelType:
    AutoModelForCausalLM, _, _, _, _ = _import_transformers()
    model = cast(ModelType, AutoModelForCausalLM.from_pretrained(model_name))
    model.config.pad_token_id = model.config.eos_token_id  # type: ignore[attr-defined]
    return cast(ModelType, model.to(device))


def train_local_model(
    history_dir: str,
    output_dir: str = DEFAULT_LOCAL_MODEL_DIR,
    base_model: str = DEFAULT_BASE_MODEL,
    epochs: int = 2,
    batch_size: int = 2,
    learning_rate: float = 5e-5,
    max_length: int = DEFAULT_MAX_LENGTH,
    device: Optional[str] = None,
    save_steps: int = 1000,
    logging_steps: int = 50,
) -> str:
    torch = _import_torch()
    _, _, DataCollatorForLanguageModeling, Trainer, TrainingArguments = _import_transformers()

    device = device or ("cuda" if torch.cuda.is_available() else "cpu")
    tokenizer = prepare_tokenizer(base_model)
    dataset = build_dataset(history_dir, tokenizer, max_length=max_length)
    if len(dataset) == 0:
        raise ValueError("未找到可用于训练的对话历史数据，请先保存会话记录到 chat_history/。")

    model = prepare_model(base_model, device)
    data_collator = DataCollatorForLanguageModeling(tokenizer=tokenizer, mlm=False)
    os.makedirs(output_dir, exist_ok=True)

    training_args = TrainingArguments(
        output_dir=output_dir,
        overwrite_output_dir=True,  # type: ignore[call-arg]
        num_train_epochs=epochs,
        per_device_train_batch_size=batch_size,
        learning_rate=learning_rate,
        logging_steps=logging_steps,
        save_steps=save_steps,
        save_total_limit=2,
        fp16=torch.cuda.is_available(),
        evaluation_strategy="no",  # type: ignore[call-arg]
        report_to=[],
    )

    trainer = Trainer(
        model=model,
        tokenizer=tokenizer,  # type: ignore[call-arg]
        args=training_args,
        train_dataset=dataset,
        data_collator=data_collator,
    )

    trainer.train()
    trainer.save_model(output_dir)
    tokenizer.save_pretrained(output_dir)  # type: ignore[attr-defined]

    return output_dir


MAX_LOCAL_MODEL_CACHE_SIZE = 2

_local_generation_cache: "OrderedDict[str, Dict[str, object]]" = OrderedDict()


def load_generation_model(model_dir: str, device: Optional[str] = None) -> Tuple[TokenizerType, ModelType]:
    torch = _import_torch()
    AutoModelForCausalLM, _, _, _, _ = _import_transformers()
    device = device or ("cuda" if torch.cuda.is_available() else "cpu")
    cache = _local_generation_cache.get(model_dir)
    if cache and cache.get("device") == device:
        _local_generation_cache.move_to_end(model_dir)
        return cache["tokenizer"], cache["model"]

    if model_dir in _local_generation_cache:
        _local_generation_cache.pop(model_dir, None)

    tokenizer = prepare_tokenizer(model_dir)
    model = cast(ModelType, AutoModelForCausalLM.from_pretrained(model_dir))
    model = cast(ModelType, model.to(device))
    model.eval()

    while len(_local_generation_cache) >= MAX_LOCAL_MODEL_CACHE_SIZE:
        evicted_dir, evicted = _local_generation_cache.popitem(last=False)
        evicted_model = evicted.get("model")
        if evicted_model is not None:
            try:
                cast(Any, evicted_model).to("cpu")
            except Exception:
                pass

    _local_generation_cache[model_dir] = {"tokenizer": tokenizer, "model": model, "device": device}
    return tokenizer, model


def generate_with_local_model(
    model_dir: str,
    prompt: str,
    max_new_tokens: int = 128,
    temperature: float = 0.8,
    top_p: float = 0.9,
    device: Optional[str] = None,
) -> str:
    torch = _import_torch()
    tokenizer, model = load_generation_model(model_dir, device=device)
    inputs = tokenizer(prompt, return_tensors="pt", truncation=True, max_length=DEFAULT_MAX_LENGTH)
    inputs = cast(Any, inputs).to(model.device)
    output = model.generate(  # type: ignore[call-arg]
        **inputs,
        max_new_tokens=max_new_tokens,
        temperature=temperature,
        top_p=top_p,
        do_sample=True,
        pad_token_id=tokenizer.eos_token_id,  # type: ignore[attr-defined]
        eos_token_id=tokenizer.eos_token_id,  # type: ignore[attr-defined]
    )
    text = tokenizer.decode(output[0], skip_special_tokens=True)  # type: ignore[call-arg]
    return text[len(prompt) :].strip()
