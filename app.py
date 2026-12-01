import pandas as pd
import streamlit as st
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait
from bs4 import BeautifulSoup

COLUMNS = ['site', 'company', 'title', 'location', 'career']
SORT_COLUMN = 'company'      
FILTER_COLUMN = 'title'
KEYWORD = '데이터분석'
SAMPLE_FILES = ['sample_data/sample_saramin.csv', 'sample_data/sample_jobkorea.csv']

def crawl_saramin():
    driver = webdriver.Chrome()
    try:
        wait = WebDriverWait(driver, 10)
        driver.get('https://www.saramin.co.kr/zf_user/')
        wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, '#btn_search'))).click()
        box = wait.until(EC.visibility_of_element_located((By.CSS_SELECTOR, '#ipt_keyword_recruit')))
        box.clear()
        box.send_keys(KEYWORD)
        wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, '#btn_search_recruit'))).click()
        wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, 'div.item_recruit')))

        soup = BeautifulSoup(driver.page_source, 'html.parser')
        rows = []
        for item in soup.select('div.item_recruit'):
            title_tag = item.select_one('h2.job_tit > a')
            company_tag = item.select_one('strong.corp_name > a')
            if title_tag is None or company_tag is None:
                continue
            cond = item.select('div.job_condition > span')
            rows.append([
                'Saramin',
                company_tag.get_text(strip=True),
                title_tag.get_text(strip=True),
                cond[0].get_text(strip=True) if len(cond) > 0 else '',
                cond[1].get_text(strip=True) if len(cond) > 1 else '',
            ])
        return pd.DataFrame(rows, columns=COLUMNS)
    finally:
        driver.quit()


def crawl_jobkorea():
    driver = webdriver.Chrome()
    try:
        wait = WebDriverWait(driver, 10)
        driver.get('https://www.jobkorea.co.kr/')
        box = wait.until(EC.visibility_of_element_located(
            (By.CSS_SELECTOR, 'input[placeholder="JOB 검색"]')))
        box.click()
        box.clear()
        box.send_keys(KEYWORD)
        box.send_keys(Keys.ENTER)

        base = '//*[contains(@id, "-content-recruit")]/div/div[2]/div[2]/div[{i}]/div/div/div/div[2]'
        title_x = base + '/div[2]/a/span'
        company_x = base + '/span/a/span[1]'
        location_x = base + '/div[3]/div[1]/div[1]/div[1]/span'
        career_x = base + '/div[3]/div[2]/div[1]/span'

        def get_text(xpath):
            els = driver.find_elements(By.XPATH, xpath)
            return els[0].get_attribute('textContent').strip() if els else ''

        wait.until(EC.presence_of_element_located((By.XPATH, title_x.format(i=1))))
        rows = []
        for i in range(1, 21):
            title = get_text(title_x.format(i=i))
            if not title:
                continue
            rows.append(['JobKorea', get_text(company_x.format(i=i)), title,
                        get_text(location_x.format(i=i)), get_text(career_x.format(i=i))])
        return pd.DataFrame(rows, columns=COLUMNS)
    finally:
        driver.quit()


def load_samples():
    return pd.concat([pd.read_csv(f) for f in SAMPLE_FILES], ignore_index=True)


# 화면
st.title('채용공고 대시보드')

if st.button('채용공고 수집'):
    try:
        with st.spinner('사람인 수집 중'):
            df_saramin = crawl_saramin()
        with st.spinner('잡코리아 수집 중'):
            df_jobkorea = crawl_jobkorea()
        df = pd.concat([df_saramin, df_jobkorea], ignore_index=True)
        if df.empty:
            raise ValueError('수집 결과가 없습니다.')
        st.session_state['df'] = df
        st.session_state['source'] = '직접 수집'
    except Exception as e:
        st.warning(f'수집 실패(차단 또는 구조 변경 가능성): {e}')
        st.info('제공된 표본 CSV(sample_data)로 대체합니다.')
        st.session_state['df'] = load_samples()
        st.session_state['source'] = '표본 CSV 대체'

# 수집된 데이터가 있을 때만 아래 기능 표시
if 'df' in st.session_state:
    df = st.session_state['df']

    st.subheader('통합 데이터')
    st.dataframe(df, use_container_width=True)

    st.subheader('채용 사이트별 공고 수')
    st.bar_chart(df['site'].value_counts())

    st.subheader('키워드 필터 / 회사명 정렬')
    keyword = st.text_input('제목에 포함할 키워드를 입력하세요')
    sort_on = st.checkbox('회사명 오름차순 정렬')

    result = df
    if keyword.strip():
        result = result[result[FILTER_COLUMN].astype(str).str.contains(
            keyword.strip(), case=False, na=False, regex=False)]
    if sort_on:
        result = result.sort_values(SORT_COLUMN, ascending=True)

    if result.empty:
        st.info('결과가 없습니다.')
    else:
        st.write(f'{len(result)}건')
        st.dataframe(result, use_container_width=True)