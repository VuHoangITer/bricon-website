"""
Kiến thức cho chatbot: đọc thẳng nội dung ĐANG HIỂN THỊ CÔNG KHAI trên website.

- overview(): danh mục gọn của cả web (sản phẩm, bài viết, dự án...), luôn gửi kèm mỗi câu hỏi.
- search():   nội dung chi tiết của những phần liên quan nhất tới câu hỏi.

Thêm / sửa / ẩn nội dung trong admin thì chatbot biết theo sau tối đa CACHE_SECONDS giây.
Không đọc: bài nháp, tài khoản, liên hệ khách gửi, đề thi trắc nghiệm.
"""
import html
import math
import re
import time
import unicodedata
from collections import Counter
from urllib.parse import urlsplit

from flask import current_app
from sqlalchemy.orm import joinedload

from app.seo import absolute_url, site_url

CACHE_SECONDS = 120
CHUNK_CHARS = 1200      # độ dài mỗi đoạn nội dung
MAX_CONTEXT_CHARS = 9000  # tổng nội dung chi tiết gửi kèm một câu hỏi
MAX_CHUNKS_PER_PAGE = 3
MAX_PRODUCTS = 5         # số trang sản phẩm được xếp trước bài viết
MAX_PRODUCT_CHARS = 5000
MAX_BLOGS_IN_OVERVIEW = 80

_cache = {'at': 0.0, 'root': None, 'data': None}

# Khách hỏi chỗ mua (chữ đã bỏ dấu) thì mới tra danh sách đại lý
ASK_PLACE = re.compile(r'\b(dai ly|nha phan phoi|cua hang|(mua|ban)\b.{0,40}\bo dau|o dau\b.{0,15}\bban|'
                       r'(cho|noi|diem) (nao )?(ban|mua)|gan (day|nhat)|mua truc tiep)\b')

STOPWORDS = set('la va cua co cho thi ma o de bi toi em anh chi ban minh shop oi a nhe voi nay do kia khong '
                'duoc nao gi the nhu hoi xin chao muon can biet ve cac nhung mot bao nhieu bricon'.split())


# ==================== XỬ LÝ CHỮ ====================
def _plain(value):
    """HTML -> chữ thuần, giữ xuống dòng theo khối và giữ hàng của bảng"""
    text = re.sub(r'<(script|style)\b.*?</\1>', ' ', str(value or ''), flags=re.S | re.I)
    text = re.sub(r'\s*\n\s*', '\n', text)
    text = re.sub(r'</t[dh]>\s*<t[dh][^>]*>', ' | ', text, flags=re.I)
    text = re.sub(r'<br\s*/?>|</(p|div|li|tr|h[1-6]|figcaption|blockquote)>', '\n', text, flags=re.I)
    text = html.unescape(re.sub(r'<[^>]+>', ' ', text))
    lines = (' '.join(line.split()) for line in text.split('\n'))
    return '\n'.join(line for line in lines if line)


def _normalize(value):
    """Chữ thường, bỏ dấu: khách gõ 'keo cha ron' vẫn tìm ra 'keo chà ron'"""
    text = unicodedata.normalize('NFD', str(value or '').lower().replace('đ', 'd'))
    text = ''.join(c for c in text if unicodedata.category(c) != 'Mn')
    return ' '.join(re.findall(r'[a-z0-9]+', text))


def _terms(value):
    """Từ đơn (bỏ từ đệm) + cặp từ liền nhau, vì tiếng Việt thường ghép hai tiếng"""
    words = _normalize(value).split()
    singles = [w for w in words if w not in STOPWORDS]
    pairs = [f'{a} {b}' for a, b in zip(words, words[1:]) if not (a in STOPWORDS and b in STOPWORDS)]
    return singles + pairs


def _split(text):
    """Cắt nội dung dài thành nhiều đoạn, không cắt giữa dòng trừ khi dòng quá dài"""
    pieces, current = [], ''
    for line in text.split('\n'):
        while len(line) > CHUNK_CHARS:
            cut = line.rfind(' ', 0, CHUNK_CHARS)
            cut = cut if cut > 0 else CHUNK_CHARS
            if current:
                pieces.append(current)
                current = ''
            pieces.append(line[:cut])
            line = line[cut:].strip()
        if current and len(current) + len(line) > CHUNK_CHARS:
            pieces.append(current)
            current = ''
        current = f'{current}\n{line}' if current else line
    if current:
        pieces.append(current)
    return pieces


# ==================== ĐỌC NỘI DUNG WEBSITE ====================
def _tech_lines(info):
    if not isinstance(info, dict):
        return []
    lines = []
    for key, value in info.items():
        if _normalize(key) == 'tags':
            continue
        if isinstance(value, (list, tuple)):
            value = '; '.join(map(str, value))
        lines.append(f'{key}: {_plain(value)}')
    return lines


