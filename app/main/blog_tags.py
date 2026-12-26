"""
Tag bài viết tự động, không cần nhập tay.

Máy đọc tiêu đề và nội dung từng bài rồi chọn tag trong hai nguồn: tên loại sản phẩm
đang có trên web (thêm loại mới là tự có tag mới) và các từ hay dùng trong nghề ở TERMS.
Chỉ hiện tag mà bấm vào ra được ít nhất một bài khác.
"""
import html
import re
import unicodedata

MAX_TAGS = 6
MIN_MENTIONS = 3  # số lần nhắc trong nội dung khi tiêu đề không có từ đó

TERMS = """
    keo dán gạch|keo chà ron|keo chà ron epoxy|keo chà ron bột|ron epoxy|smart color|chống thấm
    phối màu|bảng màu|màu ron|đường ron|khe ron|xi măng|hồ dầu|ốp lát|gạch ốp tường|gạch giả gỗ
    gạch xám|gạch khổ lớn|đá granite|nhà tắm|nhà vệ sinh|nhà bếp|sân thượng|ban công|hồ bơi
    bong tróc|vết nứt|ố vàng|nấm mốc|dụng cụ thi công|bay răng cưa|định mức|tỷ lệ trộn
    keo cấy sắt|keo trám tường|sơn epoxy|sơn mờ kính|sơn sàn|bao bì|quy cách đóng gói
"""


def _plain(text):
    """Chữ thường, bỏ thẻ HTML, gọn khoảng trắng"""
    text = html.unescape(re.sub(r'<[^>]+>', ' | ', text or ''))
    return re.sub(r'\s+', ' ', unicodedata.normalize('NFC', text)).lower()


def _count(term, text):
    return len(re.findall(rf'(?<!\w){re.escape(term)}(?!\w)', text))


def blog_tags(blog, others, category_names=()):
    """
    Tag của một bài, liên quan nhất đứng trước.
    others: các bài đang đăng khác, cần title và excerpt (đúng hai chỗ ô tìm kiếm tìm tới).
    """
    terms = {t.strip() for t in re.split(r'[|\n]', TERMS)} | {_plain(n).strip() for n in category_names}
    terms.discard('')
    title, content = _plain(blog.title), _plain(blog.content)
    searchable = [(_plain(b.title), _plain(b.excerpt)) for b in others]

    scores = {}
    for term in terms:
        in_title, mentions = _count(term, title), _count(term, content)
        if not in_title and mentions < MIN_MENTIONS:
            continue
        if any(term in t or term in e for t, e in searchable):
            scores[term] = (20 if in_title else 0) + min(mentions, 20)

    # Đã có "keo chà ron epoxy" thì thôi "ron epoxy"
    scores = {t: n for t, n in scores.items() if not any(o.endswith(' ' + t) for o in scores)}
    ranked = sorted(scores, key=lambda t: (-scores[t], -len(t), t))
    return [t[0].upper() + t[1:] for t in ranked[:MAX_TAGS]]
