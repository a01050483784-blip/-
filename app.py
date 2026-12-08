# ============================================================
# B반 메디스토리 · 대시보드 v1
# 질문: 허가 소요 기간이 짧은 의료기기일수록 리콜 위험이 높을까?
# 데이터: FDA 510(k) 허가(2003~2023) + 리콜 + 분류 → merged.csv
# ============================================================

# ===== 0. 기본 설정 (set_page_config는 맨 처음) =====
import streamlit as st
st.set_page_config(page_title="허가의 속도와 리콜 위험", page_icon="🩺", layout="wide")

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

BLUE, GRAY = "#257de0", "#b8c4d0"
Q1, Q3 = 60, 195  # 허가 소요일수 사분위수(제3자 심사 제외 데이터 기준, 고정)
GROUPS = ["단기 (60일 이하)", "중기 (61~195일)", "장기 (196일 이상)"]

# ===== 1. 데이터 읽기 =====
@st.cache_data
def load_data():
    return pd.read_csv("merged.csv", encoding="utf-8-sig")


# ===== 2. 함수 (필터 · KPI · 차트) =====
def add_group(df):
    """허가소요일수를 단기·중기·장기 구간으로 나눈 '소요구간' 열을 붙인다."""
    df = df.copy()
    df["소요구간"] = pd.cut(df["허가소요일수"], [-1, Q1, Q3, float("inf")], labels=GROUPS)
    return df


def filter_data(df, grades, years, exclude_third=True):
    """사이드바에서 고른 등급·허가연도만 남기고, 체크하면 제3자 심사 기기를 뺀다."""
    out = df[df["등급"].isin(grades) & df["허가연도"].between(years[0], years[1])]
    if exclude_third:
        out = out[out["제3자심사"] == "N"]
    return out


def calc_kpi(df):
    """KPI 3개: 허가 건수, 평균 허가 소요일수(일), 2년 안 리콜률(%). 빈 데이터면 0을 돌려준다."""
    if len(df) == 0:
        return 0, 0.0, 0.0
    n = int(df["허가번호"].nunique())
    avg_days = round(float(df["허가소요일수"].mean()), 1)
    rate = round(float(df["2년내회수여부"].mean() * 100), 2)
    return n, avg_days, rate


def empty_fig(title):
    """데이터가 없을 때 보여 줄 빈 그래프."""
    fig = go.Figure()
    fig.add_annotation(text="조건에 맞는 데이터가 없어요", showarrow=False, x=0.5, y=0.5, xref="paper", yref="paper")
    fig.update_layout(title=title, xaxis_visible=False, yaxis_visible=False, height=360)
    return fig


def plot_avg_days(df):
    """근거 1: 2년 안 리콜된 그룹과 안 된 그룹의 평균 허가 소요일수 막대그래프(fig)."""
    title = "근거 1. 리콜 여부별 평균 허가 소요일수"
    if len(df) == 0:
        return empty_fig(title)
    g = df.groupby("2년내회수여부")["허가소요일수"].agg(["mean", "median", "count"])
    g = g.reindex([1, 0])
    labels = ["2년 안에 리콜됨", "리콜 안 됨"]
    fig = go.Figure(go.Bar(
        x=labels, y=g["mean"].round(1), marker_color=[BLUE, GRAY],
        text=[f"{v:.1f}일" if pd.notna(v) else "" for v in g["mean"]], textposition="outside",
        customdata=list(zip(g["count"].fillna(0).astype(int), g["median"])),
        hovertemplate="%{x}<br>평균 %{y:.1f}일<br>중앙값 %{customdata[1]:.0f}일<br>%{customdata[0]:,}개<extra></extra>"))
    fig.update_layout(title=title, yaxis_title="평균 허가 소요일수(일)", height=360,
                      plot_bgcolor="white", margin=dict(t=60, b=40))
    fig.update_yaxes(gridcolor="#eee", range=[0, float(g["mean"].max()) * 1.18])  # 막대 위 숫자가 잘리지 않게 여유
    return fig


