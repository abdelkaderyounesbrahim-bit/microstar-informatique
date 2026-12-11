from __future__ import annotations

from datetime import datetime, timedelta
from html import escape
from pathlib import Path
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from jinja2 import Environment, FileSystemLoader, select_autoescape
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from database.session import get_db
from database.models import AdminUser, Order, OrderItem
from backend.app.api.deps import require_admin
from backend.app.api.serializers import order_out
from backend.app.core.config import settings
from backend.app.core.security import parse_local_date_boundary
from backend.app.schemas.requests import OrderInternalNoteInput, OrderStatusInput
from backend.app.core.cache import cache_invalidate_catalog
from backend.app.services.catalog import contains_pattern
from .admin_common import _csrf

router = APIRouter(prefix="/api/v1/admin", tags=["Administration"])

@router.get("/orders")
def list_orders(
    q: str = "",
    status: str = "",
    wilaya: str = "",
    date_from: str = "",
    date_to: str = "",
    page: int = 1,
    page_size: int = 50,
    _admin: AdminUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    if status not in {"", "new", "confirmed", "cancelled"}:
        raise HTTPException(status_code=422, detail="invalid_order_status_filter")

    stmt = select(Order).order_by(Order.created_at.desc())
    if status == "new":
        stmt = stmt.where(Order.status.in_(["new", "contacted"]))
    elif status in {"confirmed", "cancelled"}:
        stmt = stmt.where(Order.status == status)
    term = q.strip()[:120]
    if term:
        like = contains_pattern(term, max_length=120)
        stmt = stmt.where(or_(
            Order.reference.ilike(like, escape="\\"),
            Order.first_name.ilike(like, escape="\\"),
            Order.last_name.ilike(like, escape="\\"),
            Order.phone.ilike(like, escape="\\"),
            Order.wilaya.ilike(like, escape="\\"),
            Order.municipality.ilike(like, escape="\\"),
        ))
    if wilaya.strip():
        wilaya_pattern = contains_pattern(wilaya, max_length=100)
        stmt = stmt.where(Order.wilaya.ilike(wilaya_pattern, escape="\\"))
    try:
        if date_from:
            stmt = stmt.where(
                Order.created_at >= parse_local_date_boundary(date_from)
            )
        if date_to:
            stmt = stmt.where(
                Order.created_at < parse_local_date_boundary(date_to, end=True)
            )
        if date_from and date_to:
            from_day = datetime.fromisoformat(date_from).date()
            to_day = datetime.fromisoformat(date_to).date()
            if from_day > to_day:
                raise HTTPException(status_code=422, detail="invalid_order_date_range")
    except (ValueError, TypeError):
        raise HTTPException(status_code=422, detail="invalid_order_date_filter") from None
    page = max(1, page)
    page_size = max(1, min(100, page_size))
    count_stmt = select(func.count()).select_from(stmt.subquery())
    total = int(db.scalar(count_stmt) or 0)
    rows = db.scalars(stmt.offset((page - 1) * page_size).limit(page_size)).all()
    return {"items": [order_out(row) for row in rows], "total": total, "page": page, "page_size": page_size}


@router.get("/orders/print-pdf")
def print_orders_pdf(
    status: str = "",
    date_from: str = "",
    date_to: str = "",
    q: str = "",
    wilaya: str = "",
    _admin: AdminUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Export a printable, multi-page PDF using the same order filters as the admin list."""
    if status not in {"", "new", "confirmed", "cancelled"}:
        raise HTTPException(status_code=422, detail="invalid_order_status_filter")
    stmt = select(Order).options(selectinload(Order.items)).order_by(Order.created_at.desc())
    if status == "new":
        stmt = stmt.where(Order.status.in_(["new", "contacted"]))
    elif status:
        stmt = stmt.where(Order.status == status)
    term = q.strip()[:120]
    if term:
        like = contains_pattern(term, max_length=120)
        stmt = stmt.where(or_(
            Order.reference.ilike(like, escape="\\"),
            Order.first_name.ilike(like, escape="\\"),
            Order.last_name.ilike(like, escape="\\"),
            Order.phone.ilike(like, escape="\\"),
            Order.wilaya.ilike(like, escape="\\"),
            Order.municipality.ilike(like, escape="\\"),
        ))
    if wilaya.strip():
        stmt = stmt.where(Order.wilaya.ilike(contains_pattern(wilaya, max_length=100), escape="\\"))
    try:
        if date_from:
            stmt = stmt.where(Order.created_at >= parse_local_date_boundary(date_from))
        if date_to:
            stmt = stmt.where(Order.created_at < parse_local_date_boundary(date_to, end=True))
        if date_from and date_to and datetime.fromisoformat(date_from).date() > datetime.fromisoformat(date_to).date():
            raise HTTPException(status_code=422, detail="invalid_order_date_range")
    except (ValueError, TypeError):
        raise HTTPException(status_code=422, detail="invalid_order_date_filter") from None

    rows = db.scalars(stmt.limit(1000)).all()
    if len(rows) >= 1000:
        raise HTTPException(status_code=422, detail="print_range_too_large_refine_filters")

    status_labels = {"new": "Pending / جديدة", "contacted": "Contacted / قيد الاتصال", "confirmed": "Confirmed / مؤكدة", "cancelled": "Cancelled / ملغاة"}
    pages = []
    for order in rows:
        items_html = "".join(
            f"<tr><td>{escape(item.product_name)}</td><td>{escape(item.sku or '')}</td><td>{item.quantity}</td><td>{float(item.unit_price):,.2f} DZD</td><td>{float(item.line_total):,.2f} DZD</td></tr>"
            for item in order.items
        )
        created = (order.created_at + timedelta(hours=1)).strftime("%Y-%m-%d %H:%M")
        pages.append(f"""
        <section class="order-page">
          <header><div><h1>MICROSTAR INFORMATIQUE</h1><p>Order sheet · Tiaret</p></div><div class="reference">{escape(order.reference)}<small>{escape(created)}</small></div></header>
          <div class="status">{escape(status_labels.get(order.status, order.status))}</div>
          <h2>Customer information</h2>
          <div class="customer"><span><b>Name</b>{escape(order.first_name)} {escape(order.last_name)}</span><span><b>Phone</b>{escape(order.phone)}</span><span><b>Wilaya</b>{escape(order.wilaya)}</span><span><b>Municipality</b>{escape(order.municipality)}</span><span class="wide"><b>Address</b>{escape(order.address or '—')}</span></div>
          <h2>Products</h2>
          <table><thead><tr><th>Product</th><th>SKU</th><th>Qty</th><th>Unit price</th><th>Total</th></tr></thead><tbody>{items_html}</tbody></table>
          <div class="totals"><strong>Product subtotal: {float(order.subtotal):,.2f} DZD</strong><strong>Order total: {float(order.total):,.2f} DZD</strong></div>
          {f'<p class="note"><b>Customer note:</b> {escape(order.customer_note)}</p>' if order.customer_note else ''}
          {f'<p class="note internal"><b>Internal note:</b> {escape(order.internal_note)}</p>' if order.internal_note else ''}
          <footer>Printed from MICROSTAR Back Office · Confirm orders by phone.</footer>
        </section>""")
    content = "".join(pages) if pages else '<section class="empty"><h1>MICROSTAR INFORMATIQUE</h1><p>No orders match the selected filters.</p></section>'
    html_doc = f"""<!doctype html><html><head><meta charset="utf-8"><style>
      @page {{ size:A4; margin:13mm }} *{{box-sizing:border-box}} body{{font-family:Arial,sans-serif;color:#173746;font-size:11px}}
      .order-page{{page-break-after:always;min-height:260mm;position:relative}} .order-page:last-child{{page-break-after:auto}}
      header{{display:flex;justify-content:space-between;align-items:flex-start;border-bottom:2px solid #0c7585;padding-bottom:12px}}
      h1{{font-size:20px;margin:0;color:#082d41}} header p{{margin:4px 0;color:#6b818a}} .reference{{font-size:16px;font-weight:bold;text-align:right}} .reference small{{display:block;font-size:10px;color:#758890;margin-top:4px}}
      .status{{display:inline-block;margin:12px 0;padding:6px 10px;border-radius:14px;background:#e9f3f5;color:#0c6474;font-weight:bold}}
      h2{{font-size:13px;color:#0c6474;margin:16px 0 7px}} .customer{{display:grid;grid-template-columns:1fr 1fr;gap:8px;padding:10px;background:#f5f8f9;border-radius:8px}}
      .customer span{{display:block}} .customer b{{display:block;color:#6c8088;font-size:9px;text-transform:uppercase;margin-bottom:2px}} .customer .wide{{grid-column:1/-1}}
      table{{width:100%;border-collapse:collapse;margin-top:8px}} th{{background:#eff5f6;text-align:left;font-size:9px}} th,td{{padding:8px 6px;border-bottom:1px solid #e5edef;vertical-align:top}}
      .totals{{display:flex;justify-content:flex-end;gap:18px;margin-top:14px;font-size:12px}} .note{{margin-top:14px;padding:9px;background:#f5f8f9;border-radius:6px;line-height:1.6}} .internal{{background:#fff7e9}}
      footer{{position:absolute;bottom:0;left:0;right:0;border-top:1px solid #e2eaec;padding-top:7px;color:#8da0a7;font-size:9px}}
      .empty{{padding:30px;border:1px dashed #d5e2e6}}
    </style></head><body>{content}</body></html>"""
    from weasyprint import HTML
    pdf = HTML(string=html_doc, base_url=str(Path.cwd())).write_pdf()
    filename = f"MICROSTAR-orders-{status or 'all'}-{date_from or 'from-start'}-{date_to or 'today'}.pdf"
    return Response(pdf, media_type="application/pdf", headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}"})


@router.get("/orders/{order_id}")
def get_order(order_id: int, _admin: AdminUser = Depends(require_admin), db: Session = Depends(get_db)):
    order = db.scalar(select(Order).options(selectinload(Order.items).selectinload(OrderItem.product)).where(Order.id == order_id))
    if not order:
        raise HTTPException(status_code=404, detail="order_not_found")
    return order_out(order, include_items=True)

@router.patch("/orders/{order_id}/status")
def update_order_status(order_id: int, payload: OrderStatusInput, request: Request,
                        _admin: AdminUser = Depends(require_admin), db: Session = Depends(get_db)):
    _csrf(request)
    order = db.get(Order, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="order_not_found")
    order.status = payload.status
    db.commit()
    cache_invalidate_catalog()
    return {"ok": True, "status": order.status}



@router.patch("/orders/{order_id}/internal-note")
def update_order_internal_note(order_id: int, payload: OrderInternalNoteInput, request: Request,
                               _admin: AdminUser = Depends(require_admin), db: Session = Depends(get_db)):
    _csrf(request)
    order = db.get(Order, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="order_not_found")
    order.internal_note = payload.internal_note
    db.commit()
    return {"ok": True, "internal_note": order.internal_note}

@router.get("/orders/{order_id}/pdf")
def order_pdf(order_id: int, _admin: AdminUser = Depends(require_admin), db: Session = Depends(get_db)):
    order = db.scalar(select(Order).options(selectinload(Order.items)).where(Order.id == order_id))
    if not order:
        raise HTTPException(status_code=404, detail="order_not_found")
    template_root = Path(__file__).resolve().parents[2] / "templates"
    env = Environment(loader=FileSystemLoader(str(template_root)), autoescape=select_autoescape(["html", "xml"]))
    template = env.get_template("pdf/order.html")
    local_date = (order.created_at + timedelta(hours=1)).strftime("%Y-%m-%d %H:%M")
    html = template.render(order=order, store=settings, order_date=local_date)
    from weasyprint import HTML
    pdf = HTML(string=html).write_pdf()
    filename = f"MICROSTAR-{order.reference}.pdf"
    return Response(
        pdf,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}"
        },
    )
