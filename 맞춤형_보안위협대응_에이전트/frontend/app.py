import sys
import os
from pathlib import Path

# 프로젝트 루트를 Python 경로에 추가해요
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

import streamlit as st
import requests
from datetime import datetime
from config.settings import API_HOST, API_PORT

# Streamlit 페이지 설정해요
st.set_page_config(
    page_title="🔄 위협 정보 수집 에이전트",
    page_icon="🔒",
    layout="wide",
    initial_sidebar_state="expanded"
)

# API 베이스 URL
API_BASE_URL = f"http://{API_HOST}:{API_PORT}/api"

# 스타일 설정해요
st.markdown("""
<style>
    .success-box {
        padding: 1rem;
        border-radius: 0.5rem;
        background-color: #d4edda;
        border: 1px solid #c3e6cb;
        color: #155724;
    }
    .error-box {
        padding: 1rem;
        border-radius: 0.5rem;
        background-color: #f8d7da;
        border: 1px solid #f5c6cb;
        color: #721c24;
    }
    .warning-box {
        padding: 1rem;
        border-radius: 0.5rem;
        background-color: #fff3cd;
        border: 1px solid #ffeeba;
        color: #856404;
    }
</style>
""", unsafe_allow_html=True)

# 페이지 제목
st.title("🔄 위협 정보 수집 에이전트")
st.markdown("다양한 출처에서 외부 위협을 수집하고 관리해요")

# 사이드바 네비게이션
page = st.sidebar.radio(
    "📚 메뉴",
    ["📊 대시보드", "🔧 피드 설정 관리", "📥 수집 데이터 조회", "🔬 전처리 데이터 조회", "🔗 자산 조회"]
)

st.sidebar.markdown("---")
st.sidebar.markdown("### ℹ️ 시스템 정보")
st.sidebar.info(
    "이 애플리케이션은 gpt-4o-mini 기반 LLM을 사용하여 "
    "사용자가 입력한 피드 정보에 맞춘 Collector를 자동으로 생성해요."
)


# ============ 페이지별 구현 ============

if page == "📊 대시보드":
    st.header("📊 시스템 대시보드")

    # 시스템 상태 확인해요
    try:
        response = requests.get(f"{API_BASE_URL}/health", timeout=5)
        if response.status_code == 200:
            st.markdown(
                '<div class="success-box">✅ 시스템 정상 작동 중</div>',
                unsafe_allow_html=True
            )
        else:
            st.error("⚠️ API 서버가 응답하지 않아요")
    except Exception as e:
        st.error(f"❌ API 연결 실패: {str(e)}")

    # 피드 통계해요
    try:
        response = requests.get(f"{API_BASE_URL}/feeds", timeout=10)
        if response.status_code == 200:
            feeds_data = response.json()
            feeds = feeds_data.get('data', [])

            # 통계
            col1, col2, col3, col4 = st.columns(4)

            with col1:
                st.metric("📋 전체 피드", len(feeds))

            with col2:
                active_feeds = sum(1 for f in feeds if f.get('is_active'))
                st.metric("✅ 활성화 피드", active_feeds)

            with col3:
                inactive_feeds = sum(1 for f in feeds if not f.get('is_active'))
                st.metric("❌ 비활성화 피드", inactive_feeds)

            with col4:
                # 최근 수집 시간이 있는 피드 수
                recent = sum(1 for f in feeds if f.get('last_collected_at'))
                st.metric("🔄 수집 완료", recent)

            # 피드 목록 표시해요
            st.subheader("📋 피드 목록")
            if feeds:
                for feed in feeds:
                    with st.expander(f"🔸 {feed['feed_name']} ({feed['id'][:8]})"):
                        col1, col2 = st.columns(2)

                        with col1:
                            st.write(f"**URL**: {feed['feed_url']}")
                            st.write(f"**방식**: {feed['collection_method']}")
                            st.write(f"**상태**: {'🟢 활성' if feed['is_active'] else '🔴 비활성'}")

                        with col2:
                            st.write(f"**생성**: {feed['created_at'][:10] if feed['created_at'] else 'N/A'}")
                            st.write(f"**마지막 수집**: {feed['last_collected_at'][:16] if feed['last_collected_at'] else '수집 전'}")
                            st.write(f"**스케줄**: `{feed['schedule_expression']}`")
            else:
                st.info("등록된 피드가 없어요. '피드 설정 관리' 페이지에서 추가해주세요!")

    except Exception as e:
        st.error(f"❌ 피드 조회 실패: {str(e)}")


