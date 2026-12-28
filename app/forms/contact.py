# ==================== FORM LIÊN HỆ ====================
from flask_wtf import FlaskForm
from wtforms import StringField, TextAreaField
from wtforms.validators import DataRequired, Length, ValidationError
from app.spam import clean_phone, is_spam, is_vn_phone


class ContactForm(FlaskForm):
    """Form liên hệ từ khách hàng"""
    name = StringField('Họ và tên', validators=[
        DataRequired(message='Bạn cho Bricon biết tên nhé'),
        Length(min=2, max=100, message='Họ tên từ 2 đến 100 ký tự')
    ])
    phone = StringField('Số điện thoại', filters=[clean_phone], validators=[
        DataRequired(message='Bricon cần số điện thoại để gọi lại')
    ])
    message = TextAreaField('Bạn cần tư vấn gì?', validators=[
        DataRequired(message='Bạn ghi giúp vài chữ cần tư vấn gì'),
        Length(max=3000, message='Nội dung dài quá 3000 ký tự')
    ])
    # Ô ẩn, khách không thấy nên luôn trống; bot hay điền hết mọi ô
    trap = StringField('Để trống ô này')

    def validate_phone(self, field):
        if not is_vn_phone(field.data):
            raise ValidationError('Số điện thoại chưa đúng, ví dụ: 0901180094')

    def validate_message(self, field):
        if not is_vn_phone(self.phone.data):
            return  # đã báo lỗi ở ô số điện thoại
        if self.trap.data or is_spam(self.name.data, self.phone.data, field.data):
            raise ValidationError('Tin chưa gửi được. Bạn viết tiếng Việt có dấu, bỏ link, hoặc gọi thẳng Bricon giúp nhé')
