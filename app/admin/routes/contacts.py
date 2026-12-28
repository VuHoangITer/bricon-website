"""
📧 Quản lý khách cần tư vấn gửi từ form ở trang Liên hệ

🔒 view_contacts: xem, tải file, đánh dấu chưa đọc | manage_contacts: xóa
"""
import csv
import re
from datetime import datetime
from io import StringIO

from flask import render_template, request, flash, redirect, url_for, make_response
from app import db
from app.models.contact import Contact
from app.decorators import permission_required
from app.admin import admin_bp
from app.models.features import feature_required


def unread_contacts():
    """Số khách cần tư vấn chưa ai xem, hiện ở menu bên trái"""
    return Contact.customers().filter(Contact.is_read.isnot(True)).count()


@admin_bp.app_context_processor
def inject_unread_contacts():
    return {'unread_contacts': unread_contacts}


# ==================== DANH SÁCH ====================
@admin_bp.route('/contacts')
@permission_required('view_contacts')
@feature_required('contacts')
def contacts():
    status = request.args.get('status')

    query = Contact.spam() if status == 'spam' else Contact.customers()
    if status == 'unread':
        query = query.filter(Contact.is_read.isnot(True))

    return render_template(
        'admin/lien_he/contacts.html',
        contacts=query.order_by(Contact.created_at.desc()).paginate(
            page=request.args.get('page', 1, type=int), per_page=20, error_out=False),
        status=status
    )


# ==================== XEM CHI TIẾT ====================
@admin_bp.route('/contacts/view/<int:id>')
@permission_required('view_contacts')
@feature_required('contacts')
def view_contact(id):
    """Mở ra là tự đánh dấu đã đọc"""
    contact = Contact.query.get_or_404(id)

    if not contact.is_read:
        contact.is_read = True
        db.session.commit()

    return render_template('admin/lien_he/contact_detail.html', contact=contact)


@admin_bp.route('/contacts/unread/<int:id>', methods=['POST'])
@permission_required('view_contacts')
@feature_required('contacts')
def mark_contact_unread(id):
    """Đánh dấu lại chưa đọc để gọi khách sau"""
    contact = Contact.query.get_or_404(id)
    contact.is_read = False
    db.session.commit()

    flash(f'Đã để {contact.name} lại mục chưa đọc.', 'success')
    return redirect(url_for('admin.contacts'))


# ==================== XÓA ====================
@admin_bp.route('/contacts/delete/<int:id>', methods=['POST'])
@permission_required('manage_contacts')
@feature_required('contacts')
def delete_contact(id):
    contact = Contact.query.get_or_404(id)
    db.session.delete(contact)
    db.session.commit()

    flash('Đã xóa liên hệ thành công!', 'success')
    return redirect(url_for('admin.contacts'))


@admin_bp.route('/contacts/delete-spam', methods=['POST'])
@permission_required('manage_contacts')
@feature_required('contacts')
def delete_spam_contacts():
    """Xóa hết những tin đang nằm trong mục Tin rác"""
    spam = Contact.spam().all()
    for contact in spam:
        db.session.delete(contact)
    db.session.commit()

    flash(f'Đã xóa {len(spam)} tin rác.', 'success')
    return redirect(url_for('admin.contacts'))


# ==================== TẢI FILE CSV ====================
def csv_response(name, header, rows):
    """File CSV mở thẳng bằng Excel không lỗi tiếng Việt"""
    def safe(value):
        # Chữ khách gõ bắt đầu bằng = + - @ sẽ bị Excel chạy như công thức
        value = value or ''
        return "'" + value if value[:1] in ('=', '+', '-', '@', '\t', '\r') else value

    out = StringIO()
    writer = csv.writer(out)
    writer.writerow(header)
    writer.writerows([safe(value) for value in row] for row in rows)

    response = make_response(out.getvalue().encode('utf-8-sig'))
    response.headers['Content-Disposition'] = f'attachment; filename={name}_{datetime.now():%Y%m%d}.csv'
    response.headers['Content-Type'] = 'text/csv; charset=utf-8'
    return response


@admin_bp.route('/contacts/export-contacts')
@permission_required('view_contacts')
@feature_required('contacts')
def export_contacts():
    """Danh sách khách cần tư vấn"""
    customers = Contact.customers().order_by(Contact.created_at.desc())
    return csv_response('khach_can_tu_van',
                        ['Họ tên', 'Số điện thoại', 'Email', 'Tiêu đề', 'Nội dung', 'Ngày gửi', 'Trạng thái'], (
        # Chèn khoảng trắng vào số để Excel không bỏ mất số 0 ở đầu
        (c.name, re.sub(r'^(\d{4})(\d{3})(\d+)$', r'\1 \2 \3', c.phone or ''), c.email, c.subject, c.message,
         c.created_at_vn.strftime('%d/%m/%Y %H:%M'), 'Đã đọc' if c.is_read else 'Chưa đọc') for c in customers
    ))
