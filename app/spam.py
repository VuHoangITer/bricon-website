"""Nhận ra số điện thoại Việt Nam và tin rác do bot gửi, dùng cho form liên hệ và trang quản trị"""
import re

# Đầu số di động đang dùng ở Việt Nam
MOBILE = r'0(3[2-9]|5[25689]|7[06-9]|8[1-9]|9\d)\d{7}'
LANDLINE = r'02\d{9}'

VIETNAMESE = re.compile('[àáảãạăằắẳẵặâầấẩẫậđèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵ]', re.I)
LINK = re.compile(r'https?://|www\.', re.I)


def clean_phone(value):
    """Bỏ khoảng trắng, dấu chấm, gạch ngang và đổi +84 thành 0"""
    return re.sub(r'^(\+84|0084|84)(?=\d{9})0?', '0', re.sub(r'[\s.\-()]', '', value or ''))


def is_mobile(phone):
    return bool(re.fullmatch(MOBILE, clean_phone(phone)))


def is_vn_phone(phone):
    return bool(re.fullmatch(f'{MOBILE}|{LANDLINE}', clean_phone(phone)))


def is_gibberish(text):
    """Một chuỗi chữ dính liền, hoa thường lộn xộn, kiểu 'vVVidNXamtMtqwCiDfT'"""
    text = (text or '').strip()
    return bool(re.fullmatch(r'[A-Za-z]{10,}', text)) and len(re.findall('[a-z][A-Z]', text)) >= 2


def is_spam(name, phone, message):
    """Chỉ bắt khi có dấu hiệu rõ, để không giấu nhầm khách thật"""
    if is_gibberish(name) and is_gibberish(message):
        return True
    # Còn lại chỉ xét tin không có chữ tiếng Việt: quảng cáo nước ngoài, dán link
    if VIETNAMESE.search(f'{name} {message}'):
        return False
    return not is_vn_phone(phone) or bool(LINK.search(message or ''))