def _static_page(template):
    """Chữ trong khối content của một trang viết sẵn (giới thiệu, hướng dẫn thi công...)"""
    try:
        page = current_app.jinja_env.get_template(template)
        context = {}
        current_app.update_template_context(context)
        if 'content' in page.blocks:
            return _plain(''.join(page.blocks['content'](page.new_context(context))))
        # Bảng màu là trang riêng, tên màu nằm trong JavaScript
        palette = re.search(r'PALETTE\s*=\s*\[(.*?)\]', page.render(context), re.S)
        names = re.findall(r"name:\s*'([^']+)'", palette.group(1)) if palette else []
        return f'{len(names)} màu ron trên bảng màu: ' + ', '.join(names) if names else ''
    except Exception as error:
        current_app.logger.error(f'Chatbot: không đọc được trang {template}: {error}')
        return ''


def _grout_type(product, details):
    """Trang sản phẩm không ghi chữ "bột" nên khách hỏi "ron bột" không tra ra; nhận biết theo thành phần"""
    if not _normalize(product.name).startswith('keo cha ron'):
        return ''
    if 'epoxy' in _normalize(product.name):
        return 'keo chà ron Epoxy 2 thành phần'
    return 'keo chà ron bột' if 'xi mang' in _normalize(details) else ''


def _phone(value):
    """Số đại lý nhập từ Excel hay bị mất số 0 ở đầu"""
    digits = re.sub(r'\D', '', str(value or ''))
    missing_zero = len(digits) in (9, 10) and not digits.startswith(('0', '1800', '1900'))
    return '0' + digits if missing_zero else str(value or '').strip()