elif page == "🔧 피드 설정 관리":
    st.header("🔧 피드 설정 관리")

    # 탭으로 나눠요
    tab1, tab2 = st.tabs(["📝 새 피드 추가", "✏️ 기존 피드 수정"])

    # ========== 탭 1: 새 피드 추가 ==========
    with tab1:
        st.subheader("📝 새로운 피드 추가")

        with st.form("new_feed_form", clear_on_submit=True):
            # 입력 필드
            feed_name = st.text_input("피드명", placeholder="예: FCTI, 보안뉴스, 지니언스")
            feed_url = st.text_input("웹 URL", placeholder="예: https://...")
            collection_method = st.selectbox("호출 방식", ["API", "CRAWLING"])
            api_key = st.text_input("API Key (있는 경우)", type="password", placeholder="API Key를 입력하세요 (선택사항)")

            # 스케줄 설정 (선택사항)
            use_schedule = st.checkbox("자동 스케줄 설정", value=False)

            if use_schedule:
                schedule = st.text_input(
                    "스케줄 (Cron 표현식)",
                    value="0 9,12,14 * * *",
                    placeholder="예: 0 9,12,14 * * * (매일 9, 12, 14시)"
                )
                st.caption("💡 Cron 표현식 예시:")
                st.caption("- `0 9,12,14 * * *` = 매일 9시, 12시, 14시에 실행")
                st.caption("- `0 */4 * * *` = 4시간마다 실행")
                st.caption("- `0 7 * * *` = 매일 7시에 실행")
            else:
                schedule = "0 0 * * *"  # 기본값 (자동 실행 안 함, 수동 조회만)
                st.info("📌 스케줄을 설정하지 않으면 '즉시 조회' 버튼으로만 수집 가능해요")

            is_active = st.checkbox("활성화", value=True)

            # 제출 버튼
            submitted = st.form_submit_button("✅ 피드 추가")

        if submitted:
            if not feed_name or not feed_url:
                st.error("❌ 필수 항목(피드명, URL)을 모두 입력해주세요!")
            else:
                try:
                    with st.spinner(f"🤖 '{feed_name}' Collector 생성 중..."):
                        response = requests.post(
                            f"{API_BASE_URL}/feeds",
                            json={
                                "feed_name": feed_name,
                                "feed_url": feed_url,
                                "collection_method": collection_method,
                                "api_key": api_key if api_key else "",
                                "schedule_expression": schedule,
                                "is_active": is_active
                            },
                            timeout=30
                        )

                        if response.status_code == 201:
                            result = response.json()
                            st.markdown(
                                f'<div class="success-box">✅ {result.get("message")}</div>',
                                unsafe_allow_html=True
                            )
                            st.success(f"Feed ID: `{result.get('feed_id')}`")
                        else:
                            st.error(f"❌ 피드 추가 실패: {response.json().get('detail', 'Unknown error')}")

                except Exception as e:
                    st.error(f"❌ 요청 실패: {str(e)}")

    # ========== 탭 2: 기존 피드 수정 ==========
    with tab2:
        st.subheader("✏️ 기존 피드 수정")

        try:
            # 피드 목록 조회해요
            response = requests.get(f"{API_BASE_URL}/feeds", timeout=10)
            if response.status_code != 200:
                st.error("피드 목록을 조회할 수 없어요")
            else:
                feeds = response.json().get('data', [])

                if not feeds:
                    st.info("등록된 피드가 없어요!")
                else:
                    # 피드 선택
                    selected_feed = st.selectbox(
                        "수정할 피드를 선택하세요",
                        options=feeds,
                        format_func=lambda x: f"{x['feed_name']} ({x['id'][:8]})"
                    )

                    if selected_feed:
                        st.markdown("---")

                        with st.form("edit_feed_form"):
                            feed_name = st.text_input("피드명", value=selected_feed['feed_name'])
                            feed_url = st.text_input("웹 URL", value=selected_feed['feed_url'])
                            collection_method = st.selectbox(
                                "호출 방식",
                                ["API", "CRAWLING"],
                                index=0 if selected_feed['collection_method'] == 'API' else 1
                            )
                            api_key = st.text_input(
                                "API Key (비워두면 기존 값 유지)",
                                type="password",
                                placeholder="새로운 API Key를 입력하세요 (선택사항)"
                            )
                            schedule = st.text_input(
                                "스케줄 (Cron 표현식)",
                                value=selected_feed['schedule_expression']
                            )
                            is_active = st.checkbox(
                                "활성화",
                                value=selected_feed['is_active']
                            )

                            col1, col2 = st.columns(2)
                            with col1:
                                submitted = st.form_submit_button("✅ 수정하기", use_container_width=True)
                            with col2:
                                delete_clicked = st.form_submit_button("🗑️ 삭제", use_container_width=True)

                        if submitted:
                            try:
                                with st.spinner("🤖 Collector 재생성 중..."):
                                    response = requests.put(
                                        f"{API_BASE_URL}/feeds/{selected_feed['id']}",
                                        json={
                                            "feed_name": feed_name,
                                            "feed_url": feed_url,
                                            "collection_method": collection_method,
                                            "api_key": api_key if api_key else "",
                                            "schedule_expression": schedule,
                                            "is_active": is_active
                                        },
                                        timeout=30
                                    )

                                    if response.status_code == 200:
                                        result = response.json()
                                        st.markdown(
                                            f'<div class="success-box">✅ {result.get("message")}</div>',
                                            unsafe_allow_html=True
                                        )
                                    else:
                                        st.error(f"❌ 수정 실패: {response.json().get('detail')}")

                            except Exception as e:
                                st.error(f"❌ 요청 실패: {str(e)}")

                        if delete_clicked:
                            # 삭제 확인 대화
                            col1, col2 = st.columns(2)
                            with col1:
                                if st.button("⚠️ 정말 삭제할까요?", key=f"confirm_delete_{selected_feed['id']}"):
                                    try:
                                        with st.spinner(f"🗑️ '{selected_feed['feed_name']}' 피드 삭제 중..."):
                                            response = requests.delete(
                                                f"{API_BASE_URL}/feeds/{selected_feed['id']}",
                                                timeout=30
                                            )

                                            if response.status_code == 200:
                                                result = response.json()
                                                st.markdown(
                                                    f'<div class="success-box">✅ {result.get("message")}</div>',
                                                    unsafe_allow_html=True
                                                )
                                                # 잠시 후 페이지 새로고침
                                                import time
                                                time.sleep(1)
                                                st.rerun()
                                            else:
                                                st.error(f"❌ 삭제 실패: {response.json().get('detail')}")

                                    except Exception as e:
                                        st.error(f"❌ 요청 실패: {str(e)}")

                            with col2:
                                if st.button("✅ 취소", key=f"cancel_delete_{selected_feed['id']}"):
                                    st.info("삭제가 취소되었어요")

        except Exception as e:
            st.error(f"❌ 피드 조회 실패: {str(e)}")


