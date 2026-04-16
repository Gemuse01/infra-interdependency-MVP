
import pandas as pd
import streamlit as st
import networkx as nx
import plotly.graph_objects as go
from pathlib import Path
import re

st.set_page_config(page_title="Infra Interdependency MVP", layout="wide")

DATA_DIR = Path(__file__).parent / "data"

@st.cache_data
def load_data():
    statements = pd.read_csv(DATA_DIR / "statements.csv")
    actor_edges = pd.read_csv(DATA_DIR / "actor_infra_edges.csv")
    di_edges = pd.read_csv(DATA_DIR / "di_edges.csv")
    metrics = pd.read_csv(DATA_DIR / "infra_metrics.csv")
    return statements, actor_edges, di_edges, metrics

statements, actor_edges, di_edges, metrics = load_data()

def simple_score(question: str, text: str) -> int:
    q_tokens = [t for t in re.findall(r"[가-힣A-Za-z0-9]+", question.lower()) if len(t) > 1]
    t_low = text.lower()
    return sum(1 for tok in q_tokens if tok in t_low)

def retrieve_statements(question: str, top_k: int = 5):
    df = statements.copy()
    df["score"] = df["raw_text"].apply(lambda x: simple_score(question, x))
    boost_terms = df["infrastructure"].apply(lambda x: 2 if x in question else 0) + df["actor"].apply(lambda x: 1 if x in question else 0)
    df["score"] = df["score"] + boost_terms
    return df.sort_values(["score", "statement_id"], ascending=[False, True]).head(top_k)

def get_infra_context(infra: str):
    related_statements = statements[statements["infrastructure"] == infra].copy()
    related_actors = sorted(related_statements["actor"].unique().tolist())
    di_out = di_edges[di_edges["infra_i"] == infra].copy()
    di_in = di_edges[di_edges["infra_j"] == infra].copy()
    di_in = di_in.rename(columns={"infra_i": "infra_j", "infra_j": "infra_i"})
    di_combined = pd.concat([di_out, di_in], ignore_index=True)
    di_combined["neighbor"] = di_combined.apply(lambda r: r["infra_j"] if r["infra_i"] == infra else r["infra_i"], axis=1)
    di_combined = di_combined.sort_values("di_score", ascending=False)
    metric = metrics[metrics["infrastructure"] == infra]
    return related_statements, related_actors, di_combined, metric

def build_actor_infra_graph(selected_infra=None):
    G = nx.Graph()
    for _, row in actor_edges.iterrows():
        G.add_node(row["actor"], node_type="actor")
        G.add_node(row["infrastructure"], node_type="infra")
        G.add_edge(row["actor"], row["infrastructure"], weight=row["weight"])
    if selected_infra and selected_infra in G:
        nodes = {selected_infra}
        nodes.update(G.neighbors(selected_infra))
        sub = G.subgraph(nodes).copy()
        return sub
    return G

def build_di_graph(selected_infra=None, top_n=8):
    G = nx.Graph()
    for _, row in di_edges.iterrows():
        G.add_node(row["infra_i"], node_type="infra")
        G.add_node(row["infra_j"], node_type="infra")
        G.add_edge(row["infra_i"], row["infra_j"], weight=row["di_score"])
    if selected_infra and selected_infra in G:
        nbrs = sorted(G[selected_infra].items(), key=lambda x: x[1]["weight"], reverse=True)[:top_n]
        nodes = {selected_infra} | {n for n, _ in nbrs}
        sub = G.subgraph(nodes).copy()
        return sub
    return G

def plot_graph(G, title):
    if len(G.nodes) == 0:
        return None
    pos = nx.spring_layout(G, seed=42)
    edge_x, edge_y = [], []
    for e in G.edges():
        x0, y0 = pos[e[0]]
        x1, y1 = pos[e[1]]
        edge_x += [x0, x1, None]
        edge_y += [y0, y1, None]
    edge_trace = go.Scatter(x=edge_x, y=edge_y, line=dict(width=1), hoverinfo="none", mode="lines")

    actor_x, actor_y, actor_text = [], [], []
    infra_x, infra_y, infra_text = [], [], []
    for n, attrs in G.nodes(data=True):
        x, y = pos[n]
        if attrs.get("node_type") == "actor":
            actor_x.append(x); actor_y.append(y); actor_text.append(n)
        else:
            infra_x.append(x); infra_y.append(y); infra_text.append(n)

    traces = [edge_trace]
    if actor_x:
        traces.append(go.Scatter(
            x=actor_x, y=actor_y, mode="markers+text", text=actor_text, textposition="top center",
            marker=dict(size=18, symbol="square"), name="Actor", hoverinfo="text"
        ))
    if infra_x:
        traces.append(go.Scatter(
            x=infra_x, y=infra_y, mode="markers+text", text=infra_text, textposition="top center",
            marker=dict(size=18, symbol="circle"), name="Infrastructure", hoverinfo="text"
        ))
    fig = go.Figure(data=traces)
    fig.update_layout(title=title, showlegend=True, margin=dict(l=10, r=10, t=40, b=10), height=430)
    fig.update_xaxes(visible=False); fig.update_yaxes(visible=False)
    return fig

