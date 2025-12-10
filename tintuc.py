import streamlit as st
import streamlit.components.v1 as components
import feedparser
from openai import OpenAI
from PIL import Image, ImageDraw, ImageFont
import textwrap
import io
import json
import requests
import re
import os
import urllib.parse
from datetime import datetime
import time

# --- CẤU HÌNH ---
HISTORY_FILE = "history.json"

st.set_page_config(
    page_title="VnExpress Infographic (Pro)",
    page_icon="🤖",
    layout="wide"
)

# --- DANH SÁCH RSS FEEDS (Đã thêm mục Xe) ---
RSS_FEEDS = {
    'tin-moi-nhat': {'name': '⭐ Tin mới nhất', 'url': 'https://vnexpress.net/rss/tin-moi-nhat.rss'},
    'thoi-su': {'name': '📰 Thời sự', 'url': 'https://vnexpress.net/rss/thoi-su.rss'},
    'the-gioi': {'name': '🌍 Thế giới', 'url': 'https://vnexpress.net/rss/the-gioi.rss'},
    'kinh-doanh': {'name': '💰 Kinh doanh', 'url': 'https://vnexpress.net/rss/kinh-doanh.rss'},
    'oto-xe-may': {'name': '🚗 Xe', 'url': 'https://vnexpress.net/rss/oto-xe-may.rss'}, # <--- MỤC MỚI THÊM
    'phap-luat': {'name': '⚖️ Pháp luật', 'url': 'https://vnexpress.net/rss/phap-luat.rss'},
    'doi-song': {'name': '🛋️ Đời sống', 'url': 'https://vnexpress.net/rss/doi-song.rss'},
    'du-lich': {'name': '✈️ Du lịch', 'url': 'https://vnexpress.net/rss/du-lich.rss'},
    'khoa-hoc': {'name': '🔬 Khoa học', 'url': 'https://vnexpress.net/rss/khoa-hoc.rss'},
    'giai-tri': {'name': '🎬 Giải trí', 'url': 'https://vnexpress.net/rss/giai-tri.rss'},
    'the-thao': {'name': '⚽ Thể thao', 'url': 'https://vnexpress.net/rss/the-thao.rss'},
    'suc-khoe': {'name': '❤️ Sức khỏe', 'url': 'https://vnexpress.net/rss/suc-khoe.rss'}
}

# --- HÀM QUẢN LÝ LỊCH SỬ ---
def load_history():
    if not os.path.exists(HISTORY_FILE):
        return []
    try:
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except:
        return []

def save_to_history(link):
    history = load_history()
    if link not in history:
        history.append(link)
        with open(HISTORY_FILE, "w", encoding="utf-8") as f:
            json.dump(history, f)

# --- HÀM HỖ TRỢ ---
def clean_html(raw_html):
    cleanr = re.compile('<.*?>')
    cleantext = re.sub(cleanr, '', raw_html)
    return cleantext

def get_font(size, bold=False):
    try:
        font_name = "Roboto-Bold.ttf" if bold else "Roboto-Regular.ttf"
        return ImageFont.truetype(font_name, size)
    except IOError:
        try:
            font_name = "arialbd.ttf" if bold else "arial.ttf"
            return ImageFont.truetype(font_name, size)
        except IOError:
            return ImageFont.load_default()

# --- HÀM TẢI VÀ LỌC TIN (CÓ CHỐNG CACHE) ---
def fetch_and_filter_news(feed_key):
    """Hàm xử lý logic tải tin và lọc tin đã đọc"""
    history_links = load_history()
    try:
        # Thêm timestamp vào URL để đánh lừa server là yêu cầu mới -> Tránh bị cache cũ
        raw_url = RSS_FEEDS[feed_key]['url']
        anti_cache_url = f"{raw_url}?t={int(time.time())}"
        
        feed_data = feedparser.parse(anti_cache_url)
        
        # Lấy tối đa 50 tin từ RSS
        all_entries = feed_data.entries[:50]
        filtered_entries = []
        
        # Lọc bỏ tin đã có trong history
        for entry in all_entries:
            if entry.link not in history_links:
                filtered_entries.append(entry)
        
        # Chuyển đổi sang format của app
        articles = [
            {
                'title': entry.title,
                'link': entry.link,
                'description': clean_html(entry.description),
                'pubDate': entry.published
            }
            for entry in filtered_entries
        ]
        return articles, len(all_entries)
    except Exception as e:
        return [], 0

