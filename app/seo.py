"""
SEO kỹ thuật dùng chung: địa chỉ gốc, canonical, chuyển hướng www, dữ liệu có cấu trúc, sitemap, robots.
"""
import html
import json
import os
import re
import xml.etree.ElementTree as ET
from urllib.parse import quote, urlsplit

from flask import current_app, redirect, request, url_for
from jinja2.utils import htmlsafe_json_dumps

# Các trang danh sách có phân trang: ?page=2 là nội dung riêng nên được giữ trong canonical
PAGINATED_ENDPOINTS = {'main.products', 'main.blog', 'main.projects'}

# Phần giới thiệu trên Google viết riêng cho từng sản phẩm (theo slug).
# Sản phẩm không có ở đây dùng câu mẫu chung product_meta_description.
PRODUCT_META_DESCRIPTIONS = {
    'keo-cha-ron-epoxy-bricon-2-thanh-phan':
        'Keo chà ron Epoxy 2 thành phần cho nhà tắm, bếp, hồ bơi. Chống thấm, kháng hóa chất. '
        'Có 30 màu cơ bản, nhận pha màu theo ý thích. Khe ron 1-10 mm.',
    'keo-cha-ron-bricon-ngoai-that-extra':
        'Keo chà ron bột túi 1 kg cho chỗ hay ướt và ngoài trời: sân thượng, WC, hồ bơi. '
        'Chống nấm mốc, chịu mài mòn, khe ron 1-6 mm. Đạt TCVN 7899-3:2008.',
    'keo-cha-ron-bricon-noi-ngoai-that-dang-hop':
        'Keo chà ron bột đóng hộp 1 kg, dùng được cả trong nhà và ngoài trời: sân thượng, WC, hồ bơi. '
        'Khe ron 1-6 mm, hạn dùng 18 tháng. Đạt TCVN 7899-3:2008.',
    'keo-cha-ron-bricon-noi-that':
        'Keo chà ron bột túi 1 kg cho tường, sàn trong nhà ở khu khô ráo. Mịn, ít bám bẩn, '
        'khe ron 1-6 mm. Chỗ thường xuyên có nước nên chọn loại Extra.',
}


# ==================== ĐỊA CHỈ ====================
def site_root():
    """Địa chỉ gốc không có dấu / cuối, lấy từ cài đặt main_url (VD: https://bricon.vn)"""
    from app.models.settings import get_setting
    parts = urlsplit((get_setting('main_url', '') or '').strip())
    if parts.scheme in ('http', 'https') and parts.netloc:
        return f'{parts.scheme}://{parts.netloc}'
    return request.url_root.rstrip('/')


def site_url(endpoint, **values):
    """Như url_for(_external=True) nhưng luôn theo địa chỉ gốc của website"""
    return site_root() + url_for(endpoint, **values)


def absolute_url(url):
    """Đổi đường dẫn nội bộ (/static/...) thành địa chỉ đầy đủ"""
    return site_root() + url if url and url.startswith('/') and not url.startswith('//') else url


def page_number():
    """Số trang của các trang danh sách, mặc định 1"""
    if request.endpoint not in PAGINATED_ENDPOINTS:
        return 1
    return max(request.args.get('page', 1, type=int), 1)


def page_suffix():
    """Phần thêm vào tiêu đề để trang 2, 3... không trùng tiêu đề trang 1"""
    return f' - Trang {page_number()}' if page_number() > 1 else ''


def canonical_url():
    """Địa chỉ chính thức của trang: bỏ sort, search... và chỉ giữ số trang"""
    url = site_root() + quote(request.path)
    return f'{url}?page={page_number()}' if page_number() > 1 else url


def redirect_www():
    """Chuyển www.<tên miền> về tên miền chính trong main_url (301)"""
    host = request.host.lower()
    if not host.startswith('www.') or request.method not in ('GET', 'HEAD'):
        return None
    root = site_root()
    if urlsplit(root).netloc.lower() != host[4:]:
        return None
    query = request.query_string.decode('latin-1')
    return redirect(root + quote(request.path) + (f'?{query}' if query else ''), code=301)


# ==================== NỘI DUNG THẺ META / JSON-LD ====================
def meta_text(value, length=160):
    """Chữ thuần một dòng từ nội dung HTML, cắt ở ranh giới từ"""
    text = html.unescape(re.sub(r'<[^>]+>', ' ', str(value or '')))
    text = ' '.join(text.split())
    if len(text) <= length:
        return text
    return text[:length - 1].rsplit(' ', 1)[0].rstrip(' ,.;:-–') + '…'


def first_paragraph(value, length=260):
    """Đoạn chữ đầu tiên trong nội dung HTML, dùng làm câu giới thiệu ngắn"""
    for paragraph in re.findall(r'<p\b[^>]*>(.*?)</p>', str(value or ''), re.S | re.I):
        text = meta_text(paragraph, length)
        if text:
            return text
    return meta_text(value, length)


