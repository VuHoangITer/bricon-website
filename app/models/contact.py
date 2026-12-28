from app import db
import re
from datetime import datetime

# Tiêu đề của các email đăng ký khuyến mãi cũ (web đã bỏ ô đăng ký), không tính là khách
NEWSLETTER_SUBJECT = 'Đăng ký nhận tin'


# ==================== CONTACT MODEL ====================
class Contact(db.Model):
    """Model lưu thông tin liên hệ từ khách hàng"""
    __tablename__ = 'contacts'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), nullable=False)
    phone = db.Column(db.String(20))
    subject = db.Column(db.String(200))
    message = db.Column(db.Text, nullable=False)
    is_read = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f'<Contact {self.name} - {self.email}>'

    @classmethod
    def customers(cls):
        """Khách cần tư vấn; tin cũ không có tiêu đề vẫn được tính"""
        return cls.query.filter(db.func.coalesce(cls.subject, '') != NEWSLETTER_SUBJECT)

    @property
    def zalo_url(self):
        """Link Zalo theo số di động, số bàn hoặc số sai thì không có"""
        digits = re.sub(r'\D', '', self.phone or '')
        digits = re.sub(r'^84(?=\d{9}$)', '0', digits)
        return f'https://zalo.me/{digits}' if re.fullmatch(r'0[35789]\d{8}', digits) else None

    @property
    def created_at_vn(self):
        """Lấy created_at theo múi giờ Việt Nam"""
        from app.utils import utc_to_vn
        return utc_to_vn(self.created_at)