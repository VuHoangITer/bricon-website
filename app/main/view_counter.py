from sqlalchemy import func

from app import db


def count_view(item, column):
    """
    Tăng lượt xem mà không đổi updated_at, để ngày cập nhật khai cho Google
    chỉ thay đổi khi nội dung thật sự được sửa.
    """
    model = type(item)
    db.session.query(model).filter(model.id == item.id).update(
        {column: func.coalesce(column, 0) + 1, model.updated_at: model.updated_at},
        synchronize_session=False
    )
    db.session.commit()
