from pykrx import stock
import streamlit as st


@st.cache_data(ttl=3600)
def get_market_all_items():
    """코스피·코스닥·ETF 전체 종목을 {종목코드: 종목명}으로 반환한다."""
    today = stock.get_nearest_business_day_in_a_week()
    tickers = (
        list(stock.get_market_ticker_list(today, market="KOSPI"))
        + list(stock.get_market_ticker_list(today, market="KOSDAQ"))
        + list(stock.get_etf_ticker_list(today))
    )
    return {ticker: stock.get_market_ticker_name(ticker) for ticker in tickers}


st.title("전체 시장 종목/ETF 검색")

try:
    all_stocks = get_market_all_items()
except Exception as error:
    st.error(f"종목 목록을 불러오지 못했습니다: {error}")
    st.stop()

if not all_stocks:
    st.warning("종목 목록이 비어 있습니다. 잠시 후 다시 시도해 주세요.")
    st.stop()

selected_code = st.selectbox(
    "종목 선택",
    options=list(all_stocks.keys()),
    format_func=lambda code: f"{all_stocks[code]} ({code})",
)
st.write(f"선택한 종목명: {all_stocks[selected_code]} (종목코드: {selected_code})")
