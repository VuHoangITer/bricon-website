import random

from flask import abort, render_template, request, redirect, url_for
from app.main import main_bp
from app.main.blog_tags import blog_tags
from app.main.view_counter import count_view
from app.models.content import BLOG_TOPICS, Blog, FAQ
from app.models.product import Category
from app.models.settings import get_setting
from sqlalchemy import case, func, or_
from sqlalchemy.orm import joinedload, load_only
from app.models.features import feature_required


# Bài đã xóa: link cũ tự chuyển sang trang thay thế (endpoint, slug)
MOVED_BLOGS = {
    'vinhomes-golden-river-ba-son-du-an-tin-dung-keo-dan-gach-keo-cha-ron-tu-bricon':
        ('main.project_detail', 'vinhomes-golden-river-ba-son'),
}


def sidebar_blogs(shown_ids, current_id=None):
    """
    Bài cho cột bên phải, tự chọn theo lượt xem:
    - 5 bài đọc nhiều nhất
    - 3 bài ngẫu nhiên trong 12 bài ít người đọc nhất, để kéo lượt xem.
      Không lặp lại bài đang hiện trên trang (shown_ids); mỗi lần tải trang một khác.
    """
    query = (Blog.query
             .options(load_only(Blog.slug, Blog.title, Blog.image, Blog.views, Blog.topic))
             .filter(Blog.is_active.is_(True)))
    views = func.coalesce(Blog.views, 0)

    popular = query.filter(Blog.id != current_id) if current_id else query
    popular = popular.order_by(views.desc(), Blog.id.desc()).limit(5).all()

    hidden = set(shown_ids) | {b.id for b in popular}
    quiet = query.filter(Blog.id.notin_(hidden)).order_by(views, Blog.id.desc()).limit(12).all()
    return popular, random.sample(quiet, min(3, len(quiet)))


@main_bp.route('/tin-tuc')
@main_bp.route('/tin-tuc/chuyen-muc/<category_slug>')
@feature_required('blogs')
def blog(category_slug=None):
    """Trang danh sách blog, có thể lọc theo chuyên mục"""
    if category_slug and category_slug not in BLOG_TOPICS:
        abort(404)

    page = request.args.get('page', 1, type=int)
    search = request.args.get('search', '')

    # Query
    query = (Blog.query
             .options(
        joinedload(Blog.author_obj),
        load_only(
            Blog.id, Blog.slug, Blog.title, Blog.excerpt, Blog.image,
            Blog.created_at, Blog.updated_at, Blog.views, Blog.author,
            Blog.topic
        )
    )
             .filter_by(is_active=True)
             )

    if category_slug:
        query = query.filter_by(topic=category_slug)

    # Search
    if search:
        query = query.filter(
            or_(
                Blog.title.ilike(f'%{search}%'),
                Blog.excerpt.ilike(f'%{search}%')
            )
        )

    # Sắp xếp mới nhất
    query = query.order_by(Blog.created_at.desc())

    # Phân trang
    per_page = 9

    pagination = query.paginate(
        page=page,
        per_page=per_page,
        error_out=False
    )

    blogs = pagination.items

    popular_blogs, suggested_blogs = sidebar_blogs([b.id for b in blogs])

    return render_template('public/tin_tuc/blogs.html',
                           blogs=blogs,
                           pagination=pagination,
                           popular_blogs=popular_blogs,
                           suggested_blogs=suggested_blogs,
                           current_topic=category_slug,
                           current_search=search)


@main_bp.route('/tin-tuc/<slug>')
@feature_required('blogs')
def blog_detail(slug):
    """Trang chi tiết blog"""
    blog = (Blog.query
            .options(joinedload(Blog.author_obj))
            .filter_by(slug=slug, is_active=True)
            ).first()
    if blog is None:
        if slug in MOVED_BLOGS:
            endpoint, new_slug = MOVED_BLOGS[slug]
            return redirect(url_for(endpoint, slug=new_slug), code=301)
        abort(404)

    # Tăng lượt xem
    count_view(blog, Blog.views)

    # Bài viết liên quan: ưu tiên cùng chuyên mục, thiếu thì lấy bài mới nhất
    related_blogs = (Blog.query
                     .options(load_only(Blog.slug, Blog.title, Blog.created_at, Blog.image))
                     .filter(Blog.id != blog.id, Blog.is_active == True)
                     .order_by(case((Blog.topic == blog.topic, 0), else_=1), Blog.created_at.desc())
                     ).limit(2).all()

    popular_blogs, suggested_blogs = sidebar_blogs([blog.id] + [b.id for b in related_blogs], current_id=blog.id)

    # Tag tự chọn theo nội dung bài
    others = (Blog.query
              .options(load_only(Blog.title, Blog.excerpt))
              .filter(Blog.id != blog.id, Blog.is_active.is_(True))
              ).all()
    categories = [name for name, in Category.query.filter_by(is_active=True).with_entities(Category.name)]

    return render_template('public/tin_tuc/blog_detail.html',
                           blog=blog,
                           related_blogs=related_blogs,
                           tags=blog_tags(blog, others, categories),
                           popular_blogs=popular_blogs,
                           suggested_blogs=suggested_blogs)


@main_bp.route('/cau-hoi-thuong-gap')
@feature_required('blogs')
def faq():
    """Trang câu hỏi thường gặp"""
    faqs = FAQ.query.filter_by(is_active=True).order_by(FAQ.order).all()
    return render_template('public/faq.html', faqs=faqs)