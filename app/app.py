"""Optional Streamlit course demo with an opt-in semantic judge."""

from __future__ import annotations

import os
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for variable, relative in (
    ("TINYMATH_MODEL_PATH", "checkpoints/base-submission"),
    ("TINYMATH_V2_CHECKPOINT", "checkpoints/V2/study/epoch-3"),
    ("TINYMATH_V3B_CHECKPOINT", "checkpoints/V3b/study/epoch-1"),
):
    checkpoint = ROOT / relative
    if (checkpoint / "model.safetensors").is_file():
        os.environ.setdefault(variable, str(checkpoint))


def main() -> None:
    import streamlit as st

    from tinymath.agent.demo import load_demo_key

    judge_ready = load_demo_key(ROOT)

    from tinymath.demo import (
        load_teacher_pilot,
        load_validation_results,
        load_wsp_results,
        model_source,
    )
    from tinymath.eval.prompts import build_messages, render
    from tinymath.eval.scorer import extract_answer

    st.set_page_config(page_title="TinyMath", page_icon="∑", layout="centered")
    st.markdown("""
<style>
.stApp {background:#f5f3ec;color:#292b28}
[data-testid="stHeader"] {background:transparent}
.block-container {max-width:1060px;padding-top:2.5rem;padding-bottom:4rem}
h1,h2,h3 {font-family:Georgia,serif;font-weight:400!important;letter-spacing:-.035em}
h1 {font-size:2.5rem!important} h2 {font-size:1.8rem!important}
p,label,button {font-size:.94rem}
[data-testid="stCaptionContainer"] {color:#73756d}
.stTextArea textarea {background:#fffefa;border:1px solid #deddd4;border-radius:12px;
padding:20px!important;line-height:1.7}
.stButton button {border-radius:8px;border:1px solid #dcdad1;
background:#faf9f4;transition:background .15s}
.stButton button:hover {border-color:#76636b;color:#59434e;background:#eee9e5}
.stButton button[kind="primary"] {background:#59434e;color:white;border-color:#59434e}
[data-testid="stTabs"] [role="tablist"] {gap:28px;border-bottom:1px solid #deddd4}
[data-testid="stTabs"] [role="tab"] {background:transparent;padding:12px 0}
[data-testid="stTabs"] [aria-selected="true"] {color:#59434e}
[data-testid="stMetricValue"] {font-family:Georgia,serif;font-size:2.5rem;color:#59434e}
[data-testid="stExpander"] {border:1px solid #e0ded5;border-radius:8px;background:#faf9f5}
.brand {display:flex;align-items:center;gap:14px;margin-bottom:34px}
.brand-mark {background:#59434e;color:#fff;padding:7px 13px;font:italic 27px Georgia}
.brand-name {font-size:21px;letter-spacing:-.5px}
.brand-sub {color:#74746c;font-size:12px;margin-top:3px}
@media(max-width:640px){.block-container{padding:1.5rem 1rem}
[data-testid="stTabs"] [role="tablist"]{gap:12px}h1{font-size:2rem!important}}
</style>
<div class="brand"><span class="brand-mark">∑</span><div>
<div class="brand-name">TinyMath</div>
<div class="brand-sub">Agentic Mathematical Reasoning</div></div></div>
""", unsafe_allow_html=True)
    st.title("A little model. A considered answer.")
    st.caption("Explore mathematical reasoning, inspect each candidate, and follow the checks.")
    solve, compare, v6, results = st.tabs(
        ["Solver", "Compare", "Agentic solver", "Research"],
    )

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
        question = st.text_area(
            "Your math question", height=170, key="solver_question",
            placeholder="Enter a calculation or word problem with the quantities you know.",
        )
        examples = {
            "Shopping": "Four notebooks cost $3 each. You pay $20. What is your change?",
            "Distance": "A cyclist rides 12 km each hour for 3 hours. How far do they travel?",
            "Fractions": "Three quarters of a class of 24 students are present. How many is that?",
        }
        for column, (label, example) in zip(st.columns(3), examples.items(), strict=True):
            column.button(label, on_click=lambda value=example: st.session_state.update(
                solver_question=value,
            ), width='stretch')
        st.caption("SmolLM2 · 360M parameters · Local inference")
        if selection != "Original SmolLM2" and model_source(ROOT, selection) is None:
            st.info("Checkpoint unavailable. No trained model result is substituted.")
        if st.button("Solve", type="primary"):
            if not question.strip():
                st.warning("Enter a math question first.")
            else:
                try:
                    with st.spinner("Generating the solution…"):
                        text, answer, count, elapsed = generate(question, selection)
                    st.metric("Final answer", answer or "No valid explicit answer")
                    st.caption("Model output · verification is available in Agentic solver")
                    with st.expander("Generated solution", expanded=True):
                        st.write(text)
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

    with v6:
        st.subheader("Solve, check, and select.")
        question = st.text_area(
            "Your math question", key="v6_question", height=170,
            placeholder="Enter a word problem to inspect each candidate and its checks.",
        )
        hybrid = st.checkbox("Use GPT-6 Luna as the semantic judge")
        if hybrid and not judge_ready:
            st.info("Add OPENAI_API_KEY to the server environment or the local .env file.")
        if hybrid:
            st.caption(
                "Running this mode sends your question and C3-eligible generated candidates "
                "to OpenAI for one paid selection-only request."
            )
        st.caption("Frozen V2 · CPU inference · Up to five candidates")
        if st.button("Run solver–verifier") and question.strip():
            from tinymath.agent.demo import solve_hybrid_user_question, solve_user_question

            try:
                solver = solve_hybrid_user_question if hybrid else solve_user_question
                with st.spinner("Generating candidates and checking the reasoning…"):
                    answer = solver(ROOT, question)
            except (RuntimeError, ValueError, OSError) as error:
                st.error(f"Solver–verifier unavailable: {error}")
            else:
                st.metric("Final answer", answer.answer or "No answer")
                st.caption(answer.method.replace("_", " "))
                with st.expander("Candidate comparison"):
                    st.dataframe([
                        {"Candidate": t["candidate_index"] + 1,
                         "Answer": t["answer"] or "No extracted answer",
                         "Rule checks": "Pass" if t["passed"] else "Fail",
                         "C3": "Pass" if t["checks"]["C3"]["passed"] else "Fail"}
                        for t in answer.trace
                    ], hide_index=True, width='stretch')
                st.markdown("#### Verification trace")
                st.caption(
                    "C1 Arithmetic correctness · C2 Answer support · C3 Format and termination"
                )
                for candidate in answer.trace:
                    number = candidate["candidate_index"] + 1
                    if hybrid:
                        if number == answer.selected_index:
                            verdict = "Selected"
                        else:
                            eligible = number in answer.eligible_indices
                            verdict = "C3 eligible" if eligible else "C3 rejected"
                    else:
                        verdict = "Pass" if candidate["passed"] else "Fail"
                    with st.expander(f"Candidate {number} · {verdict}", expanded=False):
                        st.write(candidate["text"])
                        for name, check in candidate["checks"].items():
                            st.write(f"{name} · {'Pass' if check['passed'] else 'Fail'}")
                            st.caption(check["detail"])
                        if not hybrid and not candidate["passed"] and number < answer.n_candidates:
                            st.caption("Check failed. Generated another candidate.")
                st.caption(
                    f"{answer.method.replace('_', ' ')} · {len(answer.trace)} candidates "
                    f"· {answer.total_tokens} generated tokens"
                )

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
            st.caption("Source: teacher pilot report.")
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



if __name__ == "__main__":
    main()