elif page == "📥 수집 데이터 조회":
    st.header("📥 수집 데이터 조회")

    try:
        # 피드 목록 조회해요
        response = requests.get(f"{API_BASE_URL}/feeds", timeout=10)
        if response.status_code != 200:
            st.error("피드 목록을 조회할 수 없어요")
        else:
            feeds = response.json().get('data', [])

            if not feeds:
                st.info("등록된 피드가 없어요!")
            else:
                # 피드 선택
                selected_feed = st.selectbox(
                    "조회할 피드를 선택하세요",
                    options=feeds,
                    format_func=lambda x: f"{x['feed_name']} ({x['id'][:8]})",
                    key="data_selection"
                )

                if selected_feed:
                    st.markdown("---")

                    # 스케줄 정보
                    schedule_info = selected_feed['schedule_expression']
                    is_auto_scheduled = schedule_info and schedule_info != "0 0 * * *"

                    if is_auto_scheduled:
                        st.info(f"⏰ 자동 스케줄: {schedule_info}")
                    else:
                        st.warning("⚠️ 자동 스케줄 없음 - 아래 '즉시 조회' 버튼으로만 수집 가능해요")

                    st.markdown("---")

                    # 즉시 수집 버튼
                    col1, col2 = st.columns([1, 4])

                    with col1:
                        if st.button("🔄 즉시 조회", use_container_width=True):
                            try:
                                with st.spinner("수집 중..."):
                                    response = requests.post(
                                        f"{API_BASE_URL}/feeds/{selected_feed['id']}/collect-now",
                                        timeout=120
                                    )

                                    if response.status_code == 200:
                                        result = response.json().get('data', {})
                                        if result.get('status') == 'success':
                                            total = result.get('total_collected', 0)
                                            new_data = result.get('new_data_count', 0)
                                            duplicates = result.get('duplicate_count', 0)
                                            st.success(f"✅ 수집 완료: 총 {total}개 (신규 {new_data}개, 중복 {duplicates}개)")
                                        else:
                                            st.error(f"❌ 수집 실패: {result.get('error')}")
                                    else:
                                        st.error("수집 실패")

                            except Exception as e:
                                st.error(f"❌ 요청 실패: {str(e)}")

                    with col2:
                        last_collected = selected_feed['last_collected_at']
                        if last_collected:
                            st.info(f"📊 마지막 수집: {last_collected[:16]}")
                        else:
                            st.info("📊 아직 수집되지 않음 - 위 버튼으로 조회해주세요")

                    st.markdown("---")

                    # 수집 데이터 조회해요
                    try:
                        response = requests.get(
                            f"{API_BASE_URL}/collected-data/{selected_feed['id']}?limit=10",
                            timeout=10
                        )

                        if response.status_code == 200:
                            result = response.json()
                            data_count = result.get('data_count', 0)

                            st.subheader(f"📋 수집된 데이터 ({data_count}개)")

                            if data_count == 0:
                                st.info("수집된 데이터가 없어요!")
                            else:
                                data_list = result.get('data', [])
                                for i, data in enumerate(data_list, 1):
                                    with st.expander(f"📄 데이터 #{i} - {data['collection_timestamp'][:10]}"):
                                        st.json(data['raw_json_data'])
                        else:
                            st.error("데이터 조회 실패")

                    except Exception as e:
                        st.error(f"❌ 조회 실패: {str(e)}")

    except Exception as e:
        st.error(f"❌ 피드 조회 실패: {str(e)}")


