from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import torch
from peft import LoraConfig, prepare_model_for_kbit_training
from transformers import AutoModelForMultimodalLM, AutoProcessor, BitsAndBytesConfig
from trl import SFTConfig, SFTTrainer

from datasets import load_dataset


def load_yaml(path: str) -> dict:
    import yaml
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))


def make_collator(processor):
    tokenizer = processor.tokenizer
    assistant_header = [
        tokenizer.convert_tokens_to_ids("<|turn|>"),
        tokenizer.convert_tokens_to_ids("model"),
        tokenizer.convert_tokens_to_ids("\n"),
    ]

    def collate_fn(examples):
        texts = [
            processor.apply_chat_template(
                example["messages"], add_generation_prompt=False, tokenize=False
            ).strip()
            for example in examples
        ]
        batch = processor(text=texts, return_tensors="pt", padding=True)
        labels = batch["input_ids"].clone()

        for i, row in enumerate(batch["input_ids"].tolist()):
            start = None
            for idx in range(len(row) - len(assistant_header) + 1):
                if row[idx:idx + len(assistant_header)] == assistant_header:
                    start = idx + len(assistant_header)
                    break
            if start is None:
                labels[i, :] = -100
            else:
                labels[i, :start] = -100

        labels[labels == tokenizer.pad_token_id] = -100
        batch["labels"] = labels
        return batch

    return collate_fn


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="training/config.yaml")
    parser.add_argument("--train", default="datasets/sft_train.jsonl")
    parser.add_argument("--validation", default="datasets/sft_valid.jsonl")
    args = parser.parse_args()

    cfg = load_yaml(args.config)
    train_rows = sum(1 for line in Path(args.train).read_text(encoding="utf-8").splitlines() if line.strip())
    if train_rows < int(cfg["min_train_rows"]):
        raise RuntimeError(f"Refusing to train: {train_rows} rows < min_train_rows={cfg['min_train_rows']}")

    os.environ["TOKENIZERS_PARALLELISM"] = "false"

    model_id = cfg["model_id"]
    processor_id = cfg["instruction_processor_id"]
    dtype = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16

    bnb = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_use_double_quant=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_compute_dtype=dtype,
        bnb_4bit_quant_storage=dtype,
    )

    model = AutoModelForMultimodalLM.from_pretrained(
        model_id,
        dtype=dtype,
        device_map="auto",
        quantization_config=bnb,
    )
    processor = AutoProcessor.from_pretrained(processor_id)
    model.config.use_cache = False
    if torch.cuda.get_device_properties(0).total_memory / 1024**3 > 16:
        model = prepare_model_for_kbit_training(model)

    peft_config = LoraConfig(
        lora_alpha=int(cfg["lora_alpha"]),
        lora_dropout=float(cfg["lora_dropout"]),
        r=int(cfg["lora_r"]),
        bias="none",
        task_type="CAUSAL_LM",
        modules_to_save=["lm_head", "embed_tokens"],
        ensure_weight_tying=True,
    )

    train_ds = load_dataset("json", data_files=args.train, split="train")
    valid_ds = load_dataset("json", data_files=args.validation, split="train")

    training_args = SFTConfig(
        output_dir=cfg["output_dir"],
        max_length=int(cfg["max_length"]),
        num_train_epochs=float(cfg["num_train_epochs"]),
        per_device_train_batch_size=int(cfg["per_device_train_batch_size"]),
        per_device_eval_batch_size=int(cfg["per_device_eval_batch_size"]),
        gradient_accumulation_steps=int(cfg["gradient_accumulation_steps"]),
        learning_rate=float(cfg["learning_rate"]),
        warmup_ratio=float(cfg["warmup_ratio"]),
        weight_decay=float(cfg["weight_decay"]),
        lr_scheduler_type=cfg["lr_scheduler_type"],
        logging_steps=int(cfg["logging_steps"]),
        save_strategy=cfg["save_strategy"],
        eval_strategy=cfg["eval_strategy"],
        save_total_limit=int(cfg["save_total_limit"]),
        bf16=bool(cfg["bf16"]) and dtype == torch.bfloat16,
        fp16=bool(cfg["fp16"]) and dtype == torch.float16,
        gradient_checkpointing=bool(cfg["gradient_checkpointing"]),
        packing=bool(cfg["packing"]),
        seed=int(cfg["seed"]),
        report_to="tensorboard",
        dataset_kwargs={"skip_prepare_dataset": True},
        remove_unused_columns=False,
    )

    trainer = SFTTrainer(
        model=model,
        args=training_args,
        train_dataset=train_ds,
        eval_dataset=valid_ds,
        peft_config=peft_config,
        processing_class=processor,
        data_collator=make_collator(processor),
    )
    trainer.train()
    trainer.save_model(cfg["output_dir"])
    processor.save_pretrained(cfg["output_dir"])
    print(json.dumps({"status": "trained", "output_dir": cfg["output_dir"]}))


if __name__ == "__main__":
    main()
