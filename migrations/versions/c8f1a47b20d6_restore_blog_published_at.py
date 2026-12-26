"""tin tuc: tra lai thoi gian dang cho bai cu bi doi khi sua lai

Truoc day moi lan bam Luu, published_at bi ghi thanh gio hien tai. Bai tao truoc
25/12/2026 ma gio dang tu 26/12/2026 tro di la bai bi doi: lay lai theo created_at
(cung la ngay dang hien tren website).

Revision ID: c8f1a47b20d6
Revises: b5d27c90e4a8
Create Date: 2026-12-26 17:00:00

"""
from datetime import datetime

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'c8f1a47b20d6'
down_revision = 'b5d27c90e4a8'
branch_labels = None
depends_on = None


def upgrade():
    blogs = sa.table('blogs', sa.column('status', sa.String), sa.column('created_at', sa.DateTime),
                     sa.column('published_at', sa.DateTime))
    op.execute(
        blogs.update()
        .where(blogs.c.status == 'published')
        .where(blogs.c.created_at < datetime(2026, 12, 25))
        .where(blogs.c.published_at >= datetime(2026, 12, 25, 17))  # 0h ngay 26/12 gio Viet Nam
        .values(published_at=blogs.c.created_at)
    )


def downgrade():
    pass