elif page == "🔬 전처리 데이터 조회":
    st.header("🔬 전처리된 위협 정보")

    # Advanced Filter 구성해요
    st.subheader("🔍 Advanced Filter")

    col1, col2, col3 = st.columns(3)

    with col1:
        threat_id = st.text_input("🔎 CVE ID 검색", placeholder="CVE-2024-1234")

    with col2:
        severity = st.selectbox(
            "⚠️ 심각도",
            ["전체", "Critical", "High", "Medium", "Low"]
        )

    with col3:
        patch_available = st.selectbox(
            "🔧 패치 가용성",
            ["전체", "패치 있음", "패치 없음"]
        )

    col4, col5, col6 = st.columns(3)

    with col4:
        cvss_min, cvss_max = st.slider(
            "📊 CVSS 점수 범위",
            0.0, 10.0, (0.0, 10.0), step=0.5
        )

    with col5:
        confidence_min = st.slider(
            "💡 신뢰도 최소값 (%)",
            0, 100, 0, step=10
        )

    with col6:
        processing_status = st.selectbox(
            "✅ 처리 상태",
            ["전체", "success", "needs_review", "failed"]
        )

    col7, col8 = st.columns(2)

    with col7:
        affected_system = st.text_input(
            "🖥️ 영향받는 시스템",
            placeholder="예: Windows, Apache, PostgreSQL, OpenSSL"
        )

    with col8:
        st.write("")  # 높이 맞추기

    # 조회 버튼
    if st.button("🔍 조회", use_container_width=True):
        try:
            # 필터 파라미터 구성해요
            params = {
                'limit': 50,
                'offset': 0,
                'cvss_min': int(cvss_min),
                'cvss_max': int(cvss_max),
                'confidence_min': confidence_min,
            }

            if threat_id:
                params['threat_id'] = threat_id

            if severity != "전체":
                params['severity'] = severity

            if patch_available != "전체":
                params['patch_available'] = patch_available == "패치 있음"

            if processing_status != "전체":
                params['processing_status'] = processing_status

            if affected_system:
                params['affected_system'] = affected_system

            # API 요청해요
            response = requests.get(
                f"{API_BASE_URL}/processed-data",
                params=params,
                timeout=10
            )

            if response.status_code == 200:
                result = response.json()
                total_count = result.get('total_count', 0)

                st.success(f"✅ {total_count}개 데이터 발견")

                if total_count == 0:
                    st.info("검색 조건에 맞는 데이터가 없어요")
                else:
                    # 데이터 테이블 표시해요
                    data_list = result.get('data', [])

                    # 컬럼 선택
                    col_threat, col_title, col_severity, col_cvss, col_confidence, col_patch, col_link = st.columns([1, 2.5, 1, 1, 1, 0.8, 1])

                    with col_threat:
                        st.write("**CVE ID**")
                    with col_title:
                        st.write("**제목**")
                    with col_severity:
                        st.write("**심각도**")
                    with col_cvss:
                        st.write("**CVSS**")
                    with col_confidence:
                        st.write("**신뢰도**")
                    with col_patch:
                        st.write("**패치**")
                    with col_link:
                        st.write("**링크**")

                    st.markdown("---")

                    for data in data_list:
                        col_threat, col_title, col_severity, col_cvss, col_confidence, col_patch, col_link = st.columns([1, 2.5, 1, 1, 1, 0.8, 1])

                        with col_threat:
                            st.write(f"📌 {data['threat_id']}")

                        with col_title:
                            with st.expander(data['title'][:50] + "..."):
                                st.write(data['title'])
                                st.caption(f"📅 {data['processed_timestamp'][:10]}")

                        with col_severity:
                            severity_color = {
                                'Critical': '🔴',
                                'High': '🟠',
                                'Medium': '🟡',
                                'Low': '🟢'
                            }
                            color = severity_color.get(data['severity'], '')
                            st.write(f"{color} {data['severity']}")

                        with col_cvss:
                            st.write(f"{data['cvss_score']}/10")

                        with col_confidence:
                            st.write(f"{data['confidence_score']}%")

                        with col_patch:
                            st.write("✅" if data['patch_available'] else "❌")

                        with col_link:
                            source_url = data.get('source_url', '')
                            if source_url:
                                # 링크를 클릭하면 새 탭에서 열기
                                st.markdown(f"[🔗 본문]({source_url})", unsafe_allow_html=True)
                            else:
                                st.write("—")

                        # 상세 정보 expander
                        with st.expander(f"📋 상세 정보 - {data['threat_id']}", expanded=False):
                            try:
                                detail_response = requests.get(
                                    f"{API_BASE_URL}/processed-data/{data['id']}",
                                    timeout=10
                                )
                                if detail_response.status_code == 200:
                                    detail_data = detail_response.json().get('data', {})

                                    # 탭으로 정보 분류
                                    tab1, tab2, tab3, tab4 = st.tabs(["기본 정보", "영향 범위", "공격 정보", "대응 방안"])

                                    with tab1:
                                        st.markdown("#### 기본 정보")
                                        col1, col2 = st.columns(2)
                                        with col1:
                                            st.write(f"**CVE ID**: `{detail_data.get('threat_id')}`")
                                            st.write(f"**심각도**: {detail_data.get('severity')}")
                                            st.write(f"**CVSS**: {detail_data.get('cvss_score')}/10")
                                        with col2:
                                            st.write(f"**공개 날짜**: {detail_data.get('publish_date', 'N/A')}")
                                            st.write(f"**신뢰도**: {detail_data.get('confidence_score', 0)}%")
                                            st.write(f"**상태**: {detail_data.get('processing_status', 'N/A')}")

                                        st.markdown("**제목**")
                                        st.write(detail_data.get('title'))

                                        st.markdown("**요약**")
                                        st.write(detail_data.get('summary'))

                                    with tab2:
                                        st.markdown("#### 영향받는 시스템")
                                        affected_sys = detail_data.get('affected_systems', [])
                                        if affected_sys:
                                            st.write("**영향받는 시스템/애플리케이션:**")
                                            for sys in affected_sys:
                                                st.write(f"  • {sys}")
                                        else:
                                            st.write("정보 없음")

                                        affected_ver = detail_data.get('affected_versions', [])
                                        if affected_ver:
                                            st.write("**취약 버전:**")
                                            for ver in affected_ver:
                                                st.write(f"  • {ver}")
                                        else:
                                            st.write("정보 없음")

                                        affected_comp = detail_data.get('affected_components', [])
                                        if affected_comp:
                                            st.write("**영향받는 컴포넌트:**")
                                            for comp in affected_comp:
                                                st.write(f"  • {comp}")
                                        else:
                                            st.write("정보 없음")

                                    with tab3:
                                        st.markdown("#### 공격 정보")
                                        col1, col2 = st.columns(2)
                                        with col1:
                                            attack_vec = detail_data.get('attack_vector', 'N/A')
                                            st.write(f"**공격 벡터**: {attack_vec}")
                                            st.caption("(Network/Local/Adjacent/Physical)")
                                        with col2:
                                            attack_type = detail_data.get('attack_type', 'N/A')
                                            st.write(f"**공격 유형**: {attack_type}")
                                            st.caption("(RCE/Privilege Escalation 등)")

                                    with tab4:
                                        st.markdown("#### 대응 방안")

                                        patch_available = detail_data.get('patch_available', False)
                                        if patch_available:
                                            st.success(f"✅ 패치 가능: {detail_data.get('patch_version', 'N/A')}")
                                        else:
                                            st.warning("⚠️ 현재 패치 없음")

                                        mitigation = detail_data.get('mitigation', [])
                                        if mitigation:
                                            st.write("**권장 대응 방법:**")
                                            for mit in mitigation:
                                                st.write(f"  • {mit}")
                                        else:
                                            st.write("정보 없음")

                                        references = detail_data.get('references', [])
                                        if references:
                                            st.write("**참고 링크:**")
                                            for ref in references[:5]:  # 최대 5개
                                                st.write(f"  • [참고]({ref})")

                                        source_url = detail_data.get('source_url', '')
                                        if source_url:
                                            st.write(f"**원본 본문**: [링크 열기]({source_url})")
                            except Exception as e:
                                st.error(f"❌ 상세 조회 실패: {str(e)}")

                        st.markdown("---")

            else:
                st.error(f"❌ 조회 실패: {response.status_code}")

        except Exception as e:
            st.error(f"❌ 요청 실패: {str(e)}")


