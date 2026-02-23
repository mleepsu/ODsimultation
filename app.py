"""Streamlit MVP for learning support with heuristic guardrails."""

from __future__ import annotations

import time
import uuid

import streamlit as st

from db import init_db
from gemini_client import GeminiClient, GeminiClientError
from guardrails import decide_intervention
from logger import export_session_csv, export_session_json, now_iso, save_turn_log
from metrics import compute_scores
from prompts import TASK_GUIDES, build_system_prompt

st.set_page_config(page_title="학습 가드레일 MVP", page_icon="🧠", layout="wide")

init_db()

if "session_id" not in st.session_state:
    st.session_state.session_id = str(uuid.uuid4())
if "messages" not in st.session_state:
    st.session_state.messages = []
if "scores" not in st.session_state:
    st.session_state.scores = {"dependence": 0.0, "offloading": 0.0, "debt": 0.0}
if "last_intervention" not in st.session_state:
    st.session_state.last_intervention = "L0"
if "intervention_history" not in st.session_state:
    st.session_state.intervention_history = []

st.title("🧠 AI 과의존 가드레일 학습 도우미 (MVP)")

with st.sidebar:
    st.header("Gemini 연결")
    api_key = st.text_input("Gemini API Key", type="password", key="gemini_api_key")
    st.caption("키는 세션 상태에만 저장되고 디스크/DB에 저장되지 않습니다.")
    if st.button("연결 테스트"):
        if not api_key:
            st.warning("API Key를 먼저 입력해 주세요.")
        else:
            try:
                GeminiClient(api_key).ping()
                st.success("연결 성공!")
            except GeminiClientError as err:
                st.error(str(err))

    st.markdown("---")
    st.subheader("세션 로그 다운로드")
    csv_data = export_session_csv(st.session_state.session_id)
    json_data = export_session_json(st.session_state.session_id)
    st.download_button(
        "CSV 다운로드",
        data=csv_data,
        file_name=f"session_{st.session_state.session_id}.csv",
        mime="text/csv",
    )
    st.download_button(
        "JSON 다운로드",
        data=json_data,
        file_name=f"session_{st.session_state.session_id}.json",
        mime="application/json",
    )

col1, col2 = st.columns([2, 1])

with col1:
    task_type = st.selectbox("과제 유형 선택", options=list(TASK_GUIDES.keys()))
    st.info(TASK_GUIDES[task_type])

    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    prompt = st.chat_input("질문/시도한 풀이를 입력해 주세요")

with col2:
    st.subheader("실시간 위험 점수")
    st.metric("AI 과의존", f"{st.session_state.scores['dependence']:.1f}")
    st.metric("인지 오프로딩", f"{st.session_state.scores['offloading']:.1f}")
    st.metric("인지 부채", f"{st.session_state.scores['debt']:.1f}")
    st.write(f"현재 개입 레벨: **{st.session_state.last_intervention}**")

if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    if not api_key:
        with st.chat_message("assistant"):
            st.error("먼저 사이드바에 API Key를 입력해 주세요.")
    else:
        recent_user_messages = [m["content"] for m in st.session_state.messages if m["role"] == "user"][:-1]
        st.session_state.scores = compute_scores(
            user_message=prompt,
            recent_user_messages=recent_user_messages,
            prev_scores=st.session_state.scores,
            prev_intervention_level=st.session_state.last_intervention,
        )
        decision = decide_intervention(st.session_state.scores)
        st.session_state.last_intervention = decision.level
        st.session_state.intervention_history.append(decision.level)

        system_prompt = build_system_prompt(task_type=task_type, level=decision.level)

        with st.chat_message("assistant"):
            st.caption(f"개입 이유: {decision.reason}")
            placeholder = st.empty()
            rendered = ""

            try:
                client = GeminiClient(api_key)
                stream = client.stream_generate(system_prompt=system_prompt, user_message=prompt)
                try:
                    while True:
                        piece = next(stream)
                        rendered += piece
                        placeholder.markdown(rendered)
                except StopIteration as stop:
                    response = stop.value
            except GeminiClientError as err:
                rendered = f"⚠️ {err}"
                placeholder.markdown(rendered)
                response = None
            except Exception:
                rendered = "⚠️ 응답 스트리밍이 원활하지 않아 준-스트리밍으로 전환합니다."
                placeholder.markdown(rendered)
                time.sleep(0.4)
                rendered = "문제가 생겼어요. 다시 시도해 주세요."
                placeholder.markdown(rendered)
                response = None

        st.session_state.messages.append({"role": "assistant", "content": rendered})

        save_turn_log(
            {
                "timestamp": now_iso(),
                "session_id": st.session_state.session_id,
                "task_type": task_type,
                "user_message": prompt,
                "ai_message": rendered,
                "tokens_in": None if response is None else response.tokens_in,
                "tokens_out": None if response is None else response.tokens_out,
                "latency_ms": None if response is None else response.latency_ms,
                "risk_scores": st.session_state.scores,
                "intervention_level": decision.level,
                "intervention_reason": decision.reason,
            }
        )
