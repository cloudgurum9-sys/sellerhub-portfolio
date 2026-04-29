import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
from datetime import datetime, timedelta

# -------------------------------------------------------------------------
# 기본 설정 (반드시 가장 상단에 위치)
# -------------------------------------------------------------------------
st.set_page_config(page_title="SellerHub 재무/정산 자동화 대시보드", page_icon="🏢", layout="wide")

# =========================================================================
# [Data & Logic] Project 1. 다채널 오픈마켓 정산 대사
# =========================================================================
@st.cache_data
def generate_mock_data(num_records=500):
    np.random.seed(42)
    markets = ['쿠팡', '네이버 스마트스토어', '11번가', 'G마켓', '옥션']
    fee_rates = {'쿠팡': 0.10, '네이버 스마트스토어': 0.05, '11번가': 0.12, 'G마켓': 0.11, '옥션': 0.11}
    
    order_ids = [f"ORD-{20240501 + i}-{np.random.randint(1000,9999)}" for i in range(num_records)]
    selected_markets = np.random.choice(markets, num_records)
    sales_amounts = np.random.randint(1, 50, num_records) * 10000 
    
    df_internal = pd.DataFrame({'주문번호': order_ids, '마켓명': selected_markets, '사내_매출액': sales_amounts})
    df_internal['예상_수수료율'] = df_internal['마켓명'].map(fee_rates)
    df_internal['사내_정산예정액'] = df_internal['사내_매출액'] * (1 - df_internal['예상_수수료율'])
    
    df_settlement = df_internal[['주문번호', '마켓명', '사내_정산예정액']].copy()
    df_settlement = df_settlement.rename(columns={'사내_정산예정액': '마켓_실제정산액'})
    
    missing_indices = np.random.choice(df_settlement.index, int(num_records * 0.05), replace=False)
    df_settlement = df_settlement.drop(missing_indices)
    
    diff_indices = np.random.choice(df_settlement.index, int(num_records * 0.05), replace=False)
    df_settlement.loc[diff_indices, '마켓_실제정산액'] = df_settlement.loc[diff_indices, '마켓_실제정산액'] * 0.9
    
    return df_internal, df_settlement

def reconcile_data(df_internal, df_settlement):
    df_merged = pd.merge(df_internal, df_settlement, on=['주문번호', '마켓명'], how='outer')
    df_merged['사내_정산예정액'] = df_merged['사내_정산예정액'].fillna(0)
    df_merged['마켓_실제정산액'] = df_merged['마켓_실제정산액'].fillna(0)
    df_merged['차액'] = df_merged['사내_정산예정액'] - df_merged['마켓_실제정산액']
    
    def check_status(row):
        if row['사내_정산예정액'] > 0 and row['마켓_실제정산액'] == 0: return "정산 누락 (미입금)"
        elif row['사내_정산예정액'] == 0 and row['마켓_실제정산액'] > 0: return "불상일치 (미확인 입금)"
        elif abs(row['차액']) > 10: return "금액 불일치"
        else: return "정상 정산"
            
    df_merged['검증상태'] = df_merged.apply(check_status, axis=1)
    return df_merged

def highlight_errors(s):
    if s['검증상태'] == '정산 누락 (미입금)': return ['background-color: #ffe6e6'] * len(s)
    elif s['검증상태'] == '금액 불일치': return ['background-color: #fff2e6'] * len(s)
    else: return [''] * len(s)

# =========================================================================
# [Data & Logic] Project 2. 지출결의 이상탐지
# =========================================================================
@st.cache_data
def generate_expense_data(num_records=300):
    np.random.seed(42)
    departments = ['개발팀', '마케팅팀', '경영지원팀', '영업팀(셀러지원)']
    categories = ['서버비(AWS)', '마케팅/광고비', '복리후생비(식대)', '도서/교육비', '소모품비']
    vendors = {
        '서버비(AWS)': ['Amazon Web Services', 'Gabia'],
        '마케팅/광고비': ['Meta Platforms', 'Google Ads', 'Naver Search'],
        '복리후생비(식대)': ['배달의민족', '스타벅스', '근처식당A', '회식장소B'],
        '도서/교육비': ['패스트캠퍼스', '교보문고'], '소모품비': ['쿠팡', '알파문구']
    }
    
    auth_numbers = [f"AUTH-{np.random.randint(100000,999999)}" for _ in range(num_records)]
    
    card_data = []
    for i in range(num_records):
        cat = np.random.choice(categories, p=[0.1, 0.2, 0.5, 0.1, 0.1])
        vendor = np.random.choice(vendors[cat])
        amount = np.random.randint(1, 50) * 10000 if cat != '복리후생비(식대)' else np.random.randint(1, 15) * 10000
        card_data.append({
            '승인번호': auth_numbers[i], '결제일자': (datetime.today() - timedelta(days=np.random.randint(1, 30))).strftime('%Y-%m-%d'),
            '사용처': vendor, '비용항목': cat, '카드결제액': amount
        })
    df_card = pd.DataFrame(card_data)
    
    df_expense = df_card.copy()
    df_expense = df_expense.rename(columns={'카드결제액': '결의금액'})
    df_expense['부서'] = np.random.choice(departments, num_records)
    df_expense['적격증빙_첨부여부'] = 'O'
    
    missing_idx = np.random.choice(df_expense.index, int(num_records * 0.05), replace=False)
    df_expense = df_expense.drop(missing_idx)
    
    no_proof_idx = np.random.choice(df_expense.index, int(num_records * 0.08), replace=False)
    df_expense.loc[no_proof_idx, '적격증빙_첨부여부'] = 'X'
    
    diff_idx = np.random.choice(df_expense.index, int(num_records * 0.05), replace=False)
    df_expense.loc[diff_idx, '결의금액'] = df_expense.loc[diff_idx, '결의금액'] + 5000
    
    dup_rows = df_expense.sample(int(num_records * 0.03))
    df_expense = pd.concat([df_expense, dup_rows])
    
    return df_card, df_expense