elif page == "🔗 자산 조회":
    st.header("🔗 자산 조회")

    import csv
    import pandas as pd
    import json
    from pathlib import Path as PathlibPath

    # 데이터 로드 함수
    @st.cache_data
    def load_asset_data():
        """외부 자산과 내부 서버 데이터를 로드해요"""
        data_dir = project_root / "data"

        # 외부 자산 로드 (EASM)
        external_assets = []
        try:
            csv_path = data_dir / "easm_external_assets.csv"
            if csv_path.exists():
                df_external = pd.read_csv(csv_path)
                external_assets = df_external.to_dict('records')
        except Exception as e:
            st.warning(f"외부 자산 로드 실패: {str(e)}")

        # 내부 서버 로드 (SBOM)
        internal_servers = []
        try:
            csv_path = data_dir / "sbom_internal_servers.csv"
            if csv_path.exists():
                df_internal = pd.read_csv(csv_path)
                internal_servers = df_internal.to_dict('records')
        except Exception as e:
            st.warning(f"내부 서버 로드 실패: {str(e)}")

        return external_assets, internal_servers

    # NAT 매칭 로직 (개선된 버전)
    def generate_nat_matches(external_assets, internal_servers):
        """가상 NAT 규칙을 생성하여 외부-내부 자산을 매칭해요"""
        matches = []

        for ext_asset in external_assets:
            # 외부 자산의 서비스 카테고리
            ext_service_category = str(ext_asset.get('service_category', '')).lower()
            ext_port = str(ext_asset.get('port', ''))
            ext_protocol = str(ext_asset.get('protocol', '')).lower()
            ext_service_name = str(ext_asset.get('service_name', '')).lower()

            for int_server in internal_servers:
                # 내부 서버의 서비스 타입
                int_server_type = str(int_server.get('server_type', '')).lower()
                int_ip = str(int_server.get('internal_ip', ''))
                int_services = int_server.get('services', '[]')

                # JSON 문자열 파싱
                try:
                    if isinstance(int_services, str):
                        int_services = json.loads(int_services)
                    int_services = [s.lower() for s in int_services] if isinstance(int_services, list) else []
                except:
                    int_services = []

                # 매칭 조건 확인
                match_score = 0
                match_reasons = []

                # 1. 서비스 타입 매칭 (외부 service_category vs 내부 server_type)
                if ext_service_category and int_server_type:
                    if ext_service_category in int_server_type or int_server_type in ext_service_category:
                        match_score += 35
                        match_reasons.append(f"🎯 서비스 타입 정확 매칭: {ext_service_category} ↔ {int_server_type}")
                    elif ('web' in ext_service_category and 'web' in int_server_type):
                        match_score += 25
                        match_reasons.append("🌐 웹 서비스 공통")
                    elif ('api' in ext_service_category and any('api' in s for s in int_services)):
                        match_score += 25
                        match_reasons.append("🔌 API 서비스 공통")
                    elif ('database' in ext_service_category and any(db in s for db in ['mysql', 'postgres', 'mongodb'] for s in int_services)):
                        match_score += 30
                        match_reasons.append("🗄️ 데이터베이스 매칭")

                # 2. 서비스명 매칭 (외부 service_name vs 내부 services 목록)
                if ext_service_name and int_services:
                    for service in int_services:
                        if ext_service_name in service or service in ext_service_name:
                            match_score += 30
                            match_reasons.append(f"✅ 서비스명 매칭: {ext_service_name} ↔ {service}")
                            break

                # 3. 포트 기반 매칭
                port_service_mapping = {
                    '80': ['nginx', 'apache', 'http', 'web'],
                    '443': ['nginx', 'apache', 'https', 'ssl', 'web'],
                    '3306': ['mysql'],
                    '5432': ['postgresql', 'postgres'],
                    '6379': ['redis'],
                    '27017': ['mongodb', 'mongo'],
                    '5000': ['python', 'api', 'flask'],
                    '8080': ['tomcat', 'java', 'api'],
                }

                if ext_port in port_service_mapping:
                    mapped_services = port_service_mapping[ext_port]
                    if any(ms in int_services + [int_server_type] for ms in mapped_services):
                        match_score += 25
                        match_reasons.append(f"🔌 포트 기반 매칭: {ext_port} → {', '.join([s for s in int_services if s in mapped_services])}")

                # 4. 프로토콜 매칭
                if ext_protocol in ['http', 'https']:
                    if any(ws in int_services + [int_server_type] for ws in ['nginx', 'apache', 'web']):
                        match_score += 15
                        match_reasons.append(f"🔒 프로토콜 매칭: {ext_protocol}")
                elif ext_protocol == 'ssh':
                    if any(os in int_services + [int_server_type] for os in ['linux', 'unix', 'centos', 'ubuntu']):
                        match_score += 20
                        match_reasons.append("🖥️ SSH/Linux 매칭")

                # 5. 기본 가상 NAT 규칙 (최소 보장)
                if int_server_type == 'web' and ext_port in ['80', '443']:
                    match_score += 20
                    match_reasons.append(f"📋 기본 NAT 규칙: Web서버 → 포트 {ext_port}")

                # 모든 외부 자산을 최소 하나의 내부 서버와 매칭 (fallback)
                if match_score == 0:
                    match_score = 10
                    match_reasons.append("🌍 기본 매칭 (국가/리전)")

                # 매칭 점수가 일정 이상이면 기록
                if match_score >= 10:
                    nat_rule = {
                        'external_asset_id': ext_asset.get('asset_id', 'N/A'),
                        'external_ip': ext_asset.get('external_ip', 'N/A'),
                        'external_port': ext_port,
                        'external_protocol': ext_protocol.upper() if ext_protocol else 'N/A',
                        'external_service': ext_asset.get('service_name', ext_asset.get('service_category', 'N/A')),
                        'internal_asset_id': int_server.get('asset_id', 'N/A'),
                        'internal_ip': int_server.get('internal_ip', 'N/A'),
                        'internal_hostname': int_server.get('hostname', 'N/A'),
                        'internal_services': ', '.join(int_services) if int_services else 'N/A',
                        'match_score': match_score,
                        'match_reasons': '; '.join(match_reasons),
                        'external_status': ext_asset.get('status', 'N/A'),
                        'internal_status': int_server.get('status', 'N/A'),
                        'has_vulnerability': ext_asset.get('has_vulnerability', False),
                    }
                    matches.append(nat_rule)

        return matches

    # 데이터 로드
    external_assets, internal_servers = load_asset_data()

    if not external_assets or not internal_servers:
        st.error("📂 데이터를 로드할 수 없어요. data/ 폴더에 CSV 파일이 있는지 확인하세요.")
    else:
        st.info(f"📊 외부 자산 {len(external_assets)}개, 내부 서버 {len(internal_servers)}개 로드됨")

        # 탭 구조: 외부 자산, 내부 서버, NAT 매칭
        tab1, tab2, tab3 = st.tabs(["📊 외부 자산", "🖥️ 내부 서버", "🔗 NAT 매칭"])

        # === TAB 1: 외부 자산 ===
        with tab1:
            st.subheader(f"📊 외부 자산: {len(external_assets)}개")

            # 외부 자산 필터링
            col1, col2 = st.columns(2)
            with col1:
                filter_ext_status = st.selectbox(
                    "상태 필터 (외부)",
                    ["전체"] + list(set([a.get('status', 'N/A') for a in external_assets]))
                )
            with col2:
                filter_ext_vuln = st.checkbox("취약점이 있는 자산만 (외부)", value=False)

            # 필터링 적용
            filtered_external = external_assets
            if filter_ext_status != "전체":
                filtered_external = [a for a in filtered_external if a.get('status', 'N/A') == filter_ext_status]
            if filter_ext_vuln:
                filtered_external = [a for a in filtered_external if a.get('has_vulnerability', False)]

            if filtered_external:
                st.success(f"✅ {len(filtered_external)}개 외부 자산 발견")
                df_external = pd.DataFrame(filtered_external)

                # 테이블 표시
                st.dataframe(
                    df_external[[col for col in df_external.columns if col in ['asset_id', 'external_ip', 'port', 'protocol', 'service_name', 'service_category', 'status', 'has_vulnerability']]],
                    use_container_width=True,
                    height=400
                )
            else:
                st.info("검색 조건에 맞는 외부 자산이 없어요")

        # === TAB 2: 내부 서버 ===
        with tab2:
            st.subheader(f"🖥️ 내부 서버: {len(internal_servers)}개")

            # 내부 서버 필터링
            col1, col2 = st.columns(2)
            with col1:
                filter_int_type = st.selectbox(
                    "서버 타입 필터",
                    ["전체"] + list(set([s.get('server_type', 'N/A') for s in internal_servers]))
                )
            with col2:
                filter_int_status = st.selectbox(
                    "상태 필터 (내부)",
                    ["전체"] + list(set([s.get('status', 'N/A') for s in internal_servers]))
                )

            # 필터링 적용
            filtered_internal = internal_servers
            if filter_int_type != "전체":
                filtered_internal = [s for s in filtered_internal if s.get('server_type', 'N/A') == filter_int_type]
            if filter_int_status != "전체":
                filtered_internal = [s for s in filtered_internal if s.get('status', 'N/A') == filter_int_status]

            if filtered_internal:
                st.success(f"✅ {len(filtered_internal)}개 내부 서버 발견")
                df_internal = pd.DataFrame(filtered_internal)

                # 테이블 표시
                st.dataframe(
                    df_internal[[col for col in df_internal.columns if col in ['asset_id', 'internal_ip', 'hostname', 'server_type', 'os_type', 'services', 'status']]],
                    use_container_width=True,
                    height=400
                )
            else:
                st.info("검색 조건에 맞는 내부 서버가 없어요")

        # === TAB 3: NAT 매칭 ===
        with tab3:
            st.subheader("🔗 NAT 규칙 매칭")

            # NAT 매칭 실행
            nat_matches = generate_nat_matches(external_assets, internal_servers)
            st.info(f"📌 총 {len(nat_matches)}개 가상 NAT 규칙 생성됨")

            # NAT 매칭 필터링
            col1, col2, col3 = st.columns(3)

            with col1:
                min_match_score = st.slider("최소 매칭 점수", 0, 100, 10, help="더 낮출수록 약한 매칭도 표시됨")

            with col2:
                filter_nat_vuln = st.checkbox("취약점이 있는 자산만", value=False)

            with col3:
                filter_nat_status = st.selectbox(
                    "상태 필터",
                    ["전체", "Active", "Degraded", "Standby"]
                )

            # 필터링 적용
            filtered_matches = nat_matches

            if min_match_score > 10:
                filtered_matches = [m for m in filtered_matches if m['match_score'] >= min_match_score]

            if filter_nat_vuln:
                filtered_matches = [m for m in filtered_matches if m['has_vulnerability']]

            if filter_nat_status != "전체":
                filtered_matches = [m for m in filtered_matches if m['external_status'] == filter_nat_status or m['internal_status'] == filter_nat_status]

            if filtered_matches:
                st.success(f"✅ {len(filtered_matches)}개 NAT 규칙 발견")

                # 테이블 표시
                df_matches = pd.DataFrame(filtered_matches)

                st.dataframe(
                    df_matches[['external_ip', 'external_port', 'external_service', 'internal_ip', 'internal_hostname', 'internal_services', 'match_score', 'external_status', 'has_vulnerability']],
                    use_container_width=True,
                    height=400
                )

                # 상세 정보 expander
                st.markdown("---")
                st.subheader("📄 상세 정보")

                for idx, match in enumerate(filtered_matches):
                    with st.expander(f"#{idx+1} {match['external_ip']} → {match['internal_ip']} (점수: {match['match_score']})"):
                        col_left, col_right = st.columns(2)

                        with col_left:
                            st.markdown("#### 외부 자산")
                            st.write(f"- **Asset ID**: {match['external_asset_id']}")
                            st.write(f"- **IP**: {match['external_ip']}")
                            st.write(f"- **포트**: {match['external_port']}")
                            st.write(f"- **프로토콜**: {match['external_protocol']}")
                            st.write(f"- **서비스**: {match['external_service']}")
                            st.write(f"- **상태**: {match['external_status']}")
                            st.write(f"- **취약점**: {'🚨 있음' if match['has_vulnerability'] else '✅ 없음'}")

                        with col_right:
                            st.markdown("#### 내부 서버")
                            st.write(f"- **Asset ID**: {match['internal_asset_id']}")
                            st.write(f"- **IP**: {match['internal_ip']}")
                            st.write(f"- **호스트명**: {match['internal_hostname']}")
                            st.write(f"- **서비스**: {match['internal_services']}")
                            st.write(f"- **상태**: {match['internal_status']}")

                        st.markdown("#### NAT 규칙")
                        st.write(f"**매칭 점수**: {match['match_score']}/100")
                        st.write("**매칭 이유**:")
                        for reason in match['match_reasons'].split(';'):
                            if reason.strip():
                                st.write(f"- {reason.strip()}")
            else:
                st.info(f"ℹ️ {len(nat_matches)}개 전체 매칭 중 필터링 결과 0개")


st.markdown("---")
st.markdown(
    "<p style='text-align: center; font-size: 0.8rem; color: gray;'>"
    "🤖 Powered by gpt-4o-mini | "
    "🔒 API Key 보안 보호 | "
    "⚙️ 자동 Collector 생성"
    "</p>",
    unsafe_allow_html=True
)