def _build():
    from app.main.routes.home import get_available_policies
    from app.models.content import Blog, FAQ
    from app.models.distributor import Distributor
    from app.models.features import is_feature_enabled
    from app.models.job import Job
    from app.models.media import Project
    from app.models.product import Category, Product

    pages, overview = [], []   # pages: (loại, tên, link, nội dung)
    aliases = {}               # link -> cách gọi khác của sản phẩm, dùng khi tra cứu
    cards = {}                 # đường dẫn trang -> thẻ có ảnh hiện dưới tin nhắn của bot
    resize = current_app.jinja_env.filters['cld']

    def add_card(kind, title, url, image):
        if image:
            cards[urlsplit(url).path] = {'kind': kind, 'title': title, 'url': url,
                                         'image': absolute_url(resize(image, 200))}

    if is_feature_enabled('products'):
        lines = []
        products = (Product.query.options(joinedload(Product.category))
                    .filter_by(is_active=True).order_by(Product.category_id, Product.id).all())
        for p in products:
            url = site_url('main.product_detail', slug=p.slug)
            category = p.category.name if p.category else 'Khác'
            price = f'{p.price:,.0f} đ'.replace(',', '.') if p.price and p.price > 0 else 'Liên hệ'
            details = [_plain(p.description), *_tech_lines(p.technical_info)]
            aliases[url] = _grout_type(p, '\n'.join(details))
            category += f' ({aliases[url]})' if aliases[url] else ''
            lines.append(f'- {p.name} | Loại: {category} | Giá: {price} | {url}')
            body = [f'Loại: {category}', f'Giá: {price}', *details]
            add_card('Sản phẩm', p.name, url, p.image)
            pages.append(('Sản phẩm', p.name, url, '\n'.join(filter(None, body))))
        overview.append((f'SẢN PHẨM ĐANG BÁN ({len(products)})', lines))

        for c in Category.query.filter_by(is_active=True).order_by(Category.id):
            add_card('Danh mục', c.name, site_url('main.products', category_slug=c.slug), c.image)
            if c.description:
                pages.append(('Danh mục', c.name, site_url('main.products', category_slug=c.slug),
                              _plain(c.description)))

    if is_feature_enabled('blogs'):
        blogs = Blog.query.filter_by(is_active=True).order_by(Blog.created_at.desc()).all()
        lines = []
        for b in blogs:
            url = site_url('main.blog_detail', slug=b.slug)
            day = b.created_at_vn.strftime('%d/%m/%Y') if b.created_at else ''
            if len(lines) < MAX_BLOGS_IN_OVERVIEW:
                lines.append(f'- {b.title} ({day}) | {url}')
            add_card('Bài viết', b.title, url, b.image)
            pages.append(('Bài viết', b.title, url, f'{_plain(b.excerpt)}\n{_plain(b.content)}'.strip()))
        overview.append((f'TIN TỨC, KIẾN THỨC ({len(blogs)} bài, mới nhất trước)', lines))

    if is_feature_enabled('projects'):
        projects = Project.query.filter_by(is_active=True).order_by(Project.id.desc()).all()
        lines = []
        for p in projects:
            url = site_url('main.project_detail', slug=p.slug)
            facts = [f'{label}: {_plain(value)}' for label, value in (
                ('Khách hàng', p.client), ('Địa điểm', p.location), ('Năm', p.year), ('Loại dự án', p.project_type),
                ('Diện tích', p.area), ('Sản phẩm đã dùng', p.products_used)) if value]
            lines.append(f'- {p.title}' + (f' ({p.location})' if p.location else ''))
            add_card('Dự án', p.title, url, p.image)
            pages.append(('Dự án', p.title, url,
                          '\n'.join(filter(None, [*facts, _plain(p.description), _plain(p.content)]))))
        overview.append((f'DỰ ÁN ĐÃ LÀM ({len(projects)}) | {site_url("main.projects")}', lines))

    if is_feature_enabled('careers'):
        jobs = [j for j in Job.query.filter_by(is_active=True).order_by(Job.id.desc()) if not j.is_expired()]
        lines = []
        for j in jobs:
            url = site_url('main.job_detail', slug=j.slug)
            deadline = j.deadline_vn.strftime('%d/%m/%Y') if j.deadline else ''
            facts = [f'{label}: {value}' for label, value in (
                ('Phòng ban', j.department), ('Nơi làm việc', j.location), ('Hình thức', j.job_type),
                ('Cấp bậc', j.level), ('Lương', j.salary), ('Kinh nghiệm', j.experience), ('Hạn nộp', deadline),
                ('Email nhận CV', j.contact_email)) if value]
            lines.append(f'- {j.title} | {url}')
            body = [*facts, _plain(j.description), 'Yêu cầu: ' + _plain(j.requirements),
                    'Quyền lợi: ' + _plain(j.benefits)]
            pages.append(('Tuyển dụng', j.title, url, '\n'.join(filter(None, body))))
        overview.append(('ĐANG TUYỂN DỤNG', lines or ['- Hiện không có vị trí nào đang tuyển']))

    if is_feature_enabled('faqs'):
        for f in FAQ.query.filter_by(is_active=True).order_by(FAQ.order):
            pages.append(('Câu hỏi thường gặp', f.question, site_url('main.faq'), _plain(f.answer)))

    policies = get_available_policies()
    for slug, policy in policies.items():
        pages.append(('Chính sách', policy['name'], site_url('main.policy', policy_slug=slug),
                      _plain(policy['content'])))

    static_pages = (('Giới thiệu công ty', 'main.about', 'public/about.html'),
                    ('Hướng dẫn thi công', 'main.installation_guide', 'public/installation_guide.html'),
                    ('Thông số kỹ thuật (TDS), tải TDS, TCVN, catalogue', 'main.technical_docs',
                     'public/technical_docs.html'),
                    ('Bảng màu keo chà ron', 'main.color_chart', 'public/color_chart.html'))
    for name, endpoint, template in static_pages:
        pages.append(('Trang', name, site_url(endpoint), _static_page(template)))
    overview.append(('TRANG KHÁC', [f'- {name} | {site_url(endpoint)}' for name, endpoint, _ in static_pages]
                     + [f'- {p["name"]} | {site_url("main.policy", policy_slug=s)}' for s, p in policies.items()]
                     + [f'- Danh sách đại lý | {site_url("main.distributors")}',
                        f'- Liên hệ | {site_url("main.contact")}']))

    distributors = []
    for d in Distributor.query.filter_by(is_active=True).order_by(Distributor.id):
        parts = [d.address] + [part for part in (d.ward, d.district, d.city)
                               if part and _normalize(part) not in _normalize(d.address)]
        address = ', '.join(p.strip(' ,') for p in parts if p and p.strip(' ,'))
        distributors.append((d.name, f'- {d.name} | {address} | {_phone(d.phone)}'))
    cities = Counter((d.city or 'Khác').replace('Thành phố ', '')
                     for d in Distributor.query.filter_by(is_active=True))
    if cities:
        overview.append((f'ĐẠI LÝ ({sum(cities.values())} điểm)',
                         ['- ' + ', '.join(f'{city}: {count}' for city, count in cities.most_common())]))

    chunks = []
    for page_id, (kind, title, url, body) in enumerate(pages):
        for piece in _split(body):
            chunks.append({'page': page_id, 'kind': kind, 'head': f'[{kind}] {title}\nLink: {url}', 'text': piece,
                           # tên trang được tính nặng hơn nội dung
                           'terms': Counter(_terms(title) * 3 + _terms(aliases.get(url)) * 3 + _terms(piece))})
    places = [{'page': i, 'head': '', 'text': line, 'terms': Counter(_terms(line))}
              for i, (_, line) in enumerate(distributors)]

    return {
        'overview': '\n\n'.join(f'## {title}\n' + '\n'.join(lines) for title, lines in overview if lines),
        'pages': _index(chunks),
        'distributors': _index(places),
        'cards': cards,
        'has_products': any(kind == 'Sản phẩm' for kind, *_ in pages),
        'has_return_policy': 'doi-tra' in policies,
    }


