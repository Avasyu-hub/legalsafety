from fastapi import FastAPI
from app.routers.case import router as case_router

app = FastAPI()
app.include_router(case_router)

# Check the internal _IncludedRouter
for i, r in enumerate(app.router.routes):
    p = getattr(r, 'path', 'N/A')
    m = getattr(r, 'methods', 'N/A')
    print(f"  {i}: {type(r).__name__} path={p} methods={m}")
    if hasattr(r, 'routes'):
        print(f"    Has routes attribute: {len(r.routes)} routes")
        for j, sr in enumerate(r.routes):
            sp = getattr(sr, 'path', 'N/A')
            sm = getattr(sr, 'methods', 'N/A')
            print(f"      {j}: {type(sr).__name__} path={sp} methods={sm}")