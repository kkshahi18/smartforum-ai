from fastapi import FastAPI, Depends, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select, text, delete
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session
from .database import get_db, settings
from .models import User, Post, Comment
from .schemas import (
    Register,
    Login,
    Token,
    PostCreate,
    PostOut,
    CommentCreate,
    CommentOut,
    FormatRequest,
)
from .security import (
    password_hash,
    create_token,
    current_user,
    authorize_post,
    verify_password,
    dummy_hash,
)
from . import ai

app = FastAPI(title="SmartForum AI", version="0.2.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/health/ready")
def ready(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        version = db.execute(
            text("SELECT version_num FROM alembic_version")
        ).scalar_one()
        if version != "0002_phase2":
            raise HTTPException(503, "Database migration required")
    except SQLAlchemyError:
        raise HTTPException(503, "Database unavailable or migration required") from None
    return {"status": "ready"}


@app.post("/auth/register", response_model=Token, status_code=201)
def register(data: Register, db: Session = Depends(get_db)):
    if db.scalar(select(User).where(User.email == data.email.lower())):
        raise HTTPException(409, "Email already registered")
    user = User(
        name=data.name,
        email=data.email.lower(),
        password_hash=password_hash.hash(data.password),
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Email already registered") from None
    db.refresh(user)
    return Token(access_token=create_token(user.id))


@app.post("/auth/login", response_model=Token)
def login(data: Login, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == data.email.lower()))
    valid = verify_password(data.password, user.password_hash if user else dummy_hash)
    if not user or not valid:
        raise HTTPException(401, "Invalid credentials")
    return Token(access_token=create_token(user.id))


@app.get("/auth/me")
def me(user: User = Depends(current_user)):
    return {"id": user.id, "name": user.name, "role": user.role}


@app.get("/posts", response_model=list[PostOut])
def list_posts(db: Session = Depends(get_db)):
    return db.scalars(select(Post).order_by(Post.created_at.desc()).limit(100)).all()


@app.post("/posts", response_model=PostOut, status_code=201)
def create_post(
    data: PostCreate, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    post = Post(user_id=user.id, **data.model_dump())
    db.add(post)
    db.commit()
    db.refresh(post)
    return post


@app.put("/posts/{post_id}", response_model=PostOut)
def edit_post(
    post_id: int,
    data: PostCreate,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    post = db.scalar(select(Post).where(Post.id == post_id).with_for_update())
    if not post:
        raise HTTPException(404, "Post not found")
    authorize_post(user, post.user_id)
    for key, value in data.model_dump().items():
        setattr(post, key, value)
    db.commit()
    db.refresh(post)
    return post


@app.delete("/posts/{post_id}", status_code=204)
def delete_post(
    post_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    post = db.scalar(select(Post).where(Post.id == post_id).with_for_update())
    if not post:
        raise HTTPException(404, "Post not found")
    authorize_post(user, post.user_id)
    db.execute(delete(Comment).where(Comment.post_id == post_id))
    db.delete(post)
    db.commit()
    return Response(status_code=204)


@app.get("/posts/{post_id}/comments", response_model=list[CommentOut])
def list_comments(post_id: int, db: Session = Depends(get_db)):
    if not db.get(Post, post_id):
        raise HTTPException(404, "Post not found")
    return db.scalars(
        select(Comment).where(Comment.post_id == post_id).order_by(Comment.created_at)
    ).all()


@app.post("/posts/{post_id}/comments", response_model=CommentOut, status_code=201)
def add_comment(
    post_id: int,
    data: CommentCreate,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    if not db.scalar(select(Post).where(Post.id == post_id).with_for_update()):
        raise HTTPException(404, "Post not found")
    if data.parent_id:
        parent = db.get(Comment, data.parent_id)
        if not parent or parent.post_id != post_id:
            raise HTTPException(400, "Invalid parent comment")
    comment = Comment(post_id=post_id, user_id=user.id, **data.model_dump())
    db.add(comment)
    db.commit()
    db.refresh(comment)
    return comment


@app.post("/ai/format")
def format_text(
    data: FormatRequest,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    if not settings.gemini_api_key:
        raise HTTPException(503, "Gemini API key not configured")
    ai.reserve_usage(db, user.id, len(data.text))
    return {"result": ai.generate(data.text, data.action)}
