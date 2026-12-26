"""Quiz "Tìm sản phẩm phù hợp" đã bỏ, link cũ chuyển về trang Sản phẩm"""

from flask import redirect, url_for

from app.main import main_bp


@main_bp.route('/product-wizard')
@main_bp.route('/product-wizard/<path:_old>', methods=['GET', 'POST'])
def product_wizard(_old=None):
    return redirect(url_for('main.products'), code=301)
