from app import db
from app.spam import clean_phone, is_mobile, is_spam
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
        """Khách cần tư vấn, đã bỏ tin rác; tin cũ không có tiêu đề vẫn được tính"""
        return cls._messages().filter(cls.id.notin_(cls._spam_ids()))

    @classmethod
    def spam(cls):
        """Tin rác do bot gửi, vẫn giữ lại để xem khi cần"""
        return cls.query.filter(cls.id.in_(cls._spam_ids()))

    @classmethod
    def _messages(cls):
        return cls.query.filter(db.func.coalesce(cls.subject, '') != NEWSLETTER_SUBJECT)

    @classmethod
    def _spam_ids(cls):
        rows = cls._messages().with_entities(cls.id, cls.name, cls.phone, cls.message)
        return [id for id, name, phone, message in rows if is_spam(name, phone, message)]

    @property
    def zalo_url(self):
        """Link Zalo theo số di động, số bàn hoặc số sai thì không có"""
        return f'https://zalo.me/{clean_phone(self.phone)}' if is_mobile(self.phone) else None

    @property
    def created_at_vn(self):
        """Lấy created_at theo múi giờ Việt Nam"""
        from app.utils import utc_to_vn
        return utc_to_vn(self.created_at)