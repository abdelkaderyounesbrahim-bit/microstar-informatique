from __future__ import annotations

import re
from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from database.models import AdminUser, BlogPost, utcnow_naive
from database.session import get_db
from backend.app.api.deps import require_admin
from backend.app.api.serializers import blog_post_out
from backend.app.schemas.requests import BlogPostInput
from backend.app.core.cache import cache_invalidate_catalog
from backend.app.core.security import delete_blog_cover, save_blog_cover, slugify
from .admin_common import _csrf

router = APIRouter(prefix="/api/v1/admin", tags=["Administration"])


def _safe_slug(value: str) -> str:
    slug = slugify(value)[:220].strip("-")
    if not slug:
        slug = re.sub(r"[^a-z0-9-]", "", value.lower().replace(" ", "-"))[:220].strip("-")
    return slug


@router.post("/blog/upload-cover")
async def upload_blog_cover(
    request: Request,
    file: UploadFile = File(...),
    _admin: AdminUser = Depends(require_admin),
):
    _csrf(request)
    try:
        image_path = await save_blog_cover(file)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    if not image_path:
        raise HTTPException(status_code=422, detail="image_required")
    return {"image_path": image_path}


@router.get("/blog")
def list_blog_posts(_admin: AdminUser = Depends(require_admin), db: Session = Depends(get_db)):
    rows = db.scalars(select(BlogPost).order_by(BlogPost.updated_at.desc())).all()
    return {"items": [blog_post_out(row) for row in rows]}


@router.post("/blog")
def create_blog_post(payload: BlogPostInput, request: Request, _admin: AdminUser = Depends(require_admin), db: Session = Depends(get_db)):
    _csrf(request)
    slug = _safe_slug(payload.slug or payload.title)
    if not slug:
        raise HTTPException(status_code=422, detail="article_slug_required")
    post = BlogPost(
        title=payload.title, slug=slug, excerpt=payload.excerpt, content=payload.content,
        cover_image=payload.cover_image, meta_title=(payload.meta_title or payload.title)[:180],
        meta_description=(payload.meta_description or payload.excerpt)[:320], is_published=payload.is_published,
        published_at=utcnow_naive() if payload.is_published else None,
    )
    db.add(post)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="article_slug_exists") from None
    db.refresh(post)
    cache_invalidate_catalog()
    return blog_post_out(post)


@router.put("/blog/{post_id}")
def update_blog_post(post_id: int, payload: BlogPostInput, request: Request, _admin: AdminUser = Depends(require_admin), db: Session = Depends(get_db)):
    _csrf(request)
    post = db.get(BlogPost, post_id)
    if post is None:
        raise HTTPException(status_code=404, detail="article_not_found")
    was_published = post.is_published
    previous_cover = post.cover_image
    post.title = payload.title
    post.slug = _safe_slug(payload.slug or payload.title)
    post.excerpt = payload.excerpt
    post.content = payload.content
    post.cover_image = payload.cover_image
    post.meta_title = (payload.meta_title or payload.title)[:180]
    post.meta_description = (payload.meta_description or payload.excerpt)[:320]
    post.is_published = payload.is_published
    if payload.is_published and not was_published and post.published_at is None:
        post.published_at = utcnow_naive()
    if not payload.is_published:
        post.published_at = None
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="article_slug_exists") from None
    db.refresh(post)
    if previous_cover != post.cover_image:
        delete_blog_cover(previous_cover)
    cache_invalidate_catalog()
    return blog_post_out(post)


@router.delete("/blog/{post_id}")
def delete_blog_post(post_id: int, request: Request, _admin: AdminUser = Depends(require_admin), db: Session = Depends(get_db)):
    _csrf(request)
    post = db.get(BlogPost, post_id)
    if post is None:
        raise HTTPException(status_code=404, detail="article_not_found")
    old_cover = post.cover_image
    db.delete(post)
    db.commit()
    delete_blog_cover(old_cover)
    cache_invalidate_catalog()
    return {"ok": True}
