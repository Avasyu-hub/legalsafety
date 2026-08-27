from fastapi import FastAPI
from app.routers.case import router as case_router

app = FastAPI()
print("Before include_router:")
for i, r in enumerate(app.router.routes):
    p = getattr(r, 'path', 'N/A')
    m = getattr(r, 'methods', 'N/A')
    print(f"  {i}: {type(r).__name__} path={p} methods={m}")

app.include_router(case_router)
print()
print("After include_router:")
for i, r in enumerate(app.router.routes):
    p = getattr(r, 'path', 'N/A')
    m = getattr(r, 'methods', 'N/A')
    print(f"  {i}: {type(r).__name__} path={p} methods={m}")