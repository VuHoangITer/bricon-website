from flask import render_template, request
from app import db
from app.main import main_bp
from app.main.view_counter import count_view
from app.models.media import Project
from app.models.product import Category
from app.project_config import COVER_PROJECT, PROJECT_TYPES, PROJECT_TYPE_DICT
from app.models.features import feature_required

# Chữ có trong tên sản phẩm của dự án -> danh mục để khách bấm sang, xét từ trên xuống
PRODUCT_CATEGORIES = (
    ('chống thấm', 'chong-tham'),
    ('epoxy', 'keo-2-thanh-phan'),
    ('ron', 'keo-cha-ron'),
    ('dán gạch', 'keo-dan-gach'),
    ('ốp lát', 'keo-dan-gach'),
)


def active_projects():
    return Project.query.filter_by(is_active=True)


def used_products(project):
    """Ô "Sản phẩm sử dụng" mỗi dòng một món -> (tên, ghi chú, slug danh mục hoặc None)"""
    slugs = {slug for slug, in Category.query.filter_by(is_active=True).with_entities(Category.slug)}
    products = []
    for line in (project.products_used or '').splitlines():
        name, _, note = line.strip().partition(' – ')
        if name:
            slug = next((slug for word, slug in PRODUCT_CATEGORIES if word in name.lower()), None)
            products.append((name, note, slug if slug in slugs else None))
    return products


@main_bp.route('/du-an')
@feature_required('projects')
def projects():
    """Trang danh sách dự án"""
    current_type = PROJECT_TYPE_DICT.get(request.args.get('type'))
    used_types = {value for value, in active_projects().with_entities(Project.project_type).distinct()}

    query = active_projects()
    if current_type:
        query = query.filter_by(project_type=current_type['value'])

    # Ảnh lớn, dự án nổi bật, rồi tới năm mới nhất; dự án chưa điền năm xuống cuối
    projects = query.order_by(
        db.case((Project.slug == COVER_PROJECT, 0), else_=1),
        Project.is_featured.desc().nullslast(),
        Project.year.desc().nullslast(),
        Project.id.desc()
    ).paginate(page=request.args.get('page', 1, type=int), per_page=24, error_out=False)

    return render_template('public/du_an/projects.html',
                           projects=projects,
                           project_types=[t for t in PROJECT_TYPES if t['value'] in used_types],
                           current_type=current_type)


@main_bp.route('/du-an/<slug>')
@feature_required('projects')
def project_detail(slug):
    """Trang chi tiết dự án"""
    project = active_projects().filter_by(slug=slug).first_or_404()

    # Tăng lượt xem
    count_view(project, Project.view_count)

    # Dự án khác: cùng loại trước, thiếu thì lấy thêm dự án nổi bật
    related = (active_projects()
               .filter(Project.id != project.id)
               .order_by(db.case((Project.project_type == project.project_type, 0), else_=1),
                         Project.is_featured.desc().nullslast(),
                         Project.id.desc())
               .limit(4).all())

    return render_template('public/du_an/project_detail.html',
                           project=project,
                           project_type=PROJECT_TYPE_DICT.get(project.project_type),
                           products=used_products(project),
                           related=related)
