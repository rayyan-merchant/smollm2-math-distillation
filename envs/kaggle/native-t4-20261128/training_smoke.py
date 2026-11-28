"""Synthetic environment smoke only: random tiny model, no downloaded weights/data."""

import argparse
import hashlib
import importlib.metadata
import inspect
import json
import math
import traceback
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--scratch", type=Path, required=True)
    args = parser.parse_args()
    report = {
        "status": "FAILED",
        "scope": "synthetic_environment_smoke_only",
        "downloaded_model_weights": False,
        "benchmark_data_read": False,
        "canonical_evaluator_qualified": False,
    }
    try:
        import bitsandbytes as bnb
        import mlflow
        import torch
        from datasets import Dataset
        from math_verify import parse
        from tokenizers import Tokenizer, models, pre_tokenizers
        from transformers import AutoModelForCausalLM, LlamaConfig, PreTrainedTokenizerFast
        from trl import SFTConfig, SFTTrainer

        assert mlflow.__version__ == "3.18.0" and parse("$2$")
        assert torch.cuda.is_available() and torch.cuda.device_count() == 1
        assert torch.cuda.get_device_name(0) == "Tesla T4"
        report["visible_compute_devices"] = 1
        report["allocated_physical_devices"] = 2
        report["versions"] = {
            p: importlib.metadata.version(p)
            for p in [
                "torch",
                "transformers",
                "tokenizers",
                "numpy",
                "trl",
                "datasets",
                "accelerate",
                "bitsandbytes",
                "mlflow",
                "math-verify",
                "ruff",
            ]
        }
        config_kwargs = dict(
            output_dir=str(args.scratch),
            max_steps=2,
            per_device_train_batch_size=1,
            gradient_accumulation_steps=1,
            learning_rate=1e-3,
            max_length=32,
            completion_only_loss=True,
            assistant_only_loss=False,
            packing=False,
            padding_free=False,
            gradient_checkpointing=False,
            fp16=True,
            bf16=False,
            torch_compile=False,
            save_strategy="no",
            eval_strategy="no",
            logging_strategy="no",
            report_to="none",
            disable_tqdm=True,
            seed=0,
            data_seed=0,
            optim="adamw_torch",
            dataset_num_proc=1,
        )
        parameters = inspect.signature(SFTConfig).parameters
        assert set(config_kwargs) <= set(parameters), "SFTConfig API differs from reviewed call"
        assert "processing_class" in inspect.signature(SFTTrainer).parameters
        report["SFTConfig_signature"] = str(inspect.signature(SFTConfig))
        report["SFTTrainer_signature"] = str(inspect.signature(SFTTrainer))
        torch.manual_seed(0)
        vocab = {
            "<pad>": 0,
            "<bos>": 1,
            "<eos>": 2,
            "<unk>": 3,
            "alpha": 4,
            "beta": 5,
            "gamma": 6,
            "delta": 7,
        }
        raw_tokenizer = Tokenizer(models.WordLevel(vocab, unk_token="<unk>"))
        raw_tokenizer.pre_tokenizer = pre_tokenizers.WhitespaceSplit()
        tokenizer = PreTrainedTokenizerFast(
            tokenizer_object=raw_tokenizer,
            pad_token="<pad>",
            bos_token="<bos>",
            eos_token="<eos>",
            unk_token="<unk>",
        )
        examples = [
            {"prompt": "alpha beta ", "completion": "gamma <eos>"},
            {"prompt": "beta ", "completion": "delta <eos>"},
        ]
        dataset = Dataset.from_list(examples)
        config = LlamaConfig(
            vocab_size=32,
            hidden_size=32,
            intermediate_size=64,
            num_hidden_layers=1,
            num_attention_heads=2,
            num_key_value_heads=2,
            max_position_embeddings=64,
            bos_token_id=1,
            eos_token_id=2,
            pad_token_id=0,
            use_cache=False,
        )
        model = AutoModelForCausalLM.from_config(config, attn_implementation="eager")
        trainer = SFTTrainer(
            model=model,
            args=SFTConfig(**config_kwargs),
            train_dataset=dataset,
            processing_class=tokenizer,
        )
        batch = trainer.data_collator([trainer.train_dataset[i] for i in range(2)])
        for i, example in enumerate(examples):
            prefix = len(tokenizer(example["prompt"], add_special_tokens=False)["input_ids"])
            count = int(batch["attention_mask"][i].sum())
            assert bool((batch["labels"][i, :prefix] == -100).all())
            assert bool((batch["labels"][i, prefix:count] != -100).any())
            assert int(batch["labels"][i, count - 1]) == tokenizer.eos_token_id
            assert bool((batch["labels"][i, count:] == -100).all())
        report["completion_only_mask_and_supervised_EOS_verified"] = True
        assert next(model.parameters()).device.type == "cuda"
        before = next(model.parameters()).detach().cpu().numpy().tobytes()
        result = trainer.train()
        torch.cuda.synchronize()
        after = next(model.parameters()).detach().cpu().numpy().tobytes()
        assert trainer.state.global_step == 2 and math.isfinite(result.training_loss)
        assert hashlib.sha256(before).hexdigest() != hashlib.sha256(after).hexdigest()
        report.update(
            global_steps=trainer.state.global_step,
            synthetic_loss=result.training_loss,
            parameters_updated=True,
            training_autocast="float16",
            parameter_dtype=str(next(model.parameters()).dtype),
            random_model_parameters=sum(p.numel() for p in model.parameters()),
        )
        parameter = torch.nn.Parameter(torch.ones(8192, device="cuda"))
        optimizer = bnb.optim.AdamW8bit([parameter], lr=1e-3)
        old = parameter.detach().clone()
        parameter.grad = torch.ones_like(parameter)
        optimizer.step()
        torch.cuda.synchronize()
        assert bool(torch.isfinite(parameter).all()) and not torch.equal(old, parameter)
        report["bitsandbytes_GPU_optimizer_step_verified"] = True
        report["status"] = "PASSED"
    except Exception as error:
        report["error_type"] = type(error).__name__
        report["error"] = str(error)
        report["traceback"] = traceback.format_exc()
    args.out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    raise SystemExit(0 if report["status"] == "PASSED" else 2)


if __name__ == "__main__":
    main()
