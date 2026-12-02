"""Optional Streamlit course demo; never calls the teacher API or trains models."""

from __future__ import annotations

import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    import streamlit as st

    from tinymath.demo import (
        load_teacher_pilot,
        load_validation_results,
        load_wsp_results,
        model_source,
    )
    from tinymath.eval.prompts import build_messages, render
    from tinymath.eval.scorer import extract_answer

    st.set_page_config(page_title="TinyMath", page_icon="∑", layout="centered")
    st.title("TinyMath")
    st.caption("Small-model mathematical reasoning experiments")
    solve, compare, results = st.tabs(["Math Solver", "Compare Models", "Experiment Results"])

    @st.cache_resource(show_spinner="Loading the selected local model…")
    def load_model(source: str):
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer

        revision = None if Path(source).is_dir() else "a10cc1512eabd3dde888204e902eca88bddb4951"
        device = (
            "cuda" if torch.cuda.is_available()
            else "mps" if torch.backends.mps.is_available()
            else "cpu"
        )
        dtype = torch.float16 if device == "cuda" else torch.float32
        tokenizer = AutoTokenizer.from_pretrained(source, revision=revision, local_files_only=True)
        model = AutoModelForCausalLM.from_pretrained(
            source, revision=revision, dtype=dtype, attn_implementation="eager",
            trust_remote_code=False, local_files_only=True,
        )
        model.to(device).eval()
        return tokenizer, model, device

    def generate(question: str, selection: str):
        source = model_source(ROOT, selection)
        if source is None:
            raise FileNotFoundError(f"{selection} checkpoint is unavailable.")
        tokenizer, model, device = load_model(source)
        messages = build_messages("zero_shot", question, system="default")
        prompt = render(tokenizer, messages, system="default")
        inputs = tokenizer(prompt, return_tensors="pt", add_special_tokens=False).to(device)
        started = time.perf_counter()
        import torch
        with torch.inference_mode():
            output = model.generate(**inputs, do_sample=False, max_new_tokens=512,
                                    eos_token_id=tokenizer.eos_token_id,
                                    pad_token_id=tokenizer.pad_token_id)
        elapsed = time.perf_counter() - started
        generated = output[0, inputs["input_ids"].shape[1]:]
        text = tokenizer.decode(generated, skip_special_tokens=True)
        return text, extract_answer(text).answer, int(generated.numel()), elapsed

    models = ["Original SmolLM2", "Human SFT (V2)", "Raw Luna distillation (V3b)"]
    with solve:
        selection = st.selectbox("Model", models)
        question = st.text_area("Math question", height=130)
        if selection != "Original SmolLM2" and model_source(ROOT, selection) is None:
            st.info("Checkpoint unavailable. No trained model result is substituted.")
        if st.button("Solve", type="primary"):
            if not question.strip():
                st.warning("Enter a math question first.")
            else:
                try:
                    text, answer, count, elapsed = generate(question, selection)
                    st.markdown("**Generated solution**")
                    st.write(text)
                    st.metric("Extracted final answer", answer or "No valid explicit answer")
                    st.caption(f"{count} generated tokens · {elapsed:.2f} seconds")
                except Exception as exc:
                    st.error(f"Inference unavailable: {exc}")

    with compare:
        question = st.text_area("Question to compare", key="compare_question", height=110)
        selected = st.multiselect("Models to compare", models, default=[models[0]])
        if st.button("Compare selected models") and question.strip():
            for name in selected:
                st.subheader(name)
                try:
                    text, answer, count, elapsed = generate(question, name)
                    st.write(text)
                    st.caption(f"Answer: {answer or 'none'} · {count} tokens · {elapsed:.2f}s")
                except Exception as exc:
                    st.info(str(exc))

    with results:
        st.subheader("GSM8K validation baselines")
        baseline = load_validation_results(ROOT)
        if baseline:
            st.dataframe(baseline, hide_index=True, width="stretch")
        else:
            st.info("No committed baseline RunLogs were found.")
        pilot = load_teacher_pilot(ROOT)
        st.subheader("GPT-6 Luna teacher pilot")
        pilot_fields = {"correct", "extractable", "settled_cost", "elapsed", "pass_at_k"}
        if pilot and pilot_fields <= pilot.keys():
            for column, label, field in zip(
                st.columns(3), ("Correct", "Extractable", "Settled cost"),
                ("correct", "extractable", "settled_cost"),
            ):
                column.metric(label, pilot[field])
            st.caption(f"Elapsed: {pilot['elapsed']} · Pass@1–4: {pilot['pass_at_k']}")
            st.caption("Source: teacher pilot report. Full generation is pending.")
        else:
            st.info("Teacher pilot aggregate is not available.")
        st.subheader("V-WSP CPU calibration")
        wsp = load_wsp_results(ROOT)
        if wsp:
            st.dataframe(wsp, hide_index=True, width="stretch")
            st.caption(
                "50 training calibration questions; C0 was selected by the frozen accuracy-first "
                "rule. This is not validation or test performance."
            )
        else:
            st.info("WSP aggregate evidence is not present in this checkout.")
        st.caption("V2/V3b training and final GSM8K evaluation are pending.")


if __name__ == "__main__":
    main()
