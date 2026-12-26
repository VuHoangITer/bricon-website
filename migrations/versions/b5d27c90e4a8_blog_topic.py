"""tin tuc: them chuyen muc (topic) va xep san cac bai cu

Bai khong co trong danh sach duoi day de trong, van hien o "Tat ca",
vao admin chon chuyen muc sau.

Revision ID: b5d27c90e4a8
Revises: d4e8b2a61f73
Create Date: 2026-12-26 16:00:00

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'b5d27c90e4a8'
down_revision = 'd4e8b2a61f73'
branch_labels = None
depends_on = None

TOPICS = {
    'ky-thuat-thi-cong': [
        '1-bao-keo-dan-gach-25kg-dung-duoc-bao-nhieu-m2',
        '5-loi-khien-gach-bi-bong-bop-sau-khi-thi-cong-ban-co-dang-mac-phai',
        '5-then-chot-giup-cong-trinh-cua-ban-dat-chuan-ky-thuat-quoc-te-trong-khau-lat-gach',
        '8-dung-cu-thi-cong-keo-dan-gach-bricon',
        'bi-quyet-thi-cong-keo-cha-ron-lam-dung-ngay-tu-buoc-dau',
        'dan-gach-nha-tam-can-luu-y-gi-huong-dan-thi-cong-voi-keo-dan-gach-bricon',
        'khuyen-cao-thi-cong-va-xu-ly-ron-du-keo-cha-ron-epoxy-bricon-smart-color',
        'meo-xu-ly-su-co-ron-gach-thuong-gap-ron-bi-nut-o-vang-va-bong-troc',
        'nhung-cau-hoi-thuong-gap-ve-keo-dan-gach-bricon-giai-dap-tu-a-den-z',
        'quy-trinh-thi-cong-keo-dan-gach-bricon-dung-ky-thuat-7-buoc-can-biet',
        'thi-cong-keo-cha-ron-epoxy-khe-ron-bao-nhieu-mm-la-dep',
        'vi-sao-gach-op-tuong-de-bi-rot-nguyen-nhan-cach-xu-ly-triet-de',
        # Bai da soan, dang len lich 27-30/12/2026
        'cach-cha-ron-lai-gach-cu',
        '1kg-keo-cha-ron-duoc-bao-nhieu-m2',
        'quy-trinh-chong-tham-nha-ve-sinh-truoc-khi-lat-gach',
        'lat-gach-bao-lau-thi-cha-ron',
    ],
    'chon-keo-phoi-mau': [
        '7-ly-do-nen-su-dung-keo-cha-ron-bot-bricon-thay-cho-xi-mang-trang',
        'cac-loai-gach-pho-bien-cach-chon-dung-',
        'cach-phoi-mau-ron-epoxy-cho-gach-gia-go',
        'cuoc-cach-mang-tu-vua-truyen-thong-den-keo-dan-gach-chuyen-dung',
        'ho-dau-hay-keo-dan-gach-dau-la-lua-chon-phu-hop-cho-op-lat-hien-dai',
        'huong-dan-chon-keo-dan-gach-bricon',
        'nen-dung-keo-cha-ron-bot-hay-keo-epoxy',
        'phoi-mau-ron-epoxy-cho-gach-xam-chim-noi-trung-tinh',
        'sao-mau-keo-cha-ron-bot-khong-giong-mau-toi-dat-dung-voi-nghi-bricon-giao-sai-mau',
    ],
    'san-pham': [
        'bao-ve-cau-truc-tu-goc-son-chong-tham-bricon-108-cong-nghe-polymer-bien-tinh-cao-cap',
        'bricon-epoxy-grout-voc-free-giai-phap-cha-ron-vuot-troi-cho-cong-trinh',
        'keo-cay-sat-epoxy-2-thanh-phan-bricon-x2-neo-cay-chac-nhanh-ben-cho-moi-hang-muc-chiu-tai',
        'keo-cha-ron-epoxy-2-thanh-phan-bricon',
        'keo-cha-ron-epoxy-bricon-giai-phap-hoan-thien-duong-ron-ben-dep-chong-tham-va-khang-ban-keo-cha-ron-epoxy-la-gi',
        'keo-dan-gach-bricon-giai-phap-thi-cong-op-lat-ben-chac-bam-dinh-tot',
        'keo-dan-gach-keo-cha-ron-chong-tham-bricon',
        'keo-tram-tuong-da-nang-bricon-giai-phap-sua-chua-vet-nut-lo-hong-hieu-qua-cho-moi-cong-trinh',
        'son-epoxy-2-thanh-phan-bricon-khong-dung-moi-giai-phap-son-san-cong-nghiep-ben-dep-khang-hoa-chat',
        'son-mo-kinh-acrylic-bricon-1kg-giai-phap-tao-hieu-ung-kinh-mo-sang-trong-thi-cong-de-dang',
    ],
    'khuyen-mai-thong-bao': [
        'nhan-bang-mau-keo-cha-ron-bricon-mien-phi-danh-cho-cua-hang-dai-ly-va-nha-phan-phoi',
        'thong-bao-dieu-chinh-quy-cach-dong-goi-keo-cha-ron-bricon-noi-that',
        'thong-bao-thay-doi-bao-bi-keo-cha-ron-epoxy-bricon-dien-mao-moi-nhan-dien-moi',
        'tra-vo-epoxy-bricon-smart-color-nhan-ngay-2000-dong-moi-bo',
    ],
}


def upgrade():
    with op.batch_alter_table('blogs', schema=None) as batch_op:
        batch_op.add_column(sa.Column('topic', sa.String(length=40), nullable=True))
        batch_op.create_index('ix_blogs_topic', ['topic'], unique=False)

    blogs = sa.table('blogs', sa.column('slug', sa.String), sa.column('topic', sa.String))
    for topic, slugs in TOPICS.items():
        op.execute(blogs.update().where(blogs.c.slug.in_(slugs)).values(topic=topic))


def downgrade():
    with op.batch_alter_table('blogs', schema=None) as batch_op:
        batch_op.drop_index('ix_blogs_topic')
        batch_op.drop_column('topic')