def _prune(value):
    """Bỏ các trường rỗng để không khai dữ liệu trống"""
    if isinstance(value, dict):
        value = {k: _prune(v) for k, v in value.items()}
        return {k: v for k, v in value.items() if v not in (None, '', [], {})}
    if isinstance(value, (list, tuple)):
        return [v for v in map(_prune, value) if v not in (None, '', [], {})]
    return value


def jsonld(data):
    """Xuất JSON-LD hợp lệ (tự xử lý xuống dòng, ngoặc kép) và an toàn trong thẻ <script>"""
    return htmlsafe_json_dumps(_prune(data), dumps=json.dumps, ensure_ascii=False)


def breadcrumb(*items):
    """BreadcrumbList từ các cặp (tên, địa chỉ), tự thêm Trang chủ ở đầu"""
    return {
        '@context': 'https://schema.org',
        '@type': 'BreadcrumbList',
        'itemListElement': [
            {'@type': 'ListItem', 'position': i, 'name': name, 'item': url}
            for i, (name, url) in enumerate([('Trang chủ', site_url('main.index')), *items], 1)
        ],
    }


def item_list(name, items):
    """ItemList từ các cặp (tên, địa chỉ)"""
    return {
        '@context': 'https://schema.org',
        '@type': 'ItemList',
        'name': name,
        'itemListElement': [
            {'@type': 'ListItem', 'position': i, 'name': title, 'url': url}
            for i, (title, url) in enumerate(items, 1)
        ],
    }


# ==================== SITEMAP & ROBOTS ====================
def build_sitemap():
    """Sitemap luôn mới: đọc thẳng từ database mỗi lần được gọi"""
    from app import db
    from app.main.routes.home import get_available_policies
    from app.models.content import BLOG_TOPICS, Blog
    from app.models.features import is_feature_enabled
    from app.models.job import Job
    from app.models.media import Project
    from app.models.product import Category, Product

    entries = [(site_url(f'main.{name}'), None)
               for name in ('index', 'about', 'contact', 'distributors', 'color_chart', 'installation_guide',
                            'technical_docs')]
    entries += [(site_url('main.policy', policy_slug=slug), None) for slug in get_available_policies()]
    if is_feature_enabled('faqs'):
        entries.append((site_url('main.faq'), None))

    def add(feature, list_endpoint, detail_endpoint, model):
        if not is_feature_enabled(feature):
            return
        entries.append((site_url(list_endpoint), None))
        rows = db.session.query(model.slug, model.updated_at).filter(model.is_active.is_(True)).order_by(model.id)
        entries.extend((site_url(detail_endpoint, slug=slug), updated) for slug, updated in rows)

    add('products', 'main.products', 'main.product_detail', Product)
    if is_feature_enabled('products'):
        slugs = db.session.query(Category.slug).filter(Category.is_active.is_(True)).order_by(Category.id)
        entries += [(site_url('main.products', category_slug=slug), None) for (slug,) in slugs]
    add('blogs', 'main.blog', 'main.blog_detail', Blog)
    if is_feature_enabled('blogs'):
        used = {topic for (topic,) in db.session.query(Blog.topic).filter(Blog.is_active.is_(True)).distinct()}
        entries += [(site_url('main.blog', category_slug=topic), None) for topic in BLOG_TOPICS if topic in used]
    add('projects', 'main.projects', 'main.project_detail', Project)
    add('careers', 'main.careers', 'main.job_detail', Job)

    urlset = ET.Element('urlset', xmlns='http://www.sitemaps.org/schemas/sitemap/0.9')
    for loc, updated in entries:
        url = ET.SubElement(urlset, 'url')
        ET.SubElement(url, 'loc').text = loc
        if updated:
            ET.SubElement(url, 'lastmod').text = updated.strftime('%Y-%m-%d')
    return ET.tostring(urlset, encoding='utf-8', xml_declaration=True)


def build_robots():
    return f'User-agent: *\nDisallow: /admin/\nAllow: /\n\nSitemap: {site_root()}/sitemap.xml\n'


# ==================== ĐĂNG KÝ ====================
def asset_url(filename):
    """
    Địa chỉ file CSS/JS kèm mốc sửa đổi (?v=...). Máy chủ cho trình duyệt giữ file tĩnh 30 ngày,
    nên file đổi thì địa chỉ phải đổi theo, khách mới nhận được bản mới ngay.
    """
    try:
        version = int(os.path.getmtime(os.path.join(current_app.static_folder, filename)))
    except OSError:
        return url_for('static', filename=filename)
    return url_for('static', filename=filename, v=version)


def init_app(app):
    app.add_template_filter(jsonld)
    app.add_template_filter(meta_text)
    app.add_template_filter(first_paragraph)
    from app.models.content import BLOG_TOPICS
    app.add_template_global(BLOG_TOPICS, 'blog_topics')
    app.add_template_global(asset_url)
    app.add_template_global(site_url)
    app.add_template_global(absolute_url)
    app.add_template_global(canonical_url)
    app.add_template_global(page_suffix)
    app.add_template_global(breadcrumb, 'breadcrumb_ld')
    app.add_template_global(item_list, 'item_list_ld')