def detect_anomalies(df_card, df_expense):
    df_expense['중복청구_여부'] = df_expense.duplicated(subset=['승인번호'], keep=False)
    df_merged = pd.merge(df_card, df_expense[['승인번호', '부서', '결의금액', '적격증빙_첨부여부', '중복청구_여부']], on='승인번호', how='left')
    
    def tag_anomaly(row):
        if pd.isna(row['결의금액']): return "미결의 지출 (결의서 누락)"
        elif row['중복청구_여부']: return "중복 청구"
        elif row['적격증빙_첨부여부'] == 'X': return "적격증빙 미제출"
        elif row['카드결제액'] != row['결의금액']: return "금액 불일치"
        elif row['비용항목'] == '복리후생비(식대)' and row['카드결제액'] > 100000: return "한도 초과 (식대 규정)"
        else: return "정상"
            
    df_merged['이상탐지_결과'] = df_merged.apply(tag_anomaly, axis=1)
    return df_merged

def highlight_anomalies(s):
    if s['이상탐지_결과'] == '적격증빙 미제출': return ['background-color: #ffe6e6'] * len(s)
    elif s['이상탐지_결과'] == '미결의 지출 (결의서 누락)': return ['background-color: #ffcccc'] * len(s)
    elif s['이상탐지_결과'] == '중복 청구': return ['background-color: #e6e6ff'] * len(s)
    elif s['이상탐지_결과'] == '한도 초과 (식대 규정)': return ['background-color: #fff2e6'] * len(s)
    elif s['이상탐지_결과'] == '금액 불일치': return ['background-color: #ffffcc'] * len(s)
    return [''] * len(s)

# =========================================================================
# [UI] 사이드바 메뉴 및 화면 라우팅
# =========================================================================
st.sidebar.image("https://img.icons8.com/color/96/000000/shop.png", width=50) # 가상의 로고
st.sidebar.title("SellerHub 재무 시스템")
st.sidebar.markdown("---")
menu = st.sidebar.radio(
    "메뉴 이동",
    ("1. 다채널 정산 대사 (Inbound)", "2. 지출결의 이상탐지 (Outbound)")
)

st.sidebar.markdown("---")
st.sidebar.info("💡 **인턴십 포트폴리오**\n\n셀러허브 재무팀의 '자금 유입(정산)'과 '자금 유출(지출)' 검증을 자동화한 시스템입니다.")

