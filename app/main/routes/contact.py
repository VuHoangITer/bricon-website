from flask import render_template, flash, redirect, url_for, session
from app.main import main_bp
from app import db
from app.models.contact import Contact
from app.forms.contact import ContactForm


@main_bp.route('/lien-he', methods=['GET', 'POST'])
def contact():
    """Trang liên hệ"""
    form = ContactForm()

    if form.validate_on_submit():
        # Tạo contact mới
        contact = Contact(
            name=form.name.data,
            email='',  # form không hỏi email, nhưng cột này trong database bắt buộc có giá trị
            phone=form.phone.data,
            subject='Yêu cầu tư vấn',
            message=form.message.data
        )

        db.session.add(contact)
        db.session.commit()

        flash('Bricon đã nhận được yêu cầu của bạn và sẽ gọi lại sớm nhất.', 'success')
        session['lead_sent'] = True  # để trang sau báo cho GA4 đúng một lần
        return redirect(url_for('main.contact'))

    return render_template('public/contact.html', form=form, lead_sent=session.pop('lead_sent', False))