# --- HÀM NÚT CHIA SẺ ---
def get_share_link_button_html(link_to_share):
    button_style = """
        display: inline-flex; align-items: center; justify-content: center;
        background-color: #ffffff; color: #31333F;
        border: 1px solid rgba(49, 51, 63, 0.2);
        padding: 0.25rem 0.75rem; border-radius: 0.5rem;
        cursor: pointer; font-family: sans-serif; font-size: 1rem;
        height: 40px; width: 100%; box-sizing: border-box;
    """
    js_code = f"""
        <script>
        function shareLinkJs() {{
            const url = '{link_to_share}';
            if (navigator.share) {{
                navigator.share({{ title: 'Đọc bài viết', url: url }}).catch(console.error);
            }} else {{
                navigator.clipboard.writeText(url).then(() => {{ alert('✅ Đã sao chép link!'); }})
                .catch(() => {{ prompt('Copy link:', url); }});
            }}
        }}
        </script>
        <div style="display: flex; align-items: center; height: 100%;">
            <button onclick="shareLinkJs()" style="{button_style}">📤 Chia sẻ Link</button>
        </div>
    """
    return js_code

# --- HÀM VẼ INFOGRAPHIC ---
def create_infographic_image(article_title, analysis_data):
    COLORS = {
        "bg_left": "#FFFFFF", "bg_right": "#10b981", 
        "header_bg": "#047857", "text_main": "#1e293b",
        "text_light": "#FFFFFF", "accent": "#fbbf24", "box_bg": "#f8fafc"
    }

    width = 1200
    height = 1600
    img = Image.new('RGB', (width, height), color=COLORS["bg_left"])
    draw = ImageDraw.Draw(img)

    try:
        title_font = get_font(56, bold=True)
        header_font = get_font(36, bold=True)
        body_font = get_font(30)
        stat_font = get_font(40, bold=True)
        small_font = get_font(24)
    except:
        title_font = header_font = body_font = stat_font = small_font = ImageFont.load_default()

    # Layout
    sidebar_width = int(width * 0.35)
    sidebar_x = width - sidebar_width
    draw.rectangle([(sidebar_x, 0), (width, height)], fill=COLORS["bg_right"])

    header_height = 400
    draw.rectangle([(0, 0), (width, header_height)], fill=COLORS["header_bg"])
    draw.line([(50, header_height - 20), (width - 50, header_height - 20)], fill=COLORS["accent"], width=5)

    # Tiêu đề
    wrapped_title = textwrap.wrap(article_title, width=35)
    title_y = 80
    for line in wrapped_title:
        bbox = draw.textbbox((0, 0), line, font=title_font)
        text_w = bbox[2] - bbox[0]
        draw.text(((width - text_w)/2, title_y), line, font=title_font, fill=COLORS["text_light"])
        title_y += 70

    # Nội dung chính
    main_x = 50
    main_y = header_height + 60
    main_width = width - sidebar_width - 100

    draw.text((main_x, main_y), "TÓM TẮT CHÍNH", font=header_font, fill=COLORS["text_main"])
    draw.rectangle([(main_x, main_y + 50), (main_x + 100, main_y + 55)], fill=COLORS["accent"])
    main_y += 100

    for i, point in enumerate(analysis_data.get('mainPoints', [])):
        circle_size = 50
        draw.ellipse([(main_x, main_y), (main_x + circle_size, main_y + circle_size)], fill=COLORS["header_bg"])
        draw.text((main_x + 18, main_y + 8), str(i+1), font=header_font, fill="white")

        text_x = main_x + 70
        wrapped_point = textwrap.wrap(point, width=40)
        text_height = len(wrapped_point) * 40 + 20
        draw.rectangle([(text_x - 10, main_y - 10), (main_x + main_width, main_y + text_height)], fill=COLORS["box_bg"], outline="#cbd5e1")

        current_text_y = main_y
        for line in wrapped_point:
            draw.text((text_x, current_text_y), line, font=body_font, fill=COLORS["text_main"])
            current_text_y += 40
        main_y += text_height + 40

    # Sidebar
    side_x = sidebar_x + 40
    side_y = header_height + 60
    
    if analysis_data.get('statistics'):
        draw.text((side_x, side_y), "CON SỐ", font=header_font, fill=COLORS["accent"])
        side_y += 60
        for stat in analysis_data['statistics']:
            wrapped_stat = textwrap.wrap(stat, width=15)
            for line in wrapped_stat:
                draw.text((side_x, side_y), line, font=stat_font, fill=COLORS["text_light"])
                side_y += 45
            side_y += 30
            draw.line([(side_x, side_y), (side_x + 200, side_y)], fill="#FFFFFF", width=2)
            side_y += 30

    side_y += 50
    draw.text((side_x, side_y), "TỪ KHÓA", font=header_font, fill=COLORS["accent"])
    side_y += 60

    for kw in analysis_data.get('keywords', []):
        bbox = draw.textbbox((0, 0), kw, font=small_font)
        kw_w = bbox[2] - bbox[0]
        draw.rounded_rectangle([(side_x, side_y), (side_x + kw_w + 30, side_y + 50)], radius=10, outline=COLORS["accent"], width=2)
        draw.text((side_x + 15, side_y + 10), kw, font=small_font, fill=COLORS["text_light"])
        side_y += 70

    draw.rectangle([(0, height - 80), (width, height)], fill="#0f172a")
    draw.text((width/2 - 150, height - 50), "News AI Generator (GPT-4o) | Nguồn: VnExpress", font=small_font, fill="#94a3b8")

    return img

