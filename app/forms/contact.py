# ==================== FORM LIÊN HỆ ====================
import re
from flask_wtf import FlaskForm
from wtforms import StringField, TextAreaField
from wtforms.validators import DataRequired, Length, Regexp


def clean_phone(value):
    """Bỏ khoảng trắng, dấu chấm, gạch ngang và đổi +84 thành 0"""
    return re.sub(r'^(\+84|0084|84)(?=\d{9})0?', '0', re.sub(r'[\s.\-()]', '', value or ''))


class ContactForm(FlaskForm):
    """Form liên hệ từ khách hàng"""
    name = StringField('Họ và tên', validators=[
        DataRequired(message='Bạn cho Bricon biết tên nhé'),
        Length(min=2, max=100, message='Họ tên từ 2 đến 100 ký tự')
    ])
    phone = StringField('Số điện thoại', filters=[clean_phone], validators=[
        DataRequired(message='Bricon cần số điện thoại để gọi lại'),
        Regexp(r'^0\d{9,10}$', message='Số điện thoại chưa đúng, ví dụ: 0901180094')
    ])
    message = TextAreaField('Bạn cần tư vấn gì?', validators=[
        DataRequired(message='Bạn ghi giúp vài chữ cần tư vấn gì'),
        Length(max=3000, message='Nội dung dài quá 3000 ký tự')
    ])