def plot_recall_rate(df):
    """근거 2: 소요일수 구간(단기·중기·장기)별 2년 안 리콜률 막대그래프(fig)."""
    title = "근거 2. 소요일수 구간별 2년 안 리콜률"
    if len(df) == 0:
        return empty_fig(title)
    d = add_group(df)
    r = d.groupby("소요구간", observed=False)["2년내회수여부"].agg(["mean", "count"]).reindex(GROUPS)
    r["mean"] = r["mean"] * 100
    fig = go.Figure(go.Bar(
        x=GROUPS, y=r["mean"].round(2), marker_color=[BLUE, GRAY, GRAY],
        text=[f"{v:.1f}%" if pd.notna(v) else "" for v in r["mean"]], textposition="outside",
        customdata=r["count"].fillna(0).astype(int),
        hovertemplate="%{x}<br>2년 안 리콜률 %{y:.2f}%<br>%{customdata:,}개<extra></extra>"))
    fig.update_layout(title=title, yaxis_title="2년 안 리콜률(%)", height=360,
                      plot_bgcolor="white", margin=dict(t=60, b=40))
    fig.update_yaxes(gridcolor="#eee", range=[0, max(float(r["mean"].max()), 1) * 1.18])  # 막대 위 숫자가 잘리지 않게 여유
    return fig


def plot_yearly_trend(df):
    """근거 3: 허가연도별 평균 소요일수(위)와 2년 안 리콜률(아래) 꺾은선그래프(fig). 이중축 대신 두 칸으로 나눔."""
    title = "근거 3. 허가연도별 추이"
    if len(df) == 0:
        return empty_fig(title)
    y = df.groupby("허가연도").agg(days=("허가소요일수", "mean"), rate=("2년내회수여부", "mean"))
    y["rate"] = y["rate"] * 100
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.12,
                        subplot_titles=("평균 허가 소요일수(일)", "2년 안 리콜률(%)"))
    fig.add_trace(go.Scatter(x=y.index, y=y["days"].round(1), mode="lines+markers", line=dict(color=BLUE, width=2),
                             hovertemplate="%{x}년<br>평균 %{y:.1f}일<extra></extra>"), row=1, col=1)
    fig.add_trace(go.Scatter(x=y.index, y=y["rate"].round(2), mode="lines+markers", line=dict(color=BLUE, width=2),
                             hovertemplate="%{x}년<br>리콜률 %{y:.2f}%<extra></extra>"), row=2, col=1)
    fig.update_layout(title=title, showlegend=False, height=480, plot_bgcolor="white", hovermode="x unified",
                      margin=dict(t=80, b=40))
    fig.update_yaxes(gridcolor="#eee")
    return fig


# ===== 3. 화면: 제목 =====
st.title("허가 소요 기간이 짧은 의료기기일수록 리콜 위험이 높을까?")
st.caption("FDA 510(k) 허가(2003~2023) · 리콜 · 분류 데이터 | 리콜 위험 = 허가 후 2년 안에 리콜된 기기 비율")

df = load_data()

# ===== 4. 화면: 사이드바 필터 =====
with st.sidebar:
    st.header("필터")
    grade_opts = ["1등급", "2등급", "3등급", "미분류·기타"]
    grades = st.multiselect("의료기기 등급", grade_opts, default=grade_opts)
    years = st.slider("허가 연도", 2003, 2023, (2003, 2023))
    exclude_third = st.checkbox("제3자 심사 기기 제외", value=True,
                                help="제3자 심사 기기는 FDA 마지막 검토 기간만 기록돼 소요일수가 짧게 나와요.")

f = filter_data(df, grades, years, exclude_third)
if len(f) == 0:
    st.warning("조건에 맞는 기기가 없어요. 필터를 바꿔 주세요.")
    st.stop()

# ===== 5. 화면: KPI 3개 =====
n, avg_days, rate = calc_kpi(f)
c1, c2, c3 = st.columns(3)
c1.metric("허가 건수", f"{n:,}개")
c2.metric("평균 허가 소요일수", f"{avg_days}일")
c3.metric("2년 안 리콜률", f"{rate}%")

# ===== 6. 화면: 근거 차트 =====
left, right = st.columns(2)
left.plotly_chart(plot_avg_days(f), width="stretch")
right.plotly_chart(plot_recall_rate(f), width="stretch")
right.caption(f"구간 기준(사분위수): 단기 {Q1}일 이하 · 중기 {Q1 + 1}~{Q3}일 · 장기 {Q3 + 1}일 이상")
st.plotly_chart(plot_yearly_trend(f), width="stretch")

# ===== 7. 화면: 데이터 보기(접기) =====
with st.expander("데이터 보기"):
    cols = ["허가번호", "기기명", "회사", "등급", "진료과", "허가일", "허가소요일수", "리콜횟수", "2년내회수여부"]
    st.dataframe(f[cols].head(1000), width="stretch")
    st.caption(f"전체 {len(f):,}개 중 1,000개까지 보여 줘요.")