# --- UI CHÍNH ---
def main():
    with st.sidebar:
        st.header("⚙️ Cấu hình OpenAI")
        
        api_key = None
        if "OPENAI_API_KEY" in st.secrets:
            api_key = st.secrets["OPENAI_API_KEY"]
            st.success("✅ Đã kết nối API Key từ hệ thống")
        else:
            api_key = st.text_input("Nhập OpenAI API Key", type="password")
            if not api_key:
                st.warning("⚠️ Chưa có API Key")
        
        st.header("📡 Chọn nguồn tin")
        selected_feed_key = st.selectbox(
            "Chuyên mục",
            options=list(RSS_FEEDS.keys()),
            format_func=lambda x: RSS_FEEDS[x]['name']
        )
        
        # Nút Sidebar
        if st.button("🔄 Tải tin mới (50 tin)"):
            with st.spinner("Đang tải RSS..."):
                articles, total_fetched = fetch_and_filter_news(selected_feed_key)
                st.session_state['articles'] = articles
                
                if 'last_result' in st.session_state:
                    del st.session_state['last_result']
                    
                msg = f"Tìm thấy {total_fetched} tin, đã ẩn {total_fetched - len(articles)} tin cũ."
                st.success(f"{msg}\nCòn lại {len(articles)} tin mới!")

        if st.button("🗑️ Xóa lịch sử (Reset)", help="Quên hết các bài đã đọc"):
            if os.path.exists(HISTORY_FILE):
                os.remove(HISTORY_FILE)
            st.toast("Đã xóa lịch sử! Hãy tải lại tin.")

    st.title(f"📰 VnExpress AI: {RSS_FEEDS[selected_feed_key]['name']}")

    # --- KẾT QUẢ ---
    if 'last_result' in st.session_state:
        st.divider()
        st.markdown(f"### 🎨 Kết quả: {st.session_state['last_result']['title']}")
        
        original_link = st.session_state['last_result']['original_article']['link']
        col_link_text, col_share_btn = st.columns([3, 1])
        with col_link_text:
             st.markdown(f"<div style='display: flex; align-items: center; height: 100%;'>🔗 <b>Link gốc:</b>&nbsp;<a href='{original_link}' target='_blank'>{original_link}</a></div>", unsafe_allow_html=True)
        with col_share_btn:
             components.html(get_share_link_button_html(original_link), height=50)
        
        col_img, col_action = st.columns([1.5, 1])
        with col_img:
            st.image(st.session_state['last_result']['image'], caption="Infographic GPT-4o", use_column_width=True)
        with col_action:
            st.info("Các hành động tiếp theo:")
            
            buf = io.BytesIO()
            st.session_state['last_result']['image'].save(buf, format="PNG")
            byte_im = buf.getvalue()
            st.download_button("⬇️ Tải ảnh xuống máy", data=byte_im, file_name=f"infographic_{int(datetime.now().timestamp())}.png", mime="image/png", type="primary", use_container_width=True)
            
            search_query = urllib.parse.quote(st.session_state['last_result']['title'])
            search_url = f"https://www.google.com/search?q={search_query}&tbm=isch"
            st.link_button("🔍 Tìm ảnh minh họa (Google Image)", search_url, type="secondary", use_container_width=True)

            st.write("---")
            
            if st.button("✅ Đã xong (Ẩn bài này)", type="secondary", use_container_width=True):
                article_to_remove = st.session_state['last_result']['original_article']
                save_to_history(article_to_remove['link'])
                
                if 'articles' in st.session_state:
                    try:
                        st.session_state['articles'] = [a for a in st.session_state['articles'] if a['link'] != article_to_remove['link']]
                        st.toast("Đã lưu vào lịch sử!", icon="💾")
                    except ValueError: pass
                
                del st.session_state['last_result']
                st.rerun()
        st.divider()

    # --- DANH SÁCH CHỜ ---
    if 'articles' not in st.session_state:
        st.session_state['articles'] = []

    # BỐ CỤC: Tiêu đề + Nút Làm đầy
    col_header, col_refill = st.columns([4, 1])
    
    with col_header:
        count = len(st.session_state['articles'])
        if count > 0:
             st.subheader(f"📝 Danh sách chờ ({count} tin)")
        else:
             st.subheader("📝 Danh sách chờ (Trống)")

    with col_refill:
        # Nút Làm đầy (Refill)
        if st.button("🔄 Làm đầy", help="Kiểm tra xem VnExpress có bài mới chưa"):
            with st.spinner("Đang kết nối VnExpress..."):
                old_count = len(st.session_state['articles'])
                articles, total_fetched = fetch_and_filter_news(selected_feed_key)
                st.session_state['articles'] = articles
                
                new_count = len(articles)
                
                if new_count == old_count:
                    st.toast("Đã kiểm tra: Chưa có bài mới trên báo!", icon="ℹ️")
                else:
                    st.toast(f"Đã cập nhật! Có {new_count} tin trong danh sách.", icon="✅")
                    if 'last_result' in st.session_state:
                         del st.session_state['last_result']
                    st.rerun()

    # Kiểm tra danh sách rỗng
    if len(st.session_state['articles']) == 0:
        st.info("👈 Danh sách trống. Hãy bấm 'Làm đầy' hoặc chọn chuyên mục khác.")
        return

    article_titles = [a['title'] for a in st.session_state['articles']]
    selected_title = st.selectbox("Chọn bài để làm:", article_titles)
    selected_article = next(a for a in st.session_state['articles'] if a['title'] == selected_title)
    
    with st.expander("👀 Xem nội dung gốc", expanded=True):
        st.write(selected_article['description'])
        st.markdown(f"**Link:** [{selected_article['link']}]({selected_article['link']})")
        st.caption(f"Ngày đăng: {selected_article['pubDate']}")

    if 'last_result' in st.session_state:
        st.warning("⚠️ Vui lòng xử lý xong kết quả phía trên trước.")
    else:
        col1, col2 = st.columns([1, 4])
        with col1:
            if st.button("✨ Tạo ảnh", type="primary"):
                if not api_key:
                    st.error("❌ Chưa tìm thấy API Key!")
                    return

                with st.spinner("Đang xử lý..."):
                    try:
                        client = OpenAI(api_key=api_key)
                        prompt_content = f"""
                        Phân tích bài báo sau và trả về JSON thuần túy (Tiếng Việt).
                        Tiêu đề: {selected_article['title']}
                        Nội dung: {selected_article['description']}
                        
                        JSON format:
                        {{
                            "mainPoints": ["ý 1", "ý 2", "ý 3"],
                            "keywords": ["kw1", "kw2"],
                            "statistics": ["số 1", "số 2"]
                        }}
                        """

                        response = client.chat.completions.create(
                            model="gpt-4o-mini",
                            messages=[
                                {"role": "system", "content": "You are a JSON assistant."},
                                {"role": "user", "content": prompt_content}
                            ],
                            response_format={ "type": "json_object" }
                        )
                        
                        analysis_data = json.loads(response.choices[0].message.content)
                        img = create_infographic_image(selected_article['title'], analysis_data)
                        
                        st.session_state['last_result'] = {
                            'title': selected_article['title'],
                            'image': img,
                            'analysis': analysis_data,
                            'original_article': selected_article
                        }
                        st.rerun()
                    except Exception as e:
                        st.error(f"Lỗi: {str(e)}")

        with col2:
            if st.button("🚫 Bỏ qua tin này"):
                save_to_history(selected_article['link'])
                st.session_state['articles'] = [
                    a for a in st.session_state['articles'] 
                    if a['link'] != selected_article['link']
                ]
                st.toast(f"Đã bỏ qua: {selected_article['title']}", icon="🗑️")
                st.rerun()

if __name__ == "__main__":
    main()