st.title("Actor–Infrastructure + DI 탐색 MVP")
st.caption("오빠 논문 구조를 바탕으로 만든 synthetic demo. ABDICO의 Actor/Infrastructure, DI, blind spot 탐색 흐름을 반영했습니다.")

with st.sidebar:
    st.header("탐색 모드")
    mode = st.radio("선택", ["질문으로 탐색", "Infrastructure 기준 탐색", "Blind spot 보기"])
    sample_q = st.selectbox(
        "샘플 질문",
        [
            "배수펌프와 관련된 제도 문장과 연결 인프라는 뭐야?",
            "침수 방지시설의 숨은 의존성은 뭐야?",
            "공공하수처리시설이 왜 blind spot 후보야?",
            "홍수조절지와 연결된 연락체계나 안내방송이 있나?"
        ]
    )

if mode == "질문으로 탐색":
    question = st.text_input("질문 입력", value=sample_q)
    results = retrieve_statements(question, top_k=6)
    st.subheader("1) 검색된 제도 문장")
    st.dataframe(results[["statement_id","document_name","clause_id","actor","infrastructure","score","raw_text"]], use_container_width=True, hide_index=True)

    inferred_infra = results["infrastructure"].dropna().tolist()
    unique_infra = []
    for item in inferred_infra:
        if item not in unique_infra:
            unique_infra.append(item)

    st.subheader("2) 요약")
    if not unique_infra:
        st.info("관련 인프라를 찾지 못했습니다.")
    else:
        top_infra = unique_infra[0]
        rel_statements, rel_actors, di_combined, metric = get_infra_context(top_infra)
        summary = f"질문과 가장 가까운 핵심 인프라는 **{top_infra}** 입니다. "
        if rel_actors:
            summary += f"이 인프라는 주로 **{', '.join(rel_actors[:4])}** 와 연결됩니다. "
        if len(di_combined) > 0:
            neighbors = di_combined['neighbor'].head(3).tolist()
            summary += f"DI 상 상위 연관 인프라는 **{', '.join(neighbors)}** 입니다. "
        if len(metric) > 0:
            dz = float(metric.iloc[0]['delta_z_degree'])
            summary += f"ΔZ는 **{dz:.3f}** 입니다."
        st.markdown(summary)

        c1, c2 = st.columns(2)
        with c1:
            fig1 = plot_graph(build_actor_infra_graph(top_infra), f"{top_infra} 주변 Actor–Infrastructure")
            if fig1: st.plotly_chart(fig1, use_container_width=True)
        with c2:
            fig2 = plot_graph(build_di_graph(top_infra), f"{top_infra} 주변 DI 그래프")
            if fig2: st.plotly_chart(fig2, use_container_width=True)

elif mode == "Infrastructure 기준 탐색":
    infra_list = sorted(statements["infrastructure"].unique().tolist())
    infra = st.selectbox("Infrastructure 선택", infra_list, index=infra_list.index("배수펌프") if "배수펌프" in infra_list else 0)
    rel_statements, rel_actors, di_combined, metric = get_infra_context(infra)

    left, right = st.columns([1,1])
    with left:
        st.subheader("연결된 Actor")
        if rel_actors:
            st.write(", ".join(rel_actors))
        else:
            st.write("없음")
        st.subheader("관련 문장")
        st.dataframe(rel_statements[["document_name","clause_id","actor","raw_text"]], use_container_width=True, hide_index=True)

    with right:
        st.subheader("DI 상 연관 Infrastructure")
        if len(di_combined) > 0:
            st.dataframe(di_combined[["neighbor","di_score","source"]].head(10), use_container_width=True, hide_index=True)
        else:
            st.write("없음")
        st.subheader("Blind spot 지표")
        if len(metric) > 0:
            st.dataframe(metric, use_container_width=True, hide_index=True)
        else:
            st.write("지표 없음")

    c1, c2 = st.columns(2)
    with c1:
        fig1 = plot_graph(build_actor_infra_graph(infra), f"{infra} 주변 Actor–Infrastructure")
        if fig1: st.plotly_chart(fig1, use_container_width=True)
    with c2:
        fig2 = plot_graph(build_di_graph(infra), f"{infra} 주변 DI 그래프")
        if fig2: st.plotly_chart(fig2, use_container_width=True)

else:
    st.subheader("Blind spot 후보")
    blind = metrics.sort_values("delta_z_degree", ascending=False).copy()
    st.dataframe(blind, use_container_width=True, hide_index=True)

    picked = st.selectbox("후보 상세 보기", blind["infrastructure"].tolist(), index=0)
    rel_statements, rel_actors, di_combined, metric = get_infra_context(picked)
    st.markdown(f"**{picked}** 의 관련 Actor: {', '.join(rel_actors) if rel_actors else '없음'}")
    c1, c2 = st.columns(2)
    with c1:
        st.dataframe(rel_statements[["document_name","clause_id","raw_text"]], use_container_width=True, hide_index=True)
    with c2:
        st.dataframe(di_combined[["neighbor","di_score","source"]].head(10), use_container_width=True, hide_index=True)

st.markdown("---")
st.caption("이 MVP는 synthetic data 기반이며, 논문 전체 계산 엔진(meta-path/Modified PathSim 재계산) 대신 논문 구조와 예시 결과를 반영한 탐색 데모입니다.")