# -------------------------------------------------------------------------
# 화면 1: 다채널 정산 대사 시스템
# -------------------------------------------------------------------------
if menu == "1. 다채널 정산 대사 (Inbound)":
    st.title("📊 다채널 정산 자동화 대사(Reconciliation) 시스템")
    st.markdown("**[자금 유입 검증]** 여러 오픈마켓의 정산 내역과 사내 장부를 `주문번호` 기반으로 대사하여 정산 누락 및 오류를 잡아냅니다.")

    with st.spinner('정산 데이터 불러오는 중...'):
        df_internal, df_settlement = generate_mock_data(1000)
        df_result = reconcile_data(df_internal, df_settlement)

    st.header("1. 정산 검증 요약")
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("총 정산 예정액 (사내장부)", f"₩{df_result['사내_정산예정액'].sum():,.0f}")
    col2.metric("총 실제 입금액 (마켓정산)", f"₩{df_result['마켓_실제정산액'].sum():,.0f}")
    col3.metric("🚨 미수금/누락액", f"₩{df_result[df_result['검증상태'] == '정산 누락 (미입금)']['사내_정산예정액'].sum():,.0f}")
    col4.metric("⚠️ 금액 불일치", f"₩{df_result[df_result['검증상태'] == '금액 불일치']['차액'].sum():,.0f}")
    st.divider()

    st.header("2. 마켓별 정산 리스크 분석")
    col_chart1, col_chart2 = st.columns(2)
    with col_chart1:
        error_df = df_result[df_result['검증상태'] != '정상 정산']
        fig1 = px.histogram(error_df, x='마켓명', color='검증상태', title='마켓별 정산 이상 발생 건수', color_discrete_sequence=['#ff9999', '#ffcc99'])
        st.plotly_chart(fig1, use_container_width=True)
    with col_chart2:
        status_counts = df_result['검증상태'].value_counts().reset_index()
        status_counts.columns = ['검증상태', '건수']
        fig2 = px.pie(status_counts, names='검증상태', values='건수', title='전체 주문 건 정산 상태 비율', hole=0.4, color_discrete_map={'정상 정산':'#99ff99', '정산 누락 (미입금)':'#ff9999', '금액 불일치':'#ffcc99'})
        st.plotly_chart(fig2, use_container_width=True)
    st.divider()

    st.header("3. 문제 발생 전표 상세 내역")
    status_filter = st.multiselect('확인할 상태', options=['정산 누락 (미입금)', '금액 불일치', '불상일치 (미확인 입금)', '정상 정산'], default=['정산 누락 (미입금)', '금액 불일치'])
    filtered_df = df_result[df_result['검증상태'].isin(status_filter)].copy()
    
    for col in ['사내_매출액', '사내_정산예정액', '마켓_실제정산액', '차액']:
        filtered_df[col] = filtered_df[col].apply(lambda x: f"₩{x:,.0f}" if pd.notnull(x) else "₩0")
    filtered_df['예상_수수료율'] = (filtered_df['예상_수수료율'] * 100).apply(lambda x: f"{x:.0f}%")

    st.dataframe(filtered_df.style.apply(highlight_errors, axis=1), use_container_width=True, height=300)
    st.download_button(label="📥 오류 리스트 엑셀/CSV 다운로드", data=filtered_df.to_csv(index=False).encode('utf-8-sig'), file_name="settlement_errors.csv", mime="text/csv")

# -------------------------------------------------------------------------
# 화면 2: 지출결의 이상탐지 시스템
# -------------------------------------------------------------------------
elif menu == "2. 지출결의 이상탐지 (Outbound)":
    st.title("💳 법인카드 지출결의 이상탐지 시스템")
    st.markdown("**[자금 유출 검증]** 부서별 법인카드 결제 내역과 사내 지출결의서를 `승인번호` 기반으로 대조하여 비용 누수를 방지합니다.")

    with st.spinner('지출 데이터 분석 중...'):
        df_card, df_expense = generate_expense_data(500)
        df_result_exp = detect_anomalies(df_card, df_expense)

    st.header("1. 당월 지출결의 검증 요약")
    col1, col2, col3, col4 = st.columns(4)
    anomaly_df = df_result_exp[df_result_exp['이상탐지_결과'] != '정상']
    
    col1.metric("총 법인카드 결제액", f"₩{df_result_exp['카드결제액'].sum():,.0f}")
    col2.metric("🚨 이상탐지 발생 건수", f"{len(anomaly_df)}건")
    col3.metric("🧾 적격증빙 미제출", f"{len(df_result_exp[df_result_exp['이상탐지_결과'] == '적격증빙 미제출'])}건")
    col4.metric("⚠️ 미결의 지출", f"{len(df_result_exp[df_result_exp['이상탐지_결과'] == '미결의 지출 (결의서 누락)'])}건")
    st.divider()

    st.header("2. 부서별/항목별 지출 리스크")
    col_chart1, col_chart2 = st.columns(2)
    with col_chart1:
        fig1 = px.histogram(anomaly_df, x='부서', color='이상탐지_결과', title='부서별 지출결의 오류 발생 현황', barmode='group')
        st.plotly_chart(fig1, use_container_width=True)
    with col_chart2:
        fig2 = px.pie(df_result_exp, names='비용항목', values='카드결제액', title='항목별 지출 비율 (서버/마케팅 등)', hole=0.4)
        st.plotly_chart(fig2, use_container_width=True)
    st.divider()

    st.header("3. 이상탐지 상세 모니터링")
    anomaly_df_disp = anomaly_df.copy()
    anomaly_df_disp['카드결제액'] = anomaly_df_disp['카드결제액'].apply(lambda x: f"₩{x:,.0f}")
    anomaly_df_disp['결의금액'] = anomaly_df_disp['결의금액'].apply(lambda x: f"₩{x:,.0f}" if pd.notnull(x) else "미결의")

    st.dataframe(anomaly_df_disp[['결제일자', '부서', '비용항목', '사용처', '승인번호', '카드결제액', '결의금액', '적격증빙_첨부여부', '이상탐지_결과']].style.apply(highlight_anomalies, axis=1), use_container_width=True, height=300)
    st.download_button(label="📧 반려/재요청용 리스트 다운로드", data=anomaly_df_disp.to_csv(index=False).encode('utf-8-sig'), file_name="expense_anomalies.csv", mime="text/csv")