# ==================== TÌM ĐOẠN LIÊN QUAN (BM25) ====================
def _index(chunks):
    frequency = Counter(term for chunk in chunks for term in chunk['terms'])
    total = len(chunks)
    lengths = [sum(chunk['terms'].values()) for chunk in chunks]
    return {'chunks': chunks, 'lengths': lengths, 'average': (sum(lengths) / total) if total else 1,
            'idf': {t: math.log(1 + (total - n + 0.5) / (n + 0.5)) for t, n in frequency.items()}}


def _rank(index, weights):
    scored = []
    for chunk, length in zip(index['chunks'], index['lengths']):
        score = 0.0
        for term, weight in weights.items():
            count = chunk['terms'].get(term)
            if count:
                damp = 1.2 * (0.25 + 0.75 * length / index['average'])
                score += weight * index['idf'][term] * count * 2.2 / (count + damp)
        if score > 0:
            scored.append((score, chunk))
    scored.sort(key=lambda item: item[0], reverse=True)
    return scored


# ==================== HÀM DÙNG BÊN NGOÀI ====================
def get_knowledge():
    """Nội dung website, đọc lại từ database sau mỗi CACHE_SECONDS giây"""
    root = site_url('main.index')
    if _cache['data'] is None or _cache['root'] != root or time.monotonic() - _cache['at'] > CACHE_SECONDS:
        try:
            data = _build()
        except Exception as error:
            # Lỗi đọc dữ liệu thì dùng bản cũ, chatbot vẫn trả lời được
            from app import db
            db.session.rollback()
            current_app.logger.error(f'Chatbot: lỗi đọc dữ liệu website: {error}', exc_info=True)
            if _cache['data'] is None:
                return None
            data = _cache['data']
        _cache.update(at=time.monotonic(), root=root, data=data)
    return _cache['data']


def link_cards(knowledge, reply):
    """Thẻ có ảnh cho các link bricon.vn trong câu trả lời, theo thứ tự xuất hiện, tối đa 5 thẻ"""
    found = []
    for path in re.findall(r'https?://(?:www\.)?bricon\.vn(/[\w\-/]*)', reply):
        card = knowledge['cards'].get(path.rstrip('/'))
        if card and card not in found:
            found.append(card)
    return found[:5]


def search(knowledge, question, previous_question=''):
    """Các đoạn nội dung liên quan nhất; câu hỏi trước được tính nhẹ hơn để hiểu 'còn loại kia thì sao'"""
    weights = {term: 0.35 for term in _terms(previous_question)}
    weights.update({term: 1.0 for term in _terms(question)})

    parts, used, per_page = [], 0, Counter()
    if ASK_PLACE.search(_normalize(question)) or ASK_PLACE.search(_normalize(previous_question)):
        found = _rank(knowledge['distributors'], weights)[:10]
        if found:
            found = [chunk for _, chunk in found]
            text = '[Đại lý] Tên | Địa chỉ | Điện thoại (chỉ giới thiệu đại lý đúng khu vực khách hỏi; không có thì nói chưa có, khách chưa nói khu vực thì hỏi lại)\n' + '\n'.join(c['text'] for c in found)
            parts.append(text)
            used += len(text)

    ranked = _rank(knowledge['pages'], weights)

    # Trang sản phẩm đi trước: bài viết dài và nhiều nên hay chiếm hết chỗ, làm bot chỉ nói về
    # loại có nhiều bài. Mỗi sản phẩm đủ liên quan được một đoạn.
    chosen = set()
    for score, chunk in ranked:
        if chunk['kind'] != 'Sản phẩm' or per_page[chunk['page']] or score < ranked[0][0] * 0.35:
            continue
        text = f"{chunk['head']}\n{chunk['text']}"
        if len(chosen) >= MAX_PRODUCTS or sum(map(len, parts)) + len(text) > used + MAX_PRODUCT_CHARS:
            break
        per_page[chunk['page']] += 1
        chosen.add(id(chunk))
        parts.append(text)
    used = sum(map(len, parts))

    for _, chunk in ranked:
        if id(chunk) in chosen or per_page[chunk['page']] >= MAX_CHUNKS_PER_PAGE:
            continue
        text = f"{chunk['head']}\n{chunk['text']}"
        if used + len(text) > MAX_CONTEXT_CHARS:
            break
        per_page[chunk['page']] += 1
        parts.append(text)
        used += len(text)
    return '\n\n---\n\n'.join(parts)